# OpenLamp Add-ons for Home Assistant

A Home Assistant **add-on repository**. Add-ons are containers the Supervisor builds
and manages for you (Settings → Add-ons) — no Docker knowledge needed.

## Install this repository

Settings → Add-ons → **Add-on Store** → ⋮ → **Repositories** → add:

```
https://github.com/openlamp/ha-addon-beat
```

Then install an add-on below from the store.

## Add-ons

### 🥁 [OpenLamp Beat](beat/) — flash your WLED lamps on the beat

Follows an **Ableton Link** (or MIDI-clock) session and pulses your WLED lamps **on
the beat** — phase-accurate, latency-anticipated (the flash lands *on* the beat, not
after), with a downbeat accent. It runs the [OpenLamp engine](https://github.com/openlamp/engine)
+ [beatsync](https://github.com/openlamp/midi) in the container and exposes a
**`switch.beat_sync`** in Home Assistant via MQTT discovery — flip it, your lamps beat.

- Needs the **Mosquitto** (MQTT) add-on (for the switch entity).
- Needs your HA host on the **same LAN** as the Ableton Link session (Link uses UDP
  multicast).
- WLED lamps only for now (no Tuya-connection contention; WLED is stateless + websocket).

> ⚠️ **Alpha.** The engine + beatsync run headless in the container; the first build
> compiles `aalink` (native Ableton Link) for your architecture. See [beat/DOCS.md](beat/DOCS.md).

Part of the **[OpenLamp](https://github.com/openlamp)** family (engine · lumideck ·
midi · wled-assets-card). Not affiliated with WLED, Home Assistant or Ableton — it
interoperates via each project's public interface. EUPL-1.2.
