<p align="center"><img src="assets/banner.svg" alt="OpenLamp Beat add-on" width="100%"></p>

# OpenLamp Add-ons for Home Assistant

A Home Assistant **add-on repository**. Add-ons are containers the Supervisor builds
and manages for you (Settings → Add-ons) — no Docker knowledge needed.

## Install this repository

Settings → Add-ons → **Add-on Store** → ⋮ → **Repositories** → add:

```
https://github.com/openlamp/openlamp-addon-beat
```

Then install an add-on below from the store.

## Add-ons

### 🥁 [OpenLamp Beat](beat/) — flash your WLED lamps on the beat

Follows an **Ableton Link** (or MIDI-clock) session and pulses your WLED lamps **on
the beat** — phase-accurate, latency-anticipated (the flash lands *on* the beat, not
after), with a downbeat accent. It runs the [OpenLamp engine](https://github.com/openlamp/openlamp-engine-python)
+ [beatsync](https://github.com/openlamp/openlamp-lib-beatsync) in the container and exposes a
**`switch.beat_sync`** in Home Assistant via MQTT discovery — flip it, your lamps beat.

- Needs the **Mosquitto** (MQTT) add-on (for the switch entity).
- Needs your HA host on the **same LAN** as the Ableton Link session (Link uses UDP
  multicast).
- WLED lamps only for now (no Tuya-connection contention; WLED is stateless + websocket).

> ⚠️ **Alpha.** The engine + beatsync run headless in the container; the first build
> compiles `aalink` (native Ableton Link) for your architecture. See [beat/DOCS.md](beat/DOCS.md).

## Ableton Link / GPL boundary

OpenLamp Beat follows an Ableton Link session via **aalink** (**GPLv3**, a Python binding to
the **Ableton Link** library, which is **GPLv2-or-later**). Although this add-on ships as a
**single container**, the components inside are **separate processes** communicating only over
the local HTTP API — the GPL combined-work stays confined to one process:

- **engine** (`daemon.py`) — owns the device connections, local API on `127.0.0.1:8377`.
  No Link/aalink code. MIT.
- **beatsync** ([openlamp-lib-beatsync](https://github.com/openlamp/openlamp-lib-beatsync)) — the only process
  that imports aalink; launched on demand, reaches the engine only over the local HTTP
  API. This is the single GPL-combined process.
- **MQTT bridge** (`mqtt_beat.py`) — posts commands to the engine over HTTP, publishes
  the control surface into Home Assistant via MQTT. No Link code.

Co-locating them in one container does not merge them: no in-process import, no FFI, no
linking. See the [OpenLamp architecture overview](https://github.com/openlamp/openlamp#the-family--one-repo-per-layer)
and the [engine GPL-boundary note](https://github.com/openlamp/openlamp-engine-python#ableton-link--gpl-boundary).

> **What the licence means here.** The beatsync process, once combined with aalink at build
> time, is a **GPLv3** work; the engine, MQTT bridge and this add-on's own scripts stay **MIT**.
> If you were to redistribute the built container **commercially** — bundled inside a closed,
> proprietary product — a **commercial Ableton Link license** would additionally be required
> (Link is dual-licensed GPL / commercial). This boundary was reviewed with the Ableton Link team
> (July 2026), who confirmed the separation is sound.

Part of the **[OpenLamp](https://github.com/openlamp)** family (openlamp-engine-python · openlamp-lib-beatsync · openlamp-card-wled-assets). Not affiliated with WLED, Home Assistant or Ableton — it
interoperates via each project's public interface. MIT.
