"""Common entity base."""

from __future__ import annotations

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import PzpCoordinator


class PzpEntity(CoordinatorEntity[PzpCoordinator]):
    """Entity whose name comes from the translations of its key."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: PzpCoordinator, key: str) -> None:
        """Identify the entity by its map key, never by its address or name."""
        super().__init__(coordinator)
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = coordinator.device_info
