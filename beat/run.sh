#!/usr/bin/with-contenv bash
# with-contenv (NOT bashio — bashio isn't in the debian base image, which is why the
# bashio shebang produced zero output): it injects the add-on container environment,
# crucially SUPERVISOR_TOKEN, which we need to fetch the MQTT broker credentials.
# Everything else is plain bash: options from /data/options.json, MQTT creds from the
# Supervisor API. Without with-contenv, SUPERVISOR_TOKEN is unset → MQTT connects with
# null auth → Mosquitto rejects ("not authorised") → the switch never registers.
set -uo pipefail
echo "[openlamp-beat] run.sh starting"

CONFIG_DIR=/data/openlamp
mkdir -p "${CONFIG_DIR}"
cp -f /opt/openlamp-engine/lamp.py "${CONFIG_DIR}/lamp.py" || echo "[openlamp-beat] WARN: cp lamp.py failed"

# Generate the engine's lamp config (tuya-lamps.json) from the add-on options.
python3 <<'PY'
import json
o = json.load(open("/data/options.json"))
lamps = o.get("lamps_config", [])
json.dump({"lamps": lamps, "state": {"color": "bleu"}},
          open("/data/openlamp/tuya-lamps.json", "w"), indent=2)
print("[openlamp-beat] wrote tuya-lamps.json:", len(lamps), "lamp(s)")
PY
export OPENLAMP_LAMPS_DIR="${CONFIG_DIR}"

echo "[openlamp-beat] starting OpenLamp engine (headless, :8377)…"
python3 /opt/openlamp-engine/daemon.py &
ENGINE_PID=$!
for _ in $(seq 1 30); do
  if curl -sf http://127.0.0.1:8377/status >/dev/null 2>&1; then
    echo "[openlamp-beat] engine up"; break
  fi
  sleep 1
done

# Beat parameters from options.
eval "$(python3 <<'PY'
import json
o = json.load(open("/data/options.json"))
g = lambda k, d="": ("" if o.get(k, d) is None else str(o.get(k, d)))
print("export BEAT_SOURCE=%r" % g("source", "link"))
print("export BEAT_ACTION=%r" % g("action", "pulse"))
print("export BEAT_COLORS=%r" % g("colors", ""))
print("export BEAT_SUB=%r" % g("sub", "1"))
print("export BEAT_LAMPS=%r" % g("lamps", ""))
PY
)"
export DISCOVERY_PREFIX=homeassistant

# MQTT broker creds from the Supervisor API (SUPERVISOR_TOKEN is injected into the add-on env).
if [ -n "${SUPERVISOR_TOKEN:-}" ]; then
  MQTT_JSON="$(curl -sf -H "Authorization: Bearer ${SUPERVISOR_TOKEN}" http://supervisor/services/mqtt || true)"
  if [ -n "${MQTT_JSON}" ]; then
    eval "$(python3 - "${MQTT_JSON}" <<'PY'
import json, sys
d = json.loads(sys.argv[1]).get("data", {})
print("export MQTT_HOST=%r" % d.get("host", "core-mosquitto"))
print("export MQTT_PORT=%r" % str(d.get("port", 1883)))
print("export MQTT_USER=%r" % d.get("username", ""))
print("export MQTT_PASS=%r" % d.get("password", ""))
PY
)"
    echo "[openlamp-beat] MQTT ${MQTT_HOST}:${MQTT_PORT}"
  fi
fi
export MQTT_HOST="${MQTT_HOST:-core-mosquitto}"
export MQTT_PORT="${MQTT_PORT:-1883}"

trap 'kill "${ENGINE_PID}" 2>/dev/null || true' EXIT
echo "[openlamp-beat] starting MQTT bridge (switch: Beat sync)…"
exec python3 /opt/mqtt_beat.py
