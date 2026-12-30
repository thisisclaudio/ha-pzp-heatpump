"""Binary sensors."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PzpConfigEntry, PzpCoordinator
from .entity import PzpEntity
from .points import BINARY_SENSORS, Point

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PzpConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create all status coils the controller knows."""
    coordinator = entry.runtime_data
    async_add_entities(
        PzpBinarySensor(coordinator, point)
        for point in BINARY_SENSORS
        if coordinator.supported((point.kind, point.address))
    )


class PzpBinarySensor(PzpEntity, BinarySensorEntity):
    """One status coil."""

    def __init__(self, coordinator: PzpCoordinator, point: Point) -> None:
        """Take everything from the map."""
        super().__init__(coordinator, point.key)
        self._address = (point.kind, point.address)
        self._attr_entity_registry_enabled_default = point.enabled and (
            point.need is None or point.need(coordinator.data)
        )
        if point.device_class:
            self._attr_device_class = BinarySensorDeviceClass(point.device_class)
        if point.diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self) -> bool:
        """Coil state."""
        return bool(self.coordinator.data[self._address])
