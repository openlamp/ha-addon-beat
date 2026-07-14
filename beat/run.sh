#!/usr/bin/with-contenv bashio
# shellcheck shell=bash
set -e

bashio::log.info "OpenLamp Beat starting…"

CONFIG_DIR=/data/openlamp
mkdir -p "${CONFIG_DIR}"

# The engine loads lamp.py + tuya-lamps.json from OPENLAMP_LAMPS_DIR. Vendor lamp.py
# there and generate tuya-lamps.json from the add-on options (schema per engine.py:
# WLED lamp = {"name","type":"wled","host":"<ip-or-host>"}).
cp -f /opt/openlamp-engine/lamp.py "${CONFIG_DIR}/lamp.py"

bashio::config 'lamps_config' > /tmp/lamps_config.json
export CONFIG_DIR
python3 <<'PY'
import json, os
lamps = json.load(open("/tmp/lamps_config.json"))
json.dump({"lamps": lamps, "state": {"color": "bleu"}},
          open(os.path.join(os.environ["CONFIG_DIR"], "tuya-lamps.json"), "w"), indent=2)
print("wrote tuya-lamps.json with %d lamp(s)" % len(lamps))
PY
export OPENLAMP_LAMPS_DIR="${CONFIG_DIR}"

bashio::log.info "Starting OpenLamp engine (headless, local API :8377)…"
python3 /opt/openlamp-engine/daemon.py &
ENGINE_PID=$!

# Wait for the engine's local API (don't die if it's slow — the shim still comes up).
for _ in $(seq 1 30); do
  if curl -sf http://127.0.0.1:8377/status >/dev/null 2>&1; then
    bashio::log.info "Engine up."
    break
  fi
  sleep 1
done

# MQTT broker credentials from Home Assistant's Mosquitto add-on (services: mqtt:need).
export MQTT_HOST="$(bashio::services mqtt 'host')"
export MQTT_PORT="$(bashio::services mqtt 'port')"
export MQTT_USER="$(bashio::services mqtt 'username')"
export MQTT_PASS="$(bashio::services mqtt 'password')"

# Beat parameters (sent to the engine's beat: command when the switch turns ON).
export BEAT_SOURCE="$(bashio::config 'source')"
export BEAT_ACTION="$(bashio::config 'action')"
export BEAT_COLORS="$(bashio::config 'colors')"
export BEAT_SUB="$(bashio::config 'sub')"
export BEAT_LAMPS="$(bashio::config 'lamps')"
export DISCOVERY_PREFIX="homeassistant"

# Stop the engine if the bridge exits, so the Supervisor restarts a clean pair.
trap 'kill "${ENGINE_PID}" 2>/dev/null || true' EXIT

bashio::log.info "Starting MQTT bridge (switch: Beat sync)…"
exec python3 /opt/mqtt_beat.py
