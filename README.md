# PZP / Kermi Heat Pump for Home Assistant

Local integration for heat pumps with the PZP controller (Modbus TCP, device ID `0xAAA2`,
also sold by Kermi), including a live diagram card. No cloud, no YAML, no extra Python packages.

Written from *Protocol MODBUS_TCP for PZP_HP v02_17_00-0303* and checked on a brine
heat pump with software 2.15.0, protocol 3.02 (reading, and the hot water override).

## Install

Copy `custom_components/pzp_heatpump` to `/config/custom_components/` (or add this
repository in the Marketplace), restart Home Assistant, then
**Settings > Devices & services > Add integration > PZP / Kermi Heat Pump**.

Setup only reads. It finds out which registers the firmware knows and which sensors are
fitted; what is not fitted is created but disabled, so everything stays accessible.
Minimum/maximum of the setpoints and the polling interval are under **Configure**.

The controller accepts **one Modbus client at a time** and needs about two seconds between
connections. The integration therefore connects briefly for each poll. Any other Modbus
client on the heat pump (second Home Assistant, Node-RED, ...) must not hold the connection.

## Card

```yaml
type: custom:pzp-heatpump-card
# optional: title, device_id (only needed with several heat pumps)
animation: auto   # auto (default), always, off
```

Only parts that are running move. `auto` stands still if the device asks for reduced motion
(on Windows: Settings > Accessibility > Visual effects > Animation effects); `always` ignores that.

The card is loaded by the integration, no resource entry needed. It finds its entities
itself. Tap a value for its history. Heating circuit 2 appears once the entity
"Circuit 2 pump" is enabled (off by default: controllers report circuits that do not exist).

The controller does not report the mixer position, only whether it is opening or closing.

## Overriding setpoints

Buffer and hot water each have a **number** (value) and a **switch** (override on/off).
The number starts at the value the heat pump uses now, so switching on does not change the
target until you change the number. It can still start a hot water charge at once: on the
tested unit the demand came within seconds, although the tank was above its restart
temperature. Avoid switching the override on and off often.

How it works, as the protocol defines it:

1. value to its register (`50100` buffer, `50108` hot water), read back
2. release bit in `50005` / `50015`; other bits are left alone
3. heartbeat on coil `50001`, about every 20 s

**If Home Assistant stops, the heat pump returns to its own control 100 s after the last
heartbeat.** After a restart Home Assistant resumes the override. Removing or disabling
the integration ends it.

More overrides (hysteresis, mixer, pool, cooling, blocking hot water or compressor, ...)
exist as disabled entities. "Setting: ..." switches are different: they change the
controller permanently.

Left out on purpose: direct control of compressor, pumps, mixer motor and heater, switching
off the anti-short-cycle protection, operating mode Test/Service, and the LAN/mail settings.

## Development

`points.py` is the register map and the only place to add a point. Then run
`python tools/build_translations.py`.

`sh tests/run_e2e.sh` starts Home Assistant and a simulator in Docker and tests setup,
overrides, heartbeat, restart and removal. It never talks to a real heat pump. Home
Assistant stays available at http://localhost:8199 (test / test).
