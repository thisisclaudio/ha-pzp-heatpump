"""Write translations/*.json from the register map. Run after every change of points.py."""

import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).parents[1] / "custom_components" / "pzp_heatpump"
spec = importlib.util.spec_from_file_location("points", ROOT / "points.py")
points = importlib.util.module_from_spec(spec)
sys.modules["points"] = points
spec.loader.exec_module(points)

EN, DE = 0, 1


def build(lang: int) -> dict:
    t = lambda en, de: (en, de)[lang]  # noqa: E731
    name = lambda item: {"name": t(item.en, item.de)}  # noqa: E731
    entity: dict = {
        "sensor": {
            "operating_state": {
                "name": t("Operating state", "Betriebszustand"),
                "state": {key: t(en, de) for key, en, de in points.OPERATING_STATES},
            }
        },
        "binary_sensor": {p.key: name(p) for p in points.BINARY_SENSORS},
        "number": {},
        "switch": {},
        "button": {
            "release_all": {"name": t("Release all overrides", "Alle Übersteuerungen beenden")},
            "fault_reset": {"name": t("Reset fault", "Störung zurücksetzen")},
        },
    }
    for p in points.SENSORS:
        entity["sensor"][p.key] = name(p)
        if p.options:
            entity["sensor"][p.key]["state"] = {k: t(en, de) for k, en, de in p.options}
    for o in points.OVERRIDES:
        if o.kind == points.REG:
            entity["number"][o.key] = {"name": f"{t(o.en, o.de)} {t('override value', 'Vorgabe')}"}
            entity["switch"][o.key] = {"name": f"{t(o.en, o.de)} {t('override', 'übersteuern')}"}
        else:
            entity["switch"][o.key] = name(o)
    for s in points.SETTINGS:
        entity["switch"][s.key] = name(s)

    connection = {
        "host": t("IP address or host name", "IP-Adresse oder Hostname"),
        "port": "Port",
        "unit_id": t("Modbus unit ID", "Modbus Unit-ID"),
    }
    limits = {"scan_interval": t("Polling interval", "Abfrageintervall")}
    for o in points.OVERRIDES:
        if o.enabled:
            limits[f"{o.key}_min"] = f"{t(o.en, o.de)}: Minimum"
            limits[f"{o.key}_max"] = f"{t(o.en, o.de)}: Maximum"
    return {
        "title": t("PZP / Kermi Heat Pump", "PZP / Kermi Wärmepumpe"),
        "config": {
            "step": {
                "user": {
                    "title": t("Connect heat pump", "Wärmepumpe verbinden"),
                    "description": t(
                        "Address of the heat pump controller. Setting up only reads.",
                        "Adresse des Wärmepumpenreglers. Beim Einrichten wird nur gelesen.",
                    ),
                    "data": connection,
                },
                "reconfigure": {
                    "title": t("Change connection", "Verbindung ändern"),
                    "data": connection,
                },
            },
            "error": {
                "cannot_connect": t(
                    "No answer over Modbus TCP. The controller serves few connections at "
                    "once; try again in two minutes.",
                    "Keine Antwort über Modbus TCP. Der Regler bedient nur wenige "
                    "Verbindungen gleichzeitig; in zwei Minuten erneut versuchen.",
                ),
                "not_supported": t(
                    "This device is not a PZP / Kermi controller.",
                    "Dieses Gerät ist kein PZP-/Kermi-Regler.",
                ),
            },
            "abort": {
                "already_configured": t("Already configured", "Bereits eingerichtet"),
                "reconfigure_successful": t("Connection changed", "Verbindung geändert"),
                "unique_id_mismatch": t(
                    "This is a different heat pump", "Das ist eine andere Wärmepumpe"
                ),
            },
        },
        "options": {
            "step": {
                "init": {
                    "title": t("Options", "Optionen"),
                    "description": t(
                        "The limits apply to values entered in Home Assistant. Keep the "
                        "maximum within what your floor heating tolerates.",
                        "Die Grenzen gelten für Vorgaben aus Home Assistant. Das Maximum "
                        "muss zu dem passen, was die Fußbodenheizung verträgt.",
                    ),
                    "data": limits,
                }
            },
            "error": {
                "invalid_range": t(
                    "Each minimum must be below its maximum.",
                    "Jedes Minimum muss unter dem Maximum liegen.",
                )
            },
        },
        "entity": entity,
    }


for lang, code in ((EN, "en"), (DE, "de")):
    path = ROOT / "translations" / f"{code}.json"
    path.write_text(
        json.dumps(build(lang), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(path)
