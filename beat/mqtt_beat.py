#!/usr/bin/env python3
"""Home Assistant MQTT-discovery bridge for OpenLamp Beat.

Publishes a small control surface into Home Assistant via MQTT discovery, so the
whole beat behaviour can be driven LIVE from a Lovelace card — no add-on restart:

    switch  Beat sync          ON  -> start beatsync, OFF -> stop it
    select  Action             pulse | flash | cycle
    select  Couleur temps fort colour flashed on the downbeat (beat 1 of the bar)
    select  Couleur autres temps colour flashed on the off-beats

Every change rebuilds the engine `beat:` command and (if the switch is ON) re-issues
it to the local OpenLamp engine. The engine stops the running `beatsync` helper and
starts a fresh one with the new parameters — so a colour/action change takes effect on
the next beat, with no add-on restart and no options edit.

    beat:<source>:<action>[:<offbeat,downbeat>[:<sub>]]   (accent on by default →
    colours[0] = off-beats, colours[1] = downbeat; see beatsync LampBus.tick)

State is persisted to /data so live edits survive an add-on restart; on first boot it
is seeded from the add-on options (env vars set by run.sh).
"""
import os
import json
import urllib.parse
import urllib.request

import paho.mqtt.client as mqtt

ENGINE = "http://127.0.0.1:8377"
PREFIX = os.environ.get("DISCOVERY_PREFIX", "homeassistant")
STATE_FILE = "/data/beat_state.json"

# The engine's colour vocabulary (lamp.py / beatsync COLORS_RGB). Kept in sync so the
# Lovelace card and the HA select dropdowns only ever offer names the engine understands.
COLORS = ["rouge", "bleu", "vert", "jaune", "orange", "violet",
          "rose", "cyan", "magenta", "turquoise", "bleuclair", "blanc"]
ACTIONS = ["pulse", "flash", "cycle"]

# --- MQTT topic layout (one device, several entities) ----------------------- #
DEV = {
    "identifiers": ["openlamp_beat"],
    "name": "OpenLamp Beat",
    "manufacturer": "OpenLamp",
    "model": "beatsync (Ableton Link / MIDI clock)",
}
BASE = "openlamp/beat"
AVAIL_T = f"{BASE}/available"

SWITCH_OBJ = "openlamp_beat_beat_sync"          # kept from v0.2.0 → entity_id is stable
ACTION_OBJ = "openlamp_beat_action"
DOWN_OBJ = "openlamp_beat_downbeat_color"
OFF_OBJ = "openlamp_beat_beat_color"


def _cmd_t(obj):
    return f"{BASE}/{obj}/set"


def _state_t(obj):
    return f"{BASE}/{obj}/state"


# --------------------------------------------------------------------------- #
#  Persistent state                                                           #
# --------------------------------------------------------------------------- #
def _seed_from_env():
    cols = [c.strip() for c in os.environ.get("BEAT_COLORS", "rouge,bleu").split(",") if c.strip()]
    offbeat = cols[0] if cols else "rouge"
    downbeat = cols[1] if len(cols) > 1 else offbeat
    return {
        "on": False,                                   # engine starts with beat off
        "action": os.environ.get("BEAT_ACTION", "flash"),
        "downbeat": downbeat,
        "offbeat": offbeat,
    }


def load_state():
    st = _seed_from_env()
    try:
        with open(STATE_FILE) as f:
            saved = json.load(f)
        # Keep only known keys; a corrupt/old file falls back to the env seed.
        for k in ("action", "downbeat", "offbeat"):
            if saved.get(k):
                st[k] = saved[k]
    except (OSError, ValueError):
        pass
    # sanitise
    if st["action"] not in ACTIONS:
        st["action"] = "flash"
    if st["downbeat"] not in COLORS:
        st["downbeat"] = "bleu"
    if st["offbeat"] not in COLORS:
        st["offbeat"] = "rouge"
    st["on"] = False
    return st


def save_state(st):
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(st, f)
    except OSError as e:
        print(f"[beat] could not persist state: {e}", flush=True)


# --------------------------------------------------------------------------- #
#  Engine command                                                             #
# --------------------------------------------------------------------------- #
def beat_command(st):
    """Build the engine `beat:` command from the current state.

    pulse ignores colours (brightness only). flash/cycle pass the two colours as
    "<offbeat>,<downbeat>": with the engine's default --accent, colours[0] lights the
    off-beats and colours[1] lights the downbeat (beat 1 of the bar)."""
    if not st["on"]:
        return "beat:off"
    src = os.environ.get("BEAT_SOURCE", "link")
    action = st["action"]
    if action == "pulse":
        return f"beat:{src}:pulse"
    colors = f"{st['offbeat']},{st['downbeat']}"
    return f"beat:{src}:{action}:{colors}"


def call_engine(cmd):
    params = {"c": cmd}
    lamps = os.environ.get("BEAT_LAMPS", "").strip()
    if lamps:
        params["lamps"] = lamps
    url = f"{ENGINE}/cmd?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return json.loads(r.read()).get("ok", False)
    except Exception as e:  # noqa: BLE001 — best-effort bridge, log and report failure
        print(f"[beat] engine call failed: {e}", flush=True)
        return False


