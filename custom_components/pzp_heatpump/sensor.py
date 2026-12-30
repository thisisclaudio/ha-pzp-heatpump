"""Sensors."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PzpConfigEntry, PzpCoordinator, operating_state, signed
from .entity import PzpEntity
from .points import OPERATING_STATES, SENSORS, Point

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PzpConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create all sensors the controller knows."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            OperatingStateSensor(coordinator, "operating_state"),
            *(
                PzpSensor(coordinator, point)
                for point in SENSORS
                if coordinator.supported((point.kind, point.address))
            ),
        ]
    )


class PzpSensor(PzpEntity, SensorEntity):
    """One register."""

    def __init__(self, coordinator: PzpCoordinator, point: Point) -> None:
        """Take everything from the map."""
        super().__init__(coordinator, point.key)
        self._point = point
        self._attr_native_unit_of_measurement = point.unit
        self._attr_entity_registry_enabled_default = point.enabled and (
            point.need is None or point.need(coordinator.data)
        )
        if point.device_class:
            self._attr_device_class = SensorDeviceClass(point.device_class)
        if point.options:
            self._attr_options = [key for key, _, _ in point.options]
        elif point.unit:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        if point.scale > 1:
            self._attr_suggested_display_precision = 1
        if point.diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> float | int | str | None:
        """Scaled register value."""
        point = self._point
        value = signed(self.coordinator.data[(point.kind, point.address)])
        if point.options:
            return point.options[value][0] if 0 <= value < len(point.options) else None
        return value / point.scale if point.scale > 1 else value


class OperatingStateSensor(PzpEntity, SensorEntity):
    """What the heat pump is doing, derived from its status coils."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [key for key, _, _ in OPERATING_STATES]

    @property
    def native_value(self) -> str:
        """Current state."""
        return operating_state(self.coordinator.data)
