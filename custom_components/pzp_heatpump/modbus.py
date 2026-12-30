"""Minimal asyncio Modbus TCP client (no third-party dependency)."""

from __future__ import annotations

import asyncio
import struct
import time

CONNECT_TIMEOUT = 8
# Measured on a real controller: it serves exactly one client and needs about two seconds
# after a disconnect before it accepts the next connection.
RECONNECT_PAUSE = 2.5


class ModbusError(Exception):
    """Transport or protocol failure."""


class ModbusResponseError(ModbusError):
    """The device answered with a Modbus exception code."""

    def __init__(self, function: int, code: int) -> None:
        """Keep the exception code."""
        super().__init__(f"Modbus exception {code} for function {function}")
        self.code = code


class ModbusClient:
    """One connection, one request at a time."""

    # Shared, because the config flow and the coordinator use separate clients.
    _free_at: dict[tuple[str, int], float] = {}

    def __init__(self, host: str, port: int, unit: int, timeout: float = 5) -> None:
        """Store the connection settings."""
        self._host, self._port, self._unit, self._timeout = host, port, unit, timeout
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._transaction = 0
        self._lock = asyncio.Lock()

    def _drop(self) -> None:
        if self._writer is not None:
            self._writer.close()
            self._free_at[self._host, self._port] = time.monotonic() + RECONNECT_PAUSE
        self._reader = self._writer = None

    async def close(self) -> None:
        """Close the connection and let the controller confirm it."""
        async with self._lock:
            if self._writer is None:
                return
            try:
                async with asyncio.timeout(1.5):
                    self._writer.write_eof()
                    await self._reader.read()
            except OSError:
                pass
            finally:
                self._drop()

    async def _connect(self) -> None:
        pause = self._free_at.get((self._host, self._port), 0) - time.monotonic()
        if pause > 0:
            await asyncio.sleep(pause)
        async with asyncio.timeout(CONNECT_TIMEOUT):
            self._reader, self._writer = await asyncio.open_connection(
                self._host, self._port
            )

    async def _request(self, pdu: bytes) -> bytes:
        async with self._lock:
            # One retry on a fresh connection: the controller may drop idle sockets.
            # All requests used here are idempotent, so repeating one is safe.
            while True:
                reused = self._writer is not None
                try:
                    return await self._exchange(pdu)
                except ModbusResponseError:
                    raise
                except (OSError, EOFError, ModbusError) as err:
                    self._drop()
                    if not reused:
                        raise ModbusError(
                            f"No valid answer from {self._host}:{self._port}: {err!r}"
                        ) from err
                except BaseException:
                    # Cancelled mid-request: a late answer must not reach the next one.
                    self._drop()
                    raise

    async def _exchange(self, pdu: bytes) -> bytes:
        if self._writer is None:
            await self._connect()
        async with asyncio.timeout(self._timeout):
            self._transaction = self._transaction % 0xFFFF + 1
            self._writer.write(
                struct.pack(">HHHB", self._transaction, 0, len(pdu) + 1, self._unit)
                + pdu
            )
            await self._writer.drain()
            while True:
                transaction, protocol, length, _ = struct.unpack(
                    ">HHHB", await self._reader.readexactly(7)
                )
                if protocol or not 3 <= length <= 260:
                    raise ModbusError("Invalid response header")
                answer = await self._reader.readexactly(length - 1)
                # The controller sometimes repeats its previous answer: skip that one.
                if transaction == self._transaction:
                    break
        if answer[0] == pdu[0] | 0x80:
            raise ModbusResponseError(pdu[0], answer[1])
        if answer[0] != pdu[0]:
            raise ModbusError("Unexpected function code")
        return answer

    async def read_registers(self, address: int, count: int) -> list[int]:
        """Read holding registers (FC 3)."""
        answer = await self._request(struct.pack(">BHH", 3, address, count))
        if len(answer) != 2 + count * 2:
            raise ModbusError("Unexpected data length")
        return list(struct.unpack(f">{count}H", answer[2:]))

    async def read_coils(self, address: int, count: int) -> list[int]:
        """Read coils (FC 1)."""
        answer = await self._request(struct.pack(">BHH", 1, address, count))
        data = answer[2:]
        if len(data) != (count + 7) // 8:
            raise ModbusError("Unexpected data length")
        return [data[i // 8] >> (i % 8) & 1 for i in range(count)]

    async def write_register(self, address: int, value: int) -> None:
        """Write one holding register (FC 6)."""
        await self._request(struct.pack(">BHH", 6, address, value & 0xFFFF))

    async def write_coil(self, address: int, value: bool) -> None:
        """Write one coil (FC 5)."""
        await self._request(struct.pack(">BHH", 5, address, 0xFF00 if value else 0))
