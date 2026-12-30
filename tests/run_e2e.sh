#!/bin/sh
# Fresh Home Assistant + simulator in Docker, then e2e.py. Leaves both running (port 8199).
set -e
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")"
here=$(pwd -W 2>/dev/null || pwd)
image=ghcr.io/home-assistant/home-assistant:${HA_VERSION:-2026.12.4}
docker rm -f pzpsim pzpha >/dev/null 2>&1 || true
docker network create pzp >/dev/null 2>&1 || true
docker run -d --name pzpsim --network pzp -p 5021:5021 -v "$here:/t:ro" --entrypoint python3 "$image" /t/simulator.py 5020 >/dev/null
docker create --name pzpha --network pzp -p 8199:8123 "$image" >/dev/null
printf 'default_config:\nlogger:\n  default: warning\n' > "$here/.configuration.yaml"
docker cp "$here/.configuration.yaml" pzpha:/config/configuration.yaml >/dev/null
docker cp "$here/../custom_components" pzpha:/config/ >/dev/null
rm "$here/.configuration.yaml"
docker start pzpha >/dev/null
unset MSYS_NO_PATHCONV
until curl -sf -m 2 http://localhost:8199/api/onboarding >/dev/null; do sleep 2; done
PYTHONIOENCODING=utf-8 python "$here/e2e.py" http://localhost:8199 5021
