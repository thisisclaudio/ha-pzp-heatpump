"""Diagnostics: a raw dump helps to check the map against another controller."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from .coordinator import PzpConfigEntry
from .points import REG

SERIAL_REGISTERS = {*range(8, 12), *range(200, 210)}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PzpConfigEntry
) -> dict[str, Any]:
    """Return raw values without serial numbers."""
    coordinator = entry.runtime_data
    return {
        "data": async_redact_data(entry.data, {CONF_HOST}),
        "options": dict(entry.options),
        "overrides": coordinator.wanted,
        "unsupported": sorted(f"{k}:{a}" for k, a in coordinator.unsupported),
        "values": {
            f"{kind}:{address}": value
            for (kind, address), value in sorted((coordinator.data or {}).items())
            if not (kind == REG and address in SERIAL_REGISTERS)
        },
    }
