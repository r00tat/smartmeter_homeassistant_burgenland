# Smartmeter Austria für Home Assistant

> **English:** Reads Austrian smart meters (Netz Burgenland, Netz NÖ, Wiener
> Netze, Energienetze Steiermark, Salzburg Netz, TINETZ, Smart Meter 2.0 H1)
> through their customer interface and brings the values into Home Assistant,
> either as a Home Assistant integration (installed via the Marketplace) or as
> a standalone Docker container that publishes via MQTT.
> **[English documentation → README.en.md](README.en.md)**

Liest österreichische Smart Meter über die Kundenschnittstelle aus und bringt
Verbrauch, Einspeisung, Leistung, Spannung und Strom in Home Assistant, auch
ins Energie-Dashboard.

## Unterstützte Zähler

| Netzbetreiber | Zähler | Schnittstelle | Status |
| --- | --- | --- | --- |
| Netz Burgenland | Landis+Gyr E450 | Infrarot (optisch) oder kabelgebunden | getestet |
| Netz NÖ / EVN | Sagemcom T210-D | M-Bus | getestet |
| Wiener Netze | Siemens IM150/IM350/IM351, Iskraemeco AM550, Landis+Gyr E450 | Infrarot | getestet |
| Energienetze Steiermark | Landis+Gyr E450 | M-Bus | nach Spezifikation, ungetestet |
| Energienetze Steiermark | Sagemcom | DSMR P1 | nach Spezifikation, ungetestet |
| Salzburg Netz | Kaifa / Honeywell MA309M | M-Bus | nach Spezifikation, ungetestet |
| TINETZ (Tirol) | Kaifa / Honeywell MA110M / MA309M | M-Bus | nach Spezifikation, ungetestet |
| alle (Smart Meter 2.0) | Kundenschnittstelle H1 | DSMR P1 | nach Spezifikation, ungetestet |

