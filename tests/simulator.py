"""Modbus TCP simulator of the controller. Never talks to a real heat pump.

Implements the documented behaviour: a value written to 50xxx becomes effective only while
its release bit is set and coil 50001 was written within the last 100 seconds.
`python simulator.py [port]`; a line "coil 300 1" or "reg 100 350" on the control port
(port + 1) changes a value, "drop" closes the connections, "log" returns all writes.
"""

import asyncio
import json
from pathlib import Path
import struct
import sys
import time

seed = json.loads((Path(__file__).parent / "seed.json").read_text())
REG = {int(k): v for k, v in seed["registers"].items()}
COIL = {int(k): v for k, v in seed["coils"].items()}
TIMEOUT = float(sys.argv[2]) if len(sys.argv) > 2 else 100
OWN = {144: REG[144], 137: REG[137]}
last_heartbeat = -1e9
writes: list[str] = []
clients: set[asyncio.StreamWriter] = set()
free_at = 0.0  # like the real controller: one client, two seconds pause
violations: list[str] = []


def refresh() -> None:
    active = time.monotonic() - last_heartbeat < TIMEOUT
    COIL[50000] = int(active)
    REG[144] = REG[50100] if active and REG[50005] >> 2 & 1 else OWN[144]
    REG[137] = REG[50108] if active and REG[50015] & 1 else OWN[137]


def handle(pdu: bytes) -> bytes:
    global last_heartbeat
    refresh()
    fc, address, count = struct.unpack(">BHH", pdu[:5])
    error = lambda code: bytes((fc | 0x80, code))  # noqa: E731
    if fc == 3:
        wanted = range(address, address + count)
        if not 1 <= count <= 125 or any(a not in REG for a in wanted):
            return error(2)
        return bytes((3, count * 2)) + b"".join(struct.pack(">H", REG[a] & 0xFFFF) for a in wanted)
    if fc == 1:
        wanted = range(address, address + count)
        if any(a not in COIL and not 1 <= a <= 2047 for a in wanted):
            return error(2)
        data = bytearray((count + 7) // 8)
        for i, a in enumerate(wanted):
            data[i // 8] |= COIL.get(a, 0) << (i % 8)
        return bytes((1, len(data))) + bytes(data)
    if fc == 6:
        if not 50000 <= address < 60004 or address not in REG:
            return error(2)
        REG[address] = count
        writes.append(f"reg {address} {count}")
        return pdu
    if fc == 5:
        if address < 2000 or address not in COIL:
            return error(2)
        value = int(count == 0xFF00)
        writes.append(f"coil {address} {value}")
        if address == 50001:
            last_heartbeat = time.monotonic()
        else:
            COIL[address] = value
        return pdu
    return error(1)


async def modbus(reader, writer):
    global free_at
    if clients or time.monotonic() < free_at:
        violations.append("busy" if clients else "too early")
        writer.close()
        return
    clients.add(writer)
    repeat = 2  # the real controller sometimes sends its first answer twice
    try:
        while True:
            tid, _, length, unit = struct.unpack(">HHHB", await reader.readexactly(7))
            answer = handle(await reader.readexactly(length - 1))
            frame = struct.pack(">HHHB", tid, 0, len(answer) + 1, unit) + answer
            writer.write(frame * repeat)
            repeat = 1
            await writer.drain()
    except (EOFError, OSError):
        pass
    finally:
        clients.discard(writer)
        free_at = time.monotonic() + 2
        writer.close()


async def control(reader, writer):
    parts = (await reader.readline()).decode().split()
    if parts[0] == "log":
        writer.write(("\n".join(writes) + "\n").encode())
        writes.clear()
    elif parts[0] == "violations":
        writer.write(" ".join(violations).encode())
    elif parts[0] == "drop":
        for client in list(clients):
            client.close()
    elif parts[0] == "get":
        refresh()
        writer.write(str((REG if parts[1] == "reg" else COIL)[int(parts[2])]).encode())
    else:
        (REG if parts[0] == "reg" else COIL)[int(parts[1])] = int(parts[2])
    await writer.drain()
    writer.close()


async def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5020
    await asyncio.start_server(modbus, "0.0.0.0", port)
    await asyncio.start_server(control, "0.0.0.0", port + 1)
    print("simulator on", port, flush=True)
    await asyncio.Event().wait()


asyncio.run(main())
