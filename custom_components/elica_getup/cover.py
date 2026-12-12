"""Cover platform for Elica Getup hood position control."""
from __future__ import annotations

from typing import Any

from homeassistant.components.cover import (
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CAP_POSITION, DOMAIN, POS_OPEN
from .coordinator import ElicaDataUpdateCoordinator
from .entity import ElicaEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Elica Getup cover entities from a config entry."""
    coordinator: ElicaDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        ElicaCover(coordinator, device_id) for device_id in coordinator.data
    )


class ElicaCover(ElicaEntity, CoverEntity):
    """Representation of an Elica GetUp downdraft hood elevation."""

    _attr_translation_key = "position"
    _attr_device_class = CoverDeviceClass.SHADE
    _attr_supported_features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE

    def __init__(
        self,
        coordinator: ElicaDataUpdateCoordinator,
        device_id: str,
    ) -> None:
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{device_id}_cover"

    @property
    def is_opening(self) -> bool:
        """Return True if the hood is currently rising."""
        return self.coordinator.get_movement(self._device_id) == "open"

    @property
    def is_closing(self) -> bool:
        """Return True if the hood is currently lowering."""
        return self.coordinator.get_movement(self._device_id) == "closed"

    @property
    def is_closed(self) -> bool | None:
        """Return True if the hood is closed (retracted)."""
        if self.is_opening or self.is_closing:
            return False
        device = self.device
        if device is None:
            return None
        return int(device.get(CAP_POSITION, POS_OPEN)) != POS_OPEN

    async def async_open_cover(self, **kwargs: Any) -> None:
        """Raise the hood."""
        await self.coordinator.async_open_hood(self._device_id)

    async def async_close_cover(self, **kwargs: Any) -> None:
        """Turn off fan/light and retract the hood."""
        await self.coordinator.async_close_hood(self._device_id)