Details zu jedem Zähler, zur Freischaltung und zum Schlüssel:
[docs/zaehler.md](docs/zaehler.md). Du hast einen der ungetesteten Zähler?
[Hilf mit einer Aufzeichnung](docs/zaehler.md#echte-daten-gesucht).

## So kommt der Zähler zu Home Assistant

Drei Dinge brauchst du immer:

1. **Freigeschaltete Kundenschnittstelle:** beim Netzbetreiber beantragen und
   den Schlüssel (32 Hex-Zeichen) aus dem Kundenportal holen
   ([zaehler.md](docs/zaehler.md)).
2. **Hardware, die zur Schnittstelle deines Zählers passt** (Schritt 1).
3. **Einen Weg vom Zählerkasten zu Home Assistant** (Schritt 2).

### Schritt 1: Welche Hardware, je nach Bundesland

Die Netzbetreiber haben sich für unterschiedliche Kundenschnittstellen
entschieden. Danach richtet sich, was am Zähler hängt:

| Bundesland (Netzbetreiber) | Schnittstelle am Zähler | Hardware |
| --- | --- | --- |
| Burgenland (Netz Burgenland), Wien (Wiener Netze) | **Infrarot**, optisches Fenster (IEC 62056-21) | IR-Lesekopf, hält mit einem Magneten am Zähler: als USB-Lesekopf (fertig gekauft) oder als [ESP32-Lesekopf zum Selberbauen](#eigenbau-esp32-lesekopf-mit-wlan) |
| Niederösterreich (Netz NÖ), Steiermark (L+G), Salzburg, Tirol | **M-Bus**, zweiadrig | M-Bus-Adapter, der den Bus speist (M-Bus-Master auf USB); am ESP32 ein M-Bus-auf-UART-Wandler |
| Steiermark (Sagemcom), Smart Meter 2.0 überall (H1) | **P1** (DSMR), RJ12-Buchse | P1-Kabel auf USB; am ESP32 direkt mit invertiertem RX-Pin |

Andere Netzbetreiber (z.B. Oberösterreich, Kärnten, Vorarlberg) sind noch
nicht unterstützt. Mit einer [Aufzeichnung](docs/zaehler.md#echte-daten-gesucht)
kommen sie dazu.

### Schritt 2: Wo die Hardware hängt

Der Zähler sitzt oft im Keller oder Zählerkasten, weit weg vom
Home-Assistant-Gerät. Vier Wege führen von dort zu Home Assistant:

```text
A  Zähler ─► Lesekopf/Adapter ──USB──► Home Assistant (Integration)
B  Zähler ─► Lesekopf/Adapter ──USB──► Raspberry Pi (Docker) ──MQTT──► Home Assistant
C  Zähler ─► Lesekopf ──UART──► ESP32 (ESPHome, Brücke) ──WLAN/TCP──► Home Assistant (Integration)
D  Zähler ─► ESP32-Lesekopf (ESPHome dlms_meter) ──ESPHome-API──► Home Assistant
```

| Weg | Passt, wenn … | Auswertung | Zähler | Anleitung |
| --- | --- | --- | --- | --- |
| **A** USB direkt (empfohlen) | ein USB-Kabel vom Zähler zu Home Assistant reicht | Integration | alle | [Integration](#integration-über-den-marketplace-empfohlen) |
| **B** Raspberry Pi am Zähler | am Zähler schon ein Rechner läuft oder laufen darf | Docker-Container, sendet per MQTT | alle | [Docker-Container](#standalone-docker-container) |
| **C** ESP32 als Netzwerkbrücke | am Zähler nur Strom und WLAN da sind | Integration, Port `socket://IP-des-ESP32:6638`; der ESP32 reicht nur Bytes weiter | alle, mit passender Hardware aus Schritt 1 | [Lesekopf im Netzwerk](docs/installation.md#lesekopf-im-netzwerk-per-esphome) |
| **D** ESPHome wertet selbst aus | du alles in ESPHome haben willst, ohne diese Integration | ESPHome `dlms_meter` auf dem ESP32 | Burgenland (mit [Fork des Parsers](docs/esphome-dlms-meter.md)); andere siehe [ESPHome-Doku](https://esphome.io/components/sensor/dlms_meter/) | [ESPHome dlms_meter](docs/esphome-dlms-meter.md) |

**C oder D?** Bei C bleibt die ganze Zählerlogik in dieser Integration:
alle Zähler aus der Tabelle oben, Schlüssel im Home-Assistant-Dialog,
Updates über den Marketplace. Die ESP-Firmware ändert sich nie. Bei D
braucht es keine Integration, dafür stecken Schlüssel und Zuordnung der
Werte in der ESPHome-Konfiguration, und für Burgenland ist bis zu einem
Release ein Fork des Parsers nötig.

Weitere Wege (Home-Assistant-Add-on, systemd ohne Docker) beschreibt
[docs/installation.md](docs/installation.md).

### Eigenbau: ESP32-Lesekopf mit WLAN

Für Zähler mit Infrarot-Schnittstelle (Burgenland, Wien) liegt unter
[hardware/ir-head/](hardware/ir-head/README.md) ein Lesekopf zum
Selberbauen: IR-Optik (nach dem Volkszähler-Lesekopf) und ESP32-C6 auf
einer Platine von 32 × 37 mm, USB-C als einziges Kabel. Dazu gibt es ein
3D-druckbares Gehäuse mit Ringmagnet. Die Antenne ist wählbar: auf der
Platine oder extern über SMA, z.B. im Metallschrank. Die Fertigungsdaten
für JLCPCB liegen bei.

| Platine | Gehäuse |
| --- | --- |
| ![ESP32-Lesekopf, 3D-Ansicht](hardware/ir-head/images/3d.png) | ![Gehäuse](hardware/ir-head/enclosure/images/assembled.png) |

Zwei Firmwares, beide per OTA tauschbar:
[`ir-head.yaml`](hardware/ir-head/esphome/ir-head.yaml) für Weg C und
[`ir-head-dlms.yaml`](hardware/ir-head/esphome/ir-head-dlms.yaml) für Weg D.

**Stand:** Entwurf, noch nicht gefertigt und nicht am Zähler getestet. Die
erste Serie ist ein Prototyp.

### Integration über den Marketplace (empfohlen)

[![Repository im Home Assistant Marketplace öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=r00tat&repository=smartmeter_homeassistant_burgenland&category=integration)

Liest den Zähler direkt in Home Assistant, ohne MQTT-Broker und ohne Add-on.
Funktioniert mit Home Assistant OS, Container und Core.

1. Auf den Button oben klicken, oder unter *Einstellungen → Marketplace*
   nach *Smartmeter Austria* suchen.
2. *Smartmeter Austria* installieren und Home Assistant neu starten.
3. *Einstellungen → Geräte & Dienste → Integration hinzufügen →
   Smartmeter Austria*.
4. Netzbetreiber, seriellen Port und Schlüssel eingeben. Die Integration liest
   vor dem Speichern ein Telegramm, ein falscher Schlüssel oder Port fällt also
   sofort auf.

Vor Home Assistant 2026.11 öffnet der Button HACS; dort ebenfalls nach
*Smartmeter Austria* suchen. Ein benutzerdefiniertes Repository ist nicht
mehr nötig, die Integration ist in der Standardliste.

Du nutzt bisher das Add-on? Die Integration übernimmt dessen Sensoren samt
Verlauf und Statistik: [docs/umstieg.md](docs/umstieg.md).

### Standalone Docker-Container

Für einen Lesekopf an einem anderen Gerät als Home Assistant. Der Container
liest den Zähler und sendet die Werte per MQTT an Home Assistant, die Sensoren
erscheinen dort automatisch.

Voraussetzung: ein MQTT-Broker (z.B. das Add-on *Mosquitto broker*) und die
MQTT-Integration in Home Assistant.

1. `smartmeter-config.yaml` anlegen:

   ```yaml
   meter_type: burgenland        # siehe docs/zaehler.md
   interface_type: OPTICAL
   mqtt:
     host: homeassistant.local   # Adresse des MQTT-Brokers
     user: "mqtt-benutzer"
     password: "geheim"
   dlms:
     port: /dev/ttyUSB0
     key: "0123456789ABCDEF0123456789ABCDEF"
   ```

2. `docker-compose.yml` daneben anlegen:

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

3. Starten: `docker compose up -d`, Logs: `docker compose logs -f`.

Alle Optionen (TLS, Intervall, serielle Einstellungen) stehen in
[docs/installation.md](docs/installation.md#standalone-docker-container).

## Weitere Dokumentation

- [Installation im Detail](docs/installation.md): Integration, Docker, Add-on, systemd
- [Zähler und Netzbetreiber](docs/zaehler.md): Freischaltung, Schlüssel, technische Details
- [Umstieg vom Add-on auf die Integration](docs/umstieg.md)
- [Fehlerbehebung](docs/fehlerbehebung.md): Fehlermeldungen, Debug-Logs, Verhalten bei Ausfällen
- [Entwicklung](docs/entwicklung.md): Architektur, lokale Testumgebung, neuen Zähler hinzufügen
- [Python-Library `smartmeter-austria`](smartmeter/smartmeter-austria/README.md): der Zähler-Code für eigene Projekte, auf [PyPI](https://pypi.org/project/smartmeter-austria/)

Fragen und Fehler: [GitHub Issues](https://github.com/r00tat/smartmeter_homeassistant_burgenland/issues)
