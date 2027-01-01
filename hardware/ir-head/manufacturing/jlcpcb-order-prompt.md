# JLCPCB-Bestellung ir-head v1.0: Dateien und Prompt für Claude in Chrome

## Hochzuladende Dateien

| Schritt bei JLCPCB | Datei |
| --- | --- |
| Gerber | `ir-head-v1.0-gerber.zip` |
| BOM | `ir-head-v1.0-bom-jlc.csv` |
| CPL / Pick and Place | `ir-head-v1.0-cpl-jlc.csv` |

Nicht hochladen: `ir-head-v1.0-bom.csv` (Gesamtliste inklusive T1 und D1) und
`ir-head-v1.0-bom-jlc-ext-antenna.csv` (Variante mit externer Antenne).

**Lieferbarkeit (01.01.2027):** Vom Modul mit PCB-Antenne (C6553337) hat JLC nur 1 Stück auf Lager, sonst
nur Vorbestellung. Die Variante mit externer Antenne (C20627095) ist lieferbar. Dafür die BOM
`ir-head-v1.0-bom-jlc-ext-antenna.csv` hochladen und im Prompt Variante, BOM-Datei und U1 anpassen.
Antenne und Pigtail: siehe [README](../README.md#parts-for-the-external-antenna).

## Separat bestellen

| Teil | Bezeichnung | LCSC | Hinweis |
| --- | --- | --- | --- |
| T1, Empfänger | OSRAM SFH 309 FA-4 | C2900255 | bedrahtet, 1 Stück je Platine, von Hand löten |
| D1, IR-LED | Everlight IR204C-A | C2936547 | bedrahtet, 1 Stück je Platine, von Hand löten |
| Ringmagnet | Ø 26,75/16 × 5 mm, axial magnetisiert | - | 1 Stück je Gehäuse |

## Prompt

Vorher bei JLCPCB einloggen und `../images/top.png` als Vergleichsbild an den Chat anhängen.

````text
Bereite auf https://jlcpcb.com eine Bestellung für eine Platine mit SMD-Bestückung vor und lege sie in den Warenkorb. NICHT bezahlen und keine Bestellung absenden, das mache ich selbst. Ich bin eingeloggt; falls nicht, stoppe und sag es mir. Gib keine Passwörter oder Zahlungsdaten ein.

ECKDATEN
- Projekt: ir-head v1.0 (IR-Lesekopf mit ESP32-C6), Prototyp
- Variante: PCB-Antenne (ESP32-C6-MINI-1-H4, C6553337)
- 5 Platinen, davon 2 bestückt. Ist 2 nicht wählbar, frag mich.

DATEIEN
- Gerber: ir-head-v1.0-gerber.zip
- BOM: ir-head-v1.0-bom-jlc.csv
- CPL: ir-head-v1.0-cpl-jlc.csv
Kannst du eine Datei nicht selbst hochladen, öffne die passende Upload-Stelle, nenne mir die Datei und warte, bis ich sie hochgeladen habe.

1. PLATINE
Gerber hochladen und prüfen: 2 Lagen, ca. 32 x 37 mm. Der Umriss ist absichtlich nicht rechteckig: eine Scheibe mit Zunge oben und flacher Kante unten.
- FR-4, 2 Layers, Dicke 1.6 mm, Menge 5, Single PCB
- Farbe grün, Siebdruck weiß, Oberfläche LeadFree HASL
- Kupfer 1 oz, Vias tented
- Alles andere auf Standard lassen, keine kostenpflichtigen Extras

2. BESTÜCKUNG
- PCB Assembly einschalten, nur Top Side
- PCBA Type: Economic (laut JLC für alle Teile möglich, Stand 01.01.2027); ist nur Standard wählbar, frag mich
- Menge: 2
- "Confirm Parts Placement" einschalten, falls angeboten
Verlangt JLC wegen der kleinen Platine ein Panel, Randstreifen (Edge Rails) oder eine Mindestgröße: stoppe, nenne mir Optionen und Aufpreis und warte auf meine Entscheidung.

3. BOM UND CPL
Beide Dateien hochladen und verarbeiten. Die BOM hat 20 Zeilen mit 31 Bauteilen je Platine. Jede Zeile muss genau das Teil mit der LCSC-Nummer aus der BOM bekommen. U3 muss C22365427 sein (AP2112K-3.3TRG1(MS), MSKSEMI).
Fehlt ein Teil, reicht der Bestand nicht oder schlägt JLC ein anderes Teil vor, nimm keinen Ersatz, sondern frag mich.
T1 und D1 fehlen absichtlich in BOM und CPL. Ich löte sie von Hand, ihre Löcher bleiben leer.

4. PLATZIERUNG PRÜFEN
Die Rotation von U3 (0°) ist auf das JLC-Teil C22365427 abgestimmt, die übrigen kommen direkt aus KiCad. Vergleiche die Vorschau sorgfältig, auch mit top.png, falls angehängt. Ansicht von oben, Zunge oben, flache Kante unten:
- U1: Antenne zeigt nach oben zum Ende der Zunge, Pin 1 oben links (der Punkt unten links in top.png gehört nur zum 3D-Modell)
- J1 (USB-C): Öffnung zeigt nach unten und ragt etwas über die flache Kante
- Pin 1 von U2: unten links
- Pin 1 von U3, IC1, IC2, T2, T3: unten rechts
- LED1: Plus (Anode) oben, Minus (Kathode) unten zur flachen Kante
- Alle Teile liegen mittig auf ihren Pads
Korrigiere nichts eigenmächtig. Melde mir pro Bauteil "passt", "falsch" (mit nötiger Drehung) oder "unsicher", zeig mir die Vorschau und warte auf mein OK.

5. WARENKORB
Verlangt JLC eine Produktbeschreibung, wähle die Kategorie für DIY/Hobby oder Entwicklungsplatinen; gibt es nichts Passendes, frag mich. Danach "Save to Cart". Nicht zur Kasse gehen.

ABSCHLUSS
Fasse zusammen:
- gewählte Optionen und Abweichungen von diesem Auftrag
- Kosten für Platine, Bestückung, Bauteile und Gebühren
- angezeigte Versandkosten und Lieferzeit, falls sichtbar
- alle Warnungen von JLC und offenen Punkte
Bei Unklarheiten oder unerwarteten Aufpreisen frag mich, statt zu raten.
````
