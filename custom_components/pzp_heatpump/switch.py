"""Switches: temporary overrides and permanent controller settings."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PzpConfigEntry, PzpCoordinator
from .entity import PzpEntity
from .points import COIL, OVERRIDES, REG, SETTINGS, Override, Setting

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PzpConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the switches."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            *(
                OverrideSwitch(coordinator, override)
                for override in OVERRIDES
                if coordinator.supported(
                    (override.kind, override.address), (REG, override.release)
                )
            ),
            *(
                SettingSwitch(coordinator, setting)
                for setting in SETTINGS
                if coordinator.supported((COIL, setting.address))
            ),
        ]
    )


class OverrideSwitch(PzpEntity, SwitchEntity):
    """Temporary intervention, kept alive by the heartbeat."""

    def __init__(self, coordinator: PzpCoordinator, override: Override) -> None:
        """Set up."""
        super().__init__(coordinator, override.key)
        self._override = override
        self._attr_entity_registry_enabled_default = override.enabled

    @property
    def is_on(self) -> bool:
        """On only when wanted AND released in the controller."""
        override = self._override
        return (
            bool(self.coordinator.wanted.get(override.key, {}).get("active"))
            and self.coordinator.data[(REG, override.release)] >> override.bit & 1 == 1
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Start the override."""
        await self.coordinator.async_set_override(self._override, active=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """End the override."""
        await self.coordinator.async_set_override(self._override, active=False)


class SettingSwitch(PzpEntity, SwitchEntity):
    """User setting stored in the controller; stays when Home Assistant is gone."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: PzpCoordinator, setting: Setting) -> None:
        """Set up."""
        super().__init__(coordinator, setting.key)
        self._address = setting.address

    @property
    def is_on(self) -> bool:
        """Coil state."""
        return bool(self.coordinator.data[(COIL, self._address)])

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Set the coil."""
        await self.coordinator.async_write_coil(self._address, True, verify=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Clear the coil."""
        await self.coordinator.async_write_coil(self._address, False, verify=True)
