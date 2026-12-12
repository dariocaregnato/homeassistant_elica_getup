"""DataUpdateCoordinator for the Elica Getup integration."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
import time
from typing import Any, Literal

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ElicaApiClient, ElicaApiError, ElicaAuthError
from .const import (
    CAP_FAN_MODE,
    CAP_FAN_SPEED,
    CAP_LIGHT_BRIGHTNESS,
    CAP_POSITION,
    CONF_AUTO_CLOSE_ON_FAN_OFF,
    CONF_DEVICE_NAME,
    CONF_MOVEMENT_DURATION,
    CONF_SCAN_INTERVAL,
    DEFAULT_AUTO_CLOSE_ON_FAN_OFF,
    DEFAULT_DEVICE_NAME,
    DEFAULT_MOVEMENT_DURATION,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    FAN_MODE_MANUAL,
    FILTERS_BY_TYPE,
    POS_CLOSE_CMD,
    POS_CLOSED_STATE,
    POS_OPEN,
)

_LOGGER = logging.getLogger(__name__)

MovementDirection = Literal["open", "closed"]

# Grace period after sending a command during which a scheduled poll will not
# overwrite optimistic state with stale cloud data.
_OPTIMISTIC_POLL_GUARD_SECONDS = 6.0
# Delay between shutting off fan/light and lowering the hood
_CLOSE_PRE_DELAY_SECONDS = 1.5
# Small delay before sending early follow-up command while hood starts raising
_EARLY_FOLLOWUP_DELAY_SECONDS = 1.5
# Delay before fetching ground truth from cloud after a command completes
_POST_COMMAND_REFRESH_DELAY_SECONDS = 3.0


class ElicaDataUpdateCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Coordinator managing polling, optimistic state, and non-blocking hood motion."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: ElicaApiClient,
        entry: ConfigEntry,
    ) -> None:
        self.client = client
        self.config_entry = entry

        scan_interval = int(
            entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )

        self._moving_to: dict[str, MovementDirection | None] = {}
        self._movement_tasks: dict[str, asyncio.Task[None]] = {}
        self._refresh_tasks: dict[str, asyncio.Task[None]] = {}
        self._pending_open_actions: dict[str, dict[str, dict[str, int]]] = {}
        self._optimistic_guard_until: dict[str, float] = {}

    @property
    def device_name(self) -> str:
        """Return the configured device name."""
        return str(
            self.config_entry.data.get(CONF_DEVICE_NAME, DEFAULT_DEVICE_NAME)
        )

    @property
    def movement_duration(self) -> float:
        """Return configured hood movement duration in seconds."""
        return float(
            self.config_entry.options.get(
                CONF_MOVEMENT_DURATION, DEFAULT_MOVEMENT_DURATION
            )
        )

    @property
    def auto_close_on_fan_off(self) -> bool:
        """Return whether turning off the fan should also close the hood."""
        return bool(
            self.config_entry.options.get(
                CONF_AUTO_CLOSE_ON_FAN_OFF, DEFAULT_AUTO_CLOSE_ON_FAN_OFF
            )
        )

    def get_movement(self, device_id: str) -> MovementDirection | None:
        """Return current simulated movement direction ('open', 'closed', or None)."""
        return self._moving_to.get(device_id)

    def is_hood_open(self, device_id: str) -> bool:
        """Return True if the hood is currently reported as open (raised)."""
        device = (self.data or {}).get(device_id)
        if not device:
            return False
        return int(device.get(CAP_POSITION, POS_OPEN)) == POS_OPEN

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """Fetch latest state from the Elica cloud."""
        try:
            devices = await self.client.async_get_devices()
        except ElicaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except ElicaApiError as err:
            raise UpdateFailed(str(err)) from err

        now = time.monotonic()
        existing = self.data or {}
        merged: dict[str, dict[str, Any]] = {}

        for device_id, cloud_device in devices.items():
            prev_device = existing.get(device_id)
            in_motion = self._moving_to.get(device_id) is not None
            in_guard = now < self._optimistic_guard_until.get(device_id, 0.0)

            if prev_device and (in_motion or in_guard):
                # Keep optimistic control states while a command or motion is in flight,
                # while still updating filters and metadata from the cloud.
                combined = dict(cloud_device)
                for cap_key in (
                    CAP_POSITION,
                    CAP_FAN_MODE,
                    CAP_FAN_SPEED,
                    CAP_LIGHT_BRIGHTNESS,
                ):
                    if cap_key in prev_device:
                        combined[cap_key] = prev_device[cap_key]
                merged[device_id] = combined
            else:
                merged[device_id] = cloud_device

        return merged

    def _apply_local_caps(self, device_id: str, caps: dict[str, int]) -> None:
        """Apply optimistic capability values locally and notify all entities."""
        current = {k: dict(v) for k, v in (self.data or {}).items()}
        if device_id in current:
            current[device_id].update(caps)
        self._optimistic_guard_until[device_id] = (
            time.monotonic() + _OPTIMISTIC_POLL_GUARD_SECONDS
        )
        self.async_set_updated_data(current)

    def _notify_state(self) -> None:
        """Push current coordinator data to all subscribed entities."""
        self.async_set_updated_data(dict(self.data or {}))

    def _cancel_task(self, task_map: dict[str, asyncio.Task[None]], device_id: str) -> None:
        """Cancel and remove a tracked background task if still running."""
        task = task_map.pop(device_id, None)
        if task and not task.done():
            task.cancel()

    def _schedule_delayed_refresh(
        self,
        device_id: str,
        delay: float = _POST_COMMAND_REFRESH_DELAY_SECONDS,
    ) -> None:
        """Schedule a single debounced cloud refresh after a command."""
        self._cancel_task(self._refresh_tasks, device_id)

        async def _delayed_refresh() -> None:
            try:
                await asyncio.sleep(delay)
                # Expire guard so the verification poll accepts real cloud state
                if self._moving_to.get(device_id) is None:
                    self._optimistic_guard_until[device_id] = 0.0
                    await self.async_request_refresh()
            except asyncio.CancelledError:
                return
            except Exception as err:  # pragma: no cover - defensive
                _LOGGER.debug("Post-command refresh error for %s: %s", device_id, err)

        self._refresh_tasks[device_id] = self.hass.async_create_task(_delayed_refresh())

    async def async_open_hood(
        self,
        device_id: str,
        *,
        pending_category: Literal["fan", "light"] | None = None,
        pending_caps: dict[str, int] | None = None,
    ) -> None:
        """Open (raise) the hood without blocking the HA service call."""
        self._cancel_task(self._movement_tasks, device_id)
        self._cancel_task(self._refresh_tasks, device_id)

        try:
            await self.client.async_send_capabilities(device_id, {CAP_POSITION: POS_OPEN})
        except ElicaApiError as err:
            raise HomeAssistantError(f"Failed to open hood: {err}") from err

        self._moving_to[device_id] = "open"
        if pending_category and pending_caps:
            self._pending_open_actions.setdefault(device_id, {})[pending_category] = dict(
                pending_caps
            )
            self._apply_local_caps(device_id, pending_caps)
        else:
            self._notify_state()

        self._movement_tasks[device_id] = self.hass.async_create_task(
            self._async_finish_open(device_id)
        )

    async def _async_finish_open(self, device_id: str) -> None:
        """Background task that completes hood opening and flushes queued commands."""
        try:
            # If any fan/light command was queued while opening, try sending it
            # early in case the hood accepts it during motion, then re-confirm
            # once fully open.
            early_delay = min(_EARLY_FOLLOWUP_DELAY_SECONDS, self.movement_duration)
            await asyncio.sleep(early_delay)

            early_actions = self._merge_pending_actions(device_id)
            if early_actions:
                try:
                    await self.client.async_send_capabilities(device_id, early_actions)
                except ElicaApiError as err:
                    _LOGGER.debug(
                        "Early follow-up command during hood raise failed (will retry when open): %s",
                        err,
                    )

            remaining = max(0.0, self.movement_duration - early_delay)
            if remaining > 0:
                await asyncio.sleep(remaining)

            self._moving_to[device_id] = None
            self._apply_local_caps(device_id, {CAP_POSITION: POS_OPEN})

            final_actions = self._pop_pending_actions(device_id)
            if final_actions:
                try:
                    await self.client.async_send_capabilities(device_id, final_actions)
                    self._apply_local_caps(device_id, final_actions)
                except ElicaApiError as err:
                    _LOGGER.warning(
                        "Failed sending queued post-open capabilities %s to %s: %s",
                        final_actions,
                        device_id,
                        err,
                    )

            self._schedule_delayed_refresh(device_id)
        except asyncio.CancelledError:
            return

    async def async_close_hood(self, device_id: str) -> None:
        """Turn off fan/light and close (lower) the hood without blocking HA."""
        self._cancel_task(self._movement_tasks, device_id)
        self._cancel_task(self._refresh_tasks, device_id)
        self._pending_open_actions.pop(device_id, None)

        shutdown_caps = {
            CAP_LIGHT_BRIGHTNESS: 0,
            CAP_FAN_MODE: FAN_MODE_MANUAL,
            CAP_FAN_SPEED: 0,
        }
        try:
            await self.client.async_send_capabilities(device_id, shutdown_caps)
        except ElicaApiError as err:
            raise HomeAssistantError(f"Failed to turn off hood before closing: {err}") from err

        self._moving_to[device_id] = "closed"
        self._apply_local_caps(device_id, shutdown_caps)

        self._movement_tasks[device_id] = self.hass.async_create_task(
            self._async_finish_close(device_id)
        )

    async def _async_finish_close(self, device_id: str) -> None:
        """Background task that sends the lower command and completes hood closing."""
        try:
            await asyncio.sleep(_CLOSE_PRE_DELAY_SECONDS)
            try:
                await self.client.async_send_capabilities(
                    device_id, {CAP_POSITION: POS_CLOSE_CMD}
                )
            except ElicaApiError as err:
                _LOGGER.error("Failed to send hood close command for %s: %s", device_id, err)
                self._moving_to[device_id] = None
                self._optimistic_guard_until[device_id] = 0.0
                self._notify_state()
                await self.async_request_refresh()
                return

            await asyncio.sleep(self.movement_duration)
            self._moving_to[device_id] = None
            self._apply_local_caps(
                device_id,
                {
                    CAP_POSITION: POS_CLOSED_STATE,
                    CAP_LIGHT_BRIGHTNESS: 0,
                    CAP_FAN_MODE: FAN_MODE_MANUAL,
                    CAP_FAN_SPEED: 0,
                },
            )
            self._schedule_delayed_refresh(device_id)
        except asyncio.CancelledError:
            return

    def _merge_pending_actions(self, device_id: str) -> dict[str, int]:
        """Combine pending capability actions for a device without clearing them."""
        merged: dict[str, int] = {}
        for caps in self._pending_open_actions.get(device_id, {}).values():
            merged.update(caps)
        return merged

    def _pop_pending_actions(self, device_id: str) -> dict[str, int]:
        """Combine and clear pending capability actions for a device."""
        merged = self._merge_pending_actions(device_id)
        self._pending_open_actions.pop(device_id, None)
        return merged

    async def async_set_capabilities(
        self,
        device_id: str,
        category: Literal["fan", "light"],
        caps: dict[str, int],
        *,
        require_open: bool,
    ) -> None:
        """Send fan or light capabilities, opening the hood asynchronously if needed."""
        moving = self._moving_to.get(device_id)

        if require_open and (moving == "closed" or (moving is None and not self.is_hood_open(device_id))):
            # Raise the hood immediately (non-blocking) and queue the desired state
            await self.async_open_hood(
                device_id,
                pending_category=category,
                pending_caps=caps,
            )
            return

        if require_open and moving == "open":
            # Hood is already rising: update queued target so final state matches latest request
            self._pending_open_actions.setdefault(device_id, {})[category] = dict(caps)
            self._apply_local_caps(device_id, caps)
            try:
                await self.client.async_send_capabilities(device_id, caps)
            except ElicaApiError as err:
                _LOGGER.debug(
                    "Command %s while hood is opening failed (will retry when open): %s",
                    caps,
                    err,
                )
            return

        # Hood is open or action does not require opening (e.g. turn_off)
        if not require_open and device_id in self._pending_open_actions:
            self._pending_open_actions[device_id].pop(category, None)

        try:
            await self.client.async_send_capabilities(device_id, caps)
        except ElicaApiError as err:
            raise HomeAssistantError(f"Failed to send Elica command: {err}") from err

        self._apply_local_caps(device_id, caps)
        self._schedule_delayed_refresh(device_id)

    async def async_reset_filter(
        self,
        device_id: str,
        filter_type: Literal["grease", "charcoal"],
    ) -> None:
        """Reset a hood filter counter via the Elica cloud API and refresh state."""
        device = (self.data or {}).get(device_id)
        filter_info = (device or {}).get(FILTERS_BY_TYPE, {}).get(filter_type)
        filter_id = filter_info.get("id") if isinstance(filter_info, dict) else None
        if filter_id is None:
            raise HomeAssistantError(
                f"Cannot reset {filter_type} filter: filter ID not available"
            )

        try:
            await self.client.async_reset_filter(device_id, int(filter_id))
        except ElicaApiError as err:
            raise HomeAssistantError(
                f"Failed to reset {filter_type} filter: {err}"
            ) from err

        self._optimistic_guard_until[device_id] = 0.0
        await self.async_request_refresh()

    def async_cancel_background_tasks(self) -> None:
        """Cancel all running background movement and refresh tasks on unload."""
        for task in list(self._movement_tasks.values()):
            if not task.done():
                task.cancel()
        self._movement_tasks.clear()

        for task in list(self._refresh_tasks.values()):
            if not task.done():
                task.cancel()
        self._refresh_tasks.clear()

        self._moving_to.clear()
        self._pending_open_actions.clear()
