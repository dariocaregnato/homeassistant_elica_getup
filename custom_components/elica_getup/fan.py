"""Fan platform for Elica Getup hood extraction control."""
from __future__ import annotations

from typing import Any

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util.percentage import (
    ordered_list_item_to_percentage,
    percentage_to_ordered_list_item,
)

from .const import (
    CAP_FAN_MODE,
    CAP_FAN_SPEED,
    DOMAIN,
    FAN_MODE_BOOST_1,
    FAN_MODE_BOOST_2,
    FAN_MODE_MANUAL,
    FAN_OFF_CAPS,
    FILTER_CHARCOAL,
    FILTER_GREASE,
    ORDERED_NAMED_FAN_SPEEDS,
    SPEED_TO_CAPS,
)
from .coordinator import ElicaDataUpdateCoordinator
from .entity import ElicaEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Elica Getup fan entities from a config entry."""
    coordinator: ElicaDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        ElicaFan(coordinator, device_id) for device_id in coordinator.data
    )


class ElicaFan(ElicaEntity, FanEntity):
    """Representation of an Elica GetUp hood fan."""

    _attr_translation_key = "fan"
    _attr_supported_features = (
        FanEntityFeature.SET_SPEED
        | FanEntityFeature.TURN_OFF
        | FanEntityFeature.TURN_ON
        | FanEntityFeature.PRESET_MODE
    )
    _attr_speed_count = len(ORDERED_NAMED_FAN_SPEEDS)
    _attr_preset_modes = ORDERED_NAMED_FAN_SPEEDS

    def __init__(
        self,
        coordinator: ElicaDataUpdateCoordinator,
        device_id: str,
    ) -> None:
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{device_id}_fan"

    @property
    def is_on(self) -> bool:
        """Return True if the fan is running (normal speed or boost)."""
        device = self.device
        if device is None:
            return False
        return (
            int(device.get(CAP_FAN_SPEED, 0)) > 0
            or int(device.get(CAP_FAN_MODE, 0)) > FAN_MODE_MANUAL
        )

    @property
    def preset_mode(self) -> str | None:
        """Return the active speed preset name."""
        device = self.device
        if device is None:
            return None
        mode = int(device.get(CAP_FAN_MODE, 0))
        speed = int(device.get(CAP_FAN_SPEED, 0))
        if mode == FAN_MODE_BOOST_2:
            return "Boost 2"
        if mode == FAN_MODE_BOOST_1:
            return "Boost 1"
        if speed in (1, 2, 3):
            return str(speed)
        return None

    @property
    def percentage(self) -> int:
        """Return the current speed percentage (0-100)."""
        mode = self.preset_mode
        if mode in ORDERED_NAMED_FAN_SPEEDS:
            return ordered_list_item_to_percentage(ORDERED_NAMED_FAN_SPEEDS, mode)
        return 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose filter efficiency values as optional diagnostic attributes."""
        device = self.device
        if device is None:
            return {}
        attrs: dict[str, Any] = {}
        if FILTER_GREASE in device:
            attrs["grease_filter_efficiency"] = device[FILTER_GREASE]
        if FILTER_CHARCOAL in device:
            attrs["charcoal_filter_efficiency"] = device[FILTER_CHARCOAL]
        return attrs

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Turn on the fan (defaults to speed 1 / 20% when unspecified)."""
        if percentage is not None:
            await self.async_set_percentage(percentage)
            return
        if preset_mode is not None:
            await self.async_set_preset_mode(preset_mode)
            return
        await self.async_set_preset_mode(ORDERED_NAMED_FAN_SPEEDS[0])

    async def async_set_percentage(self, percentage: int) -> None:
        """Set the fan speed by percentage (0 turns off)."""
        if percentage <= 0:
            await self.async_turn_off()
            return
        speed = percentage_to_ordered_list_item(ORDERED_NAMED_FAN_SPEEDS, percentage)
        await self.async_set_preset_mode(speed)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set the fan speed by named preset."""
        caps = SPEED_TO_CAPS.get(preset_mode)
        if caps is None:
            raise ValueError(
                f"Invalid preset mode '{preset_mode}'. Valid modes: {ORDERED_NAMED_FAN_SPEEDS}"
            )
        await self.coordinator.async_set_capabilities(
            self._device_id,
            "fan",
            caps,
            require_open=True,
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the fan (properly exiting Boost 1 / Boost 2 modes)."""
        if self.coordinator.auto_close_on_fan_off:
            await self.coordinator.async_close_hood(self._device_id)
            return

        await self.coordinator.async_set_capabilities(
            self._device_id,
            "fan",
            FAN_OFF_CAPS,
            require_open=False,
        )
