"""Connectivity of the IR reading head: net name -> list of (ref, pad number).

Pad numbers refer to the EasyEDA footprints in kicad/lib/ir_head.pretty. Pin meaning per footprint:

Optical part (topology of the Volkszaehler "IR-Schreib-Lesekopf, TTL-Interface", refs as there):
  T1 SFH 309 FA-4:       1 emitter, 2 collector (OSRAM "pad 1: emitter", collector = package marking)
  D1 IR204C-A:           1 cathode ("-"), 2 anode ("+")
  IC1/IC2 74LVC1G17:     1 NC, 2 A, 3 GND, 4 Y, 5 VCC
  T2 BC807-40, T3 BC817-40 (SOT-23): 1 B, 2 E, 3 C

  Receiver: light -> T1 conducts -> T3 base high -> T3 on -> IC2 input low -> RX low (light = 0 = SPACE,
  IEC 62056-21 4.3.5). Transmitter: TX low -> IC1 output low -> T2 (PNP) on -> D1 lights. So both
  directions are non-inverted at the UART: idle (MARK, 1) = dark.
  Changes against Volkszaehler (spec.md): R5 100k pulls the TX input of IC1 up, so the LED stays dark while
  the ESP pin floats during reset/boot; the supply diode D2 (BAT46W, reverse polarity protection of the
  cable) is gone because there is no cable any more, the circuit runs directly from +3V3. Volkszaehler pads
  X1 +Ub, X2 TXD, X3 RXD, X4 GND are the nets +3V3, IR_TX, IR_RX, GND.

ESP32-C6-MINI-1(U) (datasheet v1.5, table 3-1): 1/2/11/14/36-53 GND (49 = 3 x 3 centre pads), 3 3V3, 8 EN,
  13 IO1, 17 IO12/USB_D-, 18 IO13/USB_D+, 22 IO8, 23 IO9, 25 IO19, 27 IO21; 4/7/21/32-35 NC.
  GPIO19 = IR_RX (UART RX), GPIO1 = IR_TX (UART TX), GPIO21 = status LED, GPIO8/9 = strapping pull-ups,
  GPIO12/13 = USB Serial/JTAG. UART0 (GPIO16/17) is left alone: the ROM boot log would flash the IR LED.
J1 USB-C:        A4B9/B4A9 VBUS, A1B12/B1A12 GND, A5 CC1, B5 CC2, A6/B6 D+, A7/B7 D-, 8-11 shell (all SMD)
U2 USBLC6-2SC6:  1/6 I/O1, 3/4 I/O2, 2 GND, 5 VBUS
U3 AP2112K-3.3:  1 VIN, 2 GND, 3 EN, 4 NC, 5 VOUT
SW1/SW2 TS-1088: 1, 2
LED1 KT-0805Y:   1 A, 2 K
"""

ESP_GND_PADS = ["1", "2", "11", "14"] + [str(n) for n in range(36, 54)]

NETS: dict[str, list[tuple[str, str]]] = {
    # USB and power
    "VBUS_USB": [("J1", "A4B9"), ("J1", "B4A9"), ("F1", "1")],
    "+5V": [("F1", "2"), ("U2", "5"), ("U3", "1"), ("U3", "3"), ("C7", "1")],
    "+3V3": [("U3", "5"), ("C8", "1"), ("C4", "1"), ("C5", "1"), ("U1", "3"), ("R6", "1"), ("R7", "1"),
             ("R8", "1"), ("TP3", "1"),
             # optical part (Volkszaehler +Ub)
             ("T1", "2"), ("C1", "1"), ("C2", "1"), ("C3", "1"), ("R4", "1"), ("R5", "1"), ("IC1", "5"),
             ("IC2", "5"), ("T2", "2")],
    "GND": [("J1", "A1B12"), ("J1", "B1A12"), ("J1", "8"), ("J1", "9"), ("J1", "10"), ("J1", "11"),
            ("U2", "2"), ("U3", "2"), ("C7", "2"), ("C8", "2"), ("C4", "2"), ("C5", "2"), ("C6", "2"),
            ("R10", "2"), ("R11", "2"), ("SW1", "2"), ("SW2", "2"), ("LED1", "2"), ("TP4", "1"),
            ("R1", "2"), ("T3", "2"), ("C1", "2"), ("C2", "2"), ("C3", "2"), ("R2", "2"), ("IC1", "3"),
            ("IC2", "3")] + [("U1", pad) for pad in ESP_GND_PADS],
    "CC1": [("J1", "A5"), ("R10", "1")],
    "CC2": [("J1", "B5"), ("R11", "1")],
    "USB_DP": [("J1", "A6"), ("J1", "B6"), ("U2", "3"), ("U2", "4"), ("U1", "18")],
    "USB_DN": [("J1", "A7"), ("J1", "B7"), ("U2", "1"), ("U2", "6"), ("U1", "17")],
    # ESP32-C6
    "EN": [("U1", "8"), ("R6", "2"), ("C6", "1"), ("SW1", "1")],
    "BOOT_IO9": [("U1", "23"), ("R7", "2"), ("SW2", "1")],
    "IO8": [("U1", "22"), ("R8", "2")],
    "LED_STAT": [("U1", "27"), ("R9", "1")],
    "LED_STAT_A": [("R9", "2"), ("LED1", "1")],
    # optical part: receiver
    "T1_E": [("T1", "1"), ("R1", "1"), ("T3", "1")],
    "RX_IN": [("T3", "3"), ("R4", "2"), ("IC2", "2")],
    "IR_RX": [("IC2", "4"), ("U1", "25"), ("TP1", "1")],
    # optical part: transmitter
    "IR_TX": [("U1", "13"), ("IC1", "2"), ("R5", "2"), ("TP2", "1")],
    "TX_BUF": [("IC1", "4"), ("R3", "1")],
    "T2_B": [("R3", "2"), ("T2", "1")],
    "LED_A": [("T2", "3"), ("D1", "2")],
    "LED_K": [("D1", "1"), ("R2", "1")],
}

# Volkszaehler TTL head connectivity (from the published schematic "ir_schreib_lesekopf_ttl_neu_v1"),
# as sets of refs per net, with the cable pads X1..X4. D2 sat between X1 and +Ub; without the cable it is
# dropped and X1 is +Ub itself (spec.md "Changes against Volkszaehler").
VOLKSZAEHLER_NETS = [
    {"X1", "T1", "C1", "C2", "C3", "R4", "IC1", "IC2", "T2"},              # +Ub
    {"T1", "R1", "T3"},                                                    # T1 emitter, R1, T3 base
    {"T3", "R4", "IC2"},                                                   # T3 collector, R4, IC2 A
    {"IC2", "X3"},                                                         # RXD
    {"X2", "IC1"},                                                         # TXD
    {"IC1", "R3"},                                                         # IC1 Y -> R3
    {"R3", "T2"},                                                          # R3 -> T2 base
    {"T2", "D1"},                                                          # T2 collector -> D1 anode
    {"D1", "R2"},                                                          # D1 cathode -> R2
    {"X4", "R1", "T3", "C1", "C2", "C3", "R2", "IC1", "IC2"},              # GND
]
VOLKSZAEHLER_REFS = {"T1", "T2", "T3", "D1", "R1", "R2", "R3", "R4", "C1", "C2", "C3", "IC1", "IC2"}
# Volkszaehler cable pads -> our nets
VZ_PADS = {"X1": "+3V3", "X2": "IR_TX", "X3": "IR_RX", "X4": "GND"}
