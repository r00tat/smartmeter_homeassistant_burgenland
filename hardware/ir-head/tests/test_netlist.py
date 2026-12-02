"""Connectivity checks: pads, ESP pins, and equivalence with the Volkszaehler TTL head."""

import re
from pathlib import Path

import pytest

from scripts.netlist import ESP_GND_PADS, NETS, VOLKSZAEHLER_NETS, VOLKSZAEHLER_REFS, VZ_PADS
from scripts.parts import ESP_PINS, PARTS

LIB = Path(__file__).resolve().parents[1] / "kicad" / "lib" / "ir_head.pretty"
PAD_NAME = re.compile(r'\(pad "?([^" ]+)"? ')


def all_pads():
    return [pad for pads in NETS.values() for pad in pads]


def test_every_pad_once():
    pads = all_pads()
    dup = {p for p in pads if pads.count(p) > 1}
    assert dup == set()


def test_only_known_refs():
    refs = {p.ref for p in PARTS}
    assert {ref for ref, _ in all_pads()} <= refs


def test_every_part_connected():
    used = {ref for ref, _ in all_pads()}
    assert {p.ref for p in PARTS} - used == set()


@pytest.mark.skipif(not LIB.exists(), reason="run scripts/fetch_footprints.py first")
def test_pads_exist_in_footprints():
    names = {}
    for p in PARTS:
        names[p.ref] = set(PAD_NAME.findall((LIB / f"{p.footprint}.kicad_mod").read_text()))
    missing = [(ref, pad) for ref, pad in all_pads() if pad not in names[ref]]
    assert missing == []


def _net_of(ref, pad):
    return next(n for n, pads in NETS.items() if (ref, pad) in pads)


def test_esp_pins():
    # ESP32-C6-MINI-1 datasheet v1.5 table 3-1: pin 13 = IO1, 25 = IO19, 27 = IO21, 17/18 = USB D-/D+
    pin_of_gpio = {1: "13", 19: "25", 21: "27"}
    assert _net_of("U1", pin_of_gpio[ESP_PINS["IR_RX"]]) == "IR_RX"
    assert _net_of("U1", pin_of_gpio[ESP_PINS["IR_TX"]]) == "IR_TX"
    assert _net_of("U1", pin_of_gpio[ESP_PINS["LED"]]) == "LED_STAT"
    assert _net_of("U1", "17") == "USB_DN" and _net_of("U1", "18") == "USB_DP"
    assert _net_of("U1", "3") == "+3V3" and _net_of("U1", "8") == "EN"
    assert _net_of("U1", "22") == "IO8" and _net_of("U1", "23") == "BOOT_IO9"
    assert all(_net_of("U1", pad) == "GND" for pad in ESP_GND_PADS)


def test_uart0_and_strapping_pins_not_used_for_ir():
    # GPIO16/17 (pins 31/30) carry the ROM boot log, GPIO8/9/15 are strapping pins
    used = {pad for ref, pad in all_pads() if ref == "U1"}
    assert not used & {"30", "31", "20"}
    assert ESP_PINS["IR_RX"] not in (8, 9, 15, 16, 17) and ESP_PINS["IR_TX"] not in (8, 9, 15, 16, 17)


def test_volkszaehler_topology():
    """Every Volkszaehler net exists, restricted to the Volkszaehler parts, with the cable pads X1..X4 mapped."""
    ours = []
    for net, pads in NETS.items():
        refs = {ref for ref, _ in pads if ref in VOLKSZAEHLER_REFS}
        refs |= {x for x, n in VZ_PADS.items() if n == net}
        if refs:
            ours.append(refs)
    for vz in VOLKSZAEHLER_NETS:
        assert vz in ours, f"Volkszaehler net {sorted(vz)} missing"
    # and no extra connections between Volkszaehler parts
    for refs in ours:
        if len(refs) > 1:
            assert refs in VOLKSZAEHLER_NETS, f"extra net {sorted(refs)}"


def test_only_r5_added_to_optical_part():
    optical_nets = {"T1_E", "RX_IN", "TX_BUF", "T2_B", "LED_A", "LED_K"}
    extra = {ref for n in optical_nets for ref, _ in NETS[n]} - VOLKSZAEHLER_REFS
    assert extra == set()
    # R5 pulls the TX buffer input up to +3V3
    assert ("R5", "1") in NETS["+3V3"] and ("R5", "2") in NETS["IR_TX"]


def test_receiver_and_transmitter_polarity_chain():
    assert ("T1", "1") in NETS["T1_E"] and ("T1", "2") in NETS["+3V3"]       # emitter to R1/T3 base
    assert ("D1", "2") in NETS["LED_A"] and ("D1", "1") in NETS["LED_K"]       # anode from T2 collector
    assert ("T2", "2") in NETS["+3V3"]                                          # PNP emitter at the supply
