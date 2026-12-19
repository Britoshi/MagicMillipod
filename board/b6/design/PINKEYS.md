# B.6 netlist: pin-key spellings

The exact pin keys used in `netlist.json` (written by `netlist.py`), kind by kind, and the datasheet pin each key stands for. This file lists spellings only; it gives no nets. A wiring checker can use it so that its keys match the netlist's keys.

Keys are case-sensitive and ASCII only. `VOL-` uses a plain hyphen-minus, although decisions.md writes "Vol−" with a Unicode minus. `EN/UVLO` contains a slash.

**Two-terminal parts** (resistors, capacitors, fuses, the fuse holder, net ties, the solder jumper, tactile switches and the bidirectional TVS) use `1` and `2`:
- `1` is the end on the first net that decisions.md's Connections column names;
- `2` is the end on the second.
- So "X to Y" gives `1` = X and `2` = Y.

## Passives and protection

| Kind (in netlist.json) | Refs | Key | Stands for |
|---|---|---|---|
| `resistor` | R1–R42 | `1`, `2` | the two leads or pads (no polarity), in the order above |
| `capacitor` | every C not listed in the next row | `1`, `2` | the two leads or pads (no polarity), in the order above |
| `capacitor_polarised` (electrolytic) | C4, C5, C6, C7, C8, C15, C16, C17, C22, C34 | `1` | plus lead (+) |
| | | `2` | minus lead (−, the striped side) |
| `fuse` | F1, F3, F4 (radial PTC); F2 (ATO blade) | `1`, `2` | the two leads or blades (no polarity) |
| `fuse_holder` | XF2 (Keystone 3557-2) | `1` | the clip that takes F2's `1` blade (each clip's PCB pins together) |
| | | `2` | the clip that takes F2's `2` blade |
| `tvs_bidirectional` | D1, D2, D3 (SMBJ28CA, SMB) | `1` | the pad on the line side (the protected input) |
| | | `2` | the pad on the return side. The part has no polarity |
| `net_tie` | NT1, NT2 | `1`, `2` | the two sides of the tie |
| `jumper2` | JP1 (2-pad solder jumper) | `1`, `2` | its two pads |
| `testpoint` | TP1–TP11 | `1` | its one pad |

## Diodes, LEDs and MOSFETs

| Kind | Refs | Key | Stands for |
|---|---|---|---|
| `diode` | D4–D18 (SB560, BAT85, 1N5819, 1N4148) | `A` | anode |
| | | `K` | cathode (the band end) |
| `led` | LED1–LED3 (3 mm) | `A` | anode (long lead) |
| | | `K` | cathode (short lead, flat side) |
| `nmos` | Q1–Q8 (onsemi NTMFS5C628NLT1G, DFN5 5 x 6 mm / SO-8FL) | `G` | gate, pin 4 |
| | | `D` | drain, pin 5 and the exposed pad |
| | | `S` | source, pins 1, 2 and 3 |

## Switches

| Kind | Refs | Key | Stands for |
|---|---|---|---|
| `tactile_switch` | SW1, SW3, SW4 (Omron B3F-1000, 6 mm) | `1` | the terminal pair on the first-named net. The B3F joins terminals 1–2 inside, and 3–4 inside; the switch closes between the two pairs |
| | | `2` | the other terminal pair |
| `dip_switch` | SW2 (Würth 418117270904, 4 positions, DIP-8 footprint) | `1A` … `4A` | position n's pin on the A row |
| | | `1B` … `4B` | the pin directly opposite it across the 7.62 mm gap: each pole joins those two pins (B.5 `design/parts_mechanical.md` 6f). In DIP-8 numbering, `nA` is pin n and `nB` is pin 9 − n (derived, not stated by Würth) |

## Connectors

| Kind | Refs | Key | Stands for |
|---|---|---|---|
| `barrel_jack` | J1, J2, J3, J7, J12 | `centre` | the centre-pin contact (plus) |
| | | `sleeve` | the sleeve (outer) contact (minus) |
| | | `switch` | the switch (shunt) contact. J1 (Same Sky PJ-063AH) has one, not connected. The GlobTek JACK-C/JACK-L have two terminals only, so the key is present and null |
| `connector` | J4 (4-pin), J5, J6 (3-pin), J8 (JST-XH 2-pin), J9 (1x10), J10, J11 (2-pin) | `1` … `n` | connector pin 1 … n, as decisions.md numbers them |

**J12 note.** J12 may end up a 3.5 mm jack (option O7, Same Sky PJ-031DH) or a 2-pin terminal. Then `centre` stands for the plus contact or terminal and `sleeve` for the minus. `switch` stays null.

## Regulators and ICs

Keys are the pin names as decisions.md writes them. Where one name is used for several pins, each key carries its pin number (or `TAB`).

