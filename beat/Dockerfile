ARG BUILD_FROM
FROM ${BUILD_FROM}

# Build toolchain for aalink (Ableton Link, native pybind11) + git to vendor the engine.
RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-pip python3-venv git build-essential cmake curl \
    && rm -rf /var/lib/apt/lists/*

# Both git dependencies below are pinned to an exact commit SHA, NOT to a branch.
# An unpinned `git+https://...` (or `git clone --depth 1`) resolves to whatever sits
# on main the day the image is built: two builds of this same Dockerfile then produce
# two different add-ons, and a breaking change upstream lands in a user's HA without
# a version bump here. `--depth 1` shortens history; it pins nothing.
#
# To bump either pin: read the SHA you want and paste it in, e.g.
#   gh api repos/openlamp/openlamp-lib-beatsync/commits/main --jq .sha
#   gh api repos/openlamp/openlamp-engine-python/commits/main --jq .sha
# then bump the add-on version in config.yaml + CHANGELOG.md so HA offers the update.

# beatsync + Ableton Link (aalink), the MQTT shim's client, and tinytuya (the engine
# imports it even when only WLED lamps are used). openlamp-midi is installed from git,
# not PyPI: the published PyPI release lags the repo (Link support lives on HEAD), so
# pinning a PyPI version fails to resolve — hence a git SHA, which pins just as hard.
# --break-system-packages: the HA base image ships a PEP-668 "externally managed"
# Python; we own this container, so it's fine.
ARG BEATSYNC_SHA=de75cb5229a08d5436ae6bc03e758201ae465844
RUN pip3 install --no-cache-dir --break-system-packages \
      "openlamp-midi[link] @ git+https://github.com/openlamp/openlamp-lib-beatsync@${BEATSYNC_SHA}" \
      "paho-mqtt>=2.0" \
      "tinytuya>=1.13"

# The engine (engine.py + lamp.py) is a script-style repo, not a pip module — vendor it.
# `git clone --depth 1` can't take an arbitrary SHA, so fetch that one commit instead:
# GitHub serves a specific SHA to a shallow fetch, so this stays a one-commit download.
ARG ENGINE_SHA=e84a82d3a80a411499c1a2ec0fa0ee51b2577a4c
RUN git init /opt/openlamp-engine \
    && git -C /opt/openlamp-engine remote add origin https://github.com/openlamp/openlamp-engine-python \
    && git -C /opt/openlamp-engine fetch --depth 1 origin "${ENGINE_SHA}" \
    && git -C /opt/openlamp-engine checkout --detach FETCH_HEAD

COPY run.sh /run.sh
COPY mqtt_beat.py /opt/mqtt_beat.py
RUN chmod +x /run.sh

CMD [ "/run.sh" ]
