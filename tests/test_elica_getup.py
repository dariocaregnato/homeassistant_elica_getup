"""Unit tests for the refactored Elica Getup integration."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import json
import sys
import types
import unittest
from unittest.mock import MagicMock

# ---------------------------------------------------------------------------
# Lightweight Home Assistant stubs so tests run anywhere without HA installed
# ---------------------------------------------------------------------------


def _install_ha_stubs() -> None:
    if "homeassistant" in sys.modules:
        return

    ha = types.ModuleType("homeassistant")
    sys.modules["homeassistant"] = ha

    # homeassistant.const
    const_mod = types.ModuleType("homeassistant.const")
    const_mod.CONF_PASSWORD = "password"
    const_mod.CONF_USERNAME = "username"
    const_mod.PERCENTAGE = "%"

    class Platform:
        LIGHT = "light"
        FAN = "fan"
        SENSOR = "sensor"
        COVER = "cover"
        BUTTON = "button"

    class EntityCategory:
        CONFIG = "config"

    const_mod.Platform = Platform
    const_mod.EntityCategory = EntityCategory
    sys.modules["homeassistant.const"] = const_mod

    # homeassistant.core
    core_mod = types.ModuleType("homeassistant.core")

    class HomeAssistant:
        def __init__(self) -> None:
            self.data: dict = {}

        def async_create_task(self, coro):
            return asyncio.create_task(coro)

    core_mod.HomeAssistant = HomeAssistant
    core_mod.callback = lambda fn: fn
    sys.modules["homeassistant.core"] = core_mod

    # homeassistant.exceptions
    exc_mod = types.ModuleType("homeassistant.exceptions")

    class HomeAssistantError(Exception):
        pass

    class ConfigEntryAuthFailed(HomeAssistantError):
        pass

    exc_mod.HomeAssistantError = HomeAssistantError
    exc_mod.ConfigEntryAuthFailed = ConfigEntryAuthFailed
    sys.modules["homeassistant.exceptions"] = exc_mod

    # homeassistant.config_entries
    ce_mod = types.ModuleType("homeassistant.config_entries")

    class ConfigEntry:
        def __init__(self, data: dict, options: dict | None = None, entry_id: str = "e1") -> None:
            self.data = data
            self.options = options or {}
            self.entry_id = entry_id

    class ConfigFlow:
        def __init_subclass__(cls, **kwargs):
            super().__init_subclass__()

    class OptionsFlow:
        pass

    ce_mod.ConfigEntry = ConfigEntry
    ce_mod.ConfigFlow = ConfigFlow
    ce_mod.OptionsFlow = OptionsFlow
    sys.modules["homeassistant.config_entries"] = ce_mod

    # homeassistant.data_entry_flow
    def_mod = types.ModuleType("homeassistant.data_entry_flow")
    def_mod.FlowResult = dict
    sys.modules["homeassistant.data_entry_flow"] = def_mod

    # homeassistant.helpers.*
    helpers_mod = types.ModuleType("homeassistant.helpers")
    sys.modules["homeassistant.helpers"] = helpers_mod

    aiohttp_mod = types.ModuleType("homeassistant.helpers.aiohttp_client")
    aiohttp_mod.async_get_clientsession = lambda hass: MagicMock()
    sys.modules["homeassistant.helpers.aiohttp_client"] = aiohttp_mod

    dr_mod = types.ModuleType("homeassistant.helpers.device_registry")

    class DeviceInfo(dict):
        pass

    dr_mod.DeviceInfo = DeviceInfo
    sys.modules["homeassistant.helpers.device_registry"] = dr_mod

    ep_mod = types.ModuleType("homeassistant.helpers.entity_platform")
    ep_mod.AddEntitiesCallback = object
    sys.modules["homeassistant.helpers.entity_platform"] = ep_mod

    uc_mod = types.ModuleType("homeassistant.helpers.update_coordinator")

    class UpdateFailed(Exception):
        pass

    class DataUpdateCoordinator:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, hass, logger, *, name: str, update_interval: timedelta) -> None:
            self.hass = hass
            self.logger = logger
            self.name = name
            self.update_interval = update_interval
            self.data = None
            self.last_update_success = True
            self._listeners: list = []

        async def async_refresh(self) -> None:
            self.data = await self._async_update_data()
            self.last_update_success = True
            for cb in list(self._listeners):
                cb()

        async def async_request_refresh(self) -> None:
            await self.async_refresh()

        def async_set_updated_data(self, data) -> None:
            self.data = data
            self.last_update_success = True
            for cb in list(self._listeners):
                cb()

    class CoordinatorEntity:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, coordinator) -> None:
            self.coordinator = coordinator

        @property
        def available(self) -> bool:
            return bool(self.coordinator.last_update_success)

    uc_mod.UpdateFailed = UpdateFailed
    uc_mod.DataUpdateCoordinator = DataUpdateCoordinator
    uc_mod.CoordinatorEntity = CoordinatorEntity
    sys.modules["homeassistant.helpers.update_coordinator"] = uc_mod

    # homeassistant.util.percentage
    util_mod = types.ModuleType("homeassistant.util")
    sys.modules["homeassistant.util"] = util_mod

    pct_mod = types.ModuleType("homeassistant.util.percentage")

    def ordered_list_item_to_percentage(ordered_list, item) -> int:
        idx = ordered_list.index(item)
        return int((idx + 1) * 100 / len(ordered_list))

    def percentage_to_ordered_list_item(ordered_list, percentage: int):
        idx = min(
            len(ordered_list) - 1,
            max(0, int((percentage - 1) * len(ordered_list) / 100)),
        )
        return ordered_list[idx]

    pct_mod.ordered_list_item_to_percentage = ordered_list_item_to_percentage
    pct_mod.percentage_to_ordered_list_item = percentage_to_ordered_list_item
    sys.modules["homeassistant.util.percentage"] = pct_mod

    # homeassistant.components.*
    comp_mod = types.ModuleType("homeassistant.components")
    sys.modules["homeassistant.components"] = comp_mod

    cover_mod = types.ModuleType("homeassistant.components.cover")

    class CoverEntity:
        pass

    class CoverDeviceClass:
        SHADE = "shade"

    class CoverEntityFeature:
        OPEN = 1
        CLOSE = 2

    cover_mod.CoverEntity = CoverEntity
    cover_mod.CoverDeviceClass = CoverDeviceClass
    cover_mod.CoverEntityFeature = CoverEntityFeature
    sys.modules["homeassistant.components.cover"] = cover_mod

    fan_mod = types.ModuleType("homeassistant.components.fan")

    class FanEntity:
        pass

    class FanEntityFeature:
        SET_SPEED = 1
        PRESET_MODE = 8
        TURN_OFF = 16
        TURN_ON = 32

    fan_mod.FanEntity = FanEntity
    fan_mod.FanEntityFeature = FanEntityFeature
    sys.modules["homeassistant.components.fan"] = fan_mod

    light_mod = types.ModuleType("homeassistant.components.light")

    class LightEntity:
        pass

    class ColorMode:
        BRIGHTNESS = "brightness"

    light_mod.ATTR_BRIGHTNESS = "brightness"
    light_mod.ColorMode = ColorMode
    light_mod.LightEntity = LightEntity
    sys.modules["homeassistant.components.light"] = light_mod

    sensor_mod = types.ModuleType("homeassistant.components.sensor")

    class SensorEntity:
        pass

    class SensorStateClass:
        MEASUREMENT = "measurement"

    sensor_mod.SensorEntity = SensorEntity
    sensor_mod.SensorStateClass = SensorStateClass
    sys.modules["homeassistant.components.sensor"] = sensor_mod

    button_mod = types.ModuleType("homeassistant.components.button")

    class ButtonEntity:
        pass

    button_mod.ButtonEntity = ButtonEntity
    sys.modules["homeassistant.components.button"] = button_mod

    diag_mod = types.ModuleType("homeassistant.components.diagnostics")
    diag_mod.async_redact_data = lambda data, to_redact: {
        k: ("**REDACTED**" if k in to_redact else v) for k, v in data.items()
    }
    sys.modules["homeassistant.components.diagnostics"] = diag_mod


_install_ha_stubs()

# Stub aiohttp if not installed in the local test environment
if "aiohttp" not in sys.modules:
    aiohttp_stub = types.ModuleType("aiohttp")

    class ClientError(Exception):
        pass

    class ClientTimeout:
        def __init__(self, total=None):
            self.total = total

    class ClientSession:
        pass

    aiohttp_stub.ClientError = ClientError
    aiohttp_stub.ClientTimeout = ClientTimeout
    aiohttp_stub.ClientSession = ClientSession
    sys.modules["aiohttp"] = aiohttp_stub

from homeassistant.config_entries import ConfigEntry  # noqa: E402
from homeassistant.core import HomeAssistant  # noqa: E402
from homeassistant.exceptions import ConfigEntryAuthFailed  # noqa: E402

from custom_components.elica_getup.api import (  # noqa: E402
    ElicaApiClient,
    ElicaAuthError,
    _normalize_device,
)
from custom_components.elica_getup.const import (  # noqa: E402
    CAP_FAN_MODE,
    CAP_FAN_SPEED,
    CAP_LIGHT_BRIGHTNESS,
    CAP_LIGHT_ENABLE,
    CAP_POSITION,
    CONF_APP_UUID,
    CONF_AUTO_CLOSE_ON_FAN_OFF,
    CONF_DEVICE_NAME,
    CONF_MOVEMENT_DURATION,
    FAN_MODE_BOOST_1,
    FAN_MODE_BOOST_2,
    FAN_MODE_MANUAL,
    FILTER_CHARCOAL,
    FILTER_GREASE,
    FILTERS_BY_TYPE,
    POS_CLOSE_CMD,
    POS_CLOSED_STATE,
    POS_OPEN,
)
from custom_components.elica_getup.coordinator import (  # noqa: E402
    ElicaDataUpdateCoordinator,
)
from custom_components.elica_getup.button import ElicaResetFilterButton  # noqa: E402
from custom_components.elica_getup.cover import ElicaCover  # noqa: E402
from custom_components.elica_getup.fan import ElicaFan  # noqa: E402
from custom_components.elica_getup.light import ElicaLight  # noqa: E402
from custom_components.elica_getup.sensor import ElicaFilterSensor  # noqa: E402


class _FakeResponse:
    def __init__(self, status: int, body: object = None) -> None:
        self.status = status
        self._body = body

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def text(self) -> str:
        if self._body is None:
            return ""
        if isinstance(self._body, str):
            return self._body
        return json.dumps(self._body)

    async def json(self, content_type=None):
        return self._body


class _FakeSession:
    def __init__(self, responses: list[_FakeResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[tuple[str, str, dict]] = []

    def post(self, url, **kwargs):
        self.calls.append(("POST", url, kwargs))
        return self._responses.pop(0)

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self._responses.pop(0)


class _FakeApiClient:
    def __init__(self, devices: dict[str, dict]) -> None:
        self.devices = devices
        self.sent: list[tuple[str, dict[str, int]]] = []
        self.reset_calls: list[tuple[str, int]] = []
        self.raise_on_fetch: Exception | None = None

    async def async_get_devices(self):
        if self.raise_on_fetch:
            raise self.raise_on_fetch
        return {k: dict(v) for k, v in self.devices.items()}

    async def async_send_capabilities(self, device_id: str, caps: dict[str, int]):
        self.sent.append((device_id, dict(caps)))

    async def async_reset_filter(self, device_id: str, filter_id: int):
        self.reset_calls.append((device_id, filter_id))


class TestElicaApiClient(unittest.IsolatedAsyncioTestCase):
    async def test_401_triggers_immediate_token_refresh_and_retry(self) -> None:
        session = _FakeSession(
            [
                _FakeResponse(200, {"access_token": "tok1", "expires_in": 3600}),
                _FakeResponse(401, {"error": "expired"}),
                _FakeResponse(200, {"access_token": "tok2", "expires_in": 3600}),
                _FakeResponse(200, {"status": "ok"}),
            ]
        )
        client = ElicaApiClient(session, "u@example.com", "secret", "uuid1")

        await client.async_send_capabilities("dev1", {CAP_FAN_SPEED: 2})

        # Expect: POST token (tok1), POST commands (401), POST token (tok2), POST commands (200)
        self.assertEqual(len(session.calls), 4)
        self.assertEqual(session.calls[1][2]["headers"]["Authorization"], "Bearer tok1")
        self.assertEqual(session.calls[3][2]["headers"]["Authorization"], "Bearer tok2")

    async def test_auth_error_raised_on_invalid_credentials(self) -> None:
        session = _FakeSession([_FakeResponse(401, "invalid_grant")])
        client = ElicaApiClient(session, "u@example.com", "wrong", "uuid1")
        with self.assertRaises(ElicaAuthError):
            await client.async_authenticate()

    def test_normalize_device_handles_floats_and_none(self) -> None:
        raw = {
            "id": "hood_test",
            "dataModel": {
                "53": "4",
                "64": "1.0",
                "96": None,
                "110": "invalid",
                "71": 1,
            },
            "filters": [
                {"type": "charcoal", "efficiency": "32.0"},
                {"type": "grease", "efficiency": 0},
            ],
        }
        norm = _normalize_device(raw)
        self.assertEqual(norm[CAP_POSITION], 4)
        self.assertEqual(norm[CAP_FAN_MODE], 1)
        self.assertNotIn(CAP_LIGHT_BRIGHTNESS, norm)
        self.assertNotIn(CAP_FAN_SPEED, norm)
        self.assertEqual(norm[FILTER_CHARCOAL], 32)
        self.assertEqual(norm[FILTER_GREASE], 0)


class TestElicaEntitiesAndCoordinator(unittest.IsolatedAsyncioTestCase):
    def _make_coordinator(
        self,
        device_state: dict,
        *,
        movement_duration: float = 0.05,
        auto_close: bool = False,
    ) -> tuple[ElicaDataUpdateCoordinator, _FakeApiClient]:
        hass = HomeAssistant()
        entry = ConfigEntry(
            data={
                "username": "u@example.com",
                "password": "pw",
                CONF_APP_UUID: "uuid1",
                CONF_DEVICE_NAME: "Kappa",
            },
            options={
                CONF_MOVEMENT_DURATION: movement_duration,
                CONF_AUTO_CLOSE_ON_FAN_OFF: auto_close,
            },
        )
        api = _FakeApiClient({"hood_test": dict(device_state)})
        coord = ElicaDataUpdateCoordinator(hass, api, entry)
        coord.data = {"hood_test": dict(device_state)}
        return coord, api

    async def test_boost_turn_off_resets_cap_64_and_marks_off(self) -> None:
        coord, api = self._make_coordinator(
            {
                "id": "hood_test",
                CAP_POSITION: POS_OPEN,
                CAP_FAN_MODE: FAN_MODE_BOOST_2,
                CAP_FAN_SPEED: 0,
            }
        )
        fan = ElicaFan(coord, "hood_test")
        self.assertTrue(fan.is_on)
        self.assertEqual(fan.preset_mode, "Boost 2")
        self.assertEqual(fan.percentage, 100)

        await fan.async_turn_off()

        self.assertEqual(
            api.sent[-1],
            ("hood_test", {CAP_FAN_MODE: FAN_MODE_MANUAL, CAP_FAN_SPEED: 0}),
        )
        self.assertFalse(fan.is_on)
        self.assertIsNone(fan.preset_mode)
        self.assertEqual(fan.percentage, 0)
        coord.async_cancel_background_tasks()

    async def test_rapid_open_close_cancels_previous_movement_without_race(self) -> None:
        coord, api = self._make_coordinator(
            {"id": "hood_test", CAP_POSITION: POS_CLOSED_STATE},
            movement_duration=0.05,
        )
        # Speed up close pre-delay for fast test
        import custom_components.elica_getup.coordinator as coord_mod

        old_pre = coord_mod._CLOSE_PRE_DELAY_SECONDS
        old_refresh = coord_mod._POST_COMMAND_REFRESH_DELAY_SECONDS
        coord_mod._CLOSE_PRE_DELAY_SECONDS = 0.02
        coord_mod._POST_COMMAND_REFRESH_DELAY_SECONDS = 5.0
        try:
            cover = ElicaCover(coord, "hood_test")
            await cover.async_open_cover()
            self.assertTrue(cover.is_opening)

            # Immediately tap close before open finishes (reproduces 21:26 bug!)
            await cover.async_close_cover()
            self.assertTrue(cover.is_closing)
            self.assertFalse(cover.is_opening)

            await asyncio.sleep(0.12)
            # Final state MUST be closed — the cancelled open MUST NOT flip it back!
            self.assertFalse(cover.is_closing)
            self.assertFalse(cover.is_opening)
            self.assertTrue(cover.is_closed)
            self.assertIn(("hood_test", {CAP_POSITION: POS_CLOSE_CMD}), api.sent)
        finally:
            coord_mod._CLOSE_PRE_DELAY_SECONDS = old_pre
            coord_mod._POST_COMMAND_REFRESH_DELAY_SECONDS = old_refresh
            coord.async_cancel_background_tasks()

    async def test_fan_turn_on_while_closed_is_non_blocking_and_updates_cover(self) -> None:
        coord, api = self._make_coordinator(
            {"id": "hood_test", CAP_POSITION: POS_CLOSED_STATE, CAP_FAN_MODE: 1, CAP_FAN_SPEED: 0},
            movement_duration=0.06,
        )
        import custom_components.elica_getup.coordinator as coord_mod

        old_early = coord_mod._EARLY_FOLLOWUP_DELAY_SECONDS
        old_refresh = coord_mod._POST_COMMAND_REFRESH_DELAY_SECONDS
        coord_mod._EARLY_FOLLOWUP_DELAY_SECONDS = 0.02
        coord_mod._POST_COMMAND_REFRESH_DELAY_SECONDS = 5.0
        try:
            cover = ElicaCover(coord, "hood_test")
            fan = ElicaFan(coord, "hood_test")

            # Must return immediately (well under movement_duration)
            await asyncio.wait_for(fan.async_set_percentage(40), timeout=0.03)
            self.assertTrue(cover.is_opening)
            self.assertTrue(fan.is_on)
            self.assertEqual(fan.preset_mode, "2")
            self.assertEqual(api.sent[0], ("hood_test", {CAP_POSITION: POS_OPEN}))

            # After movement completes, speed command was sent and cover is open
            await asyncio.sleep(0.1)
            self.assertFalse(cover.is_opening)
            self.assertFalse(cover.is_closed)
            self.assertIn(
                ("hood_test", {CAP_FAN_MODE: FAN_MODE_MANUAL, CAP_FAN_SPEED: 2}),
                api.sent,
            )
        finally:
            coord_mod._EARLY_FOLLOWUP_DELAY_SECONDS = old_early
            coord_mod._POST_COMMAND_REFRESH_DELAY_SECONDS = old_refresh
            coord.async_cancel_background_tasks()

    async def test_light_low_brightness_does_not_turn_off_and_is_non_blocking(self) -> None:
        coord, api = self._make_coordinator(
            {"id": "hood_test", CAP_POSITION: POS_OPEN, CAP_LIGHT_BRIGHTNESS: 0},
            movement_duration=0.05,
        )
        light = ElicaLight(coord, "hood_test")
        await light.async_turn_on(brightness=1)

        self.assertEqual(
            api.sent[-1],
            ("hood_test", {CAP_LIGHT_BRIGHTNESS: 1, CAP_LIGHT_ENABLE: 1}),
        )
        self.assertTrue(light.is_on)
        self.assertGreaterEqual(light.brightness, 1)
        coord.async_cancel_background_tasks()

    async def test_fan_turn_on_percentage_zero_turns_off(self) -> None:
        coord, api = self._make_coordinator(
            {"id": "hood_test", CAP_POSITION: POS_OPEN, CAP_FAN_MODE: FAN_MODE_BOOST_1, CAP_FAN_SPEED: 0}
        )
        fan = ElicaFan(coord, "hood_test")
        await fan.async_turn_on(percentage=0)
        self.assertFalse(fan.is_on)
        self.assertEqual(
            api.sent[-1],
            ("hood_test", {CAP_FAN_MODE: FAN_MODE_MANUAL, CAP_FAN_SPEED: 0}),
        )
        coord.async_cancel_background_tasks()

    async def test_sensor_returns_none_when_missing(self) -> None:
        coord, _ = self._make_coordinator({"id": "hood_test", FILTER_CHARCOAL: 32})
        charcoal = ElicaFilterSensor(coord, "hood_test", FILTER_CHARCOAL)
        grease = ElicaFilterSensor(coord, "hood_test", FILTER_GREASE)
        self.assertEqual(charcoal.native_value, 32)
        self.assertIsNone(grease.native_value)

    async def test_coordinator_raises_auth_failed_on_elica_auth_error(self) -> None:
        coord, api = self._make_coordinator({"id": "hood_test"})
        api.raise_on_fetch = ElicaAuthError("bad creds")
        with self.assertRaises(ConfigEntryAuthFailed):
            await coord._async_update_data()

    async def test_auto_close_on_fan_off_option(self) -> None:
        coord, api = self._make_coordinator(
            {"id": "hood_test", CAP_POSITION: POS_OPEN, CAP_FAN_MODE: 1, CAP_FAN_SPEED: 2},
            movement_duration=0.05,
            auto_close=True,
        )
        fan = ElicaFan(coord, "hood_test")
        cover = ElicaCover(coord, "hood_test")
        await fan.async_turn_off()
        self.assertTrue(cover.is_closing)
        self.assertFalse(fan.is_on)
        self.assertEqual(
            api.sent[0],
            ("hood_test", {CAP_LIGHT_BRIGHTNESS: 0, CAP_FAN_MODE: FAN_MODE_MANUAL, CAP_FAN_SPEED: 0}),
        )
        coord.async_cancel_background_tasks()

    async def test_optimistic_poll_guard_preserves_recent_command_state(self) -> None:
        # Cloud still reports fan off (stale), while local command just turned speed 3 on
        coord, _ = self._make_coordinator(
            {"id": "hood_test", CAP_POSITION: POS_OPEN, CAP_FAN_MODE: 1, CAP_FAN_SPEED: 0, FILTER_CHARCOAL: 30}
        )
        fan = ElicaFan(coord, "hood_test")
        await fan.async_set_preset_mode("3")
        self.assertEqual(fan.preset_mode, "3")

        # Simulate a scheduled cloud poll returning stale fan speed 0 but fresh filter 31
        coord.client.devices["hood_test"][FILTER_CHARCOAL] = 31
        merged = await coord._async_update_data()
        coord.data = merged
        self.assertEqual(fan.preset_mode, "3")
        self.assertEqual(coord.data["hood_test"][FILTER_CHARCOAL], 31)
        coord.async_cancel_background_tasks()

    async def test_diagnostics_redacts_secrets(self) -> None:
        from custom_components.elica_getup.const import DOMAIN
        from custom_components.elica_getup.diagnostics import (
            async_get_config_entry_diagnostics,
        )

        coord, _ = self._make_coordinator(
            {"id": "hood_test", "serialNumber": "SECRET123", CAP_POSITION: POS_OPEN}
        )
        coord.hass.data.setdefault(DOMAIN, {})[coord.config_entry.entry_id] = coord
        diag = await async_get_config_entry_diagnostics(coord.hass, coord.config_entry)
        self.assertEqual(diag["entry"]["data"]["password"], "**REDACTED**")
        self.assertEqual(diag["entry"]["data"]["username"], "**REDACTED**")
        self.assertEqual(diag["entry"]["data"]["app_uuid"], "**REDACTED**")

    async def test_reset_filter_button_and_sensor_attributes(self) -> None:
        raw = {
            "id": "hood_test",
            "filters": [
                {
                    "id": 10001,
                    "type": "grease",
                    "status": "to_be_cleaned",
                    "lastReset": "2024-04-15 20:30:13.0",
                    "isResettable": True,
                    "efficiency": 0,
                },
                {
                    "id": 10002,
                    "type": "charcoal",
                    "status": "good",
                    "lastReset": "2025-12-13 20:26:15.0",
                    "isResettable": True,
                    "efficiency": 32,
                },
            ],
        }
        norm = _normalize_device(raw)
        coord, api = self._make_coordinator(norm)

        grease_sensor = ElicaFilterSensor(coord, "hood_test", FILTER_GREASE)
        self.assertEqual(grease_sensor.native_value, 0)
        self.assertEqual(grease_sensor.extra_state_attributes["status"], "to_be_cleaned")
        self.assertEqual(grease_sensor.extra_state_attributes["filter_id"], 10001)

        grease_btn = ElicaResetFilterButton(coord, "hood_test", "grease")
        charcoal_btn = ElicaResetFilterButton(coord, "hood_test", "charcoal")

        await grease_btn.async_press()
        await charcoal_btn.async_press()

        self.assertEqual(api.reset_calls, [("hood_test", 10001), ("hood_test", 10002)])

    async def test_api_reset_filter_sends_filter_id_query_param(self) -> None:
        session = _FakeSession(
            [
                _FakeResponse(200, {"access_token": "tok1", "expires_in": 3600}),
                _FakeResponse(200, {}),
            ]
        )
        client = ElicaApiClient(session, "u@example.com", "pw", "uuid1")
        await client.async_reset_filter("hood_test", 10001)
        method, url, kwargs = session.calls[1]
        self.assertEqual(method, "POST")
        self.assertTrue(url.endswith("/hood_test/resetFilter"))
        self.assertEqual(kwargs["params"], {"filterId": 10001})


if __name__ == "__main__":
    unittest.main()
