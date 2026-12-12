"""Base entity class for the Elica Getup integration."""
from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ElicaDataUpdateCoordinator


class ElicaEntity(CoordinatorEntity[ElicaDataUpdateCoordinator]):
    """Common base class for all Elica Getup entities."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ElicaDataUpdateCoordinator,
        device_id: str,
    ) -> None:
        super().__init__(coordinator)
        self._device_id = device_id

    @property
    def device(self) -> dict[str, Any] | None:
        """Return the latest device data dictionary from the coordinator."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(self._device_id)

    @property
    def available(self) -> bool:
        """Return True if coordinator has data and this device is present."""
        return super().available and self.device is not None

    @property
    def device_info(self) -> DeviceInfo:
        """Return device metadata shared across all entities of this hood."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._device_id)},
            name=self.coordinator.device_name,
            manufacturer="Elica",
            model="GetUp",
        )
