#!/usr/bin/env python3
"""Builds sample/netlist.json: a stand-in wiring list for developing the checks.

THIS IS NOT THE REAL WIRING LIST. The real one is design/netlist.json and is
written by somebody else. This sample exists only so that test_wiring.py and
mutants.py can be exercised before the real file is there.

It is transcribed from design/decisions.md section 2 NET BY NET (the opposite
direction from the tables inside test_wiring.py, which go PART BY PART), so a
slip in one transcription shows up as a disagreement with the other.

Run:  python3 -I make_sample.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# net -> every pin on it, written "REF.PIN"
NETS = {
    "VIN_RAW": ["J1.1", "J1B.1", "F1.1", "W1.1"],
    "VIN_FUSED": ["F1.2", "Q1.D"],
    "+12V": ["Q1.S", "D1.K", "C1.+", "J2.1", "U3.VIN", "C5.+", "TP1.1"],
    "Q1_GATE": ["Q1.G", "R23.1", "D1.A"],
    "+5V": ["U3.VOUT", "C2.+", "D3.A", "R25.1", "R29.1", "TP2.1", "U2.VIN", "U4.14",
            "C3.1", "J4.1", "J5.1", "J6.1", "J9.2"],
    "VSYS": ["D3.K", "U1.VSYS"],
    "LED1_A": ["R25.2", "LED1.A"],
    "+3V3": ["U1.3V3", "R1.2", "R2.2", "R3.1", "R4.2", "R26.2", "D5.K", "D6.K", "TP3.1", "J9.1"],
    # Pico to sound board
    "T0_PICO": ["U1.GP4", "R1.1", "R19.1"],
    "T1_PICO": ["U1.GP2", "R2.1", "R20.1"],
    "T2_PICO": ["U1.GP3", "R3.2", "R21.2"],
    "RST_PICO": ["U1.GP5", "R4.1", "R22.1"],
    "T0_SFX": ["R19.2", "U2.T0"],
    "T1_SFX": ["R20.2", "U2.T1"],
    "T2_SFX": ["R21.1", "U2.T2"],
    "RST_SFX": ["R22.2", "U2.RST"],
    "ACT_SFX": ["U2.ACT", "JP2.1"],
    "ACT_PICO": ["JP2.2", "U1.GP20"],
    # audio
    "AUD_L": ["U2.L", "R5.1", "JP1.A"],
    "AUD_R": ["U2.R", "R6.1", "JP3.A"],
    "AUD_MIX": ["R5.2", "R6.2", "JP1.B", "JP3.B"],
    "AMP_IN_A": ["JP1.C", "J3.1"],
    "AMP_IN_B": ["JP3.C", "J3.3"],
    "SPK_P": ["J10.1", "J11.1"],
    "SPK_N": ["J10.2", "J11.2"],
    # DIP switch
    "DIP1": ["U1.GP6", "SW2.1A"],
    "DIP2": ["U1.GP7", "SW2.2A"],
    "DIP3": ["U1.GP8", "SW2.3A"],
    "DIP4": ["U1.GP9", "SW2.4A"],
    # buttons
    "BTN_EXT": ["J4.4", "R26.1", "R27.1"],
    "BTN_IN": ["R27.2", "U1.GP14", "C4.1", "D5.A"],
    "STAFF_BTN": ["U1.GP15", "SW1.1", "R28.2", "D6.A"],
    "STAFF_EXT": ["J8.1", "R28.1"],
    # level shifter
    "RING1_3V3": ["U1.GP18", "U4.2", "R14.1"],
    "RING2_3V3": ["U1.GP19", "U4.5", "R15.1"],
    "RING3_3V3": ["U1.GP16", "U4.9", "R16.1"],
    "UV_3V3": ["U1.GP17", "U4.12", "R17.1"],
    "RING1_5V": ["U4.3", "R10.1"],
    "RING2_5V": ["U4.6", "R11.1"],
    "RING3_5V": ["U4.8", "R12.1"],
    "UV_5V": ["U4.11", "R13.1"],
    "RING1_DATA": ["R10.2", "J5.2"],
    "RING2_DATA": ["R11.2", "J6.2"],
    "LIGHT_DATA": ["R12.2", "J4.2"],
    "UV_GATE": ["R13.2", "Q2.G", "R18.1"],
    # UV switch
    "UV_PSU_RAW": ["J7.1", "W1.2", "F2.1"],
    "UV_PSU_P": ["F2.2", "Q3.D"],
    "UV_LIGHT_P": ["J7.3", "Q3.S", "D2.K", "D4.K"],
    "UV_LIGHT_N": ["J7.4", "Q2.D", "D4.A"],
    "Q3_GATE": ["Q3.G", "R24.2", "D2.A"],
    # spare header
    "SPARE_GP0": ["U1.GP0", "J9.4"],
    "SPARE_GP1": ["U1.GP1", "J9.5"],
    "SPARE_GP12": ["U1.GP12", "J9.6"],
    "SPARE_GP13": ["U1.GP13", "J9.7"],
    "SPARE_GP21": ["U1.GP21", "J9.8"],
    "SPARE_GP22": ["U1.GP22", "J9.9"],
    "GND": [
        "J1.2", "J1B.2", "R23.2", "C1.-", "J2.2", "U3.GND", "C5.-", "C2.-", "LED1.K", "R29.2", "TP4.1",
        "U1.GND_3", "U1.GND_8", "U1.GND_13", "U1.GND_18", "U1.GND_23", "U1.GND_28",
        "U1.GND_38", "U1.AGND",
        "U2.GND_1", "U2.GND_2", "U2.GND_3", "U2.GND_4",
        "U4.7", "U4.1", "U4.4", "U4.10", "U4.13",
        "R14.2", "R15.2", "R16.2", "R17.2", "C3.2",
        "J3.2", "J7.2", "R24.1", "Q2.S", "R18.2",
        "J4.3", "C4.2", "J5.3", "J6.3", "SW1.2", "J8.2",
        "SW2.1B", "SW2.2B", "SW2.3B", "SW2.4B",
        "J9.3", "J9.10",
    ],
}

# pins that exist and are deliberately not connected
NOT_CONNECTED = [
    "J1.3",
    "U3.PG", "U3.EN",
    "U1.GP10", "U1.GP11", "U1.GP26", "U1.GP27", "U1.GP28",
    "U1.RUN", "U1.3V3_EN", "U1.ADC_VREF", "U1.VBUS",
    "U2.T3", "U2.T4", "U2.T5", "U2.T6", "U2.T7",
    "U2.UG", "U2.TX", "U2.RX", "U2.CS", "U2.BUS",
]

# ref -> (kind, value, extra fields)
PARTS = {
    "J1": ("connector", "DC barrel jack 5.5 x 2.1 mm, centre positive", {"label": "12V IN"}),
    "J1B": ("connector", "Screw terminal 2-pin 5.08 mm", {"label": "12V IN"}),
    "F1": ("fuse", "PTC resettable, 3 A hold, 30V", {}),
    "Q1": ("pmos", "IRF4905", {}),
    "Q3": ("pmos", "IRF4905", {}),
    "Q2": ("nmos", "IRLZ44N", {}),
    "D1": ("zener", "12V zener 0.5W", {}),
    "D2": ("zener", "12V zener 0.5W", {}),
    "D3": ("diode", "1N5819", {}),
    "D4": ("diode", "SB560", {}),
    "LED1": ("led", "green 3 mm", {}),
    "C1": ("capacitor_polarised", "470 uF 35V", {}),
    "C2": ("capacitor_polarised", "470 uF 16V general-purpose electrolytic", {}),
    "C5": ("capacitor_polarised", "22 uF 50V", {}),
    "C3": ("capacitor", "100 nF 50V", {}),
    "C4": ("capacitor", "100 nF 50V", {}),
    "D5": ("diode", "BAT85", {}),
    "D6": ("diode", "BAT85", {}),
    "F2": ("fuse", "PTC resettable, 5 A hold, 30V (placeholder)", {}),
    "W1": ("link", "wire link, two holes 10.16 mm apart", {"label": "ONE SUPPLY", "default": "open", "fitted": False}),
    "U1": ("module", "Raspberry Pi Pico in two 1x20 female headers", {}),
    "U2": ("module", "Adafruit Audio FX Mini 16MB sound board", {}),
    "U3": ("regulator", "OKI-78SR-5/1.5-W36-C, 5V 1.5A, on a row of five holes", {}),
    "U4": ("ic", "74AHCT125 DIP-14 in a socket", {}),
    "J2": ("connector", "Screw terminal 2-pin 5.08 mm", {"label": "AMP PWR"}),
    "J3": ("connector", "JST-XH 3-pin", {"label": "AMP IN"}),
    "J4": ("connector", "Pluggable terminal block 4-pin 3.81 mm", {"label": "BUTTON"}),
    "J5": ("connector", "Pluggable terminal block 3-pin 3.81 mm", {"label": "RING 1 FRONT"}),
    "J6": ("connector", "Pluggable terminal block 3-pin 3.81 mm", {"label": "RING 2 BACK"}),
    "J7": ("connector", "Screw terminal 4-pin 5.08 mm", {"label": "UV LIGHT"}),
    "J8": ("connector", "JST-XH 2-pin", {"label": "STAFF BTN"}),
    "J9": ("connector", "Pin header 1x10", {"label": "SPARE", "fitted": False}),
    "J10": ("connector", "Screw terminal 2-pin 5.08 mm", {"label": "FROM AMP"}),
    "J11": ("connector", "Pluggable terminal block 2-pin 3.81 mm", {"label": "SPEAKER"}),
    "JP1": ("jumper3", "3-pad solder jumper", {"default": "B"}),
    "JP3": ("jumper3", "3-pad solder jumper", {"default": "B"}),
    "JP2": ("jumper2", "2-pad solder jumper", {"default": "open"}),
    "SW1": ("tactile_switch", "6 mm tactile button", {}),
    "SW2": ("dip_switch", "DIP switch, 4 positions", {}),
    "TP1": ("testpoint", "test point", {}),
    "TP2": ("testpoint", "test point", {}),
    "TP3": ("testpoint", "test point", {}),
    "TP4": ("testpoint", "test point", {}),
}
for _ref, _val in {
    "R1": "10k", "R2": "10k", "R3": "10k", "R4": "10k", "R5": "1k", "R6": "1k",
    "R10": "330 ohm", "R11": "330 ohm", "R12": "330 ohm", "R13": "100 ohm",
    "R14": "4.7k", "R15": "4.7k", "R16": "4.7k", "R17": "4.7k", "R18": "10k",
    "R19": "1k", "R20": "1k", "R21": "1k", "R22": "1k", "R23": "10k", "R24": "10k",
    "R25": "1k", "R26": "10k", "R27": "2.2k", "R28": "2.2k", "R29": "470 ohm",
}.items():
    PARTS[_ref] = ("resistor", _val, {})


def build():
    parts = {}
    for ref, (kind, value, extra) in PARTS.items():
        entry = {"kind": kind, "value": value, "fitted": True, "pins": {}}
        entry.update(extra)
        parts[ref] = entry
    for n in range(1, 9):
        parts["H%d" % n] = {"kind": "hole", "value": "M3, 3.2 mm" if n <= 4 else "M2.5, 2.7 mm",
                            "fitted": True, "pins": {}}
    seen = set()
    for net, pins in NETS.items():
        for item in pins:
            ref, pin = item.split(".", 1)
            assert item not in seen, "pin listed twice: " + item
            seen.add(item)
            parts[ref]["pins"][pin] = net
    for item in NOT_CONNECTED:
        ref, pin = item.split(".", 1)
        assert item not in seen, "pin listed twice: " + item
        seen.add(item)
        parts[ref]["pins"][pin] = None
    return {
        "board": "MagicMillipod carrier rev B.4",
        "note": "SAMPLE ONLY - a stand-in written by the author of the checks, not the real wiring list",
        "parts": parts,
    }


if __name__ == "__main__":
    out = os.path.join(HERE, "netlist.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(build(), fh, indent=1, sort_keys=True)
        fh.write("\n")
    print("wrote", out)
