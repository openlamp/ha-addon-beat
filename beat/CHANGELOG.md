# Changelog

## 0.1.0 (alpha)

- Initial add-on: OpenLamp engine + beatsync + MQTT `switch.beat_sync`.
- Ableton Link / MIDI-clock tempo follow, WLED lamps.

## 0.1.1

- Install openlamp-midi from git (PyPI release lagged; Link support is on HEAD).

## 0.1.2

- Fix run.sh: stdin/heredoc conflict corrupted the lamp config gen (container exited on start). Read options from /data via a quoted heredoc; add an early startup log.
