"""Sensor platform for Elica Getup filter efficiency monitoring."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, FILTER_CHARCOAL, FILTER_GREASE, FILTERS_BY_TYPE
from .coordinator import ElicaDataUpdateCoordinator
from .entity import ElicaEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Elica Getup filter sensors from a config entry."""
    coordinator: ElicaDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[ElicaFilterSensor] = []
    for device_id in coordinator.data:
        entities.append(ElicaFilterSensor(coordinator, device_id, FILTER_GREASE))
        entities.append(ElicaFilterSensor(coordinator, device_id, FILTER_CHARCOAL))
    async_add_entities(entities)


class ElicaFilterSensor(ElicaEntity, SensorEntity):
    """Representation of an Elica GetUp filter efficiency sensor."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: ElicaDataUpdateCoordinator,
        device_id: str,
        dp_id: str,
    ) -> None:
        super().__init__(coordinator, device_id)
        self._dp_id = dp_id
        self._attr_unique_id = f"{device_id}_{dp_id}"
        if dp_id == FILTER_CHARCOAL:
            self._attr_translation_key = "filter_carbon"
            self._attr_icon = "mdi:molecule"
        else:
            self._attr_translation_key = "filter_grease"
            self._attr_icon = "mdi:air-filter"

    @property
    def native_value(self) -> int | None:
        """Return the current filter efficiency percentage, or None if unavailable."""
        device = self.device
        if device is None:
            return None
        value = device.get(self._dp_id)
        return int(value) if value is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return filter metadata (status, last reset date, filter id)."""
        device = self.device
        if device is None:
            return {}
        filter_type = "charcoal" if self._dp_id == FILTER_CHARCOAL else "grease"
        meta = device.get(FILTERS_BY_TYPE, {}).get(filter_type)
        if not isinstance(meta, dict):
            return {}
        attrs: dict[str, Any] = {}
        if meta.get("status") is not None:
            attrs["status"] = meta["status"]
        if meta.get("last_reset") is not None:
            attrs["last_reset"] = meta["last_reset"]
        if meta.get("id") is not None:
            attrs["filter_id"] = meta["id"]
        return attrs
