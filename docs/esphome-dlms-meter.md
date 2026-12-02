# ESPHome `dlms_meter` und der Burgenland-Zähler

[Zurück zum README](../README.md) · [Zähler und Netzbetreiber](zaehler.md)

**Kurz:** Den Landis+Gyr E450 von Netz Burgenland kann die ESPHome-Komponente
[`dlms_meter`](https://esphome.io/components/sensor/dlms_meter/) mit der
aktuellen Version **nicht vollständig** auslesen. Empfang, HDLC und
Entschlüsselung funktionieren. Die Werte lassen sich aber nicht den Sensoren
zuordnen, weil der Zähler keine OBIS-Codes mitschickt.

Das ändert sich mit dem offenen Pull Request
[esphome-libs/dlms_parser#29](https://github.com/esphome-libs/dlms_parser/pull/29):
Er bringt Muster nach Position (`IDX(n)`, `CNT(n)`), damit lassen sich alle
14 Werte zuordnen (siehe [Mit dlms_parser#29](#mit-dlms_parser29)). Bis zu
einem Release geht das nur mit einer lokal eingebundenen Bibliothek.

Der einfache Weg mit einem ESP32 bleibt der
[Lesekopf im Netzwerk](installation.md#lesekopf-im-netzwerk-per-esphome):
Der ESP32 reicht nur die Bytes weiter, diese Integration wertet sie aus.

Stand der Prüfung: Dezember 2026, ESPHome 2026.11.2 mit der Parser-Bibliothek
[`esphome-libs/dlms_parser`](https://github.com/esphome-libs/dlms_parser) v2.2.2
und dem Pull Request #29.

## Ergebnis

| Punkt | Ergebnis |
| --- | --- |
| HDLC-Frame (`7E A0 LL CE FF 03 13 …`, HCS/FCS) | funktioniert |
| Ende eines Telegramms erkennen | funktioniert über `receive_timeout` (Pause auf der Leitung); 120 Byte alle 5 s sind unkritisch |
| LLC-Header `E6 E7 00` | funktioniert |
| `general-glo-ciphering` mit Security Control `0x30` (AES-GCM mit Tag) | funktioniert; ohne `auth_key` wird der Tag übersprungen |
| Werte den Sensoren zuordnen | **funktioniert nicht**, nur 2 von 14 Werten; mit [dlms_parser#29](https://github.com/esphome-libs/dlms_parser/pull/29) alle 14 |
| Zeitstempel aus dem Nachrichtenkopf | wird verworfen ([dlms_parser#17](https://github.com/esphome-libs/dlms_parser/issues/17)) |
| Optischer Lesekopf | kein Hindernis (UART 9600 8N1, bei Bedarf `inverted: true` am `rx_pin`) |

## Warum es nicht geht

Der E450 im Burgenland schickt nach dem Entschlüsseln eine
`data-notification` mit einer flachen Struktur aus 14 Werten. Vor jedem Wert
steht nur sein Datentyp. OBIS-Codes, Scaler und Einheiten fehlen. Die Bedeutung
eines Werts ergibt sich nur aus seiner Position:

```text
0F <invoke-id> 0C <Zeitstempel 12 Byte>
02 0E                     structure mit 14 Elementen
  12 xx xx   × 3          Spannung L1–L3 [V]
  12 xx xx   × 3          Strom L1–L3 [10 mA]
  06 xx xx xx xx × 4      +P, −P [W], +A, −A [Wh]
  12 xx xx   × 3          Winkel U/I L1–L3 [°]
  09 08 <8 Zeichen>       Zählernummer
```

`dlms_meter` ordnet Werte Sensoren über OBIS-Codes zu. Die OBIS-Codes findet
die Bibliothek mit Mustern:

- Die eingebauten Muster erwarten alle einen OBIS-Code oder eine Class-ID vor
  dem Wert. Bei diesem Zähler finden sie nichts (0 Werte).
- Mit `custom_patterns` bekommt ein Muster einen festen `default_obis`.
  Positionen kennt die Mustersprache aber nur als „erstes Element“ (`F`) und
  „letztes Element“ (`L`), nicht als „n-tes Element“.
- Ein Muster über mehrere Elemente (z.B. `F, TV, TV, TV`) liefert nur einen
  Wert und verwirft die anderen.

Mit `F, TV`, `L, TSTR` und `TV` liest die Bibliothek alle 14 Werte, kann aber
nur Spannung L1 und die Zählernummer eindeutig zuordnen. Die übrigen 12 Werte
landen auf demselben OBIS-Code; ein Sensor dafür würde immer den letzten Winkel
zeigen.

Die Konfiguration für den E450 in der ESPHome-Doku (`decryption_key` plus
`F, TDTM`) gilt für eine andere Ausprägung des E450, die vor jedem Wert seinen
OBIS-Code sendet (z.B. Zypern, Schweiz, Steiermark). Auf Burgenland ist sie
nicht übertragbar.

Nebenbei: `dlms_parser` rechnet Werte als `float32`. Zählerstände über
16,7 MWh werden dadurch auf etwa ±2 Wh gerundet. Für das Energie-Dashboard ist
das unkritisch.

## Wie geprüft wurde

1. **Quellcode gelesen:** die ESPHome-Komponente
   (`esphome/components/dlms_meter/`, Tag 2026.11.2) und die Bibliothek
   `dlms_parser` v2.2.2. Wichtige Stellen:
   - Telegramm-Ende per Timeout:
     [`dlms_meter.cpp:117-123`](https://github.com/esphome/esphome/blob/2026.11.2/esphome/components/dlms_meter/dlms_meter.cpp#L117-L123)
   - HDLC und LLC:
     [`hdlc_decoder.cpp:85-133`](https://github.com/esphome-libs/dlms_parser/blob/v2.2.2/src/dlms_parser/hdlc_decoder.cpp#L85-L133)
   - Entschlüsselung, Tag nur bei Security-Control-Bit `0x10`:
     [`apdu_handler.cpp:133-190`](https://github.com/esphome-libs/dlms_parser/blob/v2.2.2/src/dlms_parser/apdu_handler.cpp#L133-L190)
   - Standard-Muster:
     [`dlms_parser.cpp:39-51`](https://github.com/esphome-libs/dlms_parser/blob/v2.2.2/src/dlms_parser/dlms_parser.cpp#L39-L51)
   - Mustersprache und Abgleich:
     [`axdr_parser.cpp:465-686`](https://github.com/esphome-libs/dlms_parser/blob/v2.2.2/src/dlms_parser/axdr_parser.cpp#L465-L686)
2. **Auf dem Rechner getestet:** `dlms_parser` samt Werkzeug `decode_readout`
   mit CMake gebaut (die mitgelieferte Testsuite läuft durch) und damit
   Telegramme ausgewertet: zuerst eines aus
   `tests/fixtures/bgld_sample_frame.py`, dann echte.
3. **Echte Telegramme mitgeschnitten:** 60 Sekunden (12 Telegramme) direkt
   vom optischen Lesekopf eines E450 im Burgenland. Jedes Telegramm ist ein
   einzelner HDLC-Frame mit 120 Byte, Security Control `0x30`, 77 Byte
   verschlüsseltem Inhalt und 12 Byte GCM-Tag. Entschlüsselt entsprechen die
   Werte denen, die diese Integration zur selben Zeit gemeldet hat.

## Mit dlms_parser#29

Der Pull Request
[esphome-libs/dlms_parser#29](https://github.com/esphome-libs/dlms_parser/pull/29)
(offen, Stand Dezember 2026) ergänzt die Mustersprache um `CNT(n)` (Struktur
mit n Elementen) und `IDX(n)` (n-tes Element, ab 0). Damit bekommt jeder Wert
seinen eigenen `default_obis`:

| Muster | OBIS-Code | Wert |
| --- | --- | --- |
| `CNT(14), IDX(0..2), TV` | `1.0.32/52/72.7.0.255` | Spannung L1–L3 [V] |
| `CNT(14), IDX(3..5), TV` | `1.0.31/51/71.7.0.255` | Strom L1–L3 [10 mA], Filter `multiply: 0.01` |
| `CNT(14), IDX(6), TV` / `IDX(7)` | `1.0.1.7.0.255` / `1.0.2.7.0.255` | +P / −P [W] |
| `CNT(14), IDX(8), TV` / `IDX(9)` | `1.0.1.8.0.255` / `1.0.2.8.0.255` | +A / −A [Wh] |
| `CNT(14), IDX(10..12), TV` | `1.0.81.7.4/15/26.255` | Winkel U/I L1–L3 [°], 400 = kein Strom |
| `CNT(14), IDX(13), TSTR` | `0.0.96.1.0.255` | Zählernummer |

Geprüft:

- Testfall in `dlms_parser` aus `tests/fixtures/bgld_sample_frame.py`:
  entschlüsseln ohne Authentifizierungsschlüssel, mit Schlüssel (Tag geprüft),
  falscher Schlüssel ergibt 0 Werte. Die ganze Testsuite läuft durch.
- Die 12 echten Telegramme über `decode_readout`: jeweils 14 von 14 Werten.
- ESPHome 2026.11.0 kompiliert eine vollständige Konfiguration für einen ESP32
  (esp-idf), mit der Bibliothek aus dem Pull Request statt der in
  `dlms_meter` festgelegten v2.2.2.
- **Noch nicht** auf einem echten ESP32 am Zähler gelaufen.

Die Konfiguration liegt in
[examples/esphome-dlms-meter-burgenland.yaml](examples/esphome-dlms-meter-burgenland.yaml).
Bis zu einem Release von `dlms_parser` bindet sie einen lokalen Checkout mit
dem Pull Request als ESP-IDF-Komponente ein (`esp32: framework: components:`).
Eine Änderung an der ESPHome-Komponente selbst ist nicht nötig: `dlms_meter`
reicht `custom_patterns` unverändert an die Bibliothek weiter. Sobald ESPHome
eine `dlms_parser`-Version mit `IDX`/`CNT` mitbringt, entfällt dieser Teil.

Achtung: v2.2.2 ignoriert unbekannte Muster-Token stillschweigend. Mit der
festgelegten Bibliothek kompiliert die Konfiguration also, liefert aber keine
richtigen Werte.

Alternativ ordnet eine eigene ESPHome-Komponente die 14 Werte nach Position zu,
wie [bernikr/esphome-wienernetze-smartmeter](https://github.com/bernikr/esphome-wienernetze-smartmeter)
es für Wiener Netze macht (gleiches Format ohne OBIS-Codes).

## Nebenbefund: Security Control `0x30`, nicht `0x20`

Die Mitschnitte zeigen, dass der Zähler **verschlüsselt und authentisiert**
(`0x30`, mit 12-Byte-GCM-Tag), wie es die
[Spezifikation](https://assets.netzburgenland.at/Spezifikation_Kundenschnittstelle_E450_korr_2_009418889e.pdf)
sagt. Das Test-Fixture `bgld_sample_frame.py` baut inzwischen genauso
aufgebaute Telegramme: `0x30` mit Tag, 120 Byte und eine 8-stellige
Zählernummer.

Die Integration funktioniert, obwohl sie den Authentifizierungsschlüssel nicht
kennt: gurux schneidet bei `0x30` den Tag ab, prüft ihn aber nicht
(`GXDLMSChippering.decryptRaw` erzeugt den GCM-Stream mit `forEncrypt=True` und
vergleicht den Tag nie). Einen Authentifizierungsschlüssel gibt Netz Burgenland
ohnehin nicht heraus. Ein Vertragstest (`test_gurux_contract.py`) schlägt an,
falls eine neue gurux-Version den Tag doch prüft.
