# Changelog

## 0.1.0 (alpha)

- Initial add-on: OpenLamp engine + beatsync + MQTT `switch.beat_sync`.
- Ableton Link / MIDI-clock tempo follow, WLED lamps.

## 0.1.1

- Install openlamp-midi from git (PyPI release lagged; Link support is on HEAD).

## 0.1.2

- Fix run.sh: stdin/heredoc conflict corrupted the lamp config gen (container exited on start). Read options from /data via a quoted heredoc; add an early startup log.

## 0.1.3

- run.sh rewritten in plain bash (no bashio/with-contenv shebang dependency): the container was exiting with zero output. Reads options from /data/options.json, MQTT creds from the Supervisor API.

## 0.1.4

- Fix MQTT reconnect loop: drop the fixed client_id (collision with a lingering session ping-pongs the broker), let paho generate one. Add on_disconnect logging.

## 0.1.5

- Fix MQTT auth: shebang back to with-contenv bash (was env bash) so SUPERVISOR_TOKEN is injected — without it the MQTT creds were null and Mosquitto rejected the client ("not authorised"), which was the reconnect loop. on_connect now honours the reason code.

## 0.2.0

- Auto-discover WLED lamps from HA's own WLED integration (homeassistant_api) — no manual IP config, DHCP-resilient (integration tracks lamps by MAC). lamps_config now optional (override only).

## 0.3.0

- **Live control from Home Assistant** — the MQTT bridge now also publishes three `select` entities (Action, Couleur temps fort, Couleur autres temps) alongside the Beat sync switch. Changing any of them rebuilds the engine `beat:` command and, if the switch is on, re-issues it live — the new action/colours take effect on the next beat with **no add-on restart**. State is persisted to `/data` so live edits survive a restart.
- Default action is now `flash` with `colors: rouge,bleu` — with the downbeat accent on, that flashes **blue on the strong beat, red on the others** out of the box.
- Pairs with the `openlamp-beat-card` Lovelace card (a colour-swatch control panel).

## 0.3.1

- **Reproducible builds** — the two git dependencies (`openlamp-lib-beatsync`, `openlamp-engine-python`) are now pinned to exact commit SHAs instead of floating on `main`. Previously a rebuild picked up whatever was on `main` that day, so two builds of the same add-on version could ship different code, and an upstream breaking change could land in a running HA without a version bump here. (`--depth 1` shortens history; it never pinned anything.)
