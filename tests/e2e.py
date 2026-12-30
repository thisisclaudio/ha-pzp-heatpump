"""End-to-end test: fresh Home Assistant container against simulator.py.

See README, section Development. Usage: python e2e.py http://localhost:8199 5021
"""

import json
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE, CONTROL = sys.argv[1], int(sys.argv[2])
sys.stdout.reconfigure(line_buffering=True)
CLIENT = BASE + "/"
token = None


def http(method, path, data=None, form=False, ok=True):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    body = None
    if data is not None:
        body = (urllib.parse.urlencode(data) if form else json.dumps(data)).encode()
        headers["Content-Type"] = (
            "application/x-www-form-urlencoded" if form else "application/json"
        )
    request = urllib.request.Request(BASE + path, body, headers, method=method)
    try:
        raw = urllib.request.urlopen(request, timeout=60).read()
    except urllib.error.HTTPError as err:
        if ok:
            raise SystemExit(f"{method} {path}: {err.code} {err.read()[:400]}") from err
        return err.code
    return json.loads(raw) if raw[:1] in b"[{" else raw


def sim(line):
    with socket.create_connection(("localhost", CONTROL)) as s:
        s.sendall(line.encode() + b"\n")
        out = b""
        while chunk := s.recv(4096):
            out += chunk
    return out.decode().strip()


def states():
    return {s["entity_id"]: s for s in http("GET", "/api/states")}


def service(domain, name, entity, ok=True, **data):
    return http("POST", f"/api/services/{domain}/{name}", {"entity_id": entity, **data}, ok=ok)


failures = 0


def check(name, condition, info=""):
    global failures
    failures += not condition
    print("PASS" if condition else "FAIL", name, info if not condition else "")


def wait(condition, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return True
        time.sleep(1)
    return False


user = http("POST", "/api/onboarding/users", {
    "client_id": CLIENT, "name": "Test", "username": "test", "password": "test", "language": "de"})
token = http("POST", "/auth/token", {
    "grant_type": "authorization_code", "code": user["auth_code"], "client_id": CLIENT}, form=True)["access_token"]
for step in ("core_config", "analytics"):
    http("POST", f"/api/onboarding/{step}", {})
http("POST", "/api/onboarding/integration", {"client_id": CLIENT, "redirect_uri": CLIENT})

# --- config flow ---
sim("log")
flow = http("POST", "/api/config/config_entries/flow", {"handler": "pzp_heatpump"})
bad = http("POST", f"/api/config/config_entries/flow/{flow['flow_id']}", {"host": "pzpsim", "port": 5999, "unit_id": 1})
check("wrong port is refused", bad.get("errors") == {"base": "cannot_connect"}, bad)
done = http("POST", f"/api/config/config_entries/flow/{flow['flow_id']}", {"host": "pzpsim", "port": 5020, "unit_id": 1})
check("entry created", done["type"] == "create_entry", done)
entry = done["result"]["entry_id"]
check("entities appear", wait(lambda: "sensor.heat_pump_operating_state" in states()))
time.sleep(3)
again = http("POST", "/api/config/config_entries/flow", {"handler": "pzp_heatpump"})
again = http("POST", f"/api/config/config_entries/flow/{again['flow_id']}", {"host": "pzpsim", "port": 5020, "unit_id": 1})
check("second setup of the same pump aborts", again.get("reason") == "already_configured", again)

print(sum("heat_pump" in e for e in states()), "entities enabled")
check("setup and polling wrote nothing", sim("log") == "")
P = "heat_pump_"
dhw_number, dhw_switch = f"number.{P}hot_water_setpoint_override_value", f"switch.{P}hot_water_setpoint_override"
buf_number, buf_switch = f"number.{P}buffer_setpoint_override_value", f"switch.{P}buffer_setpoint_override"
dhw_target, buf_target = f"sensor.{P}hot_water_target_active", f"sensor.{P}buffer_target_active"
release = f"button.{P}release_all_overrides"
state = lambda e: states()[e]["state"]  # noqa: E731

# --- overrides ---
check("number starts at the active setpoint, not the stale register", float(state(dhw_number)) == 45.0 and float(state(buf_number)) == 40.5, (state(dhw_number), state(buf_number)))
service("number", "set_value", dhw_number, value=48)
check("number alone writes nothing", sim("log") == "")
service("switch", "turn_on", dhw_switch)
log = sim("log").split("\n")
check("value, then release bit, then heartbeat", log[:3] == ["reg 50108 480", "reg 50015 1", "coil 50001 1"], log)
check("switch on, target follows", wait(lambda: state(dhw_switch) == "on" and float(state(dhw_target)) == 48.0), state(dhw_target))
service("switch", "turn_on", buf_switch)
check("buffer starts without jump", sim("get reg 50100") == "405")
service("number", "set_value", buf_number, value=44.5)
check("buffer follows while on", wait(lambda: float(state(buf_target)) == 44.5))
check("out of range is refused", service("number", "set_value", buf_number, ok=False, value=70) in (400, 500))
check("register unchanged after refusal", sim("get reg 50100") == "445")

print("waiting 110 s for the heartbeat ...")
sim("log")
time.sleep(110)
beats = sim("log").split("\n")
check("heartbeat keeps control beyond 100 s", sim("get coil 50000") == "1" and beats.count("coil 50001 1") >= 4 and set(beats) == {"coil 50001 1"}, beats)

sim("reg 50015 0")
check("lost release bit is repaired", wait(lambda: sim("get reg 50015") == "1"))
sim("drop")
check("dropped connection recovers", wait(lambda: state(dhw_switch) == "on" and state(dhw_target) == "48.0"))

service("switch", "turn_off", dhw_switch)
check("switch off clears only its bit", sim("get reg 50015") == "0" and sim("get reg 50005") == "4")
check("target returns", wait(lambda: float(state(dhw_target)) == 45.0))
service("switch", "turn_off", buf_switch)
sim("reg 50010 2")
check("foreign release blocks a new override", service("switch", "turn_on", dhw_switch, ok=False) in (400, 500))
check("nothing half applied", sim("get reg 50015") == "0")
service("button", "press", release)
check("release all clears every register", all(sim(f"get reg {r}") == "0" for r in (50005, 50010, 50015)))
check("switches show off", wait(lambda: state(buf_switch) == "off"))

# --- restart and removal ---
service("switch", "turn_on", dhw_switch)
service("homeassistant", "restart", "all", ok=False)
time.sleep(15)


def back():
    try:
        return state(dhw_switch) == "on"
    except (OSError, KeyError, SystemExit):
        return False


check("override resumes after a restart", wait(back, 180))
http("POST", f"/api/config/config_entries/entry/{entry}/reload", {})
check("still on after reload", wait(back))
diagnostics = http("GET", f"/api/diagnostics/config_entry/{entry}")
check("diagnostics without host and serial", "pzpsim" not in json.dumps(diagnostics["data"]) and "reg:8" not in diagnostics["data"]["values"])
http("DELETE", f"/api/config/config_entries/entry/{entry}")
check("removing hands control back", sim("get reg 50015") == "0")
check("never two connections, never too early", sim("violations") == "", sim("violations"))
# Leave a configured instance behind for looking at the card.
flow = http("POST", "/api/config/config_entries/flow", {"handler": "pzp_heatpump"})
http("POST", f"/api/config/config_entries/flow/{flow['flow_id']}", {"host": "pzpsim", "port": 5020, "unit_id": 1})
print("failures:", failures)
sys.exit(bool(failures))
