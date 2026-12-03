# Smartmeter Austria for Home Assistant

[Deutsche Version](README.md)

Reads Austrian smart meters through their customer interface and brings
consumption, feed-in, power, voltage and current into Home Assistant,
including the energy dashboard.

## Supported meters

| Grid operator | Meter | Interface | Status |
| --- | --- | --- | --- |
| Netz Burgenland | Landis+Gyr E450 | infrared (optical) or wired | tested |
| Netz NÖ / EVN | Sagemcom T210-D | M-Bus | tested |
| Wiener Netze | Siemens IM150/IM350/IM351, Iskraemeco AM550, Landis+Gyr E450 | infrared | tested |
| Energienetze Steiermark | Landis+Gyr E450 | M-Bus | from specification, untested |
| Energienetze Steiermark | Sagemcom | DSMR P1 | from specification, untested |
| Salzburg Netz | Kaifa / Honeywell MA309M | M-Bus | from specification, untested |
| TINETZ (Tyrol) | Kaifa / Honeywell MA110M / MA309M | M-Bus | from specification, untested |
| all (Smart Meter 2.0) | customer interface H1 | DSMR P1 | from specification, untested |

Details on every meter, activation and key:
[docs/en/meters.md](docs/en/meters.md). You have one of the untested meters?
[Help with a capture](docs/en/meters.md#real-data-wanted).

## How the meter gets into Home Assistant

You always need three things:

1. **An activated customer interface:** request it from your grid operator
   and get the key (32 hex characters) from the customer portal
   ([meters.md](docs/en/meters.md)).
2. **Hardware that matches your meter's interface** (step 1).
3. **A way from the meter cabinet to Home Assistant** (step 2).

### Step 1: Which hardware, by federal state

The grid operators chose different customer interfaces. That decides what
goes on the meter:

| Federal state (grid operator) | Interface on the meter | Hardware |
| --- | --- | --- |
| Burgenland (Netz Burgenland), Vienna (Wiener Netze) | **Infrared**, optical port (IEC 62056-21) | IR reading head, held on the meter by a magnet: a USB head (bought ready-made) or the [DIY ESP32 reading head](#diy-esp32-reading-head-with-wi-fi) |
| Lower Austria (Netz NÖ), Styria (L+G), Salzburg, Tyrol | **M-Bus**, two wires | M-Bus adapter that powers the bus (M-Bus master to USB); on an ESP32 an M-Bus-to-UART converter |
| Styria (Sagemcom), Smart Meter 2.0 everywhere (H1) | **P1** (DSMR), RJ12 socket | P1 cable to USB; on an ESP32 directly, with an inverted RX pin |

Other grid operators (e.g. Upper Austria, Carinthia, Vorarlberg) are not
supported yet. A [capture](docs/en/meters.md#real-data-wanted) gets them added.

### Step 2: Where the hardware sits

The meter is often in the basement or a meter cabinet, far from the Home
Assistant device. There are four ways from there to Home Assistant:

```text
A  meter ─► reading head/adapter ──USB──► Home Assistant (integration)
B  meter ─► reading head/adapter ──USB──► Raspberry Pi (Docker) ──MQTT──► Home Assistant
C  meter ─► reading head ──UART──► ESP32 (ESPHome, bridge) ──Wi-Fi/TCP──► Home Assistant (integration)
D  meter ─► ESP32 reading head (ESPHome dlms_meter) ──ESPHome API──► Home Assistant
```

| Way | Fits when … | Decoding | Meters | Guide |
| --- | --- | --- | --- | --- |
| **A** USB directly (recommended) | one USB cable from the meter to Home Assistant is enough | integration | all | [Integration](#integration-via-the-marketplace-recommended) |
| **B** Raspberry Pi at the meter | a computer already runs at the meter, or may run there | Docker container, publishes via MQTT | all | [Docker container](#standalone-docker-container) |
| **C** ESP32 as network bridge | only power and Wi-Fi are available at the meter | integration, port `socket://ESP32-IP:6638`; the ESP32 only forwards bytes | all, with the matching hardware from step 1 | [Network reading head](docs/en/installation.md#network-reading-head-with-esphome) |
| **D** ESPHome decodes itself | you want everything in ESPHome, without this integration | ESPHome `dlms_meter` on the ESP32 | Burgenland (with a [parser fork](docs/esphome-dlms-meter.md)); others see the [ESPHome docs](https://esphome.io/components/sensor/dlms_meter/) | [ESPHome dlms_meter](docs/esphome-dlms-meter.md) (German) |

**C or D?** With C, all meter logic stays in this integration: every meter
in the table above, the key in the Home Assistant dialog, updates through
the Marketplace. The ESP firmware never changes. D needs no integration,
but the key and the value mapping live in the ESPHome configuration, and
Burgenland needs a parser fork until a release.

Other ways (Home Assistant add-on, systemd without Docker) are described in
[docs/en/installation.md](docs/en/installation.md).

### DIY: ESP32 reading head with Wi-Fi

For meters with an infrared interface (Burgenland, Vienna),
[hardware/ir-head/](hardware/ir-head/README.md) has a reading head to build
yourself: IR optics (after the Volkszähler reading head) and an ESP32-C6 on
one 32 × 37 mm board, with USB-C as the only cable. A 3D-printable housing
with a ring magnet comes with it. The antenna is your choice: on the board,
or external via SMA, e.g. in a metal cabinet. Manufacturing files for
JLCPCB are included.

| Board | Housing |
| --- | --- |
| ![ESP32 reading head, 3D view](hardware/ir-head/images/3d.png) | ![Housing](hardware/ir-head/enclosure/images/assembled.png) |

Two firmwares, both swappable via OTA:
[`ir-head.yaml`](hardware/ir-head/esphome/ir-head.yaml) for way C and
[`ir-head-dlms.yaml`](hardware/ir-head/esphome/ir-head-dlms.yaml) for way D.

**Status:** designed, not yet manufactured or tested on a meter. Treat the
first batch as a prototype.

### Integration via the Marketplace (recommended)

[![Open a repository inside the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=r00tat&repository=smartmeter_homeassistant_burgenland&category=integration)

Reads the meter directly in Home Assistant, without MQTT broker and without
add-on. Works with Home Assistant OS, Container and Core.

1. Click the badge above, or search for *Smartmeter Austria* under
   *Settings → Marketplace*.
2. Install *Smartmeter Austria* and restart Home Assistant.
3. *Settings → Devices & services → Add integration → Smartmeter Austria*.
4. Enter grid operator, serial port and key. The integration reads one
   telegram before it saves the entry, so a wrong key or port shows up right
   away.

Before Home Assistant 2026.11 the badge opens HACS; search for *Smartmeter
Austria* there as well. A custom repository is no longer needed, the
integration is in the default list.

Using the add-on so far? The integration takes over its sensors including
history and statistics: [docs/en/migration.md](docs/en/migration.md).

### Standalone Docker container

For a reading head on a device other than Home Assistant. The container reads
the meter and publishes the values via MQTT; the sensors show up in Home
Assistant automatically.

Requirement: an MQTT broker (e.g. the *Mosquitto broker* add-on) and the MQTT
integration in Home Assistant.

1. Create `smartmeter-config.yaml`:

   ```yaml
   meter_type: burgenland        # see docs/en/meters.md
   interface_type: OPTICAL
   mqtt:
     host: homeassistant.local   # address of the MQTT broker
     user: "mqtt-user"
     password: "secret"
   dlms:
     port: /dev/ttyUSB0
     key: "0123456789ABCDEF0123456789ABCDEF"
   ```

2. Create `docker-compose.yml` next to it:

   ```yaml
   services:
     smartmeter:
       image: docker.io/paulwoelfel/smartmeter_homeassistant_burgenland_standalone:latest
       restart: unless-stopped
       volumes:
         - ./smartmeter-config.yaml:/config/smartmeter-config.yaml:ro
       devices:
         - /dev/ttyUSB0:/dev/ttyUSB0
   ```

3. Start: `docker compose up -d`, logs: `docker compose logs -f`.

All options (TLS, interval, serial settings) are listed in
[docs/en/installation.md](docs/en/installation.md#standalone-docker-container).

## More documentation

- [Installation in detail](docs/en/installation.md): integration, Docker, add-on, systemd
- [Meters and grid operators](docs/en/meters.md): activation, key, technical details
- [Switching from the add-on to the integration](docs/en/migration.md)
- [Troubleshooting](docs/en/troubleshooting.md): error messages, debug logs, behaviour on failures
- [Development](docs/en/development.md): architecture, local test setup, adding a meter
- [Python library `smartmeter-austria`](smartmeter/smartmeter-austria/README.md): the meter code for your own projects, on [PyPI](https://pypi.org/project/smartmeter-austria/)

Questions and bugs: [GitHub Issues](https://github.com/r00tat/smartmeter_homeassistant_burgenland/issues)
