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

# Build the engine's lamp config (tuya-lamps.json). If lamps_config is set it's used
# verbatim (manual override); otherwise the lamps are AUTO-DISCOVERED from Home
# Assistant's own WLED integration via the core API — each WLED lamp is a light.* entity
# paired with an IP sensor. The integration tracks the lamp by MAC, so the IP stays
# current across DHCP leases: one source of truth, no manual config.
python3 <<'PY'
import json, os, re, urllib.request
opts = json.load(open("/data/options.json"))
lamps = opts.get("lamps_config") or []
if not lamps:
    tok = os.environ.get("SUPERVISOR_TOKEN")
    if not tok:
        print("[openlamp-beat] no SUPERVISOR_TOKEN — cannot auto-discover WLED lamps")
    else:
        try:
            req = urllib.request.Request(
                "http://supervisor/core/api/states",
                headers={"Authorization": "Bearer " + tok})
            states = json.loads(urllib.request.urlopen(req, timeout=10).read())
            lights = {s["entity_id"].split(".", 1)[1]: s
                      for s in states if s["entity_id"].startswith("light.")}
            for s in states:
                eid = s["entity_id"]
                if not eid.startswith("sensor."):
                    continue
                if not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", s.get("state") or ""):
                    continue
                obj = eid.split(".", 1)[1]
                for suf in ("_ip", "_adresse_ip", "_ip_address"):
                    if obj.endswith(suf) and obj[:-len(suf)] in lights:
                        light = lights[obj[:-len(suf)]]
                        lamps.append({
                            "name": light["attributes"].get("friendly_name") or obj[:-len(suf)].upper(),
                            "type": "wled",
                            "host": s["state"]})
                        break
            print("[openlamp-beat] auto-discovered %d WLED lamp(s) from HA: %s" % (
                len(lamps), ", ".join("%s@%s" % (l["name"], l["host"]) for l in lamps)))
        except Exception as e:
            print("[openlamp-beat] WLED auto-discovery failed:", e)
json.dump({"lamps": lamps, "state": {"color": "bleu"}},
          open("/data/openlamp/tuya-lamps.json", "w"), indent=2)
print("[openlamp-beat] wrote tuya-lamps.json: %d lamp(s)" % len(lamps))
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