**`regulator`: U3, U5 (Murata OKI-78SR-5/1.5-W36-C, 3-pin SIP)**

| Key | Datasheet pin |
|---|---|
| `VIN` | pin 1, Vin |
| `GND` | pin 2, GND |
| `VOUT` | pin 3, Vout |

**`ic`: U8, U9, U10 (TI LM74502DDF, SOT-23-8)**

| Key | Datasheet pin |
|---|---|
| `EN/UVLO` | pin 1 |
| `GND` | pin 2 |
| `NC` | pin 3, N.C. |
| `VCAP` | pin 4 |
| `VS` | pin 5 |
| `GATE` | pin 6 |
| `OV` | pin 7 |
| `SRC` | pin 8 |

**`ic`: U7 (TI UCC27524A, SOIC-8 "D")**

| Key | Datasheet pin |
|---|---|
| `ENA` | pin 1 |
| `INA` | pin 2 |
| `GND` | pin 3 |
| `INB` | pin 4 |
| `OUTB` | pin 5 |
| `VDD` | pin 6 |
| `OUTA` | pin 7 |
| `ENB` | pin 8 |

**`ic`: U4, U6 (TI SN74AHCT125N, DIP-14)**

| Key | Datasheet pin |
|---|---|
| `OE_1` | pin 1, 1OE |
| `1A` | pin 2 |
| `1Y` | pin 3 |
| `OE_4` | pin 4, 2OE |
| `2A` | pin 5 |
| `2Y` | pin 6 |
| `GND` | pin 7 |
| `3Y` | pin 8 |
| `3A` | pin 9 |
| `OE_10` | pin 10, 3OE |
| `4Y` | pin 11 |
| `4A` | pin 12 |
| `OE_13` | pin 13, 4OE |
| `VCC` | pin 14 |

decisions.md calls the four enables "OE" together, so each carries its pin number.

**`ic`: U11 (TI LM2937ES-8.0, TO-263 "KTT")**

| Key | Datasheet pin |
|---|---|
| `IN` | pin 1, input |
| `GND_2` | pin 2, ground |
| `OUT` | pin 3, output |
| `GND_TAB` | the tab, ground |

decisions.md writes "2 and tab GND", so pin 2 and the tab get one key each.

## Plug-in modules and the Mega headers

**`module`: U2 (Adafruit 2217 Audio FX + 2x2 W amp, 16 MB)**

Only its two 1x14 header rows are listed, in physical order. Its R+/R− and L−/L+ terminal blocks are not board pins.

| Row | Keys, positions 1 to 14 |
|---|---|
| Top | `VIN`, `GND_1`, `BUS`, `PB`, `TX`, `RX`, `UG`, `VOL+`, `VOL-`, `CS`, `GND_2`, `R`, `L`, `GND_3` |
| Bottom | `RST`, `T0`, `T1`, `T2`, `T3`, `T4`, `T5`, `T6`, `T7`, `T8`, `T9`, `T10`, `ACT`, `GND_4` |

How the keys map to the board's silkscreen:
- `T0` … `T10` stand for the trigger pins 0 … 10.
- `VOL+` and `VOL-` stand for Vol+ and Vol−.
- The four grounds are numbered as in B.5: `GND_1` is top position 2, `GND_2` top 11, `GND_3` top 14, and `GND_4` bottom 14.

**`mega_header`: J13–J19 (the shield's male headers into the Mega)**

Keys are the Mega's own pin names, in physical order. A name used twice on one header carries its position on that header.

| Ref | Keys in order |
|---|---|
| J13 (1x10) | `SCL`, `SDA`, `AREF`, `GND`, `D13`, `D12`, `D11`, `D10`, `D9`, `D8` |
| J14 (1x8) | `D7`, `D6`, `D5`, `D4`, `D3`, `D2`, `D1`, `D0` |
| J15 (1x8) | `D14`, `D15`, `D16`, `D17`, `D18`, `D19`, `D20`, `D21` |
| J16 (1x8, power) | `NC`, `IOREF`, `RESET`, `3V3`, `5V`, `GND_6`, `GND_7`, `VIN` |
| J17 (1x8) | `A0` … `A7` |
| J18 (1x8) | `A8` … `A15` |
| J19 (2x18) | `5V_1`, `5V_2`, `D22` … `D53`, `GND_35`, `GND_36` |

- **J16:** `NC` is the Mega's unlabelled first pin. `GND_6` and `GND_7` are positions 6 and 7.
- **J19:** odd positions are on the x 93.98 column and even positions on the x 96.52 column, row by row from y 50.80.
  - `5V_1` and `5V_2` are positions 1 and 2.
  - Dn is position n − 19.
  - `GND_35` and `GND_36` are positions 35 and 36.

## No keys

`hole` (H1–H12) has no pins.
