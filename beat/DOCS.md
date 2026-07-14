# OpenLamp Beat

Flash your WLED lamps on the beat of an **Ableton Link** (or MIDI-clock) session.

## How it works

The add-on runs, in one container:

1. the **OpenLamp engine** (holds the WLED connections, local API on `127.0.0.1:8377`),
2. **beatsync** (openlamp-midi) — follows the external tempo and flashes on the beat,
3. an **MQTT bridge** that publishes a control surface into Home Assistant.

Turning the switch **on** sends `beat:<source>:<action>:<offbeat,downbeat>` to the engine,
which starts beatsync; **off** sends `beat:off`. beatsync learns the round-trip latency so
the flash lands *on* the beat, and (under Ableton Link) accents the downbeat exactly.

## Live control (no restart)

The bridge publishes four entities under one **OpenLamp Beat** device:

| Entity | Type | What it does |
|---|---|---|
| **Beat sync** | switch | Start / stop the beat follow |
| **Action** | select | `pulse` (brightness only) · `flash` (one colour, downbeat accented) · `cycle` (advance through both colours) |
| **Couleur temps fort** | select | Colour flashed on the **downbeat** (beat 1 of the bar) |
| **Couleur autres temps** | select | Colour flashed on the **off-beats** |

Change any of them and — if the switch is on — the engine relaunches beatsync with the
new parameters on the next beat. No add-on restart, no options edit. Live edits are saved
to `/data`, so they survive a restart. The prettiest way to drive these is the
**`openlamp-beat-card`** Lovelace card (a colour-swatch panel).

Under `flash`, the two colours map via the downbeat accent: **off-beats = Couleur autres
temps**, **downbeat = Couleur temps fort**. Default `flash` + red/blue = blue on the
strong beat, red on the rest.

## Prerequisites

- **Home Assistant OS or Supervised** (this is an add-on).
- The **Mosquitto broker** add-on installed and started (the switch uses MQTT discovery).
- Your HA host on the **same LAN / broadcast domain** as the Ableton Link session —
  Link discovers peers over UDP multicast. Flat home LANs are fine; segmented VLANs
  will block it.
- **WLED** lamps reachable from HA (by IP or hostname).

## Configuration

These are **initial values** — `action` and `colors` are live-controllable from Home
Assistant (see *Live control* above); the options below just seed the first boot.

```yaml
source: link          # link (Ableton Link) | midi (MIDI clock)
action: flash         # pulse | flash | cycle  (also a live HA select)
colors: rouge,bleu    # off-beat,downbeat colour names (also live HA selects)
sub: 1                # subdivision: 1 = on each beat, 2 = eighths, 4 = sixteenths
lamps: ""             # comma-separated lamp names to target (empty = all)
lamps_config:         # your WLED lamps (name + host); host = IP or mDNS name
  - name: L1
    type: wled
    host: 192.168.1.86
  - name: L2
    type: wled
    host: 192.168.1.87
log_level: info
```

`lamps_config` becomes the engine's lamp list. `host` accepts an IP or a hostname
(e.g. `wled-l1.local`) — identity is by the WLED device, so a DHCP lease change is
tolerated once discovered.

## Use

1. Start an Ableton Link session on your music machine (Ableton Live, or any Link app)
   on the same LAN.
2. Toggle **Beat sync** on in Home Assistant. Your lamps pulse on the beat.
3. Toggle it off to stop.

Trigger it from anything HA can do: a dashboard switch, an automation (“when a party
scene starts”), a voice command, a Stream Deck via HA…

## Limitations (alpha)

- WLED only (Tuya accepts a single local connection — running it alongside HA's Tuya
  integration would contend).
- One tempo source at a time.
- The switch reflects on/off; per-beat visuals are configured via the options above,
  not yet as separate HA entities.

## Troubleshooting

- **Switch doesn't appear** → is the Mosquitto add-on running? Check this add-on's log
  for `MQTT connected; switch published.`
- **Toggling does nothing** → check the log for `engine up` and `engine call failed`.
  Verify `lamps_config` hosts are reachable from HA.
- **No beat under Link** → confirm HA and the Link session share the LAN (multicast).
  Try `source: midi` with a MIDI-clock source to isolate.
