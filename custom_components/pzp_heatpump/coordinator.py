"""Polling and overrides."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_SCAN_INTERVAL,
    CONF_UNIT_ID,
    DEFAULT_SCAN_INTERVAL,
    DEVICE_ID,
    DEVICE_ID_REGISTER,
    DOMAIN,
    HEARTBEAT_INTERVAL,
    SLOW_INTERVAL,
)
from .modbus import ModbusClient, ModbusError, ModbusResponseError
from .points import (
    BINARY_SENSORS,
    COIL,
    EXTERNAL_CONTROL_COIL,
    HEARTBEAT_COIL,
    OVERRIDES,
    REG,
    RELEASE_REGISTERS,
    SENSORS,
    Override,
    Values,
)

_LOGGER = logging.getLogger(__name__)

type PzpConfigEntry = ConfigEntry[PzpCoordinator]
type Address = tuple[str, int]
type Block = tuple[str, int, int]  # kind, first address, count

ILLEGAL_ADDRESS = 2

# Whole coil ranges, also unused ones: one long request is much cheaper than many short.
FAST: set[Address] = (
    {(COIL, a) for a in range(1, 1008)}
    | {(REG, a) for a in (*range(100, 119), *range(130, 153), 5003)}
    | {(COIL, a) for a in range(EXTERNAL_CONTROL_COIL, 50034)}
)
SLOW: set[Address] = (
    {(REG, a) for a in range(12)}
    | {(p.kind, p.address) for p in (*SENSORS, *BINARY_SENSORS)}
    | {(COIL, a) for a in range(2000, 2033)}
    | {(REG, a) for a in range(50100, 50117)}
    | {(REG, a) for a in RELEASE_REGISTERS}
) - FAST


def plan_blocks(addresses: set[Address]) -> list[Block]:
    """Group addresses into as few requests as possible without touching gaps."""
    blocks: list[Block] = []
    for kind, address in sorted(addresses):
        limit = 1024 if kind == COIL else 100
        if blocks:
            last_kind, first, count = blocks[-1]
            if last_kind == kind and address == first + count and count < limit:
                blocks[-1] = (kind, first, count + 1)
                continue
        blocks.append((kind, address, 1))
    return blocks


def signed(value: int) -> int:
    """Interpret a register as INT."""
    return value - 0x10000 if value > 0x7FFF else value


def text(values: Values, first: int, count: int) -> str | None:
    """Decode an ASCII register block."""
    raw = b"".join(values.get((REG, first + i), 0).to_bytes(2) for i in range(count))
    return raw.split(b"\0")[0].decode("ascii", "replace").strip() or None


def operating_state(values: Values) -> str:
    """Summarise the status coils."""

    def on(address: int) -> bool:
        return bool(values.get((COIL, address)))

    if on(1007):
        return "fault"
    if on(1000):
        return "utility_lock"
    if on(355):
        return "defrost"
    if on(300):
        return "hot_water" if on(601) else "buffer"
    if on(2023):
        return "standby"
    return "idle"


class PzpCoordinator(DataUpdateCoordinator[Values]):
    """Reads the controller and keeps the requested overrides alive."""

    config_entry: PzpConfigEntry

    def __init__(self, hass: HomeAssistant, entry: PzpConfigEntry) -> None:
        """Set up."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self._client = ModbusClient(
            entry.data[CONF_HOST], entry.data[CONF_PORT], entry.data[CONF_UNIT_ID]
        )
        self._session_lock = asyncio.Lock()
        self._fast = plan_blocks(FAST)
        self._slow = plan_blocks(SLOW)
        self._slow_due = 0.0
        self._heartbeat_due = 0.0
        self.unsupported: set[Address] = set()
        self._store: Store[dict[str, Any]] = override_store(hass, entry)
        # key -> {"active": bool, "value": float | None}; what Home Assistant wants.
        self.wanted: dict[str, dict[str, Any]] = {}
        self.device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @asynccontextmanager
    async def _session(self):
        """Hold the controller for a group of requests, then free the connection.

        The controller serves a single client and resets permanent connections after a
        while. Closing between cycles avoids that and leaves room for other clients.
        """
        async with self._session_lock:
            try:
                yield self._client
            finally:
                await self._client.close()

    # --- reading ---------------------------------------------------------------------

    async def _read(self, block: Block) -> Values:
        kind, first, count = block
        read = self._client.read_coils if kind == COIL else self._client.read_registers
        return {
            (kind, first + i): value
            for i, value in enumerate(await read(first, count))
        }

    async def _probe(self, blocks: list[Block]) -> tuple[list[Block], Values]:
        """Read blocks, splitting those that contain addresses this firmware lacks."""
        good: set[Address] = set()
        values: Values = {}
        queue = list(blocks)
        while queue:
            kind, first, count = block = queue.pop()
            try:
                values |= await self._read(block)
            except ModbusResponseError as err:
                if err.code != ILLEGAL_ADDRESS:
                    raise
                if count == 1:
                    self.unsupported.add((kind, first))
                    continue
                half = count // 2
                queue += [(kind, first, half), (kind, first + half, count - half)]
            else:
                good |= {(kind, first + i) for i in range(count)}
        return plan_blocks(good), values

    async def _async_setup(self) -> None:
        """Identify the controller and find out which addresses it knows."""
        self.wanted = await self._store.async_load() or {}
        try:
            async with self._session():
                self._fast, values = await self._probe(self._fast)
                self._slow, slow = await self._probe(self._slow)
        except ModbusError as err:
            raise UpdateFailed(str(err)) from err
        values |= slow
        if values.get((REG, DEVICE_ID_REGISTER)) != DEVICE_ID:
            raise UpdateFailed("The device is not a PZP / Kermi heat pump controller")
        self.data = values
        self._slow_due = time.monotonic() + SLOW_INTERVAL
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, self.config_entry.entry_id)},
            manufacturer="PZP / Kermi",
            model="Heat pump",
            serial_number=text(values, 8, 4),
            sw_version=".".join(str(values.get((REG, a), "?")) for a in (2, 3, 4)),
            configuration_url=f"http://{self.config_entry.data[CONF_HOST]}/",
        )
        if self.unsupported:
            _LOGGER.debug("Not available on this controller: %s", sorted(self.unsupported))

    async def _async_update_data(self) -> Values:
        values = dict(self.data or {})
        try:
            async with self._session():
                now = time.monotonic()
                blocks = list(self._fast)
                if slow := now >= self._slow_due:
                    blocks += self._slow
                for block in blocks:
                    values |= await self._read(block)
                if slow:
                    self._slow_due = now + SLOW_INTERVAL
                if now >= self._heartbeat_due and self.active_overrides():
                    await self._sustain(values)
                    self._heartbeat_due = now + HEARTBEAT_INTERVAL
        except ModbusError as err:
            raise UpdateFailed(str(err)) from err
        return values

    # --- overrides -------------------------------------------------------------------

    def active_overrides(self) -> list[Override]:
        """Overrides Home Assistant wants to be in force."""
        return [o for o in OVERRIDES if self.wanted.get(o.key, {}).get("active")]

    def supported(self, *addresses: Address) -> bool:
        """Whether the controller knows all these addresses."""
        return not self.unsupported.intersection(addresses)

    def limits(self, override: Override) -> tuple[float, float]:
        """Allowed range; the options can change it for the main setpoints."""
        options = self.config_entry.options
        return (
            options.get(f"{override.key}_min", override.minimum),
            options.get(f"{override.key}_max", override.maximum),
        )

    def value(self, override: Override) -> float:
        """Value entered by the user, else the one the heat pump uses right now."""
        value = self.wanted.get(override.key, {}).get("value")
        if value is None:
            # The controller reports hysteresis as a negative offset.
            raw = signed(self.data[(REG, override.active or override.address)])
            value = abs(raw) / 10
        low, high = self.limits(override)
        return min(max(value, low), high)

    def raw_value(self, override: Override) -> int:
        """Register or coil value to write for an override."""
        return 1 if override.kind == COIL else round(self.value(override) * 10)

    async def _impose(self, override: Override, values: Values) -> None:
        """Write value first, then the release bit, and read both back."""
        raw = self.raw_value(override)
        target = (override.kind, override.address)
        if override.kind == COIL:
            await self._client.write_coil(override.address, True)
        else:
            await self._client.write_register(override.address, raw)
        values |= await self._read((*target, 1))
        if values[target] != raw & 0xFFFF:
            raise HomeAssistantError(
                f"{override.en}: the heat pump kept {signed(values[target])} instead of {raw}"
            )
        await self._set_release(override, True, values)

    async def _set_release(self, override: Override, on: bool, values: Values) -> None:
        """Change only our bit of the release register."""
        address = (REG, override.release)
        values |= await self._read((*address, 1))
        mask = 1 << override.bit
        new = values[address] | mask if on else values[address] & ~mask
        if new != values[address]:
            await self._client.write_register(override.release, new)
            values |= await self._read((*address, 1))
            if values[address] != new:
                raise HomeAssistantError(
                    f"{override.en}: the heat pump did not accept the release bit"
                )

    async def _sustain(self, values: Values) -> None:
        """Renew the heartbeat and repair overrides the controller has lost."""
        for override in self.active_overrides():
            address = (REG, override.release)
            values |= await self._read((*address, 1))
            values |= await self._read((override.kind, override.address, 1))
            if (
                not values[address] >> override.bit & 1
                or values[(override.kind, override.address)]
                != self.raw_value(override) & 0xFFFF
            ):
                _LOGGER.info("Applying override %s", override.key)
                try:
                    await self._impose(override, values)
                except HomeAssistantError as err:
                    _LOGGER.warning("Override not applied: %s", err)
        await self._client.write_coil(HEARTBEAT_COIL, True)

    def _check_foreign(self, values: Values) -> None:
        """Our heartbeat would also put releases set by somebody else into force."""
        ours: dict[int, int] = {}
        for override in OVERRIDES:
            if self.wanted.get(override.key, {}).get("active"):
                ours[override.release] = ours.get(override.release, 0) | 1 << override.bit
        for register in RELEASE_REGISTERS:
            if foreign := values.get((REG, register), 0) & ~ours.get(register, 0):
                raise HomeAssistantError(
                    f"Release register {register} already contains {foreign:#06x} from "
                    "another controller. Press 'Release all overrides' first."
                )

    async def async_set_override(
        self, override: Override, *, active: bool | None = None, value: float | None = None
    ) -> None:
        """Change an override; takes effect immediately."""
        before = dict(self.wanted.get(override.key, {}))
        wanted = dict(before)
        if value is not None:
            wanted["value"] = value
        if active is not None:
            wanted["active"] = active
            if active and override.kind == REG:
                # Pin the start value: from now on the active setpoint is our own.
                wanted["value"] = self.value(override)
        is_active, was_active = bool(wanted.get("active")), bool(before.get("active"))
        values = dict(self.data)
        if is_active or was_active:
            try:
                async with self._session():
                    if is_active:
                        if not self.active_overrides():
                            for register in RELEASE_REGISTERS:
                                if self.supported((REG, register)):
                                    values |= await self._read((REG, register, 1))
                            self._check_foreign(values)
                        self.wanted[override.key] = wanted
                        await self._impose(override, values)
                        await self._client.write_coil(HEARTBEAT_COIL, True)
                        self._heartbeat_due = time.monotonic() + HEARTBEAT_INTERVAL
                    else:
                        await self._withdraw(override, values)
            except (ModbusError, HomeAssistantError) as err:
                self.wanted[override.key] = before
                if is_active and not was_active:
                    await self._try_withdraw(override)
                if isinstance(err, HomeAssistantError):
                    raise
                raise HomeAssistantError(f"Heat pump not reachable: {err}") from err
        self.wanted[override.key] = wanted
        await self._store.async_save(self.wanted)
        self.async_set_updated_data(values)
        if is_active or was_active:
            await self.async_request_refresh()

    async def _withdraw(self, override: Override, values: Values) -> None:
        await self._set_release(override, False, values)
        if override.kind == COIL:
            await self._client.write_coil(override.address, False)
            values[(COIL, override.address)] = 0

    async def _try_withdraw(self, override: Override) -> None:
        """Leave no half-applied override behind; the heartbeat timeout is the backstop."""
        try:
            async with self._session():
                await self._withdraw(override, dict(self.data))
        except (ModbusError, HomeAssistantError) as err:
            _LOGGER.warning("Could not withdraw %s: %s", override.key, err)

    async def async_release_all(self) -> None:
        """Give all control back to the heat pump, including foreign releases."""
        for wanted in self.wanted.values():
            wanted["active"] = False
        await self._store.async_save(self.wanted)
        values = dict(self.data)
        try:
            async with self._session():
                for register in RELEASE_REGISTERS:
                    if self.supported((REG, register)):
                        await self._client.write_register(register, 0)
                        values[(REG, register)] = 0
        except ModbusError as err:
            raise HomeAssistantError(
                f"Not confirmed ({err}). Without heartbeat the heat pump returns to its "
                "own control after 100 seconds"
            ) from err
        self.async_set_updated_data(values)
        await self.async_request_refresh()

    async def async_write_coil(self, address: int, value: bool, verify: bool) -> None:
        """Write a controller setting."""
        values = dict(self.data)
        try:
            async with self._session():
                await self._client.write_coil(address, value)
                values |= await self._read((COIL, address, 1))
        except ModbusError as err:
            raise HomeAssistantError(f"Heat pump not reachable: {err}") from err
        self.async_set_updated_data(values)
        if verify and values[(COIL, address)] != value:
            raise HomeAssistantError("The heat pump did not accept the setting")

    async def async_hand_back(self) -> None:
        """Return control to the heat pump when the entry is unloaded.

        Not called on a Home Assistant restart: the overrides then resume, or expire
        after 100 s if Home Assistant does not come back.
        """
        for override in self.active_overrides():
            await self._try_withdraw(override)


def override_store(hass: HomeAssistant, entry: ConfigEntry) -> Store[dict[str, Any]]:
    """Persistent override requests of one heat pump."""
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