# --------------------------------------------------------------------------- #
#  Discovery                                                                   #
# --------------------------------------------------------------------------- #
def _publish_discovery(client):
    # switch
    client.publish(f"{PREFIX}/switch/{SWITCH_OBJ}/config", json.dumps({
        "name": "Beat sync",
        "unique_id": SWITCH_OBJ,
        "command_topic": _cmd_t(SWITCH_OBJ),
        "state_topic": _state_t(SWITCH_OBJ),
        "availability_topic": AVAIL_T,
        "payload_on": "ON", "payload_off": "OFF",
        "icon": "mdi:metronome",
        "device": DEV,
    }), retain=True)
    # action select
    client.publish(f"{PREFIX}/select/{ACTION_OBJ}/config", json.dumps({
        "name": "Action",
        "unique_id": ACTION_OBJ,
        "command_topic": _cmd_t(ACTION_OBJ),
        "state_topic": _state_t(ACTION_OBJ),
        "availability_topic": AVAIL_T,
        "options": ACTIONS,
        "icon": "mdi:flash",
        "device": DEV,
    }), retain=True)
    # downbeat colour select
    client.publish(f"{PREFIX}/select/{DOWN_OBJ}/config", json.dumps({
        "name": "Couleur temps fort",
        "unique_id": DOWN_OBJ,
        "command_topic": _cmd_t(DOWN_OBJ),
        "state_topic": _state_t(DOWN_OBJ),
        "availability_topic": AVAIL_T,
        "options": COLORS,
        "icon": "mdi:palette",
        "device": DEV,
    }), retain=True)
    # off-beat colour select
    client.publish(f"{PREFIX}/select/{OFF_OBJ}/config", json.dumps({
        "name": "Couleur autres temps",
        "unique_id": OFF_OBJ,
        "command_topic": _cmd_t(OFF_OBJ),
        "state_topic": _state_t(OFF_OBJ),
        "availability_topic": AVAIL_T,
        "options": COLORS,
        "icon": "mdi:palette-outline",
        "device": DEV,
    }), retain=True)


def _publish_states(client, st):
    client.publish(_state_t(SWITCH_OBJ), "ON" if st["on"] else "OFF", retain=True)
    client.publish(_state_t(ACTION_OBJ), st["action"], retain=True)
    client.publish(_state_t(DOWN_OBJ), st["downbeat"], retain=True)
    client.publish(_state_t(OFF_OBJ), st["offbeat"], retain=True)


# --------------------------------------------------------------------------- #
#  Callbacks                                                                   #
# --------------------------------------------------------------------------- #
def make_callbacks(state):
    def on_connect(client, _userdata, _flags, reason, _props=None):
        if getattr(reason, "is_failure", False) or (isinstance(reason, int) and reason != 0):
            print(f"[beat] MQTT connect refused (reason={reason})", flush=True)
            return
        _publish_discovery(client)
        client.publish(AVAIL_T, "online", retain=True)
        _publish_states(client, state)
        for obj in (SWITCH_OBJ, ACTION_OBJ, DOWN_OBJ, OFF_OBJ):
            client.subscribe(_cmd_t(obj))
        print("[beat] MQTT connected; switch + selects published.", flush=True)

    def on_message(client, _userdata, msg):
        payload = msg.payload.decode(errors="ignore").strip()
        topic = msg.topic
        changed = False
        if topic == _cmd_t(SWITCH_OBJ):
            want_on = payload.upper() == "ON"
            if want_on != state["on"]:
                state["on"] = want_on
                changed = True
        elif topic == _cmd_t(ACTION_OBJ) and payload in ACTIONS:
            state["action"] = payload
            changed = True
        elif topic == _cmd_t(DOWN_OBJ) and payload in COLORS:
            state["downbeat"] = payload
            changed = True
        elif topic == _cmd_t(OFF_OBJ) and payload in COLORS:
            state["offbeat"] = payload
            changed = True
        if not changed:
            _publish_states(client, state)
            return
        save_state(state)
        # Re-issue to the engine. If the switch is OFF, the command is "beat:off";
        # otherwise the engine relaunches beatsync live with the new action/colours.
        ok = call_engine(beat_command(state))
        # Reflect reality: a failed start must not leave the switch showing ON.
        if state["on"] and not ok:
            state["on"] = False
        _publish_states(client, state)

    def on_disconnect(_client, _userdata, _flags, reason, _props=None):
        print(f"[beat] MQTT disconnected (reason={reason})", flush=True)

    return on_connect, on_message, on_disconnect


def main():
    state = load_state()
    # No fixed client_id: a hard-coded id collides with a lingering session from a
    # previous start and the broker ping-pong-disconnects the two → a tight reconnect
    # loop that stops the discovery entities from registering. A generated id avoids it.
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    user, pw = os.environ.get("MQTT_USER"), os.environ.get("MQTT_PASS")
    if user:
        client.username_pw_set(user, pw)
    client.will_set(AVAIL_T, "offline", retain=True)
    on_connect, on_message, on_disconnect = make_callbacks(state)
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect
    client.connect(os.environ.get("MQTT_HOST", "core-mosquitto"),
                   int(os.environ.get("MQTT_PORT", "1883")), keepalive=60)
    client.loop_forever()


if __name__ == "__main__":
    main()
