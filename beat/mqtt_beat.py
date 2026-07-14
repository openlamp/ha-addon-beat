#!/usr/bin/env python3
"""Home Assistant MQTT-discovery bridge for OpenLamp Beat.

Publishes a `switch` entity ("Beat sync") into Home Assistant via MQTT discovery.
Toggling it drives the local OpenLamp engine's beat command:

    ON  -> GET /cmd?c=beat:<source>:<action>[:colors[:sub]][&lamps=...]
    OFF -> GET /cmd?c=beat:off

The engine (running in the same add-on) supervises the openlamp-midi `beatsync`
helper, which follows the Ableton Link tempo and flashes the lamps on the beat.
State is echoed back so Home Assistant reflects the real switch position.
"""
import os
import json
import urllib.parse
import urllib.request

import paho.mqtt.client as mqtt

ENGINE = "http://127.0.0.1:8377"
PREFIX = os.environ.get("DISCOVERY_PREFIX", "homeassistant")
OBJ = "openlamp_beat_sync"
DISCO_T = f"{PREFIX}/switch/{OBJ}/config"
CMD_T = f"openlamp/{OBJ}/set"
STATE_T = f"openlamp/{OBJ}/state"
AVAIL_T = f"openlamp/{OBJ}/available"


def _beat_on_cmd() -> str:
    """Build the engine beat: command from the configured options (positional grammar
    beat:<source>:<action>[:colors[:sub]] — an empty colors slot is allowed for sub)."""
    src = os.environ.get("BEAT_SOURCE", "link")
    act = os.environ.get("BEAT_ACTION", "pulse")
    colors = os.environ.get("BEAT_COLORS", "")
    sub = os.environ.get("BEAT_SUB", "")
    cmd = f"beat:{src}:{act}"
    if colors or (sub and sub != "1"):
        cmd += f":{colors}"
        if sub and sub != "1":
            cmd += f":{sub}"
    return cmd


def _engine(cmd: str) -> bool:
    params = {"c": cmd}
    lamps = os.environ.get("BEAT_LAMPS", "").strip()
    if lamps:
        params["lamps"] = lamps
    url = f"{ENGINE}/cmd?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return json.loads(r.read()).get("ok", False)
    except Exception as e:  # noqa: BLE001 — best-effort bridge, log and report OFF
        print(f"[beat] engine call failed: {e}", flush=True)
        return False


def on_connect(client, _userdata, _flags, reason, _props=None):
    if getattr(reason, "is_failure", False) or (isinstance(reason, int) and reason != 0):
        print(f"[beat] MQTT connect refused (reason={reason})", flush=True)
        return
    disco = {
        "name": "Beat sync",
        "unique_id": OBJ,
        "command_topic": CMD_T,
        "state_topic": STATE_T,
        "availability_topic": AVAIL_T,
        "payload_on": "ON",
        "payload_off": "OFF",
        "icon": "mdi:metronome",
        "device": {
            "identifiers": ["openlamp_beat"],
            "name": "OpenLamp Beat",
            "manufacturer": "OpenLamp",
            "model": "beatsync (Ableton Link / MIDI clock)",
        },
    }
    client.publish(DISCO_T, json.dumps(disco), retain=True)
    client.publish(AVAIL_T, "online", retain=True)
    client.publish(STATE_T, "OFF", retain=True)   # engine starts with beat off
    client.subscribe(CMD_T)
    print("[beat] MQTT connected; switch published.", flush=True)


def on_message(client, _userdata, msg):
    want_on = msg.payload.decode(errors="ignore").strip().upper() == "ON"
    ok = _engine(_beat_on_cmd() if want_on else "beat:off")
    # Reflect the real outcome: if the engine call failed, don't claim ON.
    client.publish(STATE_T, "ON" if (want_on and ok) else "OFF", retain=True)


def on_disconnect(_client, _userdata, _flags, reason, _props=None):
    # Log WHY the broker dropped us — a tight connect/disconnect loop usually means a
    # client-id collision (rc 7) or auth issue. Helps diagnose without more round-trips.
    print(f"[beat] MQTT disconnected (reason={reason})", flush=True)


def main():
    # No fixed client_id: a hard-coded id collides with a lingering session from a previous
    # start, and the broker then ping-pong-disconnects the two → a tight reconnect loop that
    # prevents the discovery switch from registering. A generated id avoids that entirely.
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    user, pw = os.environ.get("MQTT_USER"), os.environ.get("MQTT_PASS")
    if user:
        client.username_pw_set(user, pw)
    client.will_set(AVAIL_T, "offline", retain=True)
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect
    client.connect(os.environ.get("MQTT_HOST", "core-mosquitto"),
                   int(os.environ.get("MQTT_PORT", "1883")), keepalive=60)
    client.loop_forever()


if __name__ == "__main__":
    main()
