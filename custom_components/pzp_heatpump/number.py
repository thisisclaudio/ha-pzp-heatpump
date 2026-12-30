"""Override values. They take effect while the switch of the same name is on."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PzpConfigEntry, PzpCoordinator
from .entity import PzpEntity
from .points import OVERRIDES, REG, Override

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PzpConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the override values."""
    coordinator = entry.runtime_data
    async_add_entities(
        OverrideNumber(coordinator, override)
        for override in OVERRIDES
        if override.kind == REG
        and coordinator.supported((REG, override.address), (REG, override.release))
    )


class OverrideNumber(PzpEntity, NumberEntity):
    """Value to impose."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX
    _attr_native_step = 0.5

    def __init__(self, coordinator: PzpCoordinator, override: Override) -> None:
        """Take range and unit from map and options."""
        super().__init__(coordinator, override.key)
        self._override = override
        self._attr_entity_registry_enabled_default = override.enabled
        self._attr_native_unit_of_measurement = override.unit
        self._attr_native_min_value, self._attr_native_max_value = coordinator.limits(
            override
        )
        # A hysteresis is a difference: with the temperature class HA would convert it
        # as an absolute temperature.
        if override.unit == UnitOfTemperature.CELSIUS:
            self._attr_device_class = NumberDeviceClass.TEMPERATURE

    @property
    def native_value(self) -> float:
        """Entered value, or the active one while nothing was entered."""
        return self.coordinator.value(self._override)

    async def async_set_native_value(self, value: float) -> None:
        """Store the value and, if the override is on, write it."""
        await self.coordinator.async_set_override(self._override, value=value)
