"""Constants."""

DOMAIN = "pzp_heatpump"

CONF_UNIT_ID = "unit_id"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_PORT = 502
DEFAULT_UNIT_ID = 1
DEFAULT_SCAN_INTERVAL = 10

DEVICE_ID_REGISTER = 1
DEVICE_ID = 0xAAA2

# Status is read every cycle, settings and raw inputs only this often (seconds): the
# controller needs about 0.6 s per request.
SLOW_INTERVAL = 300
# The controller falls back to its own regulation 100 s after the last heartbeat.
# Checked at each poll, so this leaves room for several failed polls.
HEARTBEAT_INTERVAL = 15

CARD_FILE = "pzp-heatpump-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILE}"
