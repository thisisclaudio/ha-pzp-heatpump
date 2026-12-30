"""Buttons."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PzpConfigEntry
from .entity import PzpEntity
from .points import COIL, FAULT_RESET_COIL

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PzpConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the buttons."""
    coordinator = entry.runtime_data
    buttons: list[ButtonEntity] = [ReleaseAllButton(coordinator, "release_all")]
    if coordinator.supported((COIL, FAULT_RESET_COIL)):
        buttons.append(FaultResetButton(coordinator, "fault_reset"))
    async_add_entities(buttons)


class ReleaseAllButton(PzpEntity, ButtonEntity):
    """End every override."""

    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self) -> None:
        """Give control back to the heat pump."""
        await self.coordinator.async_release_all()


class FaultResetButton(PzpEntity, ButtonEntity):
    """Acknowledge a fault."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    async def async_press(self) -> None:
        """Set the reset coil; the controller clears it by itself."""
        await self.coordinator.async_write_coil(FAULT_RESET_COIL, True, verify=False)
