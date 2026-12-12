"""Light platform for Elica Getup hood lighting control."""
from __future__ import annotations

from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CAP_LIGHT_BRIGHTNESS, CAP_LIGHT_ENABLE, DOMAIN
from .coordinator import ElicaDataUpdateCoordinator
from .entity import ElicaEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Elica Getup light entities from a config entry."""
    coordinator: ElicaDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        ElicaLight(coordinator, device_id) for device_id in coordinator.data
    )


class ElicaLight(ElicaEntity, LightEntity):
    """Representation of an Elica GetUp hood dimmable light."""

    _attr_translation_key = "light"
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def __init__(
        self,
        coordinator: ElicaDataUpdateCoordinator,
        device_id: str,
    ) -> None:
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{device_id}_light"

    @property
    def is_on(self) -> bool:
        """Return True if the hood light is on."""
        device = self.device
        if device is None:
            return False
        return float(device.get(CAP_LIGHT_BRIGHTNESS, 0)) > 0

    @property
    def brightness(self) -> int | None:
        """Return the brightness (1-255) when on, or None when off."""
        device = self.device
        if device is None:
            return None
        level = float(device.get(CAP_LIGHT_BRIGHTNESS, 0))
        if level <= 0:
            return None
        return max(1, min(255, round(level * 255 / 100)))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the hood light (raises the hood asynchronously if closed)."""
        raw_brightness = kwargs.get(ATTR_BRIGHTNESS)
        if raw_brightness is not None:
            if raw_brightness <= 0:
                await self.async_turn_off()
                return
            brightness = int(raw_brightness)
        else:
            brightness = self.brightness if self.brightness else 255

        level = max(1, min(100, round(brightness * 100 / 255)))
        await self.coordinator.async_set_capabilities(
            self._device_id,
            "light",
            {CAP_LIGHT_BRIGHTNESS: level, CAP_LIGHT_ENABLE: 1},
            require_open=True,
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the hood light."""
        await self.coordinator.async_set_capabilities(
            self._device_id,
            "light",
            {CAP_LIGHT_BRIGHTNESS: 0},
            require_open=False,
        )
