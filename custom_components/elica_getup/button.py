"""Button platform for Elica Getup maintenance actions (filter resets)."""
from __future__ import annotations

from typing import Literal

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, FILTERS_BY_TYPE
from .coordinator import ElicaDataUpdateCoordinator
from .entity import ElicaEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Elica Getup maintenance buttons from a config entry."""
    coordinator: ElicaDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[ElicaResetFilterButton] = []

    for device_id, device in coordinator.data.items():
        filters_by_type = device.get(FILTERS_BY_TYPE, {})
        for filter_type in ("grease", "charcoal"):
            meta = filters_by_type.get(filter_type)
            if isinstance(meta, dict) and meta.get("id") is not None and meta.get("is_resettable", True):
                entities.append(
                    ElicaResetFilterButton(coordinator, device_id, filter_type)
                )

    async_add_entities(entities)


class ElicaResetFilterButton(ElicaEntity, ButtonEntity):
    """Button to reset an Elica hood filter saturation counter."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:restart"

    def __init__(
        self,
        coordinator: ElicaDataUpdateCoordinator,
        device_id: str,
        filter_type: Literal["grease", "charcoal"],
    ) -> None:
        super().__init__(coordinator, device_id)
        self._filter_type: Literal["grease", "charcoal"] = filter_type
        self._attr_unique_id = f"{device_id}_reset_filter_{filter_type}"
        self._attr_translation_key = (
            "reset_filter_carbon"
            if filter_type == "charcoal"
            else "reset_filter_grease"
        )

    async def async_press(self) -> None:
        """Send the filter reset command to the Elica cloud."""
        await self.coordinator.async_reset_filter(self._device_id, self._filter_type)
