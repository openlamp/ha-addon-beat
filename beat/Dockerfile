ARG BUILD_FROM
FROM ${BUILD_FROM}

# Build toolchain for aalink (Ableton Link, native pybind11) + git to vendor the engine.
RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-pip python3-venv git build-essential cmake curl \
    && rm -rf /var/lib/apt/lists/*

# beatsync + Ableton Link (aalink), the MQTT shim's client, and tinytuya (the engine
# imports it even when only WLED lamps are used). --break-system-packages: the HA base
# image ships a PEP-668 "externally managed" Python; we own this container, so it's fine.
RUN pip3 install --no-cache-dir --break-system-packages \
      "openlamp-midi[link]>=0.2" \
      paho-mqtt>=2.0 \
      "tinytuya>=1.13"

# The engine (engine.py + lamp.py) is a script-style repo, not a pip module — vendor it.
# Pinned-ish via depth=1 on main; bump by rebuilding the add-on.
RUN git clone --depth 1 https://github.com/openlamp/engine /opt/openlamp-engine

COPY run.sh /run.sh
COPY mqtt_beat.py /opt/mqtt_beat.py
RUN chmod +x /run.sh

CMD [ "/run.sh" ]
