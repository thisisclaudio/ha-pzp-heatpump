"""Config flow."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_SCAN_INTERVAL,
    CONF_UNIT_ID,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_UNIT_ID,
    DEVICE_ID,
    DEVICE_ID_REGISTER,
    DOMAIN,
)
from .coordinator import text
from .modbus import ModbusClient, ModbusError
from .points import OVERRIDES, REG

CONNECTION = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(
            vol.Coerce(int), vol.Range(1, 65535)
        ),
        vol.Required(CONF_UNIT_ID, default=DEFAULT_UNIT_ID): vol.All(
            vol.Coerce(int), vol.Range(0, 255)
        ),
    }
)
# Overrides whose range can be adapted to the house.
LIMITED = [o for o in OVERRIDES if o.enabled]
# Physical range a user may choose from; the controller applies its own limits as well.
HARD_LIMITS = {"buffer_setpoint": (10, 60), "dhw_setpoint": (10, 60)}


async def _identify(data: dict[str, Any]) -> tuple[str | None, str | None]:
    """Return (serial number, error key)."""
    client = ModbusClient(data[CONF_HOST], data[CONF_PORT], data[CONF_UNIT_ID])
    try:
        registers = await client.read_registers(0, 12)
    except ModbusError:
        return None, "cannot_connect"
    finally:
        await client.close()
    if registers[DEVICE_ID_REGISTER] != DEVICE_ID:
        return None, "not_supported"
    return text({(REG, i): v for i, v in enumerate(registers)}, 8, 4), None


class PzpConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up by address."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Options."""
        return PzpOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            serial, error = await _identify(user_input)
            if error:
                errors["base"] = error
            else:
                if serial:
                    await self.async_set_unique_id(serial)
                    self._abort_if_unique_id_configured(
                        updates={CONF_HOST: user_input[CONF_HOST]}
                    )
                else:
                    self._async_abort_entries_match({CONF_HOST: user_input[CONF_HOST]})
                german = self.hass.config.language == "de"
                return self.async_create_entry(
                    title="Wärmepumpe" if german else "Heat pump", data=user_input
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(CONNECTION, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            serial, error = await _identify(user_input)
            if error:
                errors["base"] = error
            else:
                if serial and entry.unique_id:
                    await self.async_set_unique_id(serial)
                    self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                CONNECTION, user_input or entry.data
            ),
            errors=errors,
        )


def _number(low: float, high: float, step: float, unit: str) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=low,
            max=high,
            step=step,
            unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


class PzpOptionsFlow(OptionsFlow):
    """Polling and setpoint limits."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Single form."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if any(
                user_input[f"{o.key}_min"] >= user_input[f"{o.key}_max"] for o in LIMITED
            ):
                errors["base"] = "invalid_range"
            else:
                return self.async_create_entry(data=user_input)
        options = user_input or self.config_entry.options
        # At most 30 s: the heartbeat is sent with the polling and must stay below 100 s.
        schema: dict[Any, Any] = {
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): _number(5, 30, 1, "s"),
        }
        for o in LIMITED:
            low, high = HARD_LIMITS[o.key]
            for end, default in (("min", o.minimum), ("max", o.maximum)):
                name = f"{o.key}_{end}"
                schema[vol.Required(name, default=options.get(name, default))] = _number(
                    low, high, 0.5, o.unit
                )
        return self.async_show_form(
            step_id="init", data_schema=vol.Schema(schema), errors=errors
        )
