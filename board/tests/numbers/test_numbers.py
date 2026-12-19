#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Carrier board revision B.5: numeric design checks.

WHAT THIS IS
    Hand calculations made repeatable: Ohm's law, exact nodal analysis of the
    resistor networks, datasheet limits, and simple heat arithmetic.

WHAT THIS IS NOT
    It is NOT a circuit simulation. ngspice is not installed and was not used.
    Nothing here models switching edges, ringing, power ramps, or anything that
    changes with time other than two first-order RC time constants, in
    section 19 a steady-state harmonic sum for the 25 kHz UV ripple current, and in
    section 20 a one-capacity heat model of Q2 stepped through the show in 0.1 s
    steps. See "What these calculations cannot show" in RESULTS.md.

HOW TO RUN (Python 3 standard library only)
    python3 -I test_numbers.py                  run everything, print the table
    python3 -I test_numbers.py --write-results  the same, and also write RESULTS.md
    python3 -I test_numbers.py --no-mutations   skip the deliberately-wrong-value sweep and the
                                                1 % against 5 % resistor comparison
    Exit code 0 only if every pass/fail (gated) check passes, every negative control
    breaks its limit, and every deliberately wrong value in the sweep is caught.

INPUTS
    design/decisions.md revision B.5 (sections 2, 3, 7 to 10 and 12) and design/parts_mechanical.md
    (datasheet figures, including sections 6m BAT85, 7 RP2040 and 8 RP2350).
    design/netlist.*, design/bom.csv and tests/wiring/ were deliberately NOT read. The firmware was
    not read for sections 1 to 19; section 20 (added 2026-12-17) takes the show's timing and the UV
    brightness profile from the state files in firmware_button/MagicMillipod (named at each constant).
    The UV PWM frequency of section 19 (25 kHz since 2026-12-17) is the task's figure.

GATING RULE (written before the numbers were computed, with the exceptions named here)
    Decided with the number already known, and said so on the line itself:
      - the amplifier board's "5 to 24 V" range, gated at nominal 24.0 V (0 % margin);
      - the inrush peak against the fuse's 40 A figure, shown as information because that
        figure is a tripped-fault rating and the datasheet has no pulse rating;
      - the ground-lift case with the brightness cap removed (section 13), which was a
        pass/fail line in the revision B file and is information here, like every other
        cap-removed case.
    The UV fuse F2 is a declared placeholder in decisions.md, so its hold current is
    information; everything decided about the UV path is gated.
    Since revision B.4 the USB-only case of section 12(a) (code asks for UV while 12 V is
    off) is gated at D3's leakage figures for 25 C and at the typical 75 C curve, because
    R29 was added to make it safe. A hot D3 on the datasheet's 100 C maximum is information.
    Revision B.5 (one 12 V input for everything, UV OUT a 5 A DC jack): the input budget,
    the adapter size, F2 and the VIN_RAW currents are in section 18, information except
    the J1B and J7 ratings against the design case and a negative control. B.4's separate
    UV supply is gone: section 12(d) now covers the first moments after the 12 V plug-in.
    Pico 2 figures (pull-up as strong as 32k, pull-down as strong as 36k, erratum
    RP2350-E9 taken as a constant 120 uA: the pessimistic model) are gated wherever
    the design relies on a pin level, because decisions.md section 3 lists them.
    Section 20 (Q2 over back-to-back shows, 2026-12-17) gates the peak junction temperature at the
    task's limits: under 175 C with section 6's hand switching bound, under the 125 C design target
    with the simulation's switching loss, both with the deliberately low thermal capacity. Half that
    capacity, the first show from cold and the staff-skip case are information.
    PASS/FAIL (gated)  limits from a datasheet, decisions.md or the task brief, applied
                       to the operating envelope: 12 V supply (+/-5 %), 25 C room and a
                       40 C inside-case ambient, the loads in decisions.md, cables up to
                       3 m. The fuse F1 is also gated at 40 C and 50 C because the task
                       names those temperatures.
                       The +24 V and reversed-plug cases of sections 4 and 5 are gated
                       too, because decisions.md says the board must survive them; they
                       are judged against absolute maximum ratings (supply +5 %). The
                       amplifier board's "5 to 24 V" working range is gated at the
                       nominal 24.0 V and shown at +5 % as information.
    INFO               fault and abuse cases, compound worst-case corners beyond that
                       envelope, and quantities with no limit. An INFO line that is over
                       its indicative limit is printed as INFO-EXCEEDS and counted in
                       the summary. It does not change the exit code.
    NEG-OK / NEG-FAIL  negative control: an OLD arrangement or a deliberately wrong part,
                       put through the same model, must BREAK the named limit.
    MUT-OK / MUT-MISS  the sweep at the end: one constant is made deliberately wrong and
                       every check is run again; at least one pass/fail check must turn
                       FAIL. The sweep also reports which checks it has shown able to fail.
    THIN               a passing margin under 20 %. "THIN (part ratings)" marks the ones
                       that are fixed by the parts themselves (for example a pin sitting
                       at its own 3.3 V rail is only 9.1 % under 3.63 V whatever the
                       circuit around it does).
"""

import math
import os
import sys
import unittest
from fractions import Fraction as Fr

# =============================================================================
# 1. SOURCES. Every limit below cites one of these tags.
#    "read" = the document itself was opened while this file was written.
# =============================================================================
SOURCES = {
    "RP2040": "RP2040 datasheet, Tables 635 (pin types), 636 (reset state), 643 (absolute maximum), 646 (IO characteristics), read. "
              "https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf",
    "IRLZ44N": "Infineon IRLZ44NPbF datasheet rev 2.1, tables Absolute Maximum Ratings / Thermal Resistance / Static / Dynamic, Fig. 3 and 4, read. "
               "https://www.infineon.com/dgdl/irlz44npbf.pdf?fileId=5546d462533600a40153567217c32725",
    "IRF4905": "Infineon IRF4905PbF datasheet rev 2.2, same tables plus the source-drain (body diode) table, Fig. 4, read. "
               "https://www.infineon.com/dgdl/irf4905pbf.pdf?fileId=5546d462533600a4015355e32165197c",
    "AHCT125": "TI SN74AHCT125 datasheet SCLS264R, sections 5.1, 5.2, 5.4 and Table 4-1, read. "
               "https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf",
    "MFR": "Bourns MF-R series datasheet, 'Electrical Characteristics' table, 'Test Procedures' and 'Thermal Derating Table - Ihold / Itrip (Amps)', "
           "rows MF-R300, MF-R500, MF-R600, MF-R700, read. https://www.bourns.com/docs/Product-Datasheets/mfr.pdf",
    "SB560": "Vishay SB520 to SB560 datasheet, document 88721, ratings, electrical and thermal tables, read. https://www.vishay.com/docs/88721/sb520.pdf",
    "BAT85": "Vishay BAT85S datasheet, document 85513 rev 2.2, absolute maximum and electrical tables, read (also in PM 6m). "
             "https://www.vishay.com/docs/85513/bat85s.pdf",
    "RP2350": "RP2350 datasheet Tables 1433 and 1436 and erratum RP2350-E9, as recorded in design/parts_mechanical.md section 8 by another helper. "
              "NOT opened while this file was written (the official PDF is over the fetch tool's size limit).",
    "OKI": "Murata OKI-78SR series datasheet MDC_OKI-78SR-W36.C05, pages 2, 7, 8 (5 V model), read. "
           "https://www.murata.com/-/media/webrenewal/products/power/datasheet/oki-78sr.ashx?la=en&cvid=20200224052008000000",
    "1N5819": "onsemi 1N5817/18/19 datasheet, 'Electrical Characteristics' table and Fig. 7, 9, read. "
              "https://www.onsemi.com/pdf/datasheet/1n5817-d.pdf",
    "TPA3116": "TI TPA3116D2 datasheet SLOS708G, absolute maximum / recommended conditions, ICC, rDS(on), gain and input-impedance table, equation 2 (output power), read. "
               "https://www.ti.com/lit/ds/symlink/tpa3116d2.pdf",
    "WS2812B": "Worldsemi WS2812B datasheet (copy hosted by Adafruit), absolute maximum, electrical and timing tables, read. "
               "https://cdn-shop.adafruit.com/datasheets/WS2812B.pdf",
    "VS1000": "VLSI VS1000 datasheet v1.52, sections 3.1, 3.2, 3.3, 3.11, 3.12, read. "
              "https://www.vlsi.fi/fileadmin/datasheets/vs1000.pdf",
    "BZX55": "Vishay BZX55 series datasheet, BZX55C12 row, read. https://www.vishay.com/docs/85604/bzx55.pdf",
    "ADA": "Adafruit Audio FX guide, pinouts page, read. https://learn.adafruit.com/adafruit-audio-fx-sound-board/pinouts",
    "PM": "design/parts_mechanical.md: figures another helper read from datasheets and from the Adafruit Mini schematic (section numbers given at each use)",
    "DEC": "design/decisions.md revision B.5, sections 2, 3, 7 to 10 and 12",
    "TASK": "limit or case given in the task brief for this file, or in its B.2, B.3, B.4 and B.5 updates",
    "ASSUME": "assumption: not confirmed from a datasheet (listed in RESULTS.md)",
}

# =============================================================================
# 2. CONSTANTS. Source in every comment. ASSUMPTION = not confirmed.
# =============================================================================

# ---- operating envelope -------------------------------------------------------
V12 = 12.0                 # DEC section 3: "12V nominal"
V24 = 24.0                 # DEC section 3: must survive 24 V
SUPPLY_TOL = 0.05          # ASSUMPTION: wall supplies within +/-5 %
T_ROOM = 25.0              # TASK ("free air"); MOSFET datasheet figures are at 25 C
T_CASE = 40.0              # ASSUMPTION: air inside the closed printed case (room + about 15 C, see section 13)
T_HOT = 50.0               # TASK: fuse derating point; used as an INFO ambient elsewhere
R_TOL = 0.01               # DEC section 2: "All resistors are 1% metal film, 0.25 W". Up to revision B.3 this file used 5 %;
#                            the two are compared at the end of every run (section 9 of this file)
R_TOL_OLD = 0.05           # the tolerance used up to revision B.3, for that comparison only
R_WATT = 0.25              # DEC section 2: "All resistors are 1% metal film, 0.25 W"
V33 = 3.3                  # DEC 2.2: Pico 3V3 OUT
V33_TOL = 0.03             # ASSUMPTION: Pico 3.3 V rail within +/-3 %
V5 = 5.0                   # OKI: nominal output
V5_MIN, V5_MAX = 4.8, 5.2  # OKI page 8 and PM section 4: output 4.8 to 5.2 V
TJ_DESIGN = 125.0          # ASSUMPTION: a junction temperature to design to, well under the 175 C absolute limits

# ---- resistors and capacitors of revision B.3 that the deliberately-wrong-value sweep changes (DEC section 2) --
R_TRIG_PU = 10e3           # DEC 2.3: R1 to R4, trigger and reset lines to +3V3
R_TRIG_SER = 1e3           # DEC 2.3: R19 to R22
R_MIX = 1e3                # DEC 2.3: R5, R6
R_U4_PD = 4.7e3            # DEC 2.5 and section 9 item 2 (B.3): R14 to R17, pull-downs on the level-shifter inputs
R_U4_PD_B2 = 10e3          # their value up to revision B.2. Used only as a negative control
R_RING = 330.0             # DEC 2.5: R10 to R12
R_LED1 = 1e3               # DEC 2.1: R25
R26 = 10e3                 # DEC 2.7: BTN_EXT to +3V3
R27 = 2.2e3                # DEC 2.7 and section 8 item 1: BTN_EXT to BTN_IN (B.1 had 4.7k, revision B 1k)
R27_B1 = 4.7e3             # DEC section 8 item 1: revision B.1's value. Used only as a negative control
R28 = 2.2e3                # DEC 2.7 and section 9 item 1 (B.3): STAFF_EXT to STAFF_BTN (was 1k)
D5_FITTED = True           # DEC 2.7: BAT85 from BTN_IN (anode) to +3V3 (cathode). False only in the sweep
R29 = 470.0                # DEC 2.1 and section 10 (B.4): bleeder from +5V to GND
D6_FITTED = True           # DEC 2.7 and section 9 item 1 (B.3): BAT85 from STAFF_BTN (anode) to +3V3. False only in the sweep
PIN_HIGH_MAX = 1e-3        # TASK (B.3 update): a Pico pin driving HIGH into a pull-down must source under 1 mA

# ---- RP2040 (Pico) ------------------------------------------------------------
RP_VIH = 2.0               # RP2040 Table 646: VIH min at IOVDD = 3.3 V
RP_VIL = 0.8               # RP2040 Table 646: VIL max at IOVDD = 3.3 V
RP_VIH_MAX_OVER = 0.3      # RP2040 Table 646: VIH max = IOVDD + 0.3 V
RP_PIN_ABS_OVER = 0.5      # RP2040 Table 643: voltage at IO max = IOVDD + 0.5 V
RP_IOVDD_ABS = 3.63        # RP2040 Table 643: IOVDD max. Used as the pin limit on the sound-board lines: stricter than
#                            DEC section 3 (B.3), which allows the 3.3 V rail + 0.5 V = 3.8 V. Kept from the revision B file.
RP_VOH_MIN = 2.62          # RP2040 Table 646: VOH min at IOVDD = 3.3 V at the rated drive current
RP_VOL_MAX = 0.5           # RP2040 Table 646: VOL max at IOVDD = 3.3 V at the rated drive current
RP_DRIVE = 4e-3            # RP2040 Table 635: "Default Drive Strength is 4 mA"
RP_RPULL_MIN, RP_RPULL_MAX = 50e3, 80e3   # RP2040 Table 646: pull-up and pull-down 50 to 80 kohm
RP_IIN = 1e-6              # RP2040 Table 646: pin input leakage max 1 uA
RP_ITOTAL = 50e-3          # RP2040 Table 646: maximum total IOVDD (or IOVSS) current
# RP2040 Table 636: GPIO0..25 are type "Digital IO (FT)", reset state "Pull-Down".
# RP2040 Table 635: FT = "very little current flows into the pin whilst it is below 3.63 V and IOVDD is 0 V".
# No injection-current limit exists anywhere in the RP2040 datasheet (the text was searched).
RP_ROUT_LOW = RP_VOL_MAX / RP_DRIVE              # derived 125 ohm. ASSUMPTION: the pin acts as a resistance up to its rated current, default drive
RP_ROUT_HIGH = (V33 - RP_VOH_MIN) / RP_DRIVE     # derived 170 ohm. Same assumption.

# ---- RP2350 (Pico 2). Figures from PM section 8, which another helper read from the RP2350 datasheet. ----
P2_RPU_MIN, P2_RPU_MAX = 32e3, 86e3     # PM section 8, Table 1436 at IOVDD 3.3 V: pull-up 32 to 86 kohm
P2_RPD_MIN, P2_RPD_MAX = 36e3, 113e3    # same table: pull-down 36 to 113 kohm
P2_E9_LEAK = 120e-6        # PM section 8 / DEC section 3: erratum RP2350-E9 (A2 chips), a pin set as an input sources "typically around 120 uA"
P2_E9_VLO, P2_E9_VHI = 0.8, 2.0         # ...only while the pin is between VIL and VIH (PM section 8)
P2_E9_PEAK_TYP = 115e-6    # PM section 8: curve reading of datasheet Figure 153 (typical chip): peak about 115 uA near 1.3 V, nothing below about 1.2 V
P2_E9_VPEAK = 1.3          # same curve reading
P2_E9_RMAX = 8.2e3         # PM section 8 / DEC section 3: the maker's workaround, pull-down of 8.2 kohm or less
P2_PIN_FT_ABS = 5.5        # PM section 8, Table 1433: FT pin absolute maximum with IOVDD at 3.3 V (3.63 V with IOVDD at 0 V)
# The original Pico's and the Pico 2's VIL (0.8 V) and VIH (2.0 V) are the same (PM sections 7 and 8).
PICO_I33_MIN = 15e-3       # TASK (B.2 update): assumed minimum current the Pico itself draws from its 3.3 V rail
DEBOUNCE = 40e-3           # TASK (B.2 update): the firmware's debounce time. The code was not read here

# ---- Pico board ---------------------------------------------------------------
PICO_VSYS_MIN, PICO_VSYS_MAX = 1.8, 5.5   # PM section 1 (Pico 2 datasheet): VSYS 1.8 to 5.5 V
PICO_3V3_LOAD_MAX = 0.300  # PM section 1: "keep external load under 300 mA" on 3V3 OUT
PICO_I = 0.10              # ASSUMPTION: original Pico, running, LED on (the Pico datasheet is over the fetch tool's size limit)
PICO_W_I = 0.30            # ASSUMPTION: Pico W radio peaks
USB_VBUS_MAX = 5.25        # ASSUMPTION: USB 2.0 upper limit, from memory

# ---- sound board (Adafruit Audio FX Mini; VS1000 chip going by the pin net names in PM) --
SFX_RPU = 100e3            # PM section 2: schematic shows 100 k pull-up on each trigger and on RST, to the chip's I/O rail
SFX_RPU_TOL = 0.05         # ASSUMPTION: 5 % resistors
SFX_IOVDD = 3.3            # ASSUMPTION: I/O rail about 3.3 V (PM section 2: the guide calls TX "3.3 V logic"). VS1000 3.2 allows 1.8 to 3.6 V
SFX_IOVDD_MIN = 1.8        # VS1000 3.2: lowest I/O rail
SFX_IOVDD_MAX = 3.6        # VS1000 3.1: I/O rail absolute maximum
SFX_VIH_FRAC = 0.7         # VS1000 3.12: high-level input voltage min 0.7 x IOVDD
SFX_VIL_FRAC = 0.3         # VS1000 3.12: low-level input voltage max 0.3 x IOVDD
SFX_INJ_TOTAL = 0.200      # VS1000 3.1: "Total Injected Current on Pins +/-200 mA" (latch-up limit)
SFX_VIN_MIN, SFX_VIN_MAX = 3.0, 5.5   # ADA: "Power with 3-5.5 VDC"
SFX_I = 0.10               # ASSUMPTION: budget. VS1000 3.11 sums to 80 mA max (AVDD 55 + CVDD 25) in its sine test
SFX_OUT_RS = 470.0         # PM section 2: schematic, 470 ohm in series with each audio output
SFX_OUT_C = 10e-6          # PM section 2: then a 10 uF series capacitor per channel
SFX_FS_VRMS = 0.6          # VS1000 3.3: full-scale output voltage 450 / 530 / 600 mVrms
SFX_LOAD_MIN = 30.0        # VS1000 3.3: analog output load resistance 30 ohm; ADA: "headphones of about 30 ohms"

# ---- 74AHCT125 (U4) -------------------------------------------------------------
U4_VIH = 2.0               # AHCT125 5.2
U4_VIL = 0.8               # AHCT125 5.2
U4_VI_REC_MAX = 5.5        # AHCT125 5.2: input voltage 0 to 5.5 V (not tied to VCC)
U4_VOH_DROP_50UA = 0.1     # AHCT125 5.4: VOH min 4.4 V at VCC 4.5 V, IOH -50 uA
U4_VOL_50UA = 0.1          # AHCT125 5.4: VOL max 0.1 V at IOL 50 uA
U4_ROUT_HIGH = (4.5 - 3.8) / 8e-3     # derived 87.5 ohm from AHCT125 5.4: VOH min 3.8 V at -8 mA, VCC 4.5 V
U4_ROUT_LOW = 0.44 / 8e-3             # derived 55 ohm from AHCT125 5.4: VOL max 0.44 V at 8 mA
U4_IO_REC = 8e-3           # AHCT125 5.2: IOH / IOL 8 mA
U4_IO_ABS = 25e-3          # AHCT125 5.1: continuous output current +/-25 mA
U4_IVCC_ABS = 50e-3        # AHCT125 5.1: continuous current through VCC or GND +/-50 mA
U4_II = 1e-6               # AHCT125 5.4: input leakage +/-1 uA, specified for VCC = 0 V to 5.5 V
U4_ICC = 20e-6             # AHCT125 5.4: ICC max
U4_DICC = 1.5e-3           # AHCT125 5.4: extra supply current per input held at 3.4 V
U4_VCC_MIN, U4_VCC_MAX = 4.5, 5.5     # AHCT125 5.2
# AHCT125 Table 4-1 confirms the DIP pin numbers used in DEC 2.5 (1,4,10,13 = OE; 2/3, 5/6, 9/8, 12/11 = A/Y; 7 GND; 14 VCC).

# ---- WS2812B --------------------------------------------------------------------
WS_VIH_FRAC = 0.7          # WS2812B electrical table: VIH min 0.7 VDD
WS_VIL_FRAC = 0.3          # WS2812B electrical table: VIL max 0.3 VDD
WS_VDD_MAX = 5.3           # WS2812B absolute maximum: power supply voltage +3.5 to +5.3 V
WS_CIN = 15e-12            # WS2812B switching table: input capacity max 15 pF
WS_T0H, WS_TTOL = 0.4e-6, 0.15e-6   # WS2812B timing: T0H 0.4 us +/-150 ns (the shortest pulse)
LIGHTS_CAPPED = 0.22       # DEC section 3 (current with the brightness cap in the code)
LIGHTS_UNCAPPED = 1.26     # DEC section 3 (cap removed)

# ---- IRF4905 (Q1, Q3) -------------------------------------------------------------
PF_VDS = 55.0              # IRF4905 static table: V(BR)DSS -55 V
PF_VGS = 20.0              # IRF4905 absolute maximum: +/-20 V
PF_RDS = 0.02              # IRF4905 static table: 0.02 ohm max at VGS -10 V, 25 C
PF_RDS_VGS = 10.0          # the gate drive at which that figure is specified
PF_VTH_MIN, PF_VTH_MAX = 2.0, 4.0   # IRF4905 static table: VGS(th) -2.0 to -4.0 V
PF_RTH = 62.0              # IRF4905 thermal table: junction to ambient max, C/W
PF_TJ = 175.0              # IRF4905 absolute maximum
PF_IDSS = 25e-6            # IRF4905 static table: at -55 V, 25 C (250 uA at 150 C)
PF_K = [(25, 1.00), (60, 1.18), (100, 1.40), (140, 1.62), (175, 1.82)]   # IRF4905 Fig. 4, read off the graph (typical curve)
PF_IDM = 260.0             # IRF4905 absolute maximum: pulsed drain current -260 A (body diode ISM the same)
PF_EAS = 0.930             # IRF4905 absolute maximum: single pulse avalanche energy 930 mJ (used only as a yardstick for pulse heat)
PF_VSD = 1.6               # IRF4905 source-drain table: body diode forward voltage max 1.6 V at 38 A
PF_CISS, PF_CRSS = 3400e-12, 640e-12   # IRF4905 dynamic table (typical, VDS -25 V)

# ---- IRLZ44N (Q2) -----------------------------------------------------------------
NF_VDS = 55.0              # IRLZ44N static table
NF_VGS = 16.0              # IRLZ44N absolute maximum: +/-16 V
NF_RDS_5V = 0.025          # IRLZ44N static table: max at VGS 5.0 V
NF_RDS_4V = 0.035          # IRLZ44N static table: max at VGS 4.0 V (lowest gate voltage with a guaranteed figure)
NF_VTH_MIN, NF_VTH_MAX = 1.0, 2.0   # IRLZ44N static table
NF_RTH = 62.0              # IRLZ44N thermal table: junction to ambient max
NF_RTH_JC, NF_RTH_CS = 1.4, 0.5      # IRLZ44N thermal table
NF_TJ = 175.0              # IRLZ44N absolute maximum
NF_QGD = 25e-9             # IRLZ44N dynamic table: max, at ID 25 A, VDS 44 V, VGS 5 V
NF_QGS = 8.6e-9            # same row
NF_QG = 48e-9              # same row
NF_CISS, NF_CRSS = 1700e-12, 150e-12   # IRLZ44N dynamic table (typical, VDS 25 V)
NF_IGSS = 100e-9           # IRLZ44N static table
NF_IDSS = 25e-6            # IRLZ44N static table, 25 C (250 uA at 150 C)
NF_K = [(25, 1.00), (60, 1.22), (100, 1.50), (140, 1.85), (175, 2.20)]   # IRLZ44N Fig. 4, read off the graph (typical curve)
NF_VPLATEAU = 2.6          # ASSUMPTION: gate plateau at 5 A, read off IRLZ44N Fig. 3 (typical)

# ---- diodes ---------------------------------------------------------------------
SB560_VRRM, SB560_IF, SB560_VF = 60.0, 5.0, 0.65   # SB560 ratings table (60 V, 5.0 A average at 9.5 mm lead length); electrical table (0.65 V max at 5.0 A)
SB560_IFSM = 220.0         # SB560 ratings table: peak forward surge current
SB560_TJ = 150.0           # SB560 ratings table: operating junction temperature up to 150 C
SB560_RTH = 25.0           # SB560 thermal table: typical junction to ambient, vertical board mounting, 9.5 mm leads
SB560_IR_100 = 25e-3       # SB560 electrical table: max reverse current at rated voltage (60 V), 100 C (0.5 mA at 25 C)
D5_VF = [(0.1e-3, 0.24), (1e-3, 0.32), (10e-3, 0.40), (30e-3, 0.50), (100e-3, 0.80)]   # BAT85 electrical table: MAXIMUM forward voltage at 25 C
D5_IR_25 = 2e-6            # BAT85 electrical table: max reverse current at 25 V, 25 C (the only maximum the datasheet gives)
D5_IR_BUDGET = 20e-6       # TASK (B.2 update): leakage allowed for in the pessimistic budget. ASSUMPTION for a warm box:
#                            PM 6m extrapolates about 9 uA as a worst case at 3 V and 60 C, so 20 uA is on the safe side of it
D5_IF = 0.2                # BAT85 absolute maximum: forward continuous current 200 mA
D3_VRRM = 40.0             # 1N5819 ratings table
D3_IF = 1.0                # 1N5819 ratings table
D3_VF_0A1 = 0.34           # 1N5819 electrical table: max forward voltage at 0.1 A
D3_VF_MIN = 0.20           # ASSUMPTION: about the lowest drop at a few tens of mA (1N5819 Fig. 7 reading)
D3_IR_MAX_25 = 1.0e-3      # 1N5819 electrical table: max reverse current at rated voltage (40 V), 25 C
D3_IR_MAX_100 = 10e-3      # 1N5819 electrical table: max reverse current at rated voltage (40 V), lead at 100 C
D3_IR_TYP_25 = 40e-6       # ASSUMPTION: 1N5819 Fig. 9 "typical reverse current", read at 5 V, 25 C
D3_IR_TYP_75 = 0.6e-3      # ASSUMPTION: same figure, 75 C curve at 5 V
ZENER_VZ_MIN, ZENER_VZ_MAX = 11.4, 12.7   # BZX55C12 at 5 mA. PM 6i names the BZX55C12 as the part read; DEC says only "12V zener, 0.5 W": ASSUMPTION that it is this part
ZENER_KNEE_MIN = 9.1       # BZX55C12: leakage under 0.1 uA at 9.1 V, so it does not conduct below 9.1 V (strict lower bound)
ZENER_EXPECT_MIN = 11.0    # ASSUMPTION: realistic zener voltage at tens of uA (11.4 V less about 0.4 V of soft knee)
ZENER_P = 0.5              # BZX55: Ptot 500 mW
ZENER_VF_MAX = 1.5         # BZX55: forward voltage max at 200 mA

# ---- fuse, regulator, amplifier, capacitors, connectors ----------------------------
FUSE_IHOLD = {23: 3.00, 40: 2.49, 50: 2.31, 60: 2.04, 85: 1.56}   # MFR thermal derating table, MF-R300 row. DEC section 3 and PM 6h name the MF-R300 as F1
FUSE_ITRIP = {23: 6.00, 40: 4.98, 50: 4.62}             # same row
FUSE_VMAX = 30.0           # MFR electrical table, MF-R300
FUSE_IMAX = 40.0           # MFR electrical table: Imax 40 A. Test procedures: "Trip Cycle Life: Vmax, Imax, 100 cycles"
FUSE_RMIN, FUSE_RMAX = 0.020, 0.05   # MFR electrical table: initial resistance min and max, ohm
FUSE_R1MAX = 0.08          # MFR electrical table: one-hour post-trip resistance max, ohm
FUSE_TRIP_TEST = (15.0, 10.8)        # MFR electrical table: max time to trip, 10.8 s at 15.0 A
F2_IHOLD = {23: 5.00, 40: 4.15, 50: 3.85}   # MFR thermal derating table, MF-R500 row. DEC 2.6: "5 A hold as the placeholder"; ASSUMPTION that it is this part
F2_ITRIP = {23: 10.0, 50: 7.70}             # same row
F2_VMAX = 30.0             # MFR electrical table, MF-R500
F2_R1MAX = 0.05            # MFR electrical table, MF-R500
F2_BIGGER_50 = {"MF-R600": 4.62, "MF-R700": 5.39}   # MFR thermal derating table, 50 C column, hold current
REG_VIN_MAX = 36.0         # OKI page 7: absolute maximum and operating range 7 to 36 V
REG_VIN_MIN = 7.0          # OKI page 7
REG_IOUT = 1.5             # OKI page 7/8
REG_EFF_MIN = 0.89         # OKI page 7: efficiency min at 12 V in, full load
REG_EFF_LIGHT = 0.85       # ASSUMPTION: efficiency at about a third of full load (not tabulated)
REG_ILIM_MIN = 2.5         # OKI page 8: current limit inception min 2.5 A (hiccup, continuous short allowed)
REG_CLOAD_MAX = 3300e-6    # OKI page 8: maximum capacitive load 3300 uF at ESR 0.01 ohm
REG_CLOAD_LOWESR = 300e-6  # OKI page 8: only 300 uF for "low ESR; >0.001, <0.01 ohm"
REG_ESR_CLASS = 0.01       # OKI page 8: the boundary between those two rows
REG_CIN_REC_MIN = 10e-6    # PM section 4 (OKI technical notes): 10 to 22 uF recommended at the input
AMP_BOARD_VMAX = 24.0      # DEC section 3 and PM section 5: Parts Express 320-699 "5-24 VDC"
AMP_CHIP_VABS = 30.0       # TPA3116 absolute maximum (recommended maximum 26 V)
AMP_IQ_MAX = 0.035         # TPA3116: quiescent supply current max at 12 V, no load (chip only)
AMP_EFF_LOUD = 0.85        # ASSUMPTION: at 15 to 19 W on 12 V (the TPA3116 front page claims over 90 %)
AMP_EFF_SPEECH = 0.70      # ASSUMPTION: at a few watts average
AMP_RDS = 0.12             # TPA3116 electrical table: rDS(on) 120 mohm per output transistor (typical, 25 C)
C1_F, C1_V = 470e-6, 35.0  # DEC 2.1
C2_F, C2_V = 470e-6, 16.0  # DEC 2.1 and section 7 item 4: 470 uF 16 V general-purpose (revision B had 1000 uF 10 V)
C2_OLD_F = 1000e-6         # revision B's value, for comparison only
C5_F, C5_V = 22e-6, 50.0   # DEC 2.1 and section 7 item 5
C3_F = 100e-9              # DEC 2.5
CAP_TOL = 0.20             # ASSUMPTION: electrolytic capacitors within +/-20 %
C2_ESR_LOW = 0.1           # TASK (B.2 update): "an ESR of tenths of an ohm"; the low end is taken. ASSUMPTION (no part number is fixed)
C2_TAND = 0.16             # ASSUMPTION: loss factor of a general-purpose 16 V electrolytic at 120 Hz, from memory
RING_CAP = 3 * 7 * 100e-9  # ASSUMPTION: 100 nF beside each LED on the three 7-LED rings. DEC lists no ring capacitor on the board itself
SFX_CAP = 22e-6            # ASSUMPTION: the sound board's own supply capacitors, behind its series diode
PICO_CAP = 47e-6           # ASSUMPTION: the Pico's capacitor on VSYS, behind D3 (from memory of its schematic)
AMP_CAP = 1000e-6          # ASSUMPTION: the amplifier board's own capacitors on the 12 V rail (not documented anywhere read)
INRUSH_R = 0.15            # ASSUMPTION: lowest total loop resistance at plug-in (see section 16 for the breakdown)
INRUSH_R_STIFF = 0.09      # ASSUMPTION: a what-if floor: the fuse's minimum 0.02 ohm plus C1's own resistance 0.07 ohm and nothing else
INRUSH_L = 3e-6            # ASSUMPTION: inductance of about 3 m of supply cable loop
UV_AMPS = (1.0, 2.0, 3.0, 5.0)    # TASK (B.2 update)
LED1_VF_MIN, LED1_VF_MAX = 1.8, 3.4   # ASSUMPTION: any green LED, old or new type
LED1_IMAX = 20e-3                     # ASSUMPTION: usual 5 mm LED rating
LED1_IMIN = 1e-3                      # ASSUMPTION: still clearly visible indoors
LED1_KNEE = 1.7                       # ASSUMPTION: voltage below which a green LED passes almost nothing
JACK_I, JACK_V = 5.0, 30.0 # PM 6a: Wurth 694106301002 DC jack "5 A, 30 V DC" (the CUI alternative was not read). DEC 12 (B.5): J7 UV OUT is its 2.5 mm-pin version, Wurth 694108301002 (PM 6a-2), with the same rating
ADAPTER_I = 5.0            # TASK (B.5): the adapter figure under review, "12 V, at least 5 A / 60 W" (TODO.md)
TERM508_I = 17.5           # PM 6b: Phoenix MKDS 1,5 5.08 mm screw terminal "17.5 A, 400 V"
TERM381_I = 10.0           # PM 6c: Wurth 3.81 mm pluggable terminal "10 A (UL)"

# ---- cables (visitor button, rings) -------------------------------------------------
CABLE_LEN = 3.0            # ASSUMPTION: metres
CABLE_PF_PER_M = 100e-12   # ASSUMPTION: ordinary multi-core cable
CABLE_GND_R = 0.5          # ASSUMPTION: ground-wire and contact resistance of that cable, ohm
BUTTON_R = 100.0           # TASK: 100 ohm of cable and contact resistance
LINE_LEAK = 1e-6           # ASSUMPTION: leakage to ground on each sound-board line when nothing drives it (chip input + board)
C4 = 100e-9                # DEC 2.7
C4_TOL = 0.20              # ASSUMPTION
CASE_W, CASE_D, CASE_H = 0.160, 0.110, 0.045   # ASSUMPTION: outside of a box around the 150 x 100 mm board (DEC section 4)
PLA_SOFTEN = 60.0          # ASSUMPTION: PLA softens at about 55 to 60 C (from memory)

# ---- UV PWM at 25 kHz (2026-12-17, section 19) ---------------------------------------
UV_PWM_F = 25e3            # TASK (2026-12-17): the code's analogWriteFreq(25000) in UVLightController.hpp, so the PWM is above hearing (tests/sim/UV_AUDIO_NOISE.md)
UV_PWM_F_OLD = 1e3         # the code's frequency up to 2026-12-17 (sections 6 and 7 were worked out at it)
UV_PWM_STEPS = 255         # the code's analogWriteRange(255)
C1_RIPPLE = 1.79           # ASSUMPTION: Panasonic EEUFR1V471 rated ripple current as listed by element14 and RS (UV_AUDIO_NOISE.md section 6); conditions not confirmed, FR ratings are usually at 100 kHz, 105 C
C1_RIPPLE_UVR = 0.65       # Nichicon UVR1V471MPD, the alternative order/parts_to_buy.csv allowed for C1 until 2026-12-17 (now removed there): 650 mA as listed by RS and Future Electronics (conditions not stated; UVR is a general-purpose 85 C series, usually rated at 120 Hz)
C1_ESR = 0.07              # ASSUMPTION: C1's own resistance, as in section 16 and tests/sim models.lib
C1_ESR_LOW = 0.035         # ASSUMPTION: a low-impedance part (the FR is one) at half that; a lower ESR draws more of the ripple into C1
C5_ESR = 0.5               # ASSUMPTION: as tests/sim models.lib (22 uF 50 V, part not chosen)
AMP_ESR, AMP_ESR_HI = 0.07, 0.15   # ASSUMPTION: the amplifier board's own capacitor, as tests/sim (UV_AUDIO_NOISE.md 2b brackets 0.03 to 0.15 ohm)
AMP_JUMPER_R = 0.02        # ASSUMPTION: the amplifier's + power jumper, as tests/sim
ADAPTER_R_OUT = 0.06       # ASSUMPTION: adapter, cable and jack, section 16's breakdown (0.05 + 0.01), as tests/sim
LIGHT_L = 5e-6             # ASSUMPTION: 5 uH of UV light wiring, as section 7

# ---- Q2 over a real show (2026-12-17, section 20) -------------------------------------------------------------------
# The show, as the button code runs it (firmware_button/MagicMillipod, read 2026-12-17). A show starts with a visitor's
# press in Idle; the states then follow each other by their own timers:
SHOW_INTRO = 52.0          # IntroductionState.hpp DURATION; IntroductionState::OnStateEnter sets the UV to 0
SHOW_PRES = 121.0          # PresentationState.hpp DURATION = 60.0 * 2.0 + 1.0; the only state that lights the UV
SHOW_EXIT = 10.0           # ExitRoomState.hpp DURATION; PresentationState::OnStateExit has set the UV to 0
SHOW_IDLE_MIN = 1.01       # IdleState::OnStateEnter: UV 0, then AdafruitAudio::Reset() blocks delay(10) + delay(1000); the next
#                            loop() forgets earlier presses, lights ring 3, and a press from then on starts the next show
#                            (StateMachine::StartShow). Shortest repeat: a visitor pressing the moment ring 3 lights
UV_RAMP_RATE = 0.1         # PresentationState.hpp UV_RAMP_SPEED: brightness rises 0.1 per second from 0, clamped at 1.0
UV_FADE_AT = 80.0          # PresentationState.hpp UV_FADE_START: from 80 s into the presentation it falls ...
UV_FADE_RATE = 0.1         # ... UV_FADE_SPEED 0.1 per second, clamped at 0. UVLightController::SetBrightness: duty = int(b x 255)
UV_STUCK = None            # None = the code as written. A number = the UV held at that brightness for the whole show (a planted fault, section 8)
STAFF_GAP = 5.0            # ASSUMPTION: dark time between the end of one fade and the next presentation when staff skip the dark
#                            parts with the staff button (StateMachine::AdvanceToNextState, ResetToIdle): 3 or 4 presses, each
#                            followed by the code's 1.01 s sound-board reset; information only
SHOW_DT = 0.1              # time step of the section 20 integration, s (the brightness changes one count every 39 ms; the heat
#                            time constant is 15 s or more, so 0.1 s moves the peaks by about 0.1 C)
TO220_E, TO220_D = 9.65e-3, 14.22e-3    # PM 6e (IRLZ44N package outline PG-TO220-3-U05): smallest width E and body-plus-tab height D, m
TO220_A1, TO220_HOLE = 1.14e-3, 4.08e-3 # PM 6e: smallest tab thickness A1, largest tab hole
CU_CV = 3.45e6             # ASSUMPTION: copper 8.96 g/cm3 x 0.385 J/(g K) = 3.45 J/(cm3 K), from memory
# Q2's thermal capacity: no source in the project files gives one, so it is the copper tab ALONE at the datasheet's smallest
# outline (E x D less the hole, A1 thick): 0.49 J/K. DELIBERATELY LOW: the plastic body, the leads, the die and the board
# copper are left out (a whole TO-220 weighs about 2 g, about 1 J/K, from memory). Section 20 also runs half of it.
Q2_CTH = (TO220_E * TO220_D - math.pi * (TO220_HOLE / 2) ** 2) * TO220_A1 * CU_CV
Q2_PSW_SIM = 0.2178        # tests/sim/RESULTS.md 2.26: the model's switching loss at 25 kHz, 3.85 A, 12 V (E_on 5.055 uJ + E_off 3.656 uJ,
#                            Q2 at 99 C). Copied here, not read at run time: tests/sim reads THIS file's RESULTS.md

# The deliberately-wrong-value sweep (section 8 of this file) re-runs the whole file with one or two of the
# constants above replaced. Nothing is replaced in a normal run.
globals().update(globals().get("__OVERRIDES__") or {})

# =============================================================================
# 3. OUTPUT RECORDER
# =============================================================================
OUT = []      # every printed line
ROWS = []     # one dict per check line
SECTIONS = [] # one dict per section: number, title, its rows and its text lines (RESULTS.md is made from these)
THIN = 0.20   # margins under this are flagged
PLAIN_UNITS = ("C", "dB", "%", "x", "mm", "pF", "uF", "A2s")
QUIET = bool(globals().get("__QUIET__"))    # set only when the sweep re-runs this file


def say(line=""):
    OUT.append(line)
    if not QUIET:
        print(line)


def eng(x, unit):
    """Engineering notation for the table."""
    if x is None:
        return "n/a"
    x = float(x)
    if math.isinf(x) or math.isnan(x):
        return "no finite value (never settles)"
    if unit in PLAIN_UNITS:
        return f"{x:.4g} {unit}"
    if x == 0:
        return f"0 {unit}"
    ax = abs(x)
    for scale, pre in ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p")):
        if ax >= scale:
            return f"{x / scale:.4g} {pre}{unit}"
    return f"{x:.3g} {unit}"


def margin(value, op, limit):
    if limit is None or limit == 0 or math.isinf(float(value)) or math.isnan(float(value)):
        return None
    value, limit = float(value), float(limit)
    return (limit - value) / abs(limit) if op == "<=" else (value - limit) / abs(limit)


def meets(value, op, limit):
    if op == "<=":
        return value <= limit
    if op == ">=":
        return value >= limit
    if op == "==":
        return value == limit
    raise ValueError(op)


class Sec:
    """One numbered section of the table."""

    def __init__(self, num, title):
        self.num, self.n, self.fails = num, 0, []
        self.rec = dict(num=num, title=title, rows=[], lines=[])
        SECTIONS.append(self.rec)
        say("")
        say(f"== {num}. {title} ==")

    def _row(self, status, qty, value, op, limit, unit, src, note, kind, nat=False):
        self.n += 1
        cid = f"{self.num}.{self.n:02d}"
        m = margin(value, op, limit) if op in ("<=", ">=") else None
        thin = kind == "gate" and status == "PASS" and m is not None and m < THIN - 1e-9    # exactly 20 % is not "under 20 %"
        row = dict(id=cid, status=status, qty=qty, value=value, op=op, limit=limit, unit=unit,
                   margin=m, src=src, note=note, kind=kind, thin=thin, nat=nat)
        ROWS.append(row)
        self.rec["rows"].append(row)
        parts = [f"[{status:<12}] {cid:<6} {qty}", f"value {eng(value, unit)}"]
        if op is not None:
            lim = "exact " + eng(limit, unit) if op == "==" else f"{op} {eng(limit, unit)}"
            parts.append("limit " + lim)
            if m is None:
                parts.append("margin n/a")
            else:
                parts.append(f"margin {m * 100:+.1f}%" + ((" THIN (part ratings)" if nat else " THIN") if thin else ""))
        parts.append("src " + src)
        if note:
            parts.append(note)
        say(" | ".join(parts))

    def chk(self, qty, value, op, limit, unit, src, note="", nat=False):
        """Gated pass/fail check. nat=True: a thin margin here is fixed by the parts, not by this circuit."""
        ok = meets(value, op, limit)
        self._row("PASS" if ok else "FAIL", qty, value, op, limit, unit, src, note, "gate", nat)
        if not ok:
            self.fails.append(qty)
        return ok

    def info(self, qty, value, unit, src, op=None, limit=None, note=""):
        """Information line. With a limit it is marked INFO-EXCEEDS when over it; never gated."""
        status = "INFO"
        if op is not None and not meets(value, op, limit):
            status = "INFO-EXCEEDS"
        self._row(status, qty, value, op, limit, unit, src, note, "info")

    def neg(self, qty, value, op, limit, unit, src, note=""):
        """Negative control: passes only if the limit is BROKEN."""
        broken = not meets(value, op, limit)
        self._row("NEG-OK" if broken else "NEG-FAIL", qty, value, op, limit, unit, src,
                  ("breaks this limit, as it must" if broken else "DID NOT break the limit") + (". " + note if note else ""), "neg")
        if not broken:
            self.fails.append("negative control: " + qty)
        return broken

    def text(self, line):
        self.rec["lines"].append(line)
        say("      " + line)

    def note(self, line):
        self.rec["lines"].append("Note: " + line)
        say("      note: " + line)

    def conclude(self, line):
        self.rec["lines"].append("**=>** " + line)
        say("      => " + line)

    def table(self, title, header, rows):
        """A small table of figures already worked out above (RESULTS.md prints it as a real table)."""
        self.rec.setdefault("tables", []).append((title, list(header), [list(r) for r in rows]))
        say(f"      table: {title}")
        say("        " + " | ".join(header))
        for r in rows:
            say("        " + " | ".join(str(c) for c in r))


# =============================================================================
# 4. EXACT LINEAR SOLVER (nodal analysis with fractions)
# =============================================================================
class FloatingNetwork(Exception):
    """A node has no resistive path to any fixed voltage: there is no answer."""


def F(x):
    if isinstance(x, Fr):
        return x
    if isinstance(x, int):
        return Fr(x)
    return Fr(repr(float(x)))      # repr() gives the shortest decimal, so 0.1 becomes exactly 1/10


class Net:
    """Resistors, ideal voltage sources to ground (fixed nodes) and current sources."""

    def __init__(self):
        self.res = {}                    # name -> (node a, node b, ohms)
        self.fixed = {"GND": Fr(0)}      # node -> volts
        self.isrc = {}                   # node -> amps injected into the node

    def R(self, name, a, b, ohms):
        if name in self.res:
            raise ValueError("duplicate resistor " + name)
        ohms = F(ohms)
        if ohms <= 0 or a == b:
            raise ValueError("bad resistor " + name)
        self.res[name] = (a, b, ohms)
        return self

    def V(self, node, volts):
        self.fixed[node] = F(volts)
        return self

    def I(self, node, amps):
        self.isrc[node] = self.isrc.get(node, Fr(0)) + F(amps)
        return self

    def solve(self):
        nodes = set(self.isrc)
        adj = {}
        for a, b, _ in self.res.values():
            nodes.update((a, b))
            adj.setdefault(a, set()).add(b)
            adj.setdefault(b, set()).add(a)
        unknown = sorted(n for n in nodes if n not in self.fixed)
        seen, stack = set(self.fixed), list(self.fixed)
        while stack:
            for nb in adj.get(stack.pop(), ()):
                if nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        floating = [n for n in unknown if n not in seen]
        if floating:
            raise FloatingNetwork("floating node(s): " + ", ".join(floating))
        idx = {n: i for i, n in enumerate(unknown)}
        size = len(unknown)
        A = [[Fr(0)] * size for _ in range(size)]
        rhs = [Fr(0)] * size
        for a, b, r in self.res.values():
            g = 1 / r
            for x, y in ((a, b), (b, a)):
                if x in idx:
                    A[idx[x]][idx[x]] += g
                    if y in idx:
                        A[idx[x]][idx[y]] -= g
                    else:
                        rhs[idx[x]] += g * self.fixed[y]
        for node, amps in self.isrc.items():
            if node in idx:
                rhs[idx[node]] += amps
        for col in range(size):                       # Gauss-Jordan, exact
            piv = next((r for r in range(col, size) if A[r][col] != 0), None)
            if piv is None:
                raise FloatingNetwork("singular network")
            A[col], A[piv] = A[piv], A[col]
            rhs[col], rhs[piv] = rhs[piv], rhs[col]
            p = A[col][col]
            A[col] = [v / p for v in A[col]]
            rhs[col] /= p
            for r in range(size):
                if r != col and A[r][col] != 0:
                    f = A[r][col]
                    A[r] = [v - f * w for v, w in zip(A[r], A[col])]
                    rhs[r] -= f * rhs[col]
        volts = dict(self.fixed)
        volts.update({n: rhs[i] for n, i in idx.items()})
        return Sol(self, volts)


class Sol:
    def __init__(self, net, volts):
        self.net, self._v = net, volts

    def v(self, node):
        return self._v[node]

    def i(self, name):
        """Current through a resistor, from its first node to its second."""
        a, b, r = self.net.res[name]
        return (self._v[a] - self._v[b]) / r

    def out_of(self, node):
        """Total current leaving a node through the resistors attached to it."""
        tot = Fr(0)
        for a, b, r in self.net.res.values():
            if a == node:
                tot += (self._v[a] - self._v[b]) / r
            elif b == node:
                tot += (self._v[b] - self._v[a]) / r
        return tot


def par(*rs):
    return 1.0 / sum(1.0 / r for r in rs)


def interp(curve, x):
    """Piecewise-linear reading of a datasheet curve, extended with the end slopes."""
    pts = sorted(curve)
    if x <= pts[0][0]:
        (x0, y0), (x1, y1) = pts[0], pts[1]
    elif x >= pts[-1][0]:
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
    else:
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= x <= x1:
                break
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def junction(ta, rth, amps, r25, curve, extra_w=0.0):
    """Junction temperature with on-resistance rising with temperature (fixed-point iteration).
    Returns (Tj, watts). Tj = inf means the loop does not settle (thermal runaway)."""
    tj, p = ta, 0.0
    for _ in range(5000):
        p = amps * amps * r25 * interp(curve, tj) + extra_w
        new = ta + rth * p
        if new > 1000:
            return math.inf, math.inf
        if abs(new - tj) < 1e-9:
            return new, p
        tj = new
    return tj, p


# =============================================================================
# 5. CIRCUIT MODELS (from decisions.md section 2)
# =============================================================================
def largest(pred, lo, hi, steps=60):
    """Largest x between lo and hi for which pred(x) holds (pred true at lo, false at hi), by bisection."""
    if not pred(lo):
        return math.nan
    if pred(hi):
        return hi
    for _ in range(steps):
        mid = (lo + hi) / 2
        if pred(mid):
            lo = mid
        else:
            hi = mid
    return lo


def rc_cross(tau, v0, v_end, v_th):
    """Time for an RC edge that starts at v0 and heads for v_end to cross v_th. inf if it never gets there."""
    a, b = v0 - v_end, v_th - v_end
    if b == 0 or a / b <= 0:
        return math.inf
    return tau * math.log(a / b) if a / b > 1 else 0.0


def d5_vf_max(amps):
    """Largest forward drop the BAT85 table allows at this current: the next table row up (inf above 100 mA)."""
    for i_row, vf in D5_VF:
        if amps <= i_row:
            return vf
    return math.inf


def amp_power(rl, vp=V12, rs=AMP_RDS):
    """TPA3116 datasheet equation 2: unclipped sine power into rl, bridged output. Power at 10 % distortion = 1.25 x this."""
    return (rl / (rl + 2 * rs) * vp) ** 2 / (2 * rl)


def tline(topology, pico, v_sfx_pullup, *, v33=V33, r1=R_TRIG_PU, r19=R_TRIG_SER, rint=SFX_RPU,
          rpd=None, v_old_pullup=V33, leak=0.0):
    """One sound-board control line (T0/T1/T2/RST).
    revB: Pico pin P -- R19 1k -- sound pin S; R1 10k from P to +3V3 (DEC 2.3).
    old : Pico pin P -- 10k -- S; 10k pull-up from S (the sound-board side) to v_old_pullup (TASK).
    The sound board's own pull-up is rint from S to v_sfx_pullup.
    pico: 'low', 'high', 'reset' (pull-down rpd), 'hiz' (plain input, no pull).
    Returns (volts at sound pin, volts at Pico pin, current out of the Pico pin)."""
    n = Net()
    n.V("VSFX", v_sfx_pullup).R("Rint", "S", "VSFX", rint)
    if topology == "revB":
        n.V("V33", v33).R("R1", "P", "V33", r1).R("R19", "P", "S", r19)
    elif topology == "old":
        n.V("VUP", v_old_pullup).R("Rup", "S", "VUP", 10e3).R("Rser", "P", "S", 10e3)
    else:
        raise ValueError(topology)
    if pico == "low":
        n.R("Rout", "P", "GND", RP_ROUT_LOW)
    elif pico == "high":
        n.V("VDRV", v33).R("Rout", "VDRV", "P", RP_ROUT_HIGH)
    elif pico == "reset":
        n.R("Rpd", "P", "GND", rpd)
    elif pico != "hiz":
        raise ValueError(pico)
    if leak:
        n.I("P", leak).I("S", leak)
    s = n.solve()
    if pico == "low":
        ipin = -float(s.i("Rout"))          # negative = the pin sinks
    elif pico == "high":
        ipin = float(s.i("Rout"))           # positive = the pin sources
    elif pico == "reset":
        ipin = -float(s.i("Rpd"))
    else:
        ipin = 0.0
    return float(s.v("S")), float(s.v("P")), ipin


def socket_empty(v_sfx_pullup, pressed, rint=SFX_RPU):
    """Pico socket empty: +3V3 is NOT a source. It is a floating node joining R1..R4 and R26
    (DEC 2.2: 3V3 OUT feeds only R1 to R4, R26, D5, TP3 and J9).
    Four lines, each with the sound board's pull-up and 1 uA of leakage to ground. Visitor button optionally pressed:
    in revision B.2 that ties the +3V3 net to ground through R26 alone (D5 is reverse biased)."""
    n = Net().V("VSFX", v_sfx_pullup)
    for k in range(4):
        n.R(f"Rint{k}", f"S{k}", "VSFX", rint)
        n.R(f"R19_{k}", f"P{k}", f"S{k}", R_TRIG_SER)
        n.R(f"R1_{k}", f"P{k}", "N33", R_TRIG_PU)
        n.I(f"S{k}", -LINE_LEAK)
    n.R("R26", "N33", "BTN_EXT", R26).R("R27", "BTN_EXT", "BTN_IN", R27)
    if pressed:
        n.V("BTN_EXT", 0)
    s = n.solve()
    return float(s.v("S0")), float(s.v("N33"))


def button(pressed, *, v33=V33, r26=R26, r27=R27, rpu_int=None, r_contact=0.0, v_ext=None,
           gnd_lift=0.0, leak=0.0, v_clamp=None):
    """Visitor button input, revision B.2 (DEC 2.7): R26 from BTN_EXT to +3V3, R27 from BTN_EXT to BTN_IN (GP14),
    optional Pico internal pull-up at BTN_IN. 'leak' is current flowing INTO BTN_IN (erratum current, D5 reverse
    leakage; negative for a pin that takes current). v_ext feeds a voltage into J4 pin 4 instead of a button.
    v_clamp holds BTN_IN at a fixed voltage (D5 conducting). C4 plays no part at DC."""
    n = Net().V("V33", v33).R("R26", "BTN_EXT", "V33", r26).R("R27", "BTN_EXT", "BTN_IN", r27)
    if rpu_int:
        n.R("Rpu", "BTN_IN", "V33", rpu_int)
    if v_ext is not None:
        n.V("BTN_EXT", v_ext)
    elif pressed:
        if r_contact > 0:
            n.V("FAR_GND", gnd_lift).R("Rc", "BTN_EXT", "FAR_GND", r_contact)
        else:
            n.V("BTN_EXT", gnd_lift)
    if v_clamp is not None:
        n.V("BTN_IN", v_clamp)
    if leak:
        n.I("BTN_IN", leak)
    return n


def staff(r_series, *, v33=V33, rpu_int=None, leak=0.0):
    """Staff button or DIP switch input, closed (DEC 2.7): the pin to ground through r_series
    (R28 + cable + contact for J8; the contact alone for SW1 and SW2), optional internal pull-up,
    'leak' flowing INTO the pin. There is no external pull-up and no clamp diode."""
    n = Net().V("V33", v33).R("Rs", "PIN", "GND", r_series)
    if rpu_int:
        n.R("Rpu", "PIN", "V33", rpu_int)
    if leak:
        n.I("PIN", leak)
    return float(n.solve().v("PIN"))


def q2_gate(vcc, rout=U4_ROUT_HIGH):
    """UV gate: U4 output (VCC behind its output resistance) -- R13 100 -- gate; R18 10k to ground (DEC 2.5, 2.6)."""
    n = Net().V("VCC", vcc).R("Rout", "VCC", "Y", rout).R("R13", "Y", "G", 100).R("R18", "G", "GND", 10e3)
    return float(n.solve().v("G"))


def nf_rds_interp(vg):
    """IRLZ44N max on-resistance between the two datasheet rows (ASSUMPTION: straight line)."""
    if vg >= 5.0:
        return NF_RDS_5V
    if vg < 4.0:
        return math.inf
    return NF_RDS_4V + (NF_RDS_5V - NF_RDS_4V) * (vg - 4.0)


def guard(vin, zener=True):
    """P-MOSFET reverse guard (Q1 with D1/R23, Q3 with D2/R24), DEC 2.1 and 2.6.
    Drain = input, source = rail, gate through 10k to ground, zener cathode on the source.
    Returns the extremes over supply and zener tolerance."""
    r_lo = 10e3 * (1 - R_TOL)
    if vin > 0:
        v_hi, v_lo = vin * (1 + SUPPLY_TOL), vin * (1 - SUPPLY_TOL)
        if zener:
            vgs_max = min(v_hi, ZENER_VZ_MAX)              # largest gate drive the zener allows
            vgs_min_strict = min(v_lo, ZENER_KNEE_MIN)     # datasheet-only bound
            vgs_min_expect = min(v_lo, ZENER_EXPECT_MIN)
            iz = max(0.0, (v_hi - ZENER_VZ_MIN) / r_lo)
            pz = max(vz * max(0.0, v_hi - vz) / r_lo for vz in (ZENER_VZ_MIN, 12.0, ZENER_VZ_MAX))
            pr = max(0.0, v_hi - ZENER_KNEE_MIN) ** 2 / r_lo
        else:
            vgs_max = vgs_min_strict = v_hi                # the gate sees the whole supply
            vgs_min_expect = v_lo
            iz = pz = 0.0
            pr = 0.0
        return dict(on=True, vgs_max=vgs_max, vgs_min_strict=vgs_min_strict, vgs_min_expect=vgs_min_expect,
                    iz=iz, pz=pz, pr=pr)
    # Reversed input: the rail (source) stays at about 0 V and the gate is at 0 V through its resistor.
    v_hi = -vin * (1 + SUPPLY_TOL)
    return dict(on=False, drive=0.0, vgs_pos_max=ZENER_VF_MAX if zener else 0.0, vds=v_hi)


def backfed_rail(i_leak, uv_commanded, r29=None):
    """USB only: the dead +5V rail fed only by D3's reverse leakage (an UPPER bound on the rail).
    Loads counted: the bleeder R29 to ground (revision B.4; math.inf = not fitted), LED1 + R25 above the
    LED's knee, and (when the Pico asks for UV) U4's output driving R13 + R18, with U4's output taken as
    equal to its supply. Loads NOT counted because no datasheet gives them at these voltages: the
    regulator's output, the rings, the sound board. Returns (rail volts, Q2 gate volts)."""
    r29 = R29 if r29 is None else r29
    n = Net().I("V5", i_leak)
    if not math.isinf(r29):
        n.R("R29", "V5", "GND", r29)
    if uv_commanded:
        n.R("R13", "V5", "G", 100).R("R18", "G", "GND", 10e3)
    elif math.isinf(r29):
        return LED1_KNEE + i_leak * R_LED1, 0.0       # nothing else on the rail: all the leakage ends up in LED1
    s = n.solve()
    if float(s.v("V5")) > LED1_KNEE:
        n.V("KNEE", LED1_KNEE).R("R25", "V5", "KNEE", R_LED1)
        s = n.solve()
    return float(s.v("V5")), (float(s.v("G")) if uv_commanded else 0.0)


def mix(rin, vl, vr):
    """Mono mix (DEC 2.3): each sound-board output has 470 ohm in series on the sound board (PM section 2),
    then R5 / R6 1k to AUD_MIX, then the amplifier input to ground. Mid-band (capacitors as shorts)."""
    n = Net().V("L", vl).V("R", vr)
    n.R("RsL", "L", "AUD_L", SFX_OUT_RS).R("R5", "AUD_L", "MIX", R_MIX)
    n.R("RsR", "R", "AUD_R", SFX_OUT_RS).R("R6", "AUD_R", "MIX", R_MIX)
    n.R("Rin", "MIX", "GND", rin)
    s = n.solve()
    return float(s.v("MIX")), float(s.i("R5")), float(s.i("R6"))


def five_volt_budget(lights, pico=PICO_I):
    led1 = (V5_MAX - LED1_VF_MIN) / (R_LED1 * (1 - R_TOL))
    u4 = U4_ICC + 4 * U4_DICC + V5_MAX / 10.1e3 + 3 * (CABLE_LEN * CABLE_PF_PER_M + WS_CIN) * V5_MAX * 800e3
    r29 = V5_MAX / (R29 * (1 - R_TOL))            # the bleeder of revision B.4
    return dict(lights=lights, pico=pico, sfx=SFX_I, u4=u4, led1=led1, r29=r29, total=lights + pico + SFX_I + u4 + led1 + r29)


def twelve_volt(p_audio, eff, lights, pico=PICO_I):
    """Returns (amplifier input amps, regulator input amps, total) on the 12 V rail."""
    b = five_volt_budget(lights, pico)
    reg_eff = REG_EFF_LIGHT if b["total"] < 1.0 else REG_EFF_MIN
    i_reg = b["total"] * V5 / (reg_eff * V12)
    i_amp = p_audio / (eff * V12)
    return i_amp, i_reg, i_amp + i_reg


def trace_width_mm(amps, rise=10.0, oz=1.0):
    """IPC-2221 outer-layer rule: I = 0.048 * dT^0.44 * A^0.725 (A in square mil). ASSUMPTION: formula from memory."""
    area = (amps / (0.048 * rise ** 0.44)) ** (1 / 0.725)
    return area / (1.378 * oz) * 0.0254


# =============================================================================
# 6. THE CHECKS
# =============================================================================
class T00_Solver(unittest.TestCase):
    def test_solver_against_closed_form_answers(self):
        s = Sec("0", "Solver self-tests (exact arithmetic against closed-form answers)")
        sol = Net().V("A", 10).R("r1", "A", "M", 1000).R("r2", "M", "GND", 3000).solve()
        s.chk("divider, 10 V across 1k over 3k", sol.v("M"), "==", Fr(15, 2), "V", "closed form")
        sol = Net().V("A", 5).V("B", 3).R("ra", "A", "N", 1000).R("rb", "B", "N", 2000).R("rc", "N", "GND", 4000).solve()
        s.chk("three-resistor node (Millman)", sol.v("N"), "==",
              (Fr(5, 1000) + Fr(3, 2000)) / (Fr(1, 1000) + Fr(1, 2000) + Fr(1, 4000)), "V", "closed form")
        br = Net().V("A", 10).R("R1", "A", "X", 100).R("R2", "X", "GND", 200).R("R3", "A", "Y", 300).R("R4", "Y", "GND", 400).R("Rg", "X", "Y", 500)
        sol = br.solve()
        vth = 10 * (Fr(200, 300) - Fr(400, 700))
        rth = Fr(100 * 200, 300) + Fr(300 * 400, 700)
        s.chk("unbalanced bridge, current in the middle resistor", sol.i("Rg"), "==", vth / (rth + 500), "A", "Thevenin closed form")
        s.chk("Kirchhoff current sum at bridge node X", sol.out_of("X"), "==", Fr(0), "A", "must be exactly zero")
        sol = Net().V("A", 10).R("R1", "A", "X", 100).R("R2", "X", "GND", 200).R("R3", "A", "Y", 300).R("R4", "Y", "GND", 600).R("Rg", "X", "Y", 500).solve()
        s.chk("balanced bridge, current in the middle resistor", sol.i("Rg"), "==", Fr(0), "A", "closed form")
        sol = Net().I("N", Fr(1, 1000)).R("r", "N", "GND", 4700).solve()
        s.chk("1 mA into 4.7k", sol.v("N"), "==", Fr(47, 10), "V", "closed form")
        sol = Net().V("A", Fr(33, 10)).R("r1", "A", "M", 1000).R("stub", "M", "END", 2200).solve()
        s.chk("open-ended resistor carries no current and its far end follows", sol.v("END"), "==", Fr(33, 10), "V", "closed form")
        try:
            Net().V("A", 1).R("r1", "A", "M", 1000).R("island", "P", "Q", 1000).solve()
            caught = 0
        except FloatingNetwork:
            caught = 1
        s.chk("a floating island is refused, not given a number", caught, "==", 1, "x", "must raise FloatingNetwork")
        tj, _ = junction(25, 10, 1, 1.0, [(25, 1.0), (125, 1.0)])
        s.chk("thermal iteration with flat resistance: 25 C + 10 C/W x 1 W", round(tj, 6), "==", 35.0, "C", "closed form")
        tj, _ = junction(25, 100, 10, 0.1, [(25, 1.0), (125, 2.0)])
        s.chk("thermal iteration reports runaway when the loop gain is 1 or more", 1 if math.isinf(tj) else 0, "==", 1, "x", "loop gain 100 x 100 x 0.1 x 0.01 = 10")
        s.chk("RC edge: time from 3 V toward 0 V to cross 1 V with a 1 ms time constant", round(rc_cross(1e-3, 3, 0, 1), 12), "==", round(1e-3 * math.log(3), 12), "s", "closed form")
        s.chk("RC edge that never reaches its threshold is reported as never", 1 if math.isinf(rc_cross(1e-3, 3, 2, 1)) else 0, "==", 1, "x", "must be infinite")
        sol = Net().V("A", Fr(33, 10)).R("r1", "A", "M", 10000).R("r2", "M", "GND", 10000).solve()
        ok = s.neg("negative control: a deliberately wrong expected answer (3.3 V across 10k over 10k 'should be' 1.0 V)", sol.v("M"), "==", Fr(1), "V", "closed form is 1.65 V",
                   "the comparison rejects a wrong answer")
        self.assertTrue(ok)
        self.assertEqual(s.fails, [])


class T01_SoundLines(unittest.TestCase):
    """Brief item 1: T0/T1/T2/RST between the Pico and the sound board."""

    def test_sound_board_control_lines(self):
        s = Sec("1", "Sound-board control lines T0/T1/T2/RST (R1-R4 10k to +3V3 at the Pico pin, R19-R22 1k in series)")
        s.text("The sound board's 100k pull-up is run to 3.3 V and to 5 V, as the brief asks. parts_mechanical.md says the schematic")
        s.text("shows it on the chip's own I/O rail (1.8 to 3.6 V), so the 5 V rows are a deliberately pessimistic bracket.")
        lim_low = "TASK; RP2040 T646 VIL"
        lim_high = "TASK; RP2040 T646 VIH"
        lim_pin = "RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V)"
        lows, highs, pins, sinks = [], [], [], []

        def pin_chk(qty, vpin, note):
            # A pin at or below its own 3.3 V rail is 9.1 % under 3.63 V by definition: mark those as part-rating margins.
            s.chk(qty, vpin, "<=", RP_IOVDD_ABS, "V", lim_pin, note, nat=vpin <= V33 + 0.01)
            pins.append(vpin)

        for vp in (3.3, 5.0):
            tag = f"[pull-up {vp:g} V]"
            vs, vpin, ip = tline("revB", "low", vp)
            s.chk(f"Pico drives LOW: sound-board pin {tag}", vs, "<=", 0.8, "V", lim_low, f"Pico pin {eng(vpin, 'V')}")
            s.chk(f"Pico drives LOW: current the Pico pin sinks {tag}", -ip, "<=", RP_DRIVE, "A", "RP2040 T635/T646 (default 4 mA drive)")
            lows.append(vs)
            sinks.append(-ip)
            vs, vpin, ip = tline("revB", "high", vp)
            s.chk(f"Pico drives HIGH: sound-board pin {tag}", vs, ">=", 2.0, "V", lim_high)
            pin_chk(f"Pico drives HIGH: Pico pin {tag}", vpin, f"pin {'sources' if ip >= 0 else 'sinks'} {eng(abs(ip), 'A')}")
            highs.append(vs)
            for rpd in (RP_RPULL_MIN, RP_RPULL_MAX):
                vs, vpin, ip = tline("revB", "reset", vp, rpd=rpd)
                s.chk(f"Pico in reset, pull-down {rpd / 1e3:g}k: sound-board pin {tag}", vs, ">=", 2.0, "V", lim_high)
                pin_chk(f"Pico in reset, pull-down {rpd / 1e3:g}k: Pico pin {tag}", vpin, f"the pull-down takes {eng(-ip, 'A')}")
                highs.append(vs)
            vs, vpin, _ = tline("revB", "hiz", vp)
            s.chk(f"Pico pin a plain input, no pull: sound-board pin {tag}", vs, ">=", 2.0, "V", lim_high)
            pin_chk(f"Pico pin a plain input, no pull: Pico pin {tag}", vpin,
                    f"{eng(vpin - V33, 'V')} above the 3.3 V rail; {eng((vpin - V33) / R_TRIG_PU, 'A')} flows back into +3V3 through R1")
            highs.append(vs)
            vs, n33 = socket_empty(vp, pressed=False)
            s.chk(f"Pico socket empty, button released: sound-board pin {tag}", vs, ">=", 2.0, "V", lim_high,
                  f"the +3V3 net is not powered: it floats up to {eng(n33, 'V')} through the pull-ups (TP3 and J9 pin 1 will show it)")
            highs.append(vs)

        # The sound chip's own thresholds (stricter than 2.0 V for HIGH when its I/O rail is 3.3 V).
        vih = SFX_VIH_FRAC * SFX_IOVDD
        src = "VS1000 3.12 (0.7 x IOVDD); IOVDD 3.3 V ASSUME"
        s.chk("Pico drives LOW: sound-board pin against the sound chip's own LOW threshold at its lowest allowed I/O rail (0.3 x 1.8 V)",
              max(lows), "<=", SFX_VIL_FRAC * SFX_IOVDD_MIN, "V", "VS1000 3.12, 3.2")
        for label, mode, rpd in (("Pico drives HIGH", "high", None),
                                 ("Pico in reset, pull-down 50k", "reset", RP_RPULL_MIN),
                                 ("Pico in reset, pull-down 80k", "reset", RP_RPULL_MAX),
                                 ("Pico pin a plain input", "hiz", None)):
            vs, _, _ = tline("revB", mode, SFX_IOVDD, rpd=rpd)
            s.chk(f"{label}: sound-board pin against the sound chip's own HIGH threshold", vs, ">=", vih, "V", src)
        # Tolerance corner for the weakest HIGH: Pico in reset.
        corner = dict(v33=V33 * (1 - V33_TOL), r1=R_TRIG_PU * (1 + R_TOL), r19=R_TRIG_SER * (1 + R_TOL),
                      rint=SFX_RPU * (1 + SFX_RPU_TOL), rpd=RP_RPULL_MIN, leak=-1e-6)
        vs_corner, _, _ = tline("revB", "reset", SFX_IOVDD, **corner)
        s.chk("Pico in reset, worst corner (3V3 -3 %, R1 +tol, pull-down 50k, 1 uA leakage each pin): sound-board pin", vs_corner, ">=", 2.0, "V", lim_high)
        s.chk("Pico in reset, worst corner: sound-board pin against the sound chip's own HIGH threshold", vs_corner, ">=", vih, "V", src)
        vs36, _, _ = tline("revB", "reset", SFX_IOVDD_MAX, **corner)
        s.info("Pico in reset, worst corner, if the sound chip's I/O rail were at its 3.6 V maximum: sound-board pin", vs36, "V", "VS1000 3.1, 3.12", ">=", SFX_VIH_FRAC * SFX_IOVDD_MAX,
               "beyond the envelope: the I/O rail is expected near 3.3 V")
        vs47, _, _ = tline("revB", "reset", SFX_IOVDD, r1=4.7e3, rpd=RP_RPULL_MIN)
        _, _, ip47 = tline("revB", "low", SFX_IOVDD, r1=4.7e3)
        s.info("what-if: R1-R4 = 4.7k instead of 10k, Pico in reset, pull-down 50k: sound-board pin", vs47, "V", "ASSUME (a suggestion, not the design)", ">=", vih,
               f"the Pico would then sink {eng(-ip47, 'A')} per line when LOW")
        # Pico 2 (RP2350): its reset pull-down can be as strong as 36k (DEC section 3, PM section 8).
        src2 = "VS1000 3.12 (0.7 x IOVDD); DEC s3 / PM s8 (Pico 2 pull-down 36k to 113k)"
        vs_p2, _, _ = tline("revB", "reset", SFX_IOVDD, rpd=P2_RPD_MIN)
        s.chk("Pico 2 in reset, pull-down 36k: sound-board pin", vs_p2, ">=", 2.0, "V", lim_high)
        s.chk("Pico 2 in reset, pull-down 36k: sound-board pin against the sound chip's own HIGH threshold", vs_p2, ">=", vih, "V", src2)
        vs_p2c, _, _ = tline("revB", "reset", SFX_IOVDD, **dict(corner, rpd=P2_RPD_MIN))
        s.chk("Pico 2 in reset, worst corner (3V3 -3 %, R1 +tol, pull-down 36k, 1 uA leakage each pin): sound-board pin against the sound chip's own HIGH threshold",
              vs_p2c, ">=", vih, "V", src2)
        vs_p247, _, _ = tline("revB", "reset", SFX_IOVDD, **dict(corner, rpd=P2_RPD_MIN, r1=4.7e3 * (1 + R_TOL)))
        s.info("what-if: R1-R4 = 4.7k, Pico 2 in reset, same worst corner: sound-board pin", vs_p247, "V", "ASSUME (a suggestion, not the design)", ">=", vih)
        # Highest voltage a Pico pin can see: plain input, pull-up to the top of the 5 V rail, tolerance corner.
        v33hi = V33 * (1 + V33_TOL)
        _, vpin_c, _ = tline("revB", "hiz", V5_MAX, v33=v33hi, r1=R_TRIG_PU * (1 + R_TOL), r19=R_TRIG_SER * (1 - R_TOL),
                             rint=SFX_RPU * (1 - SFX_RPU_TOL), leak=1e-6)
        s.info("highest Pico pin voltage at the tolerance corner (plain input, pull-up to 5.2 V, 3V3 at +3 %)", vpin_c, "V", lim_pin, "<=", RP_IOVDD_ABS,
               f"the 3.3 V rail is itself at {v33hi:.2f} V in this corner")
        s.chk("plain input, pull-up to 5.2 V, tolerance corner: Pico pin above its own supply rail", vpin_c - v33hi, "<=", RP_VIH_MAX_OVER, "V", "RP2040 T646 (VIH max = IOVDD + 0.3 V)")
        s.chk("plain input, pull-up to 5.2 V, tolerance corner: Pico pin above its rail, against the absolute maximum", vpin_c - v33hi, "<=", RP_PIN_ABS_OVER, "V", "RP2040 T643 (IOVDD + 0.5 V)")
        _, vpin36, _ = tline("revB", "hiz", SFX_IOVDD_MAX)
        s.info("realistic worst case: plain input, pull-up to the sound chip's 3.6 V maximum I/O rail: Pico pin", vpin36, "V", lim_pin, "<=", RP_IOVDD_ABS)
        vs_held, n33 = socket_empty(SFX_IOVDD, pressed=True)
        s.info("Pico socket empty AND visitor button held: sound-board pin", vs_held, "V", src, ">=", vih,
               f"sneak path R1-R4 -> +3V3 net -> R26 -> button -> ground; +3V3 net at {eng(n33, 'V')}. The level is undefined: sounds may trigger. Bench nuisance only")

        # ---- negative control: the OLD arrangement ----------------------------------
        s.text("Negative control: OLD arrangement = 10k in series, plus a 10k pull-up on the sound-board side of it.")
        s.text("The brief does not say which rail that old pull-up went to, so both are run (assumption).")
        broke, old_lows = [], []
        for vup in (3.3, 5.0):
            for vp in (3.3, 5.0):
                vs, _, _ = tline("old", "low", vp, v_old_pullup=vup)
                old_lows.append(vs)
                broke.append(s.neg(f"OLD, Pico drives LOW: sound-board pin [old pull-up to {vup:g} V, sound-board pull-up {vp:g} V]",
                                   vs, "<=", 0.8, "V", lim_low, "the two 10k resistors form a divider, so a LOW never arrives"))
        _, vpin_old, _ = tline("old", "hiz", 5.0, v_old_pullup=5.0)
        s.info("OLD, old pull-up to 5 V, Pico pin a plain input: Pico pin", vpin_old, "V", lim_pin, "<=", RP_IOVDD_ABS,
               "a second limit the old arrangement breaks, if its pull-up was on 5 V")
        vs, _, _ = tline("old", "reset", 3.3, rpd=RP_RPULL_MIN)
        s.info("OLD, old pull-up to 3.3 V, Pico in reset, pull-down 50k: sound-board pin", vs, "V", lim_high, ">=", 2.0,
               "the HIGH side of the old arrangement was fine; the LOW side was the fault")
        s.conclude(f"revision B at nominal values: every LOW is {eng(max(lows), 'V')} or less, every HIGH is {eng(min(highs), 'V')} or more, "
                   f"no Pico pin goes above {eng(max(pins), 'V')}, and a pin sinks {eng(max(sinks), 'A')} at most.")
        s.conclude(f"while the Pico is in reset the lines sit at {vs_corner:.2f} V in the worst corner: "
                   f"{(vs_corner - vih) / vih * 100:.0f} % above the sound chip's own {vih:.2f} V threshold. Enough, but not generous.")
        s.conclude(f"a Pico 2 pulls down harder (as low as 36k): {vs_p2c:.2f} V in the same corner, only {(vs_p2c - vih) / vih * 100:.0f} % above that threshold. "
                   f"With R1-R4 at 4.7k it would be {vs_p247:.2f} V.")
        s.conclude(f"old arrangement: a commanded LOW stays at {min(old_lows):.2f} V or more, above the 0.8 V limit, with either pull-up rail.")
        s.conclude("firmware: pull these lines LOW or release them (make the pin an input). Adafruit says the triggers are for switches to ground, not driven levels.")
        self.assertTrue(all(broke), "the old arrangement must break the LOW limit in every variant")
        self.assertEqual(s.fails, [])


class T02_Button(unittest.TestCase):
    """Brief item 2 as changed by revisions B.1 and B.2: visitor button on GP14."""

    def test_visitor_button_input(self):
        s = Sec("2", "Visitor button GP14 (R26 10k BTN_EXT to +3V3, R27 2.2k BTN_EXT to GP14, C4 100 nF, D5 BAT85 GP14 to +3V3)")
        src_l = "RP2040 T646 and RP2350 (PM s8): VIL 0.8 V"
        src_h = "RP2040 T646 and RP2350 (PM s8): VIH 2.0 V"
        pess = P2_E9_LEAK + D5_IR_BUDGET          # current into GP14 in the pessimistic Pico 2 model
        margins = []

        def level(**kw):
            return float(button(True, **kw).solve().v("BTN_IN"))

        def low(qty, v, note=""):
            s.chk(qty, v, "<=", RP_VIL, "V", src_l, note)
            margins.append((RP_VIL - v) / RP_VIL)

        s.text("Pessimistic Pico 2 model: internal pull-up at its strongest (32k), a constant 120 uA of erratum current (RP2350-E9) and 20 uA of D5 leakage, all into GP14.")
        s.text("In reality the erratum current flows only between 0.8 and 2.0 V, so the 'realistic' lines leave it out and use D5's 2 uA datasheet maximum.")
        v = float(button(False, leak=-RP_IIN).solve().v("BTN_IN"))
        s.chk("released: level at GP14 (1 uA leakage)", v, ">=", RP_VIH, "V", src_h)
        margins.append((v - RP_VIH) / RP_VIH)
        low("pressed, original Pico, perfect contact, no internal pull-up, 21 uA leakage: level at GP14", level(leak=RP_IIN + D5_IR_BUDGET))
        corner = dict(v33=V33 * (1 + V33_TOL), r26=R26 * (1 - R_TOL), r27=R27 * (1 + R_TOL), r_contact=BUTTON_R)
        low("pressed, original Pico, 100 ohm of cable and contact, internal pull-up 50k, worst corner: level at GP14",
            level(rpu_int=RP_RPULL_MIN, leak=RP_IIN + D5_IR_BUDGET, **corner))
        low("pressed, Pico 2 pessimistic model, perfect contact, nominal parts: level at GP14", level(rpu_int=P2_RPU_MIN, leak=pess))
        sol = button(True, rpu_int=P2_RPU_MIN, leak=pess, r_contact=BUTTON_R).solve()
        low("pressed, Pico 2 pessimistic model, 100 ohm of cable and contact: level at GP14", float(sol.v("BTN_IN")),
            f"current through the contact {eng(abs(float(sol.i('Rc'))), 'A')}")
        v_pess = level(rpu_int=P2_RPU_MIN, leak=pess, **corner)
        low("pressed, Pico 2 pessimistic model, 100 ohm, worst corner (3V3 +3 %, R26 -tol, R27 +tol): level at GP14", v_pess)
        v_real = level(rpu_int=P2_RPU_MIN, leak=D5_IR_25, **corner)
        s.info("pressed, Pico 2 REALISTIC settled level (no erratum current below 0.8 V, pull-up 32k, 2 uA, 100 ohm, worst corner)", v_real, "V", src_l, "<=", RP_VIL,
               "the pessimistic level is under 0.8 V, so the pin cannot hang in the 0.8 to 2.0 V band: it falls through it and settles here")
        s.chk("resistance that makes this LOW (R27 +tol plus 100 ohm) against the Pico 2 erratum's 8.2k rule", R27 * (1 + R_TOL) + BUTTON_R, "<=", P2_E9_RMAX, "ohm",
              "DEC s3 / PM s8 (8.2k or less)")
        i_brk = largest(lambda i: level(rpu_int=P2_RPU_MIN, leak=i + D5_IR_BUDGET, **corner) <= RP_VIL, 0.0, 5e-3)
        s.info("erratum current at which the worst-corner pressed level would reach 0.8 V", i_brk, "A", "derived", ">=", P2_E9_LEAK,
               "the datasheet's 120 uA is a typical figure, not a maximum: this is the room above it")
        r_max = largest(lambda r: level(rpu_int=P2_RPU_MIN, leak=pess, r_contact=r) <= RP_VIL, 0.0, 20e3)
        s.info("largest cable + contact resistance that still reads LOW in the pessimistic model (nominal parts)", r_max, "ohm", "derived")
        s.info("steady current through the pressed button contact", V33 / R26 + V33 / (P2_RPU_MIN + R27), "A", "derived",
               note="a small 'wetting' current: prefer a button with gold-plated or sealed contacts")
        ok1 = s.neg("negative control: R27 = 4.7k (revision B.1), Pico 2 pessimistic model, 100 ohm: level at GP14",
                    level(r27=R27_B1, rpu_int=P2_RPU_MIN, leak=pess, r_contact=BUTTON_R), "<=", RP_VIL, "V", src_l, "why B.2 went to 2.2k")

        # ---- time constants against the firmware's debounce time -------------------------
        def t_press(c4):
            tau = c4 * (1 + C4_TOL) * (R27 * (1 + R_TOL) + par(BUTTON_R, R26))      # slowest: no internal pull-up helping
            return tau, rc_cross(tau, V33 * (1 + V33_TOL), v_pess, RP_VIL)

        tau_p, tp = t_press(C4)
        tau_r = C4 * (1 + C4_TOL) * (R26 + R27) * (1 + R_TOL)
        tr = rc_cross(tau_r, 0.0, V33 * (1 - V33_TOL), RP_VIH)
        src_t = "TASK (firmware debounce 40 ms; the code was not read)"
        s.info("time constant on press (C4 +20 % through R27 + 100 ohm)", tau_p, "s", "DEC 2.7 values")
        s.info("time constant on release (C4 +20 % through R26 + R27)", tau_r, "s", "DEC 2.7 values")
        s.chk("time from contact closing to GP14 below 0.8 V (heading for the pessimistic level)", tp, "<=", DEBOUNCE, "s", src_t)
        s.chk("time from contact opening to GP14 above 2.0 V", tr, "<=", DEBOUNCE, "s", src_t)
        s.note("both are far shorter than the debounce time, so C4 filters interference without eating into it. Contact bounce is the code's job.")
        ok2 = s.neg("negative control: C4 fitted as 10 uF instead of 100 nF: time from contact closing to GP14 below 0.8 V", t_press(10e-6)[1], "<=", DEBOUNCE, "s", src_t)

        # ---- a wrong voltage on J4 pin 4, Pico powered --------------------------------------
        def fault(vext, fitted=True):
            """Upper bounds: (GP14 above the 3.3 V rail, current pushed into the rail, R27 watts, D5 amps)."""
            v33, r27 = V33 * (1 - V33_TOL), R27 * (1 - R_TOL)
            i26 = (vext - v33) / (R26 * (1 - R_TOL))
            if not fitted:
                return vext - v33, i26, 0.0, 0.0             # nothing clamps: the pin follows the wire
            i27 = (vext - v33) / r27                         # the diode's own drop is not subtracted: upper bound
            return d5_vf_max(i27), i27 + i26, i27 ** 2 * r27, i27

        src_pin = "DEC s3 (pin max = 3.3 V rail + 0.5 V); BAT85 VF max table"
        res = {}
        s.text("Wrong voltage on the button wire with the Pico powered. D5 passes it to the 3.3 V rail; the pin sits one BAT85 drop above the rail.")
        for label, vext in (("5 V (rail at 5.2 V)", V5_MAX), ("12 V (supply +5 %)", V12 * (1 + SUPPLY_TOL))):
            over, i_rail, p27, i_d = res[label] = fault(vext, D5_FITTED)
            s.chk(f"{label} on J4 pin 4: GP14 above the 3.3 V rail (BAT85 maximum drop at the next table current)", over, "<=", RP_PIN_ABS_OVER, "V", src_pin,
                  f"D5 carries {eng(i_d, 'A')} at most")
            s.chk(f"{label} on J4 pin 4: current pushed into the 3.3 V rail (through D5 and R26)", i_rail, "<=", PICO_I33_MIN, "A", "TASK / ASSUME (the Pico itself draws 15 mA or more)",
                  "if the Pico drew less than this, the rail would be lifted")
            s.chk(f"{label} on J4 pin 4: heat in R27", p27, "<=", R_WATT, "W", "DEC s2 (0.25 W resistors)")
        s.chk("12 V on J4 pin 4: D5 current against its rating", res["12 V (supply +5 %)"][3], "<=", D5_IF, "A", "BAT85 abs max IF 200 mA")
        over24, i24, p24, _ = fault(V24 * (1 + SUPPLY_TOL))
        s.info("24 V (+5 %) on J4 pin 4: GP14 above the 3.3 V rail", over24, "V", src_pin, "<=", RP_PIN_ABS_OVER, "no margin left: the current is past the table's 10 mA row")
        s.info("24 V (+5 %) on J4 pin 4: current pushed into the 3.3 V rail", i24, "A", "TASK / ASSUME (15 mA)", "<=", PICO_I33_MIN)
        s.info("24 V (+5 %) on J4 pin 4: heat in R27", p24, "W", "DEC s2 (0.25 W resistors)", "<=", R_WATT)
        ok3 = s.neg("negative control: D5 left out, 5 V on J4 pin 4: GP14 above the 3.3 V rail", fault(V5_MAX, False)[0], "<=", RP_PIN_ABS_OVER, "V", src_pin,
                    "this is the fault D5 is there for")
        s.note("on the B.3 plug the button wire (pin 4) sits next to ground (pin 3), not next to +5V (pin 1): a slipped wire now reads as a pressed button.")
        s.note("with the Pico UNPOWERED the same fault feeds the dead 3.3 V rail through D5 and R26 (at most the currents above). How far the rail rises is in no datasheet: not computed.")
        s.conclude(f"released reads HIGH and pressed reads LOW with at least {min(margins) * 100:.0f} % margin, even on a Pico 2 with the erratum, 100 ohm in the cable and worst-case parts "
                   f"({v_pess:.2f} V pessimistic, {v_real:.2f} V realistic, limit 0.8 V).")
        s.conclude(f"5 V or 12 V on the button wire: GP14 stays {res['5 V (rail at 5.2 V)'][0]:.2f} V / {res['12 V (supply +5 %)'][0]:.2f} V above the rail (limit 0.5 V), "
                   f"{eng(res['12 V (supply +5 %)'][1], 'A')} at most goes into the 3.3 V rail, R27 stays cool.")
        s.conclude(f"24 V there is at the edge: {over24:.2f} V above the rail and {eng(p24, 'W')} in R27. Not a designed-for case.")
        self.assertTrue(ok1 and ok2 and ok3)
        self.assertEqual(s.fails, [])


class T03_LevelShifter(unittest.TestCase):
    """Brief item 3: 74AHCT125. Revision B.3: R14 to R17 are 4.7k."""

    def test_level_shifter(self):
        s = Sec("3", "Level shifter U4 74AHCT125 (R14-R17 4.7k pull-downs on the inputs, R10-R12 330 ohm on the ring outputs)")
        rpd_lo, rpd_hi = R_U4_PD * (1 - R_TOL), R_U4_PD * (1 + R_TOL)
        s.chk("input HIGH from the Pico, datasheet-minimum output voltage", RP_VOH_MIN, ">=", U4_VIH, "V", "AHCT125 5.2 VIH; RP2040 T646 VOH")
        v = float(Net().V("V33", V33 * (1 - V33_TOL)).R("Rout", "V33", "A", RP_ROUT_HIGH).R("R14", "A", "GND", rpd_lo).I("A", -U4_II).solve().v("A"))
        s.chk("input HIGH from the Pico, solved with the 4.7k pull-down as load (3V3 -3 %, R -tol)", v, ">=", U4_VIH, "V", "AHCT125 5.2 VIH")
        i_high = V33 * (1 + V33_TOL) / rpd_lo
        s.chk("current one Pico pin sources when HIGH into its pull-down (3V3 +3 %, R -tol, pin resistance ignored)", i_high, "<=", PIN_HIGH_MAX, "A", "TASK (under 1 mA)",
              f"all four together {eng(4 * i_high, 'A')}")
        ok_i = s.neg("negative control: 3.3k pull-downs instead of 4.7k: current one Pico pin sources when HIGH", V33 * (1 + V33_TOL) / (3.3e3 * (1 - R_TOL)), "<=", PIN_HIGH_MAX, "A",
                     "TASK (under 1 mA)", "a deliberately wrong value: much lower than 4.7k costs pin current")
        out_m = []
        for vcc in (V5_MIN, V5, V5_MAX):
            vout = vcc - U4_VOH_DROP_50UA - R_RING * 1e-6
            s.chk(f"output HIGH at the ring's data input, rail {vcc:g} V", vout, ">=", WS_VIH_FRAC * vcc, "V", "WS2812B VIH 0.7 x VDD; AHCT125 5.4 VOH")
            out_m.append((vout - WS_VIH_FRAC * vcc) / (WS_VIH_FRAC * vcc))
        s.chk("output LOW at the ring's data input", U4_VOL_50UA + R_RING * 1e-6, "<=", WS_VIL_FRAC * V5_MIN, "V", "WS2812B VIL 0.3 x VDD; AHCT125 5.4 VOL")
        neg_ok = s.neg("negative control: 3.3 V Pico pin wired straight to a ring (no level shifter)", V33, ">=", WS_VIH_FRAC * V5, "V", "WS2812B VIH 0.7 x VDD",
                       "this is why U4 is there")
        # ---- input level while the Pico is not driving ----------------------------------------
        leak = U4_II + RP_IIN
        v_reset = leak * par(rpd_hi, P2_RPD_MAX)
        s.chk("input level during Pico reset (4.7k and the weakest internal pull-down together, 2 uA total leakage)", v_reset, "<=", U4_VIL, "V", "AHCT125 5.2 VIL")
        s.chk("input level with the Pico socket empty (4.7k and 1 uA leakage)", U4_II * rpd_hi, "<=", U4_VIL, "V", "AHCT125 5.2 VIL")
        s.text("Pico 2 erratum RP2350-E9 (A2 chips): a pin left as an input can source about 120 uA while it is between 0.8 and 2.0 V. Pessimistic model: 120 uA all the time.")
        v_e9 = (P2_E9_LEAK + U4_II) * rpd_hi
        s.chk("Pico 2 pessimistic model: 120 uA of erratum current (+1 uA) through 4.7k +tol: level at the level shifter's input", v_e9, "<=", U4_VIL, "V",
              "AHCT125 5.2 VIL 0.8 V; DEC s3 / PM s8 (120 uA)", "this is what keeps the UV switch and the ring data OFF")
        s.chk("pull-down value (+tol) against the erratum's 8.2k rule", rpd_hi, "<=", P2_E9_RMAX, "ohm", "DEC s3 / PM s8 (8.2k or less)")
        s.info("erratum current at which the input would reach 0.8 V", U4_VIL / rpd_hi - U4_II, "A", "derived", ">=", P2_E9_LEAK,
               "the datasheet's 120 uA is a typical figure, not a maximum: this is the room above it")
        ok_e9 = s.neg("negative control: R14-R17 = 10k (revision B.2), same 120 uA: level at the level shifter's input", (P2_E9_LEAK + U4_II) * R_U4_PD_B2 * (1 + R_TOL), "<=", U4_VIL, "V",
                      "AHCT125 5.2 VIL 0.8 V", "why B.3 went to 4.7k")
        s.info("realistic: current the 4.7k pull-down sinks at 1.3 V, where a typical chip's erratum current peaks at about 115 uA", P2_E9_VPEAK / rpd_hi, "A",
               "PM s8 (curve reading)", ">=", P2_E9_PEAK_TYP, "more than the pin can source, so the level cannot stay there")
        s.info("realistic settled level (no erratum current below 0.8 V; 2 uA leakage)", leak * rpd_hi, "V", "AHCT125 5.2 VIL", "<=", U4_VIL)
        n = Net().V("V33", V33 * (1 + V33_TOL)).R("Rpu", "V33", "A", RP_RPULL_MIN).R("R14", "A", "GND", rpd_hi).I("A", leak)
        s.chk("input level if firmware wrongly turned on the original Pico's internal pull-up (50k, worst corner)", float(n.solve().v("A")), "<=", U4_VIL, "V", "AHCT125 5.2 VIL")
        n = Net().V("V33", V33 * (1 + V33_TOL)).R("Rpu", "V33", "A", P2_RPU_MIN).R("R14", "A", "GND", rpd_hi).I("A", leak)
        s.chk("input level if firmware wrongly turned on a Pico 2's internal pull-up (32k, worst corner)", float(n.solve().v("A")), "<=", U4_VIL, "V", "AHCT125 5.2 VIL; DEC s3 (32k)")
        n = Net().V("V33", V33 * (1 + V33_TOL)).R("Rpu", "V33", "A", P2_RPU_MIN).R("R14", "A", "GND", rpd_hi).I("A", leak + P2_E9_LEAK)
        s.info("two things wrong at once: Pico 2 pull-up on by mistake AND a constant 120 uA of erratum current", float(n.solve().v("A")), "V", "AHCT125 5.2 VIL", "<=", U4_VIL,
               "needs a firmware error on an A2 chip; the realistic erratum current is zero at this level")
        s.info("for comparison: the internal pull-down alone (113k, 2 uA), if R14-R17 were left out", leak * P2_RPD_MAX, "V", "AHCT125 5.2 VIL", "<=", U4_VIL,
               "the internal pull-down exists only while the Pico is powered and, on an A2 Pico 2, cannot beat the erratum current")
        # ---- shorted ring data line ------------------------------------------------------------
        i_short = V5_MAX / (R_RING * (1 - R_TOL))
        s.chk("current in one 330 ohm resistor with that ring's data line shorted to ground", i_short, "<=", U4_IO_ABS, "A", "AHCT125 5.1 (continuous output current)",
              "upper bound: output resistance taken as zero")
        s.chk("power in that 330 ohm resistor", i_short ** 2 * R_RING * (1 - R_TOL), "<=", R_WATT, "W", "DEC s2 (0.25 W resistors)")
        s.info("shorted ring data line: that current against the 8 mA the output is specified for", i_short, "A", "AHCT125 5.2 IOH", "<=", U4_IO_REC,
               "over the specified drive, under the absolute maximum: the output sags but is not damaged")
        s.conclude(f"3.3 V in is read as HIGH with {(RP_VOH_MIN - U4_VIH) / U4_VIH * 100:.0f} % margin on datasheet minimums; "
                   f"the output clears the ring's threshold by {min(out_m) * 100:.0f} % or more. Straight 3.3 V drive would not.")
        s.conclude(f"with 4.7k the inputs stay LOW even against a constant 120 uA from a Pico 2: {v_e9:.2f} V against 0.8 V "
                   f"({(U4_VIL - v_e9) / U4_VIL * 100:.0f} % margin). With 10k it would be {(P2_E9_LEAK + U4_II) * R_U4_PD_B2 * (1 + R_TOL):.2f} V.")
        s.conclude(f"a Pico pin driving HIGH sources {eng(i_high, 'A')} into its pull-down, under the 1 mA asked for; a shorted data line draws {eng(i_short, 'A')}, inside the 25 mA rating.")
        self.assertTrue(neg_ok and ok_i and ok_e9)
        self.assertEqual(s.fails, [])


def guard_cases(s, ref, zref, rref, amps):
    """Shared body of sections 4 (Q1) and 5 (Q3): the four input cases and the heat at the stated current."""
    src_vgs = "IRF4905 abs max VGS +/-20 V"
    out = {}
    for vin in (12.0, 24.0):
        g = guard(vin)
        out[vin] = g
        tag = f"+{vin:g} V in"
        s.chk(f"{tag}: gate-source voltage, largest magnitude", g["vgs_max"], "<=", PF_VGS, "V", src_vgs,
              f"clamped by {zref}" if vin > 20 else "supply +5 %")
        s.chk(f"{tag}: gate drive, strict datasheet bound, against the highest threshold (is the FET ON?)", g["vgs_min_strict"], ">=", PF_VTH_MAX, "V",
              "IRF4905 VGS(th) max 4 V; BZX55 does not conduct below 9.1 V", "ON")
        s.info(f"{tag}: expected gate drive against the 10 V at which on-resistance is specified", g["vgs_min_expect"], "V",
               "IRF4905 RDS(on) test condition; zener knee ASSUME", ">=", PF_RDS_VGS)
        s.info(f"{tag}: {zref} current", g["iz"], "A", f"derived (zener at 11.4 V, supply +5 %, {rref} -tol)")
        s.chk(f"{tag}: {zref} power", g["pz"], "<=", ZENER_P, "W", "BZX55 Ptot 0.5 W")
        s.chk(f"{tag}: {rref} power", g["pr"], "<=", R_WATT, "W", "DEC s2 (0.25 W resistors)")
    tj25, p25 = junction(T_ROOM, PF_RTH, amps, PF_RDS, PF_K)
    tj40, _ = junction(T_CASE, PF_RTH, amps, PF_RDS, PF_K)
    s.info(f"+12 V or +24 V in: voltage drop across {ref} at {amps:g} A (warmed up, 25 C room)", p25 / amps, "V", "IRF4905 RDS(on) 0.02 ohm, Fig. 4")
    s.info(f"+12 V or +24 V in: dissipation in {ref} at {amps:g} A", p25, "W", "IRF4905 RDS(on) 0.02 ohm, Fig. 4")
    s.chk(f"+12 V or +24 V in: {ref} junction temperature at {amps:g} A, free air, 25 C", tj25, "<=", PF_TJ, "C", "IRF4905 TJ max, RthJA 62 C/W")
    s.chk(f"+12 V or +24 V in: {ref} junction temperature at {amps:g} A, inside the case at 40 C", tj40, "<=", PF_TJ, "C", "IRF4905 TJ max; 40 C ASSUME")
    for vin in (-12.0, -24.0):
        g = guard(vin)
        out[vin] = g
        tag = f"{vin:g} V in (reversed)"
        s.chk(f"{tag}: gate drive toward ON against the lowest threshold (is the FET OFF?)", g["drive"], "<=", PF_VTH_MIN, "V", "IRF4905 VGS(th) min 2 V", "OFF")
        s.chk(f"{tag}: gate-source voltage, largest magnitude (the zener's forward drop)", g["vgs_pos_max"], "<=", PF_VGS, "V", src_vgs)
        s.chk(f"{tag}: drain-source voltage the FET blocks (supply +5 %)", g["vds"], "<=", PF_VDS, "V", "IRF4905 V(BR)DSS 55 V")
    s.note(f"reversed input: the rail and the gate both stay at 0 V, so {zref} and {rref} carry no current and dissipate nothing.")
    s.info("reversed input: leakage through the blocking FET", PF_IDSS, "A", "IRF4905 IDSS at 55 V, 25 C (250 uA at 150 C)")
    out.update(tj25=tj25, tj40=tj40, p=p25)
    return out


def guard_negative(s, tcase, zref):
    """Negative control for sections 4 and 5: the same model with the zener removed."""
    src_vgs = "IRF4905 abs max VGS +/-20 V"
    g12, g24 = guard(12.0, zener=False), guard(24.0, zener=False)
    s.info(f"without {zref}, +12 V in: gate-source voltage", g12["vgs_max"], "V", src_vgs, "<=", PF_VGS, "12 V alone would have been fine")
    ok = s.neg(f"negative control: {zref} removed, +24 V in: gate-source voltage", g24["vgs_max"], "<=", PF_VGS, "V", src_vgs)
    tcase.assertTrue(ok, "removing the zener must break the gate limit at 24 V")
    tcase.assertTrue(meets(g12["vgs_max"], "<=", PF_VGS), "the control must single out the 24 V case")
    return g24["vgs_max"]


class T04_MainGuard(unittest.TestCase):
    """Brief item 4: Q1 with D1 and R23."""

    def test_main_input_guard_q1(self):
        s = Sec("4", "Main input guard Q1 IRF4905 with D1 (12 V zener) and R23 10k, at +12, +24, -12, -24 V")
        r = guard_cases(s, "Q1", "D1", "R23", 3.0)
        v24 = V24 * (1 + SUPPLY_TOL)
        s.chk("+24 V in: C1 (470 uF) voltage rating, supply +5 %", v24, "<=", C1_V, "V", "DEC 2.1 (35 V capacitor)")
        s.chk("+24 V in: regulator U3 input, supply +5 %", v24, "<=", REG_VIN_MAX, "V", "OKI p7 (36 V max)")
        s.chk("+24 V in: fuse F1 voltage rating, supply +5 %", v24, "<=", FUSE_VMAX, "V", "MFR MF-R300 Vmax 30 V")
        s.chk("+24 V in: DC jack J1 voltage rating, supply +5 %", v24, "<=", JACK_V, "V", "PM 6a (Wurth jack 30 V DC)")
        s.chk("+24 V in: amplifier chip absolute maximum, supply +5 %", v24, "<=", AMP_CHIP_VABS, "V", "TPA3116 abs max 30 V (recommended max 26 V)")
        s.chk("+24 V in, nominal 24.0 V: amplifier board's stated working range", V24, "<=", AMP_BOARD_VMAX, "V", "DEC s3 / PM s5 (5 to 24 V)",
              "ZERO margin. Gated at the nominal voltage because the figure is a working range; see the next line")
        s.info("+24 V in, supply +5 %: against the amplifier board's 24 V", v24, "V", "DEC s3 / PM s5", "<=", AMP_BOARD_VMAX,
               "over the board's stated range; the chip allows 26 V recommended, 30 V absolute; the board's own capacitor ratings are unknown")
        vneg = guard_negative(s, self, "D1")
        s.conclude(f"+12 V and +24 V: Q1 is ON, gate held to {r[24.0]['vgs_max']:.1f} V or less by D1, {eng(r['p'], 'W')} at 3 A, "
                   f"junction {r['tj25']:.0f} C in free air and {r['tj40']:.0f} C inside the case.")
        s.conclude(f"-12 V and -24 V: Q1 is OFF and blocks {r[-24.0]['vds']:.1f} V at most against its 55 V rating; nothing downstream sees the reversed supply.")
        s.conclude(f"without D1 the gate would see {vneg:.1f} V at 24 V in, over the 20 V rating: D1 is doing real work.")
        s.conclude("24 V is exactly the amplifier board's stated limit: no margin there. 'Survives 24 V' rests on the chip's 26 V / 30 V ratings and on capacitors nobody has checked.")
        self.assertEqual(s.fails, [])


class T05_UvGuard(unittest.TestCase):
    """Brief item 5: Q3 with D2 and R24."""

    def test_uv_supply_guard_q3(self):
        s = Sec("5", "UV branch guard Q3 (B.5: on the 12 V input) IRF4905 with D2 (12 V zener) and R24 10k, at +12, +24, -12, -24 V")
        r = guard_cases(s, "Q3", "D2", "R24", 5.0)
        v24 = V24 * (1 + SUPPLY_TOL)
        s.chk("+24 V supply: Q2 drain-source voltage when off, supply +5 %", v24, "<=", NF_VDS, "V", "IRLZ44N V(BR)DSS 55 V")
        s.chk("+24 V supply: D4 reverse voltage when Q2 is on, supply +5 %", v24, "<=", SB560_VRRM, "V", "DEC s3 (SB560 60 V)")
        s.chk("UV current through the J7 DC jack UV OUT (B.5; B.4 had a 17.5 A screw terminal here)", 5.0, "<=", JACK_I, "A",
              "PM 6a-2 (Wurth 694108301002 jack 5 A, J1's jack with a 2.5 mm pin); DEC s3 (5 A)", "ZERO margin: a light over 5 A needs a different socket")
        s.note("B.5: the UV branch is fed from the 12 V input (J1, J1B) through fuse F2 before Q3, ahead of F1 and Q1. The +12/+24/-12/-24 V cases above are that input: sections 17 and 18.")
        vneg = guard_negative(s, self, "D2")
        s.conclude(f"same behaviour as Q1. At 5 A Q3 dissipates {eng(r['p'], 'W')} and reaches {r['tj25']:.0f} C in free air, {r['tj40']:.0f} C at 40 C inside the case.")
        s.conclude(f"without D2 the gate would see {vneg:.1f} V on a 24 V supply, over the 20 V rating.")
        self.assertEqual(s.fails, [])


class T06_UvSwitch(unittest.TestCase):
    """Brief item 6: Q2."""

    def test_uv_switch_q2(self):
        s = Sec("6", "UV switch Q2 IRLZ44N (gate from U4 through R13 100 ohm, R18 10k to ground), 5 A, 1 kHz PWM (the code's rate until 2026-12-17; 25 kHz: section 19)")
        vg_min, vg_nom, vg_max = q2_gate(V5_MIN), q2_gate(V5), q2_gate(V5_MAX, rout=1e-3)
        s.chk("gate voltage when ON, +5V rail at its 4.8 V minimum", vg_min, ">=", 4.0, "V", "IRLZ44N: lowest VGS with a guaranteed RDS(on)",
              "U4 output resistance 87.5 ohm, from its VOH row")
        s.info("gate voltage when ON, +5V rail at 5.0 V", vg_nom, "V", "derived")
        s.chk("gate voltage when ON, +5V rail at its 5.2 V maximum", vg_max, "<=", NF_VGS, "V", "IRLZ44N abs max VGS +/-16 V")
        s.info("on-resistance used for pass/fail (the 4 V row, because the gate can be just under 5 V)", NF_RDS_4V, "ohm", "IRLZ44N static table")
        s.info("on-resistance by straight-line interpolation at the minimum gate voltage", nf_rds_interp(vg_min), "ohm", "ASSUME (interpolation)")
        tj25, p25 = junction(T_ROOM, NF_RTH, 5.0, NF_RDS_4V, NF_K)
        s.info("dissipation at 5 A, 100 % duty, free air 25 C (resistance risen with temperature)", p25, "W", "IRLZ44N RDS(on), Fig. 4")
        s.info("temperature rise at 5 A, 100 % duty, free air", tj25 - T_ROOM, "C", "IRLZ44N RthJA 62 C/W")
        s.chk("junction temperature at 5 A, 100 % duty, free air 25 C", tj25, "<=", NF_TJ, "C", "IRLZ44N TJ max 175 C")
        tj40, p40 = junction(T_CASE, NF_RTH, 5.0, NF_RDS_4V, NF_K)
        s.chk("junction temperature at 5 A, 100 % duty, inside the case at 40 C", tj40, "<=", NF_TJ, "C", "IRLZ44N TJ max; 40 C ASSUME", f"{eng(p40, 'W')}")
        tj50, _ = junction(T_HOT, NF_RTH, 5.0, NF_RDS_4V, NF_K)
        s.info("junction temperature at 5 A, 100 % duty, ambient 50 C", tj50, "C", "IRLZ44N TJ max", "<=", NF_TJ)
        gain = NF_RTH * 25 * NF_RDS_4V * (NF_K[-1][1] - NF_K[-2][1]) / (NF_K[-1][0] - NF_K[-2][0])
        s.info("thermal feedback factor at 5 A (must stay under 1 or the part runs away)", gain, "x", "derived from the Fig. 4 slope", "<=", 1.0)
        # switching loss
        i_on = (V5_MIN - NF_VPLATEAU) / (100 + U4_ROUT_HIGH)
        i_off = NF_VPLATEAU / (100 + U4_ROUT_LOW)
        q_sw = NF_QGD + NF_QGS / 2
        t_on, t_off = q_sw / i_on, q_sw / i_off
        s.info("gate drive current during turn-on (plateau 2.6 V, ASSUME)", i_on, "A", "derived: (4.8 V - 2.6 V) / (R13 + 87.5 ohm)")
        s.info("gate drive current during turn-off", i_off, "A", "derived: 2.6 V / (R13 + 55 ohm)")
        s.info("switching time, turn-on", t_on, "s", "IRLZ44N Qgd 25 nC + half of Qgs 8.6 nC", note=f"turn-off {eng(t_off, 's')}")
        psw = {}
        for vuv in (12.0, 24.0):
            psw[vuv] = 1000 * 0.5 * vuv * 5.0 * (t_on + t_off)
            s.info(f"switching loss at 1 kHz, 5 A, {vuv:g} V supply (upper bound: half V x I x t per edge)", psw[vuv], "W", "derived")
        s.info("gate-drive power at 1 kHz", NF_QG * V5 * 1000, "W", "IRLZ44N Qg 48 nC")
        tj25p, _ = junction(T_ROOM, NF_RTH, 5.0, NF_RDS_4V, NF_K, psw[12.0])
        s.chk("junction temperature, 12 V UV, 5 A, PWM just under 100 % (full conduction plus switching loss), free air 25 C", tj25p, "<=", NF_TJ, "C", "IRLZ44N TJ max")
        tj40p, _ = junction(T_CASE, NF_RTH, 5.0, NF_RDS_4V, NF_K, psw[12.0])
        s.chk("junction temperature, 12 V UV, 5 A, PWM just under 100 %, inside the case at 40 C", tj40p, "<=", NF_TJ, "C", "IRLZ44N TJ max; 40 C ASSUME")
        tj50p, _ = junction(T_HOT, NF_RTH, 5.0, NF_RDS_4V, NF_K, psw[12.0])
        s.info("junction temperature, 12 V UV, 5 A, PWM just under 100 %, ambient 50 C", tj50p, "C", "IRLZ44N TJ max", "<=", NF_TJ)
        tj50p24, _ = junction(T_HOT, NF_RTH, 5.0, NF_RDS_4V, NF_K, psw[24.0])
        s.info("24 V supply (survival case), 5 A, PWM, ambient 50 C", tj50p24, "C", "IRLZ44N TJ max", "<=", NF_TJ)
        cooler = {}
        for amps in (4.0, 3.0, 2.0):
            cooler[amps], _ = junction(T_HOT, NF_RTH, amps, NF_RDS_4V, NF_K, psw[12.0] * amps / 5.0)
            s.info(f"for comparison: {amps:g} A, 12 V, PWM, ambient 50 C", cooler[amps], "C", "IRLZ44N TJ max", "<=", NF_TJ)
        tj_hs, _ = junction(T_HOT, NF_RTH_JC + NF_RTH_CS + 20.0, 5.0, NF_RDS_4V, NF_K, psw[12.0])
        s.info("what-if: a small 20 C/W clip-on heatsink, 5 A, 12 V, PWM, ambient 50 C", tj_hs, "C", "IRLZ44N RthJC 1.4, RthCS 0.5; heatsink ASSUME", "<=", NF_TJ)
        # off level
        v_off = U4_VOL_50UA * 10e3 / 10.1e3 + NF_IGSS * 10e3
        s.chk("gate level while the Pico is in reset (U4 input LOW, output LOW)", v_off, "<=", NF_VTH_MIN, "V", "IRLZ44N VGS(th) min 1 V; AHCT125 VOL")
        s.chk("gate level with U4 unpowered or out of its socket (R18 and gate leakage only)", NF_IGSS * 10e3, "<=", NF_VTH_MIN, "V", "IRLZ44N VGS(th) min, IGSS")
        # negative control
        vg_old = float(Net().V("V33", V33).R("Rs", "V33", "G", 10e3).R("Rpd", "G", "GND", 10e3).solve().v("G"))
        ok = s.neg("negative control: old breadboard gate (3.3 V through 10k with 10k to ground)", vg_old, ">=", 4.0, "V",
                   "IRLZ44N: lowest VGS with a guaranteed RDS(on)")
        s.info("old breadboard gate against the highest threshold (at its threshold a FET passes only 250 uA)", vg_old, "V", "IRLZ44N VGS(th) max 2 V", ">=", NF_VTH_MAX)
        s.note("since 2026-12-17 the code runs the UV PWM at 25 kHz, not 1 kHz. The 1 kHz lines above are kept for the record; the switching "
               "times (6.14) do not depend on the frequency. Everything that grows with the frequency is worked out again in section 19.")
        s.conclude(f"the gate gets {vg_min:.2f} to {vg_max:.2f} V. That can be under the datasheet's 5 V row, so the 0.035 ohm (4 V) figure is used: {eng(p25, 'W')} at 5 A.")
        s.conclude(f"Q2 passes at 5 A but runs HOT with no heatsink: {tj25:.0f} C in 25 C free air, {tj40:.0f} C at 40 C inside the case "
                   f"({tj40p:.0f} C with PWM switching loss on top).")
        s.conclude(f"at 50 C ambient it reaches {tj50p:.0f} C with PWM, over its 175 C limit. A 3 A light would give {cooler[3.0]:.0f} C; "
                   f"a small clip-on heatsink at 5 A gives {tj_hs:.0f} C.")
        s.conclude("the real UV light current is still unknown (decisions.md section 6). Above about 3 A, fit a heatsink on Q2.")
        s.conclude(f"old breadboard drive: {vg_old:.2f} V at the gate, below the 2 V worst-case threshold: the FET may not turn on at all.")
        self.assertTrue(ok)
        self.assertEqual(s.fails, [])


class T07_ClampDiode(unittest.TestCase):
    """Brief item 7: D4."""

    def test_clamp_diode_d4(self):
        s = Sec("7", "Clamp diode D4 SB560 across the UV light")
        v24 = V24 * (1 + SUPPLY_TOL)
        s.chk("reverse voltage when Q2 is on, 24 V supply +5 %", v24, "<=", SB560_VRRM, "V", "SB560 VRRM 60 V")
        s.chk("peak current when Q2 turns off (the light's 5 A) against the diode's average rating", 5.0, "<=", SB560_IF, "A", "SB560 IF(AV) 5.0 A; DEC s3 (5 A light)",
              "ZERO margin as a peak; the diode only conducts between PWM pulses, see the next lines")
        s.chk("the same 5 A peak against the diode's surge rating", 5.0, "<=", SB560_IFSM, "A", "SB560 IFSM 220 A")
        s.info("average diode current if the light were fully inductive at 50 % duty", 2.5, "A", "derived: (1 - duty) x 5 A", "<=", SB560_IF)
        p_ind = 2.5 * SB560_VF
        s.info("diode dissipation in that case", p_ind, "W", "SB560 VF max 0.65 V at 5 A")
        s.info("diode junction temperature in that case, 40 C inside the case", T_CASE + SB560_RTH * p_ind, "C", "SB560 TJ max 150 C, RthJA 25 C/W typical; 40 C ASSUME", "<=", SB560_TJ)
        e = 0.5 * 5e-6 * 25
        i_led = e * 1000 / SB560_VF
        s.info("average diode current for an LED light with 5 uH of wiring (energy per pulse / 0.65 V x 1 kHz)", i_led, "A", "ASSUME (5 uH of cable)", "<=", SB560_IF)
        s.info("heat from reverse leakage while Q2 is on, upper bound (25 mA at 60 V and 100 C, taken at 25.2 V)", SB560_IR_100 * v24, "W", "SB560 IR max at 100 C",
               note="at 25 C the figure is 0.5 mA: 13 mW")
        s.note("at 100 % duty the diode carries no forward current at all.")
        ok = s.neg("negative control: a 1N5819 (1 A) fitted in D4's place: 5 A peak against its average rating", 5.0, "<=", D3_IF, "A", "1N5819 IF(AV) 1 A",
                   "a deliberately wrong part")
        s.conclude(f"60 V rating against {v24:.1f} V. The 5 A peak equals the diode's 5 A average rating, but a UV LED light is nearly resistive, "
                   f"so the real average is about {eng(i_led, 'A')}.")
        self.assertTrue(ok)
        self.assertEqual(s.fails, [])


class T08_FiveVoltBudget(unittest.TestCase):
    """Brief item 8."""

    def test_five_volt_budget(self):
        s = Sec("8", "5 V budget against the 1.5 A regulator (Murata OKI-78SR-5/1.5)")
        b = five_volt_budget(LIGHTS_CAPPED)
        s.info("lights, brightness cap in place", b["lights"], "A", "DEC s3")
        s.info("Pico (through D3)", b["pico"], "A", "ASSUME")
        s.info("sound board", b["sfx"], "A", "ASSUME (VS1000 3.11 sums to 80 mA max)")
        s.info("level shifter U4 (4 inputs at 3.3 V, gate divider, data bursts)", b["u4"], "A", "AHCT125 5.4 delta-ICC 1.5 mA per input; derived")
        s.info("LED1", b["led1"], "A", "derived (LED 1.8 V, rail 5.2 V, R25 -tol)")
        s.info("R29, the bleeder added in revision B.4 (5.2 V across 470 ohm -tol)", b["r29"], "A", "DEC 2.1 (R29 470 ohm)")
        s.chk("R29 dissipation with the rail at its 5.2 V maximum", V5_MAX ** 2 / (R29 * (1 - R_TOL)), "<=", R_WATT, "W", "DEC s2 (0.25 W resistors)")
        s.chk("TOTAL with the brightness cap", b["total"], "<=", REG_IOUT, "A", "OKI p7 (1.5 A)")
        bu = five_volt_budget(LIGHTS_UNCAPPED)
        s.info("TOTAL with the cap removed (information, as the brief asks)", bu["total"], "A", "OKI p7 (1.5 A)", "<=", REG_IOUT)
        bw = five_volt_budget(LIGHTS_UNCAPPED, PICO_W_I)
        s.info("TOTAL with the cap removed and a Pico W at radio peak", bw["total"], "A", "OKI p7 (1.5 A); Pico W ASSUME", "<=", REG_IOUT)
        s.info("regulator's own heat at the capped load", b["total"] * V5 * (1 / REG_EFF_LIGHT - 1), "W", "ASSUME (85 % at light load)")
        s.note(f"the regulator limits its output at {REG_ILIM_MIN} A or more and survives a continuous short (OKI p8). So with the cap removed it does NOT cut out:")
        s.note("it carries on at or just over its 1.5 A rating and runs hotter; the datasheet gives no shutdown temperature.")
        ok = s.neg("negative control: a 1 A regulator (7805 class) in U3's place: TOTAL with the cap removed", bu["total"], "<=", 1.0, "A", "ASSUME (a deliberately wrong part)")
        self.assertTrue(ok)
        s.conclude(f"capped: {eng(b['total'], 'A')} of 1.5 A, {(REG_IOUT - b['total']) / REG_IOUT * 100:.0f} % spare. "
                   f"Cap removed: {eng(bu['total'], 'A')}, inside the rating with almost nothing spare, and {eng(bw['total'], 'A')} (over it) with a Pico W.")
        s.conclude("keep the brightness cap in the code. If it ever goes, fit the 2.5 A Pololu alternative named in parts_mechanical.md.")
        self.assertEqual(s.fails, [])


def audio_cases():
    """The amplifier cases of section 9, one channel in use: (label, speaker ohm, watts out, efficiency, source)."""
    out = []
    for name, rl in (("PC105-8, 8 ohm", 8.0), ("4 ohm speaker", 4.0)):
        p_clean = amp_power(rl)
        out.append((f"{name}: speech or music at normal volume (1/8 of the unclipped power, {p_clean / 8:.2f} W)", rl, p_clean / 8, AMP_EFF_SPEECH, "normal"))
        out.append((f"{name}: sustained full power (10 % distortion, {1.25 * p_clean:.1f} W)", rl, 1.25 * p_clean, AMP_EFF_LOUD, "full"))
    return out


class T09_TwelveVoltBudget(unittest.TestCase):
    """Brief item 9, with the B.2 cases: both speakers, normal volume and sustained full power."""

    def test_twelve_volt_budget_and_fuse(self):
        s = Sec("9", "12 V budget against fuse F1 (Bourns MF-R300: holds 3.00 A at 23 C, 2.49 A at 40 C, 2.31 A at 50 C)")
        s.text("Pass/fail cases: every case with the brightness cap in place. Cap-removed and hard-clipping cases are information.")
        s.text("Amplifier power from the TPA3116 datasheet's equation 2 at 12 V with 0.12 ohm per output transistor; 10 % distortion = 1.25 x the unclipped power.")
        s.text("B.5: the UV light is fed from the same 12 V input but through its own fuse F2, ahead of F1, so its current does NOT pass F1. These figures are F1's load; the input's total is in section 18.")
        hold = {t: FUSE_IHOLD[t] for t in (23, 40, 50)}
        src = {t: f"MFR derating table, {t} C column" for t in hold}
        _, ireg, _ = twelve_volt(0, 1.0, LIGHTS_CAPPED)
        s.info("regulator input current, lights capped (85 % efficient, ASSUME)", ireg, "A", "derived; OKI")
        s.info("waiting for a visitor: amplifier idle (chip figure) + regulator input", AMP_IQ_MAX + ireg, "A", "TPA3116 ICC 35 mA max; derived")
        totals = {}
        for label, rl, watts, eff, kind in audio_cases():
            ia, _, tot = twelve_volt(watts, eff, LIGHTS_CAPPED)
            totals[(rl, kind)] = tot
            s.info(f"{label}: amplifier input current ({eff * 100:.0f} % efficient, ASSUME)", ia, "A", "TPA3116 eq. 2; derived")
            for t in (23, 40, 50):
                s.chk(f"{label}: board + amplifier, fuse at {t} C", tot, "<=", hold[t], "A", src[t])
        # the original brief's cases
        _, _, t3 = twelve_volt(3, AMP_EFF_SPEECH, LIGHTS_CAPPED)
        _, _, t15 = twelve_volt(15, AMP_EFF_LOUD, LIGHTS_CAPPED)
        _, _, t19 = twelve_volt(19, AMP_EFF_LOUD, LIGHTS_CAPPED)
        s.chk("original brief: speech 3 W average + capped lights, fuse at 50 C", t3, "<=", hold[50], "A", src[50])
        s.chk("original brief: 15 W continuous + capped lights, fuse at 50 C", t15, "<=", hold[50], "A", src[50])
        s.chk("original brief: 19 W continuous + capped lights, fuse at 23 C", t19, "<=", hold[23], "A", src[23])
        s.chk("original brief: 19 W continuous + capped lights, fuse at 50 C", t19, "<=", hold[50], "A", src[50])
        # information
        full4 = totals[(4.0, "full")]
        p_max = (hold[50] - ireg) * V12 * AMP_EFF_LOUD
        s.info("largest sustained audio power the fuse holds at 50 C (capped lights)", p_max, "W", "derived")
        _, iregu, u4 = twelve_volt(1.25 * amp_power(4.0), AMP_EFF_LOUD, LIGHTS_UNCAPPED)
        s.info("regulator input current, cap removed", iregu, "A", "derived; OKI p7 gives 0.69 A typ at full load")
        for t in (23, 50):
            s.info(f"4 ohm speaker at sustained full power + cap removed, fuse at {t} C", u4, "A", src[t], "<=", hold[t])
        p_clip = 2 * amp_power(4.0)
        _, _, tclip = twelve_volt(p_clip, AMP_EFF_LOUD, LIGHTS_CAPPED)
        s.info(f"4 ohm speaker driven into hard clipping (square wave, {p_clip:.0f} W) + capped lights, fuse at 23 C", tclip, "A", src[23], "<=", hold[23],
               "abuse case: the fuse may open after a while, which is its job")
        s.info("voltage lost in the fuse at 4 ohm full power (0.08 ohm maximum)", full4 * FUSE_R1MAX, "V", "MFR R1max")
        s.info("heat in the fuse at 4 ohm full power", full4 ** 2 * FUSE_R1MAX, "W", "MFR R1max")
        s.chk("largest steady load (4 ohm full power + cap removed) through the DC jack J1", u4, "<=", JACK_I, "A", "PM 6a (Wurth jack 5 A)")
        s.info("current the fuse may pass for a long time without opening, 23 C, against the jack's rating", FUSE_ITRIP[23], "A", "MFR Itrip; PM 6a (5 A)", "<=", JACK_I,
               "fault case: between 3 A and 6 A the fuse may or may not open. B.5: J1 also carries the UV branch (F2), so only the adapter's own limit protects J1 (section 18)")
        ok = s.neg("negative control: the fuse's 85 C hold current (1.56 A) used by mistake for the 4 ohm full-power case", full4, "<=", FUSE_IHOLD[85], "A",
                   "MFR derating table, 85 C column", "a deliberately wrong figure")
        n8, f8, n4 = totals[(8.0, "normal")], totals[(8.0, "full")], totals[(4.0, "normal")]
        s.conclude(f"normal volume draws {eng(n8, 'A')} (8 ohm) or {eng(n4, 'A')} (4 ohm): under a fifth of what the fuse holds even at 50 C.")
        s.conclude(f"sustained full power: {eng(f8, 'A')} with the 8 ohm PC105-8 ({(hold[50] - f8) / hold[50] * 100:.0f} % under the 50 C hold current); "
                   f"{eng(full4, 'A')} with a 4 ohm speaker, only {(hold[50] - full4) / hold[50] * 100:.0f} % under it at 50 C and {(hold[40] - full4) / hold[40] * 100:.0f} % at 40 C.")
        s.conclude("so the 8 ohm speaker cannot trip F1 with music; a 4 ohm speaker held at full power in a hot box is close to it, and with the brightness cap removed it is over.")
        self.assertTrue(ok)
        self.assertEqual(s.fails, [])


class T10_MonoMix(unittest.TestCase):
    """Brief item 10."""

    def test_mono_mix(self):
        s = Sec("10", "Mono mix R5/R6 1k (plus the sound board's own 470 ohm per output) into the amplifier input")
        cases = [("60k (20 dB gain)", 60e3), ("9k (36 dB gain)", 9e3),
                 ("30k: both amplifier inputs on the mix node, 60k each (JP1 and JP3 both default to MIX)", 30e3),
                 ("4.5k: both amplifier inputs on the mix node, 9k each", 4.5e3)]
        both, single = [], []
        for label, rin in cases:
            g, _, _ = mix(rin, 1, 1)
            both.append(-20 * math.log10(g))
            s.chk(f"level loss, same signal on both channels, into {label}", both[-1], "<=", 3.0, "dB",
                  "ASSUME (3 dB: easily made up with the volume knob); TPA3116 input-impedance table")
            g1, _, _ = mix(rin, 1, 0)
            single.append(-20 * math.log10(g1))
            s.info(f"level loss when the sound is on one channel only, into {label}", single[-1], "dB", "derived")
        _, i5, _ = mix(4.5e3, SFX_FS_VRMS, -SFX_FS_VRMS)
        s.info("worst current one sound-board output must drive (left = minus right, full scale 0.6 V rms)", abs(i5), "A", "VS1000 3.3 full scale; derived")
        _, i5m, _ = mix(4.5e3, SFX_FS_VRMS, SFX_FS_VRMS)
        s.info("current one output drives with the same signal on both channels, into 4.5k", abs(i5m), "A", "derived")
        s.chk("lightest load one sound-board output ever sees (left = minus right)", SFX_OUT_RS + R_MIX, ">=", SFX_LOAD_MIN, "ohm",
              "VS1000 3.3 (30 ohm load); ADA ('headphones of about 30 ohms')")
        n = Net().V("L", 1).V("R", 1).R("RsL", "L", "AUD_L", SFX_OUT_RS).R("R5", "AUD_L", "MIX", 47e3).R("RsR", "R", "AUD_R", SFX_OUT_RS).R("R6", "AUD_R", "MIX", 47e3).R("Rin", "MIX", "GND", 9e3)
        ok = s.neg("negative control: R5 and R6 fitted as 47k instead of 1k: level loss into 9k", -20 * math.log10(float(n.solve().v("MIX"))), "<=", 3.0, "dB",
                   "ASSUME (3 dB)", "a deliberately wrong part value")
        self.assertTrue(ok)
        fc = 1 / (2 * math.pi * SFX_OUT_C * (SFX_OUT_RS + R_MIX + 2 * 4.5e3))
        s.info("bass roll-off corner from the sound board's 10 uF output capacitors into 4.5k", fc, "Hz", "PM s2 (10 uF); derived")
        s.conclude(f"a mono file on both channels loses {min(both):.1f} to {max(both):.1f} dB; a sound on one channel only arrives "
                   f"{min(single):.1f} to {max(single):.1f} dB down, which is what a passive mono mix does.")
        s.conclude(f"the sound board drives {eng(abs(i5), 'A')} at most into {eng(SFX_OUT_RS + R_MIX, 'ohm')} or more: trivial for an output meant for 30 ohm headphones.")
        self.assertEqual(s.fails, [])


class T11_Led1AndD3(unittest.TestCase):
    """Brief item 11."""

    def test_led1_and_vsys_diode_d3(self):
        s = Sec("11", "LED1 through R25 1k; D3 1N5819 from +5V to VSYS")
        i_hi = (V5_MAX - LED1_VF_MIN) / (R_LED1 * (1 - R_TOL))
        i_lo = (V5_MIN - LED1_VF_MAX) / (R_LED1 * (1 + R_TOL))
        s.chk("LED1 current, highest (LED 1.8 V, rail 5.2 V, R25 -tol)", i_hi, "<=", LED1_IMAX, "A", "ASSUME (20 mA LED)")
        s.chk("LED1 current, lowest (LED 3.4 V, rail 4.8 V, R25 +tol)", i_lo, ">=", LED1_IMIN, "A", "ASSUME (1 mA still visible)")
        s.chk("R25 power", i_hi ** 2 * R_LED1 * (1 - R_TOL), "<=", R_WATT, "W", "DEC s2 (0.25 W resistors)")
        vsys_lo = V5_MIN - D3_VF_0A1
        vsys_hi = V5_MAX - D3_VF_MIN
        s.chk("VSYS from the 5 V rail, lowest (rail 4.8 V, D3 drops 0.34 V at 0.1 A)", vsys_lo, ">=", PICO_VSYS_MIN, "V", "PM s1 (VSYS 1.8 to 5.5 V); 1N5819 table")
        s.chk("VSYS from the 5 V rail, highest (rail 5.2 V, D3 drops 0.2 V)", vsys_hi, "<=", PICO_VSYS_MAX, "V", "PM s1 (VSYS 1.8 to 5.5 V); D3 drop ASSUME", nat=True)
        s.chk("D3 current (Pico W at radio peak) against its rating", PICO_W_I, "<=", D3_IF, "A", "1N5819 ratings (1 A); Pico W ASSUME")
        s.chk("D3 reverse voltage with USB only (VSYS up, +5V rail at 0 V)", USB_VBUS_MAX, "<=", D3_VRRM, "V", "1N5819 ratings (40 V); USB 5.25 V ASSUME")
        s.info("most current USB can push backwards through D3 into the 5 V rail, 25 C, datasheet maximum", D3_IR_MAX_25, "A", "1N5819 table (at 40 V; less at 5 V)")
        s.info("typical current USB pushes backwards through D3 at 5 V and 25 C", D3_IR_TYP_25, "A", "1N5819 Fig. 9 reading (ASSUME)")
        load = five_volt_budget(LIGHTS_CAPPED)["total"]
        s.info("that maximum as a share of what the 5 V rail needs", 100 * D3_IR_MAX_25 / load, "%", "derived")
        s.text("Proof by reasoning that USB cannot power the 5 V rail: VSYS touches the 5 V rail only through D3 (decisions.md 2.1 and 2.2: VBUS is")
        s.text("not connected, VSYS goes to D3's cathode only). With USB only, D3's cathode (about 4.7 V) is above its anode (0 V), so D3 is reverse")
        s.text(f"biased and passes only leakage: {eng(D3_IR_MAX_25, 'A')} at most at 25 C, against the {eng(load, 'A')} the rail needs. In the other direction the Pico's own")
        s.text("diode between VBUS and VSYS (Pico datasheet, from memory) keeps the board's 5 V out of the USB cable. Section 12(a) shows what that leakage can still do.")
        s.conclude(f"LED1 runs at {eng(i_lo, 'A')} to {eng(i_hi, 'A')}. VSYS sits at {vsys_lo:.2f} to {vsys_hi:.2f} V, inside the Pico's 1.8 to 5.5 V range. "
                   "USB cannot power the 5 V rail.")
        self.assertEqual(s.fails, [])


class T12_PowerUpStates(unittest.TestCase):
    """Brief item 12: explicit power-up states."""

    def test_power_up_states(self):
        s = Sec("12", "Power-up states (a) to (f): gates, level-shifter inputs, sound-board lines, back-feeding, can the UV light turn on")
        s.note("Q3's gate depends only on the 12 V input (B.5: the UV branch's only supply), never on the logic: input absent = 0 V and off; present = ON with the gate clamped (section 5).")
        vih_sfx = SFX_VIH_FRAC * SFX_IOVDD
        g12 = guard(12.0)
        gate_low = U4_VOL_50UA * 10e3 / 10.1e3 + NF_IGSS * 10e3
        u4_in_reset = (U4_II + RP_IIN) * par(R_U4_PD * (1 + R_TOL), P2_RPD_MAX)     # weakest internal pull-down of either Pico

        # ---------------------------------------------------------------- (a)
        s.text("(a) USB only, 12 V absent. The Pico runs from USB and +3V3 is up; the +12V and +5V rails are dead; sound board, U4 and rings are unpowered.")
        s.chk("(a) Q1 gate-source voltage (gate 0 V through R23, source 0 V), toward ON", 0.0, "<=", PF_VTH_MIN, "V", "IRF4905 VGS(th) min", "OFF, with nothing to switch")
        s.chk("(a) level-shifter inputs, driven to 3.3 V by the Pico while U4 has no supply", V33 * (1 + V33_TOL), "<=", U4_VI_REC_MAX, "V",
              "AHCT125 5.2 (VI up to 5.5 V whatever VCC is); 5.1 lists no clamp to VCC",
              "the inputs take 1 uA at most with VCC = 0 V (5.4), so U4 is not back-powered through them")
        i_push = V33 * (1 + V33_TOL) / (1e3 * (1 - R_TOL))
        i_in = V33 * (1 + V33_TOL) / (11e3 * (1 - R_TOL))
        s.info("(a) current into ONE unpowered sound-board pin if the Pico drives it HIGH (through 1k only)", i_push, "A", "derived, with the pin's clamp taken as 0 V")
        s.chk("(a) the four lines together, Pico driving all HIGH, against the sound chip's limit", 4 * i_push, "<=", SFX_INJ_TOTAL, "A",
              "VS1000 3.1 (total injected current 200 mA, latch-up limit)")
        s.chk("(a) the four lines together, Pico driving all HIGH, against what the Pico may source in total", 4 * i_push, "<=", RP_ITOTAL, "A", "RP2040 T646 (50 mA total)")
        s.info("(a) current into one sound-board pin if the Pico pin is an input (through R1 + 1k)", i_in, "A", "derived", note=f"four lines {eng(4 * i_in, 'A')}")
        s.note("(a) sound-board lines: the Pico side follows the firmware; the sound-board side is held near its dead supply by the chip's input protection. No datasheet gives that level.")
        s.note("(a) that current cannot reach the +5V rail: the sound board has a Schottky diode in series with its Vin (parts_mechanical.md section 2).")
        s.chk("(a) Q2 gate with the UV command LOW or the Pico pin not driving", NF_IGSS * 10e3, "<=", NF_VTH_MIN, "V", "IRLZ44N VGS(th) min, IGSS",
              "reasoning: with its input LOW the buffer's output is LOW or off at any supply voltage, and R18 holds the gate at 0 V")
        r29h = R29 * (1 + R_TOL)
        src_g = "IRLZ44N VGS(th) min 1 V; 1N5819 table (1 mA max at 25 C and 40 V); DEC 2.1 (R29 470 ohm)"
        src_fig = "IRLZ44N VGS(th) min 1 V; 1N5819 Fig. 9 reading (ASSUME); DEC 2.1 (R29 470 ohm)"
        s.text("(a) Back-feed through D3 with the bleeder R29 (470 ohm from +5V to ground, revision B.4). Upper-bound model: all of D3's leakage flows into the dead rail;")
        s.text("    the loads counted are R29 (+tol) and, when UV is commanded, R13 + R18 with U4's output taken as equal to its supply.")
        rail_idle, _ = backfed_rail(D3_IR_MAX_25, False, r29h)
        s.info("(a) dead +5V rail, nothing commanded, D3 leakage at its 1 mA datasheet maximum: against LED1's turn-on knee", rail_idle, "V",
               "1N5819 table (1 mA at 25 C); LED1 knee 1.7 V ASSUME", "<=", LED1_KNEE,
               "LED1 stays dark on USB alone, so a lit LED1 now does mean the 5 V rail is up")
        s.info("(a) for the record, revision B.3 (no R29): the same rail at a typical 40 uA", backfed_rail(D3_IR_TYP_25, False, math.inf)[0], "V", "LED1 knee 1.7 V ASSUME",
               note="just over LED1's knee: this is where it could glow faintly on USB alone")
        gates, rails = {}, {}
        for label, ileak in (("typical 40 uA at 25 C", D3_IR_TYP_25), ("typical 0.6 mA at 75 C", D3_IR_TYP_75), ("datasheet maximum 1 mA at 25 C", D3_IR_MAX_25)):
            rails[label], gates[label] = backfed_rail(ileak, True, r29h)
            s.info(f"(a) dead +5V rail with UV commanded, D3 leakage {label}", rails[label], "V", "DEC s10 ('the rail stays under 0.5 V')", "<=", 0.5)
            s.chk(f"(a) Q2 gate if firmware commands UV ON while the +5V rail is fed only by D3 leakage ({label})", gates[label], "<=", NF_VTH_MIN, "V", src_g if ileak == D3_IR_MAX_25 else src_fig,
                  "upper bound: U4's output taken as equal to its supply")
        i_lim = largest(lambda i: backfed_rail(i, True, r29h)[1] <= NF_VTH_MIN, 0.0, 0.1)
        s.info("(a) D3 leakage at which the Q2 gate would reach 1 V", i_lim, "A", "derived; 1N5819 table (1 mA maximum at 25 C)", ">=", D3_IR_MAX_25)
        s.info("(a) the 1N5819's hot figure (10 mA maximum at 100 C and its full 40 V) against that", D3_IR_MAX_100, "A", "1N5819 table (TL = 100 C, rated voltage)", "<=", i_lim,
               "not this situation: D3 sees 5 V here, not 40 V, and the board is idle and cool. But the bleeder does not cover a hot diode on the datasheet's worst figure")
        g_no = backfed_rail(D3_IR_MAX_25, True, math.inf)[1]
        g_10k = backfed_rail(D3_IR_MAX_25, True, 10e3)[1]
        s.neg("negative control: no R29 (revision B.3), D3 leakage 1 mA: Q2 gate", g_no, "<=", NF_VTH_MIN, "V", src_g, "the case that led to revision B.4")
        s.neg("negative control: R29 fitted as 10k, D3 leakage 1 mA: Q2 gate", g_10k, "<=", NF_VTH_MIN, "V", src_g, "a deliberately wrong value")
        g_typ, g_max = gates["typical 40 uA at 25 C"], gates["datasheet maximum 1 mA at 25 C"]
        s.conclude(f"(a) nothing turns on by itself: Q1 off, Q2's gate at 0 V, level shifter not back-powered, sound-board pins fed {eng(i_push, 'A')} each at most")
        s.conclude(f"    ({eng(i_in, 'A')} if the firmware leaves the trigger pins as inputs when idle, which is the better habit).")
        s.conclude(f"(a) with R29, code that asks for UV on USB power alone cannot half-drive Q2: the dead rail reaches {eng(rails['datasheet maximum 1 mA at 25 C'], 'V')} and the gate "
                   f"{eng(g_max, 'V')} at D3's 1 mA maximum (limit 1 V); {eng(g_typ, 'V')} at a typical 40 uA.")
        s.conclude(f"    Without R29 the gate bound was {g_no:.2f} V. The gate would reach 1 V at {eng(i_lim, 'A')} of leakage. LED1 no longer glows on USB alone.")

        # ---------------------------------------------------------------- (b)
        s.text("(b) 12 V only (normal). Q1 on, +5V up, Pico fed through D3. Until the code starts, every GPIO is an input with a 50k-80k pull-down.")
        s.chk("(b) Q1 gate drive against its highest threshold", g12["vgs_min_strict"], ">=", PF_VTH_MAX, "V", "IRF4905 VGS(th) max; BZX55 does not conduct below 9.1 V", "ON")
        vs_b, _, _ = tline("revB", "reset", SFX_IOVDD, rpd=RP_RPULL_MIN)
        s.chk("(b) sound-board lines while the Pico boots (pull-down 50k)", vs_b, ">=", vih_sfx, "V", "VS1000 3.12 (0.7 x IOVDD)",
              "HIGH: no sound is triggered, reset is not asserted")
        vs_b2, _, _ = tline("revB", "reset", SFX_IOVDD, rpd=P2_RPD_MIN)
        s.chk("(b) sound-board lines while a Pico 2 boots (pull-down as strong as 36k)", vs_b2, ">=", vih_sfx, "V", "VS1000 3.12 (0.7 x IOVDD); DEC s3 / PM s8", "HIGH")
        s.chk("(b) level-shifter inputs while the Pico boots", u4_in_reset, "<=", U4_VIL, "V", "AHCT125 5.2 VIL", "LOW: ring data lines idle LOW")
        s.note("(b) Pico 2 with the A2 chip: its erratum current does not flow straight after reset (PM s8), and if a pin is later left as an input")
        s.note("    R14-R17 (4.7k) still hold it LOW: gated in section 3.")
        s.chk("(b) Q2 gate while the Pico boots", gate_low, "<=", NF_VTH_MIN, "V", "IRLZ44N VGS(th) min; AHCT125 VOL", "UV off")
        s.note("(b) no unpowered part is driven from a powered one: every part on the board is powered in this state.")
        s.conclude("(b) clean start: no false sound trigger, ring data LOW, UV off until the code turns it on.")

        # ---------------------------------------------------------------- (c)
        s.text("(c) USB and 12 V together. VSYS takes whichever source is higher after its diode.")
        vsys_usb = USB_VBUS_MAX - D3_VF_MIN
        s.chk("(c) highest VSYS (USB at 5.25 V through the Pico's own diode)", vsys_usb, "<=", PICO_VSYS_MAX, "V", "PM s1 (VSYS max 5.5 V); USB and diode ASSUME", nat=True)
        s.chk("(c) reverse voltage across D3 if USB wins (VSYS 5.05 V, rail 4.8 V)", vsys_usb - V5_MIN, "<=", D3_VRRM, "V", "1N5819 ratings", "D3 blocks: USB does not feed the rail")
        s.note("(c) no current flows from the board into the USB cable: VBUS is not connected on the carrier, and the Pico's own diode blocks VSYS to VBUS (from memory).")
        s.conclude("(c) every gate and line is as in (b). The two supplies do not fight: each is behind its own diode.")

        # ---------------------------------------------------------------- (d)
        s.text("(d) B.5: 12 V just plugged in, before the regulator has started, no USB. The UV branch is live at once through F2 and Q3; U4, the Pico and the")
        s.text("    sound board have no supply yet, so level-shifter inputs and sound-board lines are at 0 V. (B.4's case (d) was a separate UV supply on with 12 V")
        s.text("    absent. B.5 has no separate UV supply, so that case cannot happen; this is the state that replaces it, with the same figures.)")
        s.note("(d) Q1 gate: ON as in (b), but nothing behind the regulator is powered yet.")
        for vuv in (12.0, 24.0):
            g = guard(vuv)
            s.chk(f"(d) Q3 gate-source voltage with a {vuv:g} V supply on the 12 V input", g["vgs_max"], "<=", PF_VGS, "V", "IRF4905 abs max VGS", "Q3 ON: UV_LIGHT_P is live")
        s.chk("(d) Q2 gate (R18 to ground, gate leakage only)", NF_IGSS * 10e3, "<=", NF_VTH_MIN, "V", "IRLZ44N VGS(th) min, IGSS", "Q2 OFF")
        s.info("(d) current through the UV light with Q2 off", NF_IDSS, "A", "IRLZ44N IDSS at 55 V, 25 C (250 uA at 150 C)", note="far too little to light it")
        s.note("(d) no unpowered part is driven from the UV branch: the UV nets reach no logic part; apart from F2 on the 12 V input they share only ground (decisions.md 2.6).")
        s.conclude("(d) the UV light cannot turn on: only U4 can raise Q2's gate, and U4 has no supply until the regulator starts. The plug-in edge itself is in section 13.")

        # ---------------------------------------------------------------- (e)
        s.text("(e) Pico socket empty, 12 V present. +5V up; the +3V3 net has no source and floats.")
        s.note("(e) Q1 gate: as in (b), ON (12 V present); Q3 is ON as well (B.5: it hangs on the same 12 V input).")
        vs_e, n33 = socket_empty(SFX_IOVDD, pressed=False)
        s.chk("(e) sound-board lines, visitor button released", vs_e, ">=", vih_sfx, "V", "VS1000 3.12 (0.7 x IOVDD)", "HIGH, held by the sound board's own pull-ups")
        vs_eh, _ = socket_empty(SFX_IOVDD, pressed=True)
        s.info("(e) sound-board lines, visitor button held", vs_eh, "V", "VS1000 3.12 (0.7 x IOVDD)", ">=", vih_sfx, "undefined level: see section 1")
        s.chk("(e) level-shifter inputs (R14-R17 and 1 uA leakage)", U4_II * R_U4_PD * (1 + R_TOL), "<=", U4_VIL, "V", "AHCT125 5.2 VIL", "LOW")
        s.chk("(e) Q2 gate", gate_low, "<=", NF_VTH_MIN, "V", "IRLZ44N VGS(th) min; AHCT125 VOL", "UV off")
        s.info("(e) voltage that appears on the unpowered +3V3 net, TP3 and J9 pin 1", n33, "V", "derived",
               note="fed through 100k + 11k per line: harmless, but a meter on TP3 will not read 0 V")
        s.conclude("(e) safe and quiet: ring data LOW, UV off, no sound, unless someone holds the visitor button (then the sound board may play).")

        # ---------------------------------------------------------------- (f)
        s.text("(f) Pico held in reset, 12 V present. +3V3 stays up; every GPIO is an input with a pull-down: 50k-80k (RP2040 Table 636), 36k-113k on a Pico 2.")
        s.note("(f) Q1 gate: as in (b), ON (12 V present); Q3 is ON as well (B.5: it hangs on the same 12 V input).")
        for rpd in (RP_RPULL_MIN, RP_RPULL_MAX, P2_RPD_MIN):
            vs, vpin, _ = tline("revB", "reset", SFX_IOVDD, rpd=rpd)
            s.chk(f"(f) sound-board lines, pull-down {rpd / 1e3:g}k{' (Pico 2)' if rpd == P2_RPD_MIN else ''}", vs, ">=", vih_sfx, "V", "VS1000 3.12 (0.7 x IOVDD)", f"HIGH; Pico pin {eng(vpin, 'V')}")
        s.chk("(f) level-shifter inputs", u4_in_reset, "<=", U4_VIL, "V", "AHCT125 5.2 VIL", "LOW")
        s.chk("(f) Q2 gate", gate_low, "<=", NF_VTH_MIN, "V", "IRLZ44N VGS(th) min; AHCT125 VOL", "UV off")
        n = button(False)
        n.R("Rpd", "BTN_IN", "GND", RP_RPULL_MIN)
        s.info("(f) visitor-button pin GP14 (R26 + R27 up against the 50k pull-down)", float(n.solve().v("BTN_IN")), "V", "derived", note="not read while in reset")
        s.note("(f) no unpowered part is driven from a powered one: everything is powered.")
        s.conclude("(f) a reset in the middle of a show turns the UV off, leaves the ring data LOW (the rings keep their last colours) and triggers no sound.")
        self.assertEqual(s.fails, [])


class T13_Extras(unittest.TestCase):
    """Brief item 13: what else a careful reviewer would compute."""

    def test_further_checks(self):
        s = Sec("13", "Further checks")
        v33h = V33 * (1 + V33_TOL)
        # 5 V rail tolerance against every 5 V part
        s.chk("5 V rail at its 5.2 V maximum against the rings' supply rating", V5_MAX, "<=", WS_VDD_MAX, "V", "WS2812B abs max (3.5 to 5.3 V); OKI p8", nat=True)
        s.chk("5 V rail at its 5.2 V maximum against U4's supply range", V5_MAX, "<=", U4_VCC_MAX, "V", "AHCT125 5.2 (4.5 to 5.5 V)", nat=True)
        s.chk("5 V rail at its 5.2 V maximum against the sound board's supply range", V5_MAX, "<=", SFX_VIN_MAX, "V", "ADA (3 to 5.5 V)", nat=True)
        s.chk("5 V rail at its 4.8 V minimum against U4's supply range", V5_MIN, ">=", U4_VCC_MIN, "V", "AHCT125 5.2", nat=True)
        v_reg_in = V12 * (1 - SUPPLY_TOL) - 3 * (FUSE_R1MAX + PF_RDS * interp(PF_K, 60))
        s.chk("12 V supply -5 %, after the fuse and Q1 at 3 A, against the regulator's minimum input", v_reg_in, ">=", REG_VIN_MIN, "V", "OKI p7 (7 V min)")
        # the Pico's 3.3 V output and its pins
        i33 = 4 * v33h / (R_TRIG_PU * (1 - R_TOL)) + v33h / (R26 * (1 - R_TOL))
        s.chk("load on the Pico's 3V3 pin (R1-R4 with all four lines LOW, plus R26 with the button pressed)", i33, "<=", PICO_3V3_LOAD_MAX, "A", "PM s1 (under 300 mA)")
        _, _, ip = tline("revB", "low", 5.0)
        i_pins = 4 * -ip + 4 * v33h / (R_U4_PD * (1 - R_TOL))
        s.chk("all Pico pins together (four lines LOW, four level-shifter inputs HIGH into 4.7k)", i_pins, "<=", RP_ITOTAL, "A", "RP2040 T646 (50 mA total; a Pico 2 allows 100 mA)")
        # J4 neighbours (B.3 pin order: 1 = +5V, 2 = LIGHT_DATA, 3 = GND, 4 = BTN_EXT)
        s.info("J4 pins 1 and 2 shorted (+5V to ring-3 data) while the data is LOW: current into U4's output", V5_MAX / (R_RING * (1 - R_TOL)), "A",
               "AHCT125 5.1 (continuous output current 25 mA)", "<=", U4_IO_ABS, "the same size as the shorted-to-ground case in section 3")
        s.note("J4 pins 2 and 3 shorted (data to ground): the gated case in section 3. Pins 3 and 4 shorted (ground to button wire): reads as a pressed button, nothing is stressed.")
        s.note(f"J4 pins 1 and 3 shorted (+5V to ground): the regulator limits at {REG_ILIM_MIN} A or more and survives (OKI p8). The 5 V cable outputs have no fuse of their own.")
        # ground lift on the shared J4 ground wire
        pess = P2_E9_LEAK + D5_IR_BUDGET
        lifted = {}
        src_l = "RP2040 T646 / RP2350 VIL 0.8 V; cable 0.5 ohm ASSUME"
        for label, iring, gated in (("capped lights", LIGHTS_CAPPED / 3, True), ("cap removed", LIGHTS_UNCAPPED / 3, False)):
            lift = iring * CABLE_GND_R
            v_o = float(button(True, rpu_int=RP_RPULL_MIN, r_contact=BUTTON_R, gnd_lift=lift, leak=RP_IIN + D5_IR_BUDGET).solve().v("BTN_IN"))
            v_p = float(button(True, rpu_int=P2_RPU_MIN, r_contact=BUTTON_R, gnd_lift=lift, leak=pess).solve().v("BTN_IN"))
            v_r = float(button(True, rpu_int=P2_RPU_MIN, r_contact=BUTTON_R, gnd_lift=lift, leak=D5_IR_25).solve().v("BTN_IN"))
            lifted[label] = (v_o, v_p, v_r)
            q = f"pressed button with ring 3's return current lifting the shared ground wire ({label}, {eng(lift, 'V')})"
            if gated:
                s.chk(q + ": original Pico", v_o, "<=", RP_VIL, "V", src_l)
                s.chk(q + ": Pico 2 pessimistic model", v_p, "<=", RP_VIL, "V", src_l)
            else:
                s.info(q + ": original Pico", v_o, "V", src_l, "<=", RP_VIL)
                s.info(q + ": Pico 2 pessimistic model", v_p, "V", src_l, "<=", RP_VIL,
                       "information, like every cap-removed case (this line was pass/fail in the revision B file, on the original Pico's figures)")
                s.info(q + ": Pico 2 realistic settled level", v_r, "V", src_l, "<=", RP_VIL)
        # ring data edge
        ccab = CABLE_LEN * CABLE_PF_PER_M + WS_CIN
        frac = WS_VIH_FRAC * V5 / (V5 - U4_VOH_DROP_50UA)
        k_edge = math.inf if frac >= 1 else math.log(1 / (1 - frac))     # inf: the edge never gets there
        r_drive = R_RING * (1 + R_TOL) + U4_ROUT_HIGH
        t_rise = r_drive * ccab * k_edge
        s.chk("ring data: time for a rising edge to reach the ring's HIGH threshold through U4's output, 330 ohm and 3 m of cable", t_rise, "<=", WS_T0H - WS_TTOL, "s",
              "WS2812B timing (shortest pulse 0.4 us - 150 ns); cable ASSUME", "single RC estimate, no reflections; U4's output taken as 87.5 ohm")
        c_max = (WS_T0H - WS_TTOL) / k_edge / r_drive - WS_CIN
        s.info("largest cable capacitance on a ring data line by that estimate", c_max * 1e12, "pF", "derived", note=f"about {c_max / CABLE_PF_PER_M:.1f} m at 100 pF/m")
        i_all = 3 * V5_MAX / (R_RING * (1 - R_TOL)) + V5_MAX / 10.1e3
        s.info("U4 supply current with all three ring data lines shorted to ground at once", i_all, "A", "AHCT125 5.1 (50 mA through VCC or GND)", "<=", U4_IVCC_ABS,
               "triple fault; one short alone is the gated check in section 3")
        # connectors
        p_full4 = 1.25 * amp_power(4.0)
        i_spk = math.sqrt(p_full4 / 4.0)
        s.chk(f"speaker current ({p_full4:.0f} W into 4 ohm) through the 3.81 mm pluggable terminal J11", i_spk, "<=", TERM381_I, "A", "PM 6c (Wurth 10 A); TPA3116 eq. 2")
        # enclosure heat
        b = five_volt_budget(LIGHTS_CAPPED)
        p_amp = 3 / AMP_EFF_SPEECH - 3
        p_reg = b["total"] * V5 * (1 / REG_EFF_LIGHT - 1)
        p_logic = (b["pico"] + b["sfx"] + b["u4"] + b["led1"] + b["r29"]) * V5
        tj_q2, p_q2 = junction(T_CASE, NF_RTH, 5.0, NF_RDS_4V, NF_K)
        _, p_q3 = junction(T_CASE, PF_RTH, 5.0, PF_RDS, PF_K)
        p_tot = p_amp + p_reg + p_logic + p_q2 + p_q3
        area = 2 * (CASE_W * CASE_D + CASE_W * CASE_H + CASE_D * CASE_H) - CASE_W * CASE_D     # the face against the wall is not counted
        rise = p_tot / (8.0 * area)
        s.info("heat made inside the case in a show (speech 3 W, capped lights, UV at 5 A continuous)", p_tot, "W", "derived",
               note=f"amplifier {p_amp:.2f}, regulator {p_reg:.2f}, Pico + sound + U4 + LED + R29 {p_logic:.2f}, Q2 {p_q2:.2f}, Q3 {p_q3:.2f} W")
        s.info("rough air temperature rise inside a closed 160 x 110 x 45 mm box (8 W/m2K, back face not counted)", rise, "C", "ASSUME (rule of thumb, easily 50 % out)",
               "<=", T_CASE - T_ROOM, "this is where the 40 C inside-case figure comes from; the planned vent slots help")
        _, p_q2b = junction(T_CASE, NF_RTH, 2.0, NF_RDS_4V, NF_K)
        _, p_q3b = junction(T_CASE, PF_RTH, 2.0, PF_RDS, PF_K)
        s.info("rough air temperature rise inside the closed box with a UV light of 2 A instead of 5 A", (p_amp + p_reg + p_logic + p_q2b + p_q3b) / (8.0 * area), "C", "ASSUME (rule of thumb)")
        tab = tj_q2 - p_q2 * NF_RTH_JC
        s.info("Q2 metal tab temperature at 5 A inside the case (no heatsink)", tab, "C", "IRLZ44N RthJC 1.4 C/W; PLA softening ASSUME", "<=", PLA_SOFTEN,
               "keep printed plastic clear of Q2 and Q3, or print in PETG or ABS, or fit a heatsink")
        # supply edges on Q2's gate (B.5: the 12 V plug-in edge reaches the UV branch before U4 has a supply)
        s.info("Q2 gate lifted by the 12 V input's plug-in edge while U4 is unpowered: 24 V rising in 1 ms", 10e3 * NF_CRSS * 24 / 1e-3, "V", "IRLZ44N Crss 150 pF; 1 ms edge ASSUME", "<=", NF_VTH_MIN)
        s.info("Q2 gate lifted by the 12 V input's plug-in edge while U4 is unpowered: instant 24 V step (capacitive divider Crss / (Crss + Ciss))", 24 * NF_CRSS / (NF_CRSS + NF_CISS), "V",
               "IRLZ44N Crss, Ciss (typical at 25 V)", "<=", NF_VTH_MIN,
               f"a very fast hot-plug could blink the light for about {eng(10e3 * (NF_CRSS + NF_CISS), 's')}: harmless, and not shown by calculation")
        # copper
        for label, amps in (("UV path (F2, Q3, J7, Q2, D4), 5 A", 5.0), ("F1 branch (F1, Q1, +12V) up to F1's hold current, 3 A; B.5: the input copper ahead of F1 and F2 is in section 18", 3.0), (f"speaker, {i_spk:.2f} A rms", i_spk)):
            s.info(f"copper track width needed, 1 oz outer layer, 10 C rise: {label}", trace_width_mm(amps), "mm", "ASSUME (IPC-2221 formula from memory)",
                   note="a requirement for the board layout; the layout itself is not checked here")
        s.conclude("the 5 V parts all sit inside their supply ranges at 5.2 V; the rings' own limit is 5.3 V, which is normal for these LEDs but leaves 2 %.")
        s.conclude(f"the shared ground wire in the button cable: with the lights capped a pressed button reads {lifted['capped lights'][1]:.2f} V at worst (pessimistic Pico 2). "
                   f"With the cap removed the pessimistic figure is {lifted['cap removed'][1]:.2f} V against 0.8 V; the realistic one is {lifted['cap removed'][2]:.2f} V.")
        s.conclude(f"ring data cables work to about {c_max / CABLE_PF_PER_M:.1f} m by this estimate; 3 m is assumed.")
        s.conclude(f"at 5 A of UV current Q2 and Q3 add {p_q2 + p_q3:.1f} W inside the box and Q2's tab reaches about {tab:.0f} C, far above what PLA can stand nearby.")
        self.assertEqual(s.fails, [])


class T14_StaffButton(unittest.TestCase):
    """Revision B.3: staff button plug J8 (R28 2.2k, clamp D6), on-board button SW1, DIP switches SW2."""

    def test_staff_button_and_switches(self):
        s = Sec("14", "Staff button GP15 (plug J8 through R28 2.2k, D6 BAT85 GP15 to +3V3; SW1 direct) and DIP switches SW2 (GP6 to GP9, direct)")
        src_l = "RP2040 T646 and RP2350 (PM s8): VIL 0.8 V"
        pess = P2_E9_LEAK + D5_IR_BUDGET
        v33h, v33l = V33 * (1 + V33_TOL), V33 * (1 - V33_TOL)
        s.text("None of these inputs has an external pull-up or a capacitor (DEC 2.7): the code must turn the internal pull-ups on and do all the debouncing.")
        s.chk("open (button released, switch off): level with the weakest internal pull-up (Pico 2, 86k) and 1 uA of leakage", v33l - RP_IIN * P2_RPU_MAX, ">=", RP_VIH, "V",
              "RP2040 T646 and RP2350 (PM s8): VIH 2.0 V")
        r_j8 = R28 * (1 + R_TOL) + BUTTON_R
        v_o = staff(r_j8, v33=v33h, rpu_int=RP_RPULL_MIN, leak=RP_IIN + D5_IR_BUDGET)
        v_p = staff(r_j8, v33=v33h, rpu_int=P2_RPU_MIN, leak=pess)
        v_r = staff(r_j8, v33=v33h, rpu_int=P2_RPU_MIN, leak=D5_IR_25)
        s.chk("J8 button pressed, original Pico (pull-up 50k, 21 uA, R28 +tol plus 100 ohm): level at GP15", v_o, "<=", RP_VIL, "V", src_l)
        s.chk("J8 button pressed, Pico 2 pessimistic model (pull-up 32k, 120 uA + 20 uA, R28 +tol plus 100 ohm): level at GP15", v_p, "<=", RP_VIL, "V", src_l)
        s.info("J8 button pressed, Pico 2 REALISTIC settled level (no erratum current below 0.8 V, 2 uA)", v_r, "V", src_l, "<=", RP_VIL)
        s.chk("resistance that makes this LOW (R28 +tol plus 100 ohm) against the Pico 2 erratum's 8.2k rule", r_j8, "<=", P2_E9_RMAX, "ohm", "DEC s3 / PM s8 (8.2k or less)")
        v_sw1 = staff(BUTTON_R, v33=v33h, rpu_int=P2_RPU_MIN, leak=pess)
        s.chk("SW1 pressed or a DIP switch on (straight to ground, 100 ohm allowed for the contact), Pico 2 pessimistic model: level", v_sw1, "<=", RP_VIL, "V", src_l)
        ok1 = s.neg("negative control: R28 = 10k, Pico 2 pessimistic model: level at GP15", staff(10e3 * (1 + R_TOL) + BUTTON_R, v33=v33h, rpu_int=P2_RPU_MIN, leak=pess),
                    "<=", RP_VIL, "V", src_l, "a deliberately wrong value")

        def fault(vext, fitted=True):
            """Upper bounds with vext on J8 pin 1, Pico powered: (GP15 above the rail, current into the rail, R28 watts)."""
            r28 = R28 * (1 - R_TOL)
            if not fitted:
                return vext - v33l, 0.0, 0.0
            i = (vext - v33l) / r28
            return d5_vf_max(i), i, i * i * r28

        src_pin = "DEC s3 (pin max = 3.3 V rail + 0.5 V); BAT85 VF max table"
        res = {}
        s.text("Wrong voltage on the staff-button plug with the Pico powered: the same clamp as the visitor button, without R26.")
        for label, vext in (("5 V (rail at 5.2 V)", V5_MAX), ("12 V (supply +5 %)", V12 * (1 + SUPPLY_TOL))):
            over, i_rail, p28 = res[label] = fault(vext, D6_FITTED)
            s.chk(f"{label} on J8 pin 1: GP15 above the 3.3 V rail (BAT85 maximum drop at the next table current)", over, "<=", RP_PIN_ABS_OVER, "V", src_pin)
            s.chk(f"{label} on J8 pin 1: current pushed into the 3.3 V rail through D6", i_rail, "<=", PICO_I33_MIN, "A", "TASK / ASSUME (the Pico itself draws 15 mA or more)")
            s.chk(f"{label} on J8 pin 1: heat in R28", p28, "<=", R_WATT, "W", "DEC s2 (0.25 W resistors)")
        over24, i24, p24 = fault(V24 * (1 + SUPPLY_TOL))
        s.info("24 V (+5 %) on J8 pin 1: GP15 above the 3.3 V rail", over24, "V", src_pin, "<=", RP_PIN_ABS_OVER, "no margin left")
        s.info("24 V (+5 %) on J8 pin 1: heat in R28", p24, "W", "DEC s2 (0.25 W resistors)", "<=", R_WATT)
        ok2 = s.neg("negative control: D6 left out, 5 V on J8 pin 1: GP15 above the 3.3 V rail", fault(V5_MAX, False)[0], "<=", RP_PIN_ABS_OVER, "V", src_pin)
        i_b2 = (V12 * (1 + SUPPLY_TOL) - (v33l + RP_PIN_ABS_OVER)) / (1e3 * (1 - R_TOL))
        s.info("for the record, revision B.2 (R28 1k, no D6): current the pin itself had to absorb with 12 V on the plug", i_b2, "A", "derived", note="the reason for the B.3 change")
        s.note("SW1 and the DIP switches are on the board and reach no connector, so no wrong voltage can get to them from outside.")
        s.conclude(f"the staff plug is now the same protected input as the visitor button: pressed reads {v_p:.2f} V at worst (limit 0.8 V), "
                   f"and 5 V or 12 V on the plug leaves GP15 {res['5 V (rail at 5.2 V)'][0]:.2f} / {res['12 V (supply +5 %)'][0]:.2f} V above the rail (limit 0.5 V).")
        self.assertTrue(ok1 and ok2)
        self.assertEqual(s.fails, [])


class T15_RegulatorCapacitors(unittest.TestCase):
    """B.2 update item 3: the capacitors on the regulator's output and input."""

    def test_regulator_capacitors(self):
        s = Sec("15", "Capacitors on regulator U3: C2 470 uF 16 V general purpose on the output, C5 22 uF 50 V at the input")
        s.text("The Murata datasheet allows 3300 uF on the output when the capacitor's ESR is 0.01 ohm or more, but only 300 uF of low-ESR capacitance (0.001 to 0.01 ohm).")
        low_esr_c2 = C2_ESR_LOW < REG_ESR_CLASS
        s.chk("C2's lowest expected ESR against the 0.01 ohm boundary (which limit applies?)", C2_ESR_LOW, ">=", REG_ESR_CLASS, "ohm",
              "OKI p8; C2's ESR is an ASSUMPTION (general-purpose electrolytic, no part number)", "0.01 ohm or more: the 3300 uF limit applies")
        s.info("C2's ESR estimated another way, from a typical loss factor at 120 Hz", C2_TAND / (2 * math.pi * 120 * C2_F), "ohm", "ASSUME (tan delta 0.16)", ">=", REG_ESR_CLASS)
        c2 = C2_F * (1 + CAP_TOL)
        others = RING_CAP + SFX_CAP + PICO_CAP + C3_F
        s.info("other capacitance on the 5 V rail (21 ring capacitors of 100 nF, sound board 22 uF, Pico 47 uF behind D3, C3)", others * 1e6, "uF",
               "ASSUME (decisions.md lists no ring capacitor on the board; these are typical values)")
        total = c2 + others
        s.chk("TOTAL capacitance on the regulator output (C2 +20 % and everything else)", total * 1e6, "<=", (REG_CLOAD_LOWESR if low_esr_c2 else REG_CLOAD_MAX) * 1e6, "uF",
              "OKI p8 (3300 uF at ESR 0.01 ohm or more)")
        s.chk("low-ESR part of that total (everything except C2, all counted as low-ESR to be on the safe side)", (others + (c2 if low_esr_c2 else 0.0)) * 1e6, "<=",
              REG_CLOAD_LOWESR * 1e6, "uF", "OKI p8 (300 uF for low ESR)")
        ok = s.neg("negative control: C2 fitted as a 470 uF low-ESR (polymer) capacitor: low-ESR capacitance on the output", total * 1e6, "<=", REG_CLOAD_LOWESR * 1e6, "uF",
                   "OKI p8 (300 uF for low ESR)", "why decisions.md says NOT low-ESR")
        s.info("for comparison: revision B's 1000 uF (+20 %) plus the rest", (C2_OLD_F * (1 + CAP_TOL) + others) * 1e6, "uF", "OKI p8", "<=", REG_CLOAD_MAX * 1e6)
        s.chk("C2 voltage rating against the 5 V rail at its maximum", V5_MAX, "<=", C2_V, "V", "DEC 2.1 (16 V capacitor)")
        s.chk("C5 (-20 %) against the smallest input capacitor the maker recommends", C5_F * (1 - CAP_TOL) * 1e6, ">=", REG_CIN_REC_MIN * 1e6, "uF", "PM s4 (10 to 22 uF)")
        s.chk("C5 voltage rating, 24 V supply +5 %", V24 * (1 + SUPPLY_TOL), "<=", C5_V, "V", "DEC 2.1 (50 V capacitor)")
        s.info("time for the regulator to charge all of it to 5 V at its current limit", total * V5 / REG_ILIM_MIN, "s", "OKI p8 (limit 2.5 A or more); derived")
        s.conclude(f"C2 is in the 'ESR 0.01 ohm or more' class, so the 3300 uF limit applies: {total * 1e6:.0f} uF in total, {(REG_CLOAD_MAX - total) / REG_CLOAD_MAX * 100:.0f} % under it. "
                   f"The low-ESR part is {others * 1e6:.0f} uF of an allowed 300 uF. A low-ESR 470 uF part in C2's place would break the 300 uF limit.")
        self.assertTrue(ok)
        self.assertEqual(s.fails, [])


class T16_Inrush(unittest.TestCase):
    """B.2 update item 4: plug-in inrush through F1 and Q1."""

    def test_plug_in_inrush(self):
        s = Sec("16", "Plug-in inrush through F1 and Q1 into C1 (470 uF), C5 (22 uF) and the amplifier's own capacitors")
        s.text("AN ESTIMATE, not a waveform: peak = supply voltage / loop resistance; duration = R x C. ASSUMED: at least 0.15 ohm in the loop")
        s.text("(supply output and cable about 0.05, jack 0.01, fuse 0.02 minimum, C1's own resistance about 0.07), 3 uH of cable, 1000 uF on the amplifier board.")
        s.text("The supply's own current limit is ignored; a real adapter usually limits the peak well below these figures.")
        c = (C1_F + C5_F + AMP_CAP) * (1 + CAP_TOL)
        v24 = V24 * (1 + SUPPLY_TOL)
        s.info("capacitance charged at plug-in (C1 + C5 + amplifier, +20 %)", c * 1e6, "uF", "DEC 2.1; amplifier ASSUME")
        s.info("duration (time constant R x C)", INRUSH_R * c, "s", "derived")
        pk = {}
        for label, v in (("12 V", V12 * (1 + SUPPLY_TOL)), ("24 V", v24)):
            pk[label] = v / INRUSH_R
            s.chk(f"{label} plug-in: peak current against Q1's pulsed rating (channel or body diode)", pk[label], "<=", PF_IDM, "A", "IRF4905 IDM / ISM 260 A; loop resistance ASSUME")
            s.info(f"{label} plug-in: the same peak against the fuse's 40 A figure", pk[label], "A", "MFR Imax 40 A (a tripped-fault rating; no pulse rating is published)", "<=", FUSE_IMAX,
                   "see the note below")
            i2t = v * v * c / (2 * INRUSH_R)
            s.info(f"{label} plug-in: I2t of the pulse", i2t, "A2s", "derived: V x V x C / 2R")
            s.info(f"{label} plug-in: energy left in the fuse (0.05 ohm)", i2t * FUSE_RMAX, "J", "MFR Rmax",
                   note=f"for scale: the fuse's own trip test is 15 A for up to 10.8 s, about {FUSE_TRIP_TEST[0] ** 2 * FUSE_RMAX * FUSE_TRIP_TEST[1]:.0f} J")
            s.info(f"{label} plug-in: energy left in Q1 if its body diode carried the whole charge (1.6 V x C x V)", PF_VSD * c * v, "J", "IRF4905 VSD 1.6 V max", "<=", PF_EAS,
                   "yardstick only: the single-pulse avalanche rating")

        def overshoot(r, cap):
            zeta = r / (2 * math.sqrt(INRUSH_L / cap))
            return 0.0 if zeta >= 1 else math.exp(-math.pi * zeta / math.sqrt(1 - zeta * zeta))

        s.info("loop resistance below which the 24 V peak would pass Q1's 260 A pulse rating", v24 / PF_IDM, "ohm", "derived", "<=", INRUSH_R,
               "the 24 V pass above holds only while the loop has more than this; 0.15 ohm is assumed")
        s.info("24 V plug-in, what-if: a stiff supply with only the fuse and C1 in the loop (0.09 ohm): peak current", v24 / INRUSH_R_STIFF, "A", "IRF4905 IDM 260 A; ASSUME", "<=", PF_IDM,
               "a 24 V bench supply on short thick leads; an ordinary adapter and its cable add more resistance than this")
        s.info("24 V plug-in: highest voltage on the 12 V rail with cable ringing (0.15 ohm, 3 uH)", v24 * (1 + overshoot(INRUSH_R, c)), "V", "TPA3116 abs max 30 V; ASSUME", "<=", AMP_CHIP_VABS)
        s.info("24 V plug-in, what-if: 0.09 ohm, amplifier connected: highest voltage with ringing", v24 * (1 + overshoot(INRUSH_R_STIFF, c)), "V", "TPA3116 abs max 30 V; ASSUME", "<=", AMP_CHIP_VABS)
        s.info("24 V plug-in, what-if: 0.09 ohm, amplifier unplugged (C1 and C5 only, -20 %): highest voltage with ringing", v24 * (1 + overshoot(INRUSH_R_STIFF, (C1_F + C5_F) * (1 - CAP_TOL))), "V",
               "C1 35 V (regulator 36 V); ASSUME", "<=", min(C1_V, REG_VIN_MAX), "ringing is the least certain figure here: it needs C1's real resistance")
        s.info("Q1 gate time constant (R23 x Ciss): how soon the channel takes over from the body diode", 10e3 * PF_CISS, "s", "IRF4905 Ciss 3400 pF typ")
        s.info("energy stored in C1 at 24 V (returned through Q1 if the plug is reversed while C1 is still charged)", 0.5 * C1_F * 24 ** 2, "J", "derived",
               note="Q1 is still ON at that instant; the pulse depends on cable and capacitor resistance: not shown by calculation")
        ok = s.neg("negative control: only 0.02 ohm in the loop at 24 V (the fuse's minimum resistance and nothing else): peak current", v24 / 0.02, "<=", PF_IDM, "A",
                   "IRF4905 IDM 260 A", "a deliberately wrong value")
        s.note("the fuse's 40 A figure is the largest FAULT current it is rated to cut off once tripped. A polymer fuse reacts to heat over seconds; a quarter-millisecond pulse that")
        s.note("leaves a fraction of a joule in it is a different thing, but the datasheet gives no pulse rating, so this is reported and not passed.")
        s.note("B.5: the UV branch adds no capacitor of its own, and Q2 is off at plug-in, so the UV light's own input is not charged through J1 until the code turns it on.")
        s.conclude(f"with 0.15 ohm in the loop the peak is {pk['12 V']:.0f} A at 12 V and {pk['24 V']:.0f} A at 24 V for about {eng(INRUSH_R * c, 's')}: "
                   f"inside Q1's 260 A pulse rating, over the fuse's 40 A figure (no pulse rating exists to judge that by).")
        s.conclude(f"this rests on the assumed loop resistance: under {v24 / PF_IDM:.3f} ohm the 24 V peak would pass Q1's rating. "
                   "Only a scope on the first unit, or a simulation, shows the real pulse.")
        self.assertTrue(ok)
        self.assertEqual(s.fails, [])


class T17_UvPath(unittest.TestCase):
    """B.2 update item 5: F2 and heat in the UV path at 1, 2, 3 and 5 A (B.5: the W1 part moved to section 18)."""

    def test_uv_path_f2_and_w1(self):
        s = Sec("17", "UV path at 1, 2, 3 and 5 A: heat in Q3, Q2, D4 and F2")
        s.text("The UV light's current is not known (decisions.md section 6) and F2 is a placeholder (taken as a Bourns MF-R500). So nearly all of this section is")
        s.text("information: 100 % duty, 50 C air inside the case, no heatsinks. The 5 A design case at 40 C is pass/fail in sections 5 to 7.")
        v24 = V24 * (1 + SUPPLY_TOL)
        s.chk("F2 voltage rating, 24 V supply +5 % (B.5: F2 sits on the 12 V input)", v24, "<=", F2_VMAX, "V", "MFR MF-R500 Vmax 30 V; DEC 2.6 ('rated 30V or more')")
        ok = s.neg("negative control: a 16 V fuse in F2's place, 24 V supply +5 %", v24, "<=", 16.0, "V", "ASSUME (a deliberately wrong part)")
        for amps in UV_AMPS:
            tj3, p3 = junction(T_HOT, PF_RTH, amps, PF_RDS, PF_K)
            tj2, p2 = junction(T_HOT, NF_RTH, amps, NF_RDS_4V, NF_K)
            s.info(f"{amps:g} A: heat in Q3", p3, "W", "IRF4905 RDS(on) 0.02 ohm, Fig. 4")
            s.info(f"{amps:g} A: Q3 junction temperature", tj3, "C", "IRF4905 TJ max 175 C, RthJA 62 C/W", "<=", PF_TJ)
            s.info(f"{amps:g} A: heat in Q2", p2, "W", "IRLZ44N RDS(on) 0.035 ohm (4 V row), Fig. 4")
            s.info(f"{amps:g} A: Q2 junction temperature", tj2, "C", "IRLZ44N TJ max 175 C, RthJA 62 C/W", "<=", NF_TJ, f"metal tab about {tj2 - p2 * NF_RTH_JC:.0f} C")
            s.info(f"{amps:g} A: heat in D4 (zero at 100 % duty; shown: a fully inductive light dimmed to 50 %, the worst case for D4)", amps / 2 * SB560_VF, "W", "SB560 VF max 0.65 V")
            s.info(f"{amps:g} A: heat in F2 (0.05 ohm maximum)", amps ** 2 * F2_R1MAX, "W", "MFR MF-R500 R1max")

        def big(rth, r25, curve, tj, ta=T_HOT):
            return largest(lambda i: junction(ta, rth, i, r25, curve)[0] <= tj, 0.1, 40.0)

        q2_abs, q2_des = big(NF_RTH, NF_RDS_4V, NF_K, NF_TJ), big(NF_RTH, NF_RDS_4V, NF_K, TJ_DESIGN)
        q3_abs, q3_des = big(PF_RTH, PF_RDS, PF_K, PF_TJ), big(PF_RTH, PF_RDS, PF_K, TJ_DESIGN)
        d4_heat = (SB560_TJ - T_HOT) / (SB560_RTH * SB560_VF)
        s.info("largest UV current Q2 carries without a heatsink at 50 C: junction at its 175 C limit", q2_abs, "A", "IRLZ44N TJ max; derived")
        s.info("largest UV current Q2 carries without a heatsink at 50 C: junction held to 125 C", q2_des, "A", "ASSUME (125 C design target)")
        s.info("largest UV current Q3 carries without a heatsink at 50 C: junction at its 175 C limit", q3_abs, "A", "IRF4905 TJ max; derived")
        s.info("largest UV current Q3 carries without a heatsink at 50 C: junction held to 125 C", q3_des, "A", "ASSUME (125 C design target)")
        s.info("largest AVERAGE current D4 carries at 50 C (its 5 A rating; heat alone would allow more)", min(SB560_IF, d4_heat), "A", "SB560 IF(AV) 5.0 A, TJ max 150 C, RthJA 25 C/W",
               note=f"heat alone: {d4_heat:.1f} A. D4's average current is at most the light's current x (1 - duty)")
        q2_pla = largest(lambda i: (lambda tj, p: tj - p * NF_RTH_JC)(*junction(T_HOT, NF_RTH, i, NF_RDS_4V, NF_K)) <= PLA_SOFTEN, 0.1, 40.0)
        s.info("largest UV current that keeps Q2's bare metal tab under 60 C in 50 C air (for PLA nearby)", q2_pla, "A", "ASSUME (PLA softens at about 60 C)")
        for t in (23, 40, 50):
            s.info(f"what the placeholder F2 (MF-R500) holds at {t} C, against a 5 A light", F2_IHOLD[t], "A", f"MFR derating table, MF-R500, {t} C", ">=", 5.0)
        for name, ih in F2_BIGGER_50.items():
            s.info(f"what a {name} holds at 50 C, against a 5 A light", ih, "A", "MFR derating table, 50 C", ">=", 5.0)
        s.text("Up to B.4 this section also covered the link W1 (one supply for everything). B.5 deleted W1: the UV branch always hangs on the 12 V input. "
               "The input budget that replaced those lines is section 18.")
        tj2_5, p2_5 = junction(T_HOT, NF_RTH, 5.0, NF_RDS_4V, NF_K)
        s.conclude(f"without heatsinks at 50 C: Q2 is the limit at {q2_abs:.1f} A (junction 175 C) or {q2_des:.1f} A (125 C); Q3 {q3_abs:.1f} A / {q3_des:.1f} A; D4 is not a limit.")
        s.conclude(f"at 5 A Q2 makes {eng(p2_5, 'W')} and sits at {tj2_5:.0f} C in 50 C air. Up to 3 A nothing needs a heatsink.")
        s.conclude(f"the placeholder F2 holds only {F2_IHOLD[40]:.2f} A at 40 C and {F2_IHOLD[50]:.2f} A at 50 C: a 5 A light needs the 7 A part (MF-R700, {F2_BIGGER_50['MF-R700']:.2f} A at 50 C).")
        self.assertTrue(ok)
        self.assertEqual(s.fails, [])


class T18_InputBudgetB5(unittest.TestCase):
    """Revision B.5 (decisions.md section 12): one 12 V adapter powers the board, the amplifier and the UV light."""

    def test_one_input_for_everything(self):
        s = Sec("18", "Revision B.5: one 12 V input for board, amplifier and UV light; UV current limits, adapter size, F2, VIN_RAW currents")
        s.text("B.5: the UV branch leaves the 12 V input (VIN_RAW) ahead of F1 and Q1 and runs through its own F2 and Q3 to UV OUT (J7, a 5 A DC jack: Wurth 694108301002, 5.5 x 2.5 mm, J1's body and holes with a 2.5 mm pin, so the 12 V adapter's 2.1 mm plug cannot enter).")
        s.text("So the input connector (J1 jack 5 A, or J1B screw terminal 17.5 A), the adapter and the input copper carry board + amplifier + UV light. F1 still carries only")
        s.text("the board and the amplifier (section 9). The UV light's current is unknown (decisions.md section 6): nearly all of this section is information.")
        v24 = V24 * (1 + SUPPLY_TOL)
        board = {}
        for label, rl, watts, eff, kind in audio_cases():
            board[(rl, kind)] = twelve_volt(watts, eff, LIGHTS_CAPPED)[2]
        cases = (("4 ohm speaker, sustained full power", board[(4.0, "full")]),
                 ("8 ohm speaker, sustained full power", board[(8.0, "full")]),
                 ("8 ohm speaker, normal volume", board[(8.0, "normal")]))
        worst = board[(4.0, "full")]

        # ---- gated: what the design fixes
        s.chk("+24 V in: UV OUT jack J7 voltage rating, supply +5 % (the UV branch sees the 12 V input)", v24, "<=", JACK_V, "V", "PM 6a (Wurth jack 30 V DC)")
        s.chk("design case through J1B: 4 ohm full power + capped lights + a 5 A UV light", worst + 5.0, "<=", TERM508_I, "A", "PM 6b (Phoenix MKDS 1,5: 17.5 A); DEC s3 (5 A light)")
        s.info("the same design case through the jack J1", worst + 5.0, "A", "PM 6a (Wurth jack 5 A)", "<=", JACK_I, "over: with a light this big use J1B, as decisions.md 2.6 says")
        _, _, f1_if_after = twelve_volt(1.25 * amp_power(4.0), AMP_EFF_LOUD, LIGHTS_CAPPED)
        ok = s.neg("negative control: F2 fed from +12V (after F1) instead of the input: F1 would carry 4 ohm full power + a 1 A light, fuse at 50 C",
                   f1_if_after + 1.0, "<=", FUSE_IHOLD[50], "A", "MFR derating table, MF-R300, 50 C", "why F2 sits on VIN_RAW, ahead of F1")

        # ---- largest UV current
        def big(rth, r25, curve):
            return largest(lambda i: junction(T_HOT, rth, i, r25, curve)[0] <= TJ_DESIGN, 0.1, 40.0)
        path = (("J7 UV OUT jack rating", JACK_I),
                ("F2 placeholder MF-R500 hold at 50 C", F2_IHOLD[50]),
                ("Q2 with no heatsink, 50 C air, junction 125 C", big(NF_RTH, NF_RDS_4V, NF_K)),
                ("Q3 with no heatsink, 50 C air, junction 125 C", big(PF_RTH, PF_RDS, PF_K)))
        s.text("Largest UV current: the input connector's rating less the board and amplifier, and then the UV path's own limits (J7's 5 A, the F2 placeholder,")
        s.text("Q2 and Q3 with no heatsink at 50 C held to the 125 C design junction, section 17). D4 is not a limit (section 17).")
        lim_rows = []
        for conn, rating in (("J1 jack", JACK_I), ("J1B screw terminal", TERM508_I)):
            for label, b in cases:
                room = rating - b
                s.info(f"{conn}: largest UV current the connector allows, {label} (rating less board and amplifier)", room, "A",
                       "PM 6a (5 A)" if rating == JACK_I else "PM 6b (17.5 A)")
                order = sorted((("the input connector " + conn, room),) + path, key=lambda t: t[1])
                name, val = order[0]
                then = "; ".join(f"{n} {v:.2f} A" for n, v in order[1:3])
                lim_rows.append((conn, label, f"{b:.2f}", f"{room:.2f}", f"{val:.2f}", name, then))
        s.table("UV current limits (B.5: everything from one 12 V input)",
                ("Input connector", "Speaker and volume (lights capped)", "Board + amplifier (A)", "Connector allows for UV (A)",
                 "Largest UV current (A)", "Set by", "Next limits above it"), lim_rows)
        s.text(f"With a heatsink on Q2 and the MF-R700 in F2 ({F2_BIGGER_50['MF-R700']:.2f} A at 50 C), the UV path's limit becomes J7's {JACK_I:g} A.")

        # ---- adapter
        s.text(f"Adapter. The figure under review is '12 V, at least {ADAPTER_I:g} A / {ADAPTER_I * V12:g} W' (TODO.md). It must supply board + amplifier + UV light:")
        for amps in UV_AMPS:
            for label, b in (("4 ohm full power", worst), ("8 ohm normal volume", board[(8.0, "normal")])):
                s.info(f"adapter current with a {amps:g} A UV light, {label}", b + amps, "A", f"TASK: {ADAPTER_I:g} A adapter", "<=", ADAPTER_I)
        s.info("adapter power for that figure at 12 V", ADAPTER_I * V12, "W", "TASK (B.5)", note="consistent: 5 A x 12 V = 60 W")
        hold23 = FUSE_IHOLD[23] + F2_IHOLD[23]
        trip23 = FUSE_ITRIP[23] + F2_ITRIP[23]
        s.info("F1 and F2 hold currents together at 23 C (can flow for hours with neither fuse opening) against the J1 jack", hold23, "A",
               "MFR derating table (MF-R300 3 A, MF-R500 5 A); PM 6a (5 A)", "<=", JACK_I,
               "no fuse protects J1 itself in B.5: only the adapter's own current limit does")
        s.info("F1 and F2 trip currents together at 23 C (the most that can flow before either fuse must open) against J1B", trip23, "A",
               "MFR Itrip (MF-R300 6 A, MF-R500 10 A); PM 6b (17.5 A)", "<=", TERM508_I)

        # ---- F2
        s.text("F2 placeholder (MF-R500). B.5 does not change the current F2 carries (the UV light's alone) or the voltage it sees (the 12 V input; 30 V rating, gated in 17).")
        s.info("F2 placeholder hold at 50 C against the largest UV current J1 allows at 8 ohm normal volume", F2_IHOLD[50], "A",
               "MFR derating table, MF-R500, 50 C", ">=", JACK_I - board[(8.0, "normal")])
        s.info("F2 placeholder trip current at 23 C against the UV OUT jack's 5 A", F2_ITRIP[23], "A", "MFR Itrip; PM 6a (5 A)", "<=", JACK_I,
               "a PTC does not protect a 5 A jack against a 5 to 10 A overload; the light is the load, the adapter's limit is the backstop")

        # ---- VIN_RAW currents for copper sizing
        b4 = worst
        uv_max = JACK_I                      # the most the UV branch carries in normal use: J7's rating, the 5 A design light
        f1h, f1t, f2h, f2t = FUSE_IHOLD[23], FUSE_ITRIP[23], F2_IHOLD[23], F2_ITRIP[23]
        segs = (("1. 12 V input: J1 pin 1 / J1B pin 1 to the F1/F2 split (VIN_RAW), and its ground return to J1/J1B pin 2",
                 b4 + uv_max, f1h + f2h, f1t + f2t,
                 "(a) adapter in UV OUT: none; (b) plus the light in 12V IN: the light's 3 to 5 A, backwards from the split out to J1"),
                ("2. F1 branch: the split to F1 pin 1 (VIN_RAW), then F1, Q1, +12V",
                 b4, f1h, f1t, "(a), (b): the board's own 0.26 to 2.19 A, fed backwards through F2 into the split"),
                ("3. UV branch out: the split to F2 pin 1 (VIN_RAW), F2, Q3 (UV_PSU_P, UV_LIGHT_P) to J7 centre",
                 uv_max, f2h, f2t, "(a): up to 2.19 A backwards; (b): up to 6.58 A backwards (5 A light, full power: over the hold, under the trip); "
                 "(e): J7 centre to D4 carries the reversed adapter's own limit, 5.5 to 7.5 A for a 5 A adapter"),
                ("4. UV branch back: J7 sleeve to Q2 drain (UV_LIGHT_N), Q2 source to ground",
                 uv_max, f2h, f2t, "(a), (b): as row 3, through Q2's body diode; (e): J7 sleeve to D4 as row 3"))
        rows = []
        for name, normal, hold, trip, mis in segs:
            rows.append((name, f"{normal:.2f}", f"{hold:.2f}", f"{trip:.2f}", f"{trace_width_mm(hold):.2f}", mis))
            s.info(f"VIN_RAW copper, {name[:2].strip('.')}: current for sizing (fuse hold, 23 C)", hold, "A", "MFR derating table; DEC 12",
                   note=f"normal use at worst {normal:.2f} A; before a fuse must open {trip:.2f} A")
        s.table("VIN_RAW currents for copper sizing",
                ("Segment", "Normal use, worst (A): 4 ohm full power, capped lights, 5 A UV light", "Long term, no fuse opens: hold at 23 C (A)",
                 "Fault ceiling: trip at 23 C (A)", "Track width for the hold figure, 1 oz outer, 10 C rise (mm)",
                 "Plug in the wrong socket (figures from tests/sim circuit 6, B.5 run)"),
                rows)
        s.text("Through J1 alone row 1 stops at the jack's 5 A; its normal figure needs J1B. Size each row for at least the hold figure; the trip figure is what a")
        s.text("large adapter can push before a fuse must open. Widths use the IPC-2221 formula from memory (ASSUMPTION), outer layer; inner or plane copper needs more.")

        r1 = [r for r in lim_rows if r[0] == "J1 jack"]
        s.conclude(f"through the J1 jack the largest UV light is {r1[0][4]} A with a 4 ohm speaker at full power, {r1[1][4]} A with the 8 ohm at full power and "
                   f"{r1[2][4]} A at normal volume (set by {r1[2][5]}). Through J1B the input is never the limit: the UV path is (F2 placeholder, then Q2 without a heatsink, then J7's 5 A).")
        s.conclude(f"adapter: '12 V, at least 5 A / 60 W' is right as the size for J1 (5 A x 12 V = 60 W), but 'at least' must not mean more on J1: F1 and F2 together hold "
                   f"{hold23:g} A for hours and no fuse protects the 5 A jack. On J1 use an adapter rated 5 A; a bigger one only with J1B.")
        s.conclude(f"F2: the MF-R500 placeholder is still a sound placeholder for a light up to {F2_IHOLD[50]:.2f} A in a 50 C case; for a 5 A light the MF-R700 as before. "
                   "B.5 does not move F2's sizing; it only means F2's fault current now comes through J1 and the adapter.")
        s.conclude(f"copper: the input copper (row 1) carries {hold23:g} A long term ({trip23:g} A before a fuse must open); the UV branch {f2h:g} A ({f2t:g} A).")
        self.assertTrue(ok)
        self.assertEqual(s.fails, [])


def uv_ripple(amps, duty, freq, c1_esr=None, amp_cap=None, amp_esr=None, amp=True, harmonics=401):
    """Ripple currents (A rms) in C1, C5 and the amplifier's own capacitor while the UV light is dimmed.
    A hand harmonic sum (steady state, phasors): the UV current is a 0 / amps square wave at `duty`, drawn from VIN_RAW.
    Each harmonic of it divides between the adapter lead (ADAPTER_R_OUT + j w INRUSH_L) and the capacitors on +12V,
    reached back through F1 and Q1 (their lowest resistance, FUSE_RMIN + PF_RDS: the worst case for C1). On +12V, C1,
    C5 and the amplifier's capacitor (behind its jumper) share it by their impedances. Returns (C1, C5, amplifier)."""
    c1_esr = C1_ESR if c1_esr is None else c1_esr
    amp_cap = AMP_CAP * (1 + CAP_TOL) if amp_cap is None else amp_cap
    amp_esr = AMP_ESR if amp_esr is None else amp_esr
    s1 = s5 = sa = 0.0
    for n in range(1, harmonics + 1):
        a = 2 * amps / (n * math.pi) * abs(math.sin(n * math.pi * duty))     # peak of harmonic n
        if a < 1e-12:
            continue
        w = 2 * math.pi * n * freq
        z1 = c1_esr + 1 / (1j * w * C1_F)
        z5 = C5_ESR + 1 / (1j * w * C5_F)
        za = AMP_JUMPER_R + amp_esr + 1 / (1j * w * amp_cap)
        zp = 1 / (1 / z1 + 1 / z5 + (1 / za if amp else 0))
        zlead = ADAPTER_R_OUT + 1j * w * INRUSH_L
        v = a * zlead / (zlead + FUSE_RMIN + PF_RDS + zp) * zp            # ripple on +12V
        s1 += abs(v / z1) ** 2 / 2
        s5 += abs(v / z5) ** 2 / 2
        sa += (abs(v / za) ** 2 / 2) if amp else 0.0
    return math.sqrt(s1), math.sqrt(s5), math.sqrt(sa)


class T19_UvPwm25kHz(unittest.TestCase):
    """2026-12-17: the UV PWM moved from 1 kHz to 25 kHz, above hearing (tests/sim/UV_AUDIO_NOISE.md)."""

    def test_uv_pwm_25khz(self):
        s = Sec("19", "UV PWM at 25 kHz (the code since 2026-12-17): Q2 switching heat, C1 and C5 ripple current, D4, gate drive")
        f, f_old = UV_PWM_F, UV_PWM_F_OLD
        i_max = F2_IHOLD[50]          # the largest UV light the board allows (section 18: the F2 placeholder's hold at 50 C)
        s.text("Since B.5 the UV light shares the 12 V adapter with the amplifier. At 1 kHz its switched current was heard in the speaker "
               "(tests/sim/UV_AUDIO_NOISE.md), so the code now runs the PWM at 25 kHz, above hearing. Everything that grows with the "
               "frequency is worked out again here: Q2's switching loss, the ripple current in C1 and C5, D4's freewheel current, the gate drive.")
        s.text(f"Cases: the largest UV light the board allows, {i_max:g} A (section 18), and the 5 A design light, 50 C air, no heatsink. "
               "Sections 6 and 7 keep their 1 kHz figures for the record.")

        # ---- Q2: the switching-time method of section 6 (6.14 and 6.15), unchanged
        i_on = (V5_MIN - NF_VPLATEAU) / (100 + U4_ROUT_HIGH)
        i_off = NF_VPLATEAU / (100 + U4_ROUT_LOW)
        q_sw = NF_QGD + NF_QGS / 2
        t_sw = q_sw / i_on + q_sw / i_off
        s.chk("Q2 switching time, turn-on + turn-off (section 6's upper bound), against one PWM period at 25 kHz", t_sw, "<=", 1 / f, "s",
              "derived (6.14); TASK: 25 kHz", "Q2 finishes both edges in every period, even at the hand's bound")
        s.info("one duty step at 25 kHz (one count of the code's 255)", 1 / (UV_PWM_STEPS * f), "s", "derived",
               note=f"{1 / (UV_PWM_STEPS * f_old) * 1e6:.2f} us at 1 kHz. Shorter than Q2's edges: tests/sim measures what that does to the bottom and top of the fade")
        psw = {}
        for amps in (i_max, 5.0):
            psw[amps] = f * 0.5 * V12 * amps * t_sw
            s.info(f"switching loss at 25 kHz, {amps:g} A, 12 V supply (upper bound: half V x I x t per edge, section 6's method)", psw[amps], "W", "derived (method of 6.15)",
                   note=f"{psw[amps] * f_old / f * 1e3:.0f} mW at 1 kHz")
        tj_old, _ = junction(T_HOT, NF_RTH, i_max, NF_RDS_4V, NF_K, psw[i_max] * f_old / f)
        s.info(f"for comparison, at 1 kHz: Q2 junction, {i_max:g} A, PWM just under 100 %, 50 C air, no heatsink", tj_old, "C",
               "ASSUME (125 C design target)", "<=", TJ_DESIGN)
        tj = {}
        for amps, lim, src in ((i_max, TJ_DESIGN, "ASSUME (125 C design target)"), (5.0, NF_TJ, "IRLZ44N TJ max 175 C")):
            tj[amps], p = junction(T_HOT, NF_RTH, amps, NF_RDS_4V, NF_K, psw[amps])
            s.info(f"Q2 junction, {amps:g} A, PWM at 25 kHz just under 100 % (conduction at the 4 V row + section 6's switching bound), 50 C air, no heatsink",
                   tj[amps], "C", src, "<=", lim, note=f"{p:.2f} W in total; the hand bound, not an expected value")
        k125 = interp(NF_K, TJ_DESIGN)
        p_cond125 = i_max ** 2 * NF_RDS_4V * k125
        p_allow = (TJ_DESIGN - T_HOT) / NF_RTH - p_cond125
        t_allow = p_allow / (f * 0.5 * V12 * i_max)
        s.info(f"switching loss Q2 can take at 25 kHz, {i_max:g} A, 50 C air, before its junction reaches 125 C", p_allow, "W",
               "derived: (125 - 50) / 62 C/W less conduction at 125 C (4 V row)", note=f"conduction then {p_cond125:.2f} W")
        s.info("the same budget as a switching time (turn-on + turn-off, half V x I x t per edge)", t_allow, "s", "derived")
        s.info("section 6's switching-time bound against that budget", t_sw, "s", "derived (6.14)", "<=", t_allow,
               f"{t_sw / t_allow:.1f} times the budget: the hand method cannot show Q2 cool enough at 25 kHz")
        e_needed = p_allow / f            # switching energy per period at the budget (P = (E_on + E_off) x f), for tests/sim
        s.info(f"the same budget as switching energy per period (E_on + E_off), {i_max:g} A", e_needed, "J", "derived",
               note="tests/sim measures E_on + E_off on the model (check 2.26)")
        s.note(f"the hand bound uses the datasheet's MAXIMUM gate-drain charge, 25 nC, measured with a 44 V swing; here the swing is 12 V. "
               "At 1 kHz the bound was harmless (about 12 times the switching energy tests/sim measures, check 2.07); at 25 kHz it is not.")

        # ---- C1, C5 and the amplifier's capacitor: ripple current
        grid = [(e1, ac, ae) for e1 in (C1_ESR_LOW, C1_ESR) for ac in (AMP_CAP * (1 - CAP_TOL), AMP_CAP * (1 + CAP_TOL)) for ae in (AMP_ESR, AMP_ESR_HI)]

        def worst_c1(amps, duty, freq, amp=True):
            return max(uv_ripple(amps, duty, freq, e1, ac, ae, amp)[0] for e1, ac, ae in grid)

        c1_w = worst_c1(i_max, 0.5, f)
        s.chk(f"C1 ripple current, 25 kHz, {i_max:g} A light at 50 % duty (the worst), amplifier plugged in; worst of C1 ESR 0.035 / 0.07 ohm, "
              "amplifier capacitor 0.8 / 1.2 mF and 0.07 / 0.15 ohm", c1_w, "<=", C1_RIPPLE, "A",
              "ASSUME (Panasonic FR listing 1.79 A, conditions not confirmed)", "hand harmonic sum, 401 harmonics")
        c1_sim, c5_sim, amp_sim = uv_ripple(i_max, 0.5, f)
        s.info(f"C1 ripple current, the simulation's case (C1 0.07 ohm, amplifier 1.2 mF / 0.07 ohm), 25 kHz, {i_max:g} A, 50 %", c1_sim, "A",
               "ASSUME", "<=", C1_RIPPLE, "tests/sim compares its transient against this line")
        s.info(f"C1 ripple current, the same case at 1 kHz (for comparison)", uv_ripple(i_max, 0.5, f_old)[0], "A", "ASSUME", "<=", C1_RIPPLE)
        s.info(f"C1 ripple current, 25 kHz, {i_max:g} A, 50 %, AMPLIFIER UNPLUGGED (C1 0.07 ohm)", uv_ripple(i_max, 0.5, f, amp=False)[0], "A",
               "ASSUME", "<=", C1_RIPPLE, "the amplifier's capacitor no longer takes its share")
        s.info(f"C1 ripple current, 25 kHz, {i_max:g} A, 50 %, amplifier unplugged and C1 at 0.035 ohm", uv_ripple(i_max, 0.5, f, C1_ESR_LOW, amp=False)[0], "A",
               "ASSUME", "<=", C1_RIPPLE)
        s.info("C1 ripple current, 25 kHz, 5 A light, 50 %, amplifier plugged in, worst of the same grid", worst_c1(5.0, 0.5, f), "A", "ASSUME", "<=", C1_RIPPLE)
        duties = [k / 50 for k in range(1, 50)]
        fade = math.sqrt(sum(worst_c1(i_max, d, f) ** 2 for d in duties) / len(duties))
        s.info(f"C1 ripple current averaged (rms) over a whole fade, duty 0 to 100 %, {i_max:g} A, worst of the grid", fade, "A", "derived", "<=", C1_RIPPLE,
               "a fade lasts 10 s; there are two per show of about 183 s (UV_AUDIO_NOISE.md section 5), at 0 % and 100 % there is no ripple")
        c5_w = max(uv_ripple(i_max, 0.5, f, e1, ac, ae)[1] for e1, ac, ae in grid)
        s.info(f"C5 (22 uF, 0.5 ohm ASSUMED) ripple current, 25 kHz, {i_max:g} A, 50 %, amplifier plugged in, worst of the grid", c5_w, "A", "ASSUME",
               note=f"{uv_ripple(i_max, 0.5, f, amp=False)[1]:.3f} A with the amplifier unplugged; {c5_sim:.3f} A in the simulation's case. C5's part is not chosen, so it has no rating here")
        s.info(f"the amplifier's own capacitor, ripple current, 25 kHz, {i_max:g} A, 50 % (simulation's case)", amp_sim, "A", "ASSUME",
               note=f"{uv_ripple(i_max, 0.5, f_old)[2]:.3f} A at 1 kHz; that capacitor's rating is not known")
        s.text("C2 sits on +5V behind the regulator, so the UV ripple reaches it only through the regulator: it is not counted here.")

        # ---- D4: the light's wiring inductance freewheels through D4 at every turn-off, now 25 times as often
        d4 = {}
        for amps in (i_max, 5.0):
            e = 0.5 * LIGHT_L * amps ** 2
            d4[amps] = (e * f / SB560_VF, T_HOT + SB560_RTH * e * f)
            s.info(f"D4 average current, {amps:g} A LED light with 5 uH of wiring, 25 kHz (energy per pulse / 0.65 V x f, upper bound)", d4[amps][0], "A",
                   "ASSUME (5 uH of cable)", "<=", SB560_IF, f"{e * f_old / SB560_VF * 1e3:.0f} mA at 1 kHz (section 7)")
            s.info(f"D4 junction, the same, all the stored energy taken in D4 (upper bound), 50 C air", d4[amps][1], "C",
                   "SB560 TJ max 150 C, RthJA 25 C/W typical", "<=", SB560_TJ, f"{e * f:.2f} W")

        # ---- gate drive
        p_gate = NF_QG * V5_MAX * f
        s.chk("Q2 gate-drive power at 25 kHz (Qg x V x f; upper bound: all of it in R13)", p_gate, "<=", R_WATT, "W",
              "IRLZ44N Qg 48 nC; DEC s2 (0.25 W resistors)")
        s.info("U4 output current charging and emptying Q2's gate, average", 2 * NF_QG * f, "A", "IRLZ44N Qg 48 nC", "<=", U4_IO_REC)
        s.info(f"C1 ripple current, the simulation's case ({i_max:g} A, 25 kHz, 50 %), against the Nichicon UVR1V471MPD that the order list allowed until 2026-12-17",
               c1_sim, "A", "Nichicon UVR1V471MPD 650 mA (RS / Future listing, conditions not stated)", "<=", C1_RIPPLE_UVR,
               f"worst case with the amplifier plugged in {eng(c1_w, 'A')}. Even a high-frequency factor of 1.5 on 650 mA does not reach that: removed from the order list, order the Panasonic FR")

        s.conclude(f"Q2: section 6's hand bound gives {eng(psw[i_max], 'W')} of switching loss and {tj[i_max]:.0f} C at {i_max:g} A ({tj[5.0]:.0f} C at 5 A). "
                   f"That bound cannot clear 25 kHz: Q2 can take only {eng(p_allow, 'W')} of switching at 50 C air before 125 C, which means both edges "
                   f"within {eng(t_allow, 's')} together ({eng(e_needed, 'J')} per period), and the bound is {eng(t_sw, 's')}. The simulation measures "
                   "the edges on the model and gates Q2's temperature at 25 kHz (tests/sim 2.26 to 2.28); only that model and a thermometer on the "
                   "first unit clear Q2 at 25 kHz. NOT CONFIRMED by hand.")
        s.conclude(f"C1: {eng(c1_w, 'A')} rms at the worst point of a {i_max:g} A fade with the amplifier plugged in, against 1.79 A for the Panasonic FR "
                   f"(a listing figure, conditions not confirmed). The Nichicon UVR the order list allowed until 2026-12-17 is listed at 650 mA: not enough at 25 kHz, so C1 must be the FR (the order list now names only the FR). "
                   f"With the amplifier unplugged it reaches "
                   f"{eng(uv_ripple(i_max, 0.5, f, C1_ESR_LOW, amp=False)[0], 'A')}, but only for moments of each 10 s fade.")
        s.conclude(f"D4 with 5 uH of wiring: up to {d4[5.0][0]:.1f} A average and {d4[5.0][1]:.0f} C at 5 A (upper bounds), inside its 5 A and 150 C. "
                   f"Gate drive {eng(p_gate, 'W')}: nothing.")
        self.assertEqual(s.fails, [])


def show_counts(stuck=None, gap=None):
    """Section 20. The UV duty count (0 to 255, as UVLightController::SetBrightness sets it: int(brightness x 255)) at the middle
    of every SHOW_DT step of one show cycle at the shortest repeat. A visitor's cycle: introduction (dark), presentation (ramp,
    hold, fade, dark tail), exit and idle (dark). gap: staff skip the dark parts instead, so the cycle is the presentation up to
    the end of its fade plus `gap` s of dark. stuck: the UV held at that brightness for the whole cycle (a planted fault).
    Returns (cycle length in s as stepped, list of counts)."""
    b80 = min(1.0, UV_RAMP_RATE * UV_FADE_AT)                      # brightness when the fade starts
    lit_until = min(SHOW_PRES, UV_FADE_AT + b80 / UV_FADE_RATE)    # into the presentation, when the fade reaches 0
    if gap is None:
        lead, cycle = SHOW_INTRO, SHOW_INTRO + SHOW_PRES + SHOW_EXIT + SHOW_IDLE_MIN
    else:
        lead, cycle = 0.0, lit_until + gap
    steps = int(round(cycle / SHOW_DT))
    counts = []
    for k in range(steps):
        e = (k + 0.5) * SHOW_DT - lead                              # time into the presentation
        if stuck is not None:
            b = stuck
        elif e < 0 or e >= lit_until:
            b = 0.0
        elif e < UV_FADE_AT:
            b = min(1.0, UV_RAMP_RATE * e)
        else:
            b = max(0.0, b80 - UV_FADE_RATE * (e - UV_FADE_AT))
        counts.append(int(min(1.0, max(0.0, b)) * UV_PWM_STEPS))
    return steps * SHOW_DT, counts


def q2_over_shows(counts, psw, cth, amps, ta=None, max_shows=60):
    """Section 20. Q2's junction over back-to-back shows. One thermal capacity cth (J/K) on the tab, RthJA - RthJC from the tab
    to the air at ta, and the junction RthJC above the tab with no capacity of its own (it follows the heat at once: the
    pessimistic side). Heat in each step: duty x I^2 x the 4 V-row RDS(on) risen with the junction (Fig. 4), plus psw while
    0 < duty < 255 (both edges in every period; at 0 and 255 there are none). Exact exponential step for the tab. Starts with
    the tab at ta and runs shows until the peak moves by under 0.01 C. Returns a dict: peak (the highest), first (the first
    show's peak), shows (how many ran), avg (heat averaged over the last show, W), at (s into the cycle of the last show's
    peak). A peak of inf means the junction ran away (over 1000 C)."""
    ta = T_HOT if ta is None else ta
    rca = NF_RTH - NF_RTH_JC
    decay = math.exp(-SHOW_DT / (rca * cth))
    i2r = amps * amps * NF_RDS_4V
    tc = tj = ta
    peaks, p_avg, at = [], 0.0, 0.0
    for _ in range(max_shows):
        pk, esum, at = ta, 0.0, 0.0
        for k, n in enumerate(counts):
            p = (psw if 0 < n < UV_PWM_STEPS else 0.0) + n / UV_PWM_STEPS * i2r * interp(NF_K, tj)
            t_end = ta + rca * p
            tc = t_end + (tc - t_end) * decay
            tj = tc + NF_RTH_JC * p
            if tj > 1000:
                return dict(peak=math.inf, first=(peaks or [math.inf])[0], shows=len(peaks) + 1, avg=math.inf, at=(k + 1) * SHOW_DT)
            if tj > pk:
                pk, at = tj, (k + 1) * SHOW_DT
            esum += p
        peaks.append(pk)
        p_avg = esum / len(counts)
        if len(peaks) > 1 and abs(peaks[-1] - peaks[-2]) < 0.01:
            break
    return dict(peak=max(peaks), first=peaks[0], shows=len(peaks), avg=p_avg, at=at)


def show_phase(at):
    """Section 20: where in a visitor's show cycle a moment falls (for the notes)."""
    e = at - SHOW_INTRO
    b80 = min(1.0, UV_RAMP_RATE * UV_FADE_AT)
    if e < 0:
        return "the introduction"
    if e < min(1.0 / UV_RAMP_RATE, UV_FADE_AT):
        return f"the ramp, {e:.1f} s into the presentation"
    if e < UV_FADE_AT:
        return f"the full-on hold, {e:.1f} s into the presentation"
    if e <= UV_FADE_AT + b80 / UV_FADE_RATE + SHOW_DT:
        return f"the fade, {e:.1f} s into the presentation"
    return "the dark part of the show"


class T20_Q2OverShows(unittest.TestCase):
    """2026-12-17: Q2 at 25 kHz over a real show. Section 19 took a fixed duty just under 100 % for ever; the code switches the
    UV light at part brightness only during its two 10 s fades, holds it full (no switching) in between, and keeps it dark for
    the rest of the show."""

    def test_q2_over_shows(self):
        s = Sec("20", "Q2 over back-to-back shows at 25 kHz: junction temperature with the code's real UV profile, 3.85 A light, 50 C air, no heatsink")
        i_max = F2_IHOLD[50]          # the largest UV light the board allows (section 18), as section 19
        # section 19's switching bound (section 6's method), worked out again from the same figures
        i_on = (V5_MIN - NF_VPLATEAU) / (100 + U4_ROUT_HIGH)
        i_off = NF_VPLATEAU / (100 + U4_ROUT_LOW)
        q_sw = NF_QGD + NF_QGS / 2
        psw_hand = UV_PWM_F * 0.5 * V12 * i_max * (q_sw / i_on + q_sw / i_off)
        cycle, counts = show_counts(UV_STUCK)
        t_sw = sum(1 for n in counts if 0 < n < UV_PWM_STEPS) * SHOW_DT
        t_full = sum(1 for n in counts if n >= UV_PWM_STEPS) * SHOW_DT
        tau = (NF_RTH - NF_RTH_JC) * Q2_CTH
        s.text("Section 19's Q2 temperatures at 25 kHz are steady states at a fixed duty just under 100 %: full conduction plus "
               "switching for ever. The code does not do that (firmware_button/MagicMillipod, read 2026-12-17): only the presentation "
               "lights the UV; its brightness rises 0.1 per second from 0 to full (10 s), holds full until 80 s, falls 0.1 per second "
               "to 0 (10 s) and stays dark for the rest of the presentation; every other state sets it to 0. At full (duty 255) the "
               "pin is held high and Q2 does not switch: conduction only.")
        s.text("Shortest repeat: the states follow each other by their own timers (introduction 52 s, presentation 121 s, exit 10 s), "
               "then Idle blocks for its 1.01 s sound-board reset, lights ring 3, and a visitor's press starts the next show at once. "
               "The staff button can skip states (StateMachine::AdvanceToNextState, a long press for ResetToIdle); that is not the "
               "visitor's show, so it is excluded from the gated rows and shown as information (20.10, 20.11).")
        s.text("Heat model: one thermal capacity on Q2's tab, (RthJA - RthJC) = 60.6 C/W from the tab to the 50 C air, the junction "
               "RthJC = 1.4 C/W above the tab with no capacity of its own (it follows the heat at once). Conduction: duty x I^2 x the "
               "4 V-row RDS(on), risen with the junction (Fig. 4), as sections 6, 17 and 19. Switching: the same loss in every period "
               "while 0 < duty < 255, (a) section 6's hand bound (19.03), (b) the simulation's (tests/sim 2.26). Back-to-back shows "
               "from a tab at 50 C until the peak settles (0.01 C), stepped in 0.1 s.")
        s.text("Pass/fail here, at the task's limits: the peak junction temperature over back-to-back shows under 175 C with section 6's "
               "hand switching bound (a), and under the 125 C design target with the simulation's switching loss (b), both with the "
               "deliberately low thermal capacity. Half that capacity, the first show from cold and the staff-skip case are information. "
               "The planted fault (the UV held at 50 % for the whole show) is a negative control here and an entry in the sweep.")
        s.info("shortest repeat: one show cycle when a visitor presses the moment ring 3 lights", SHOW_INTRO + SHOW_PRES + SHOW_EXIT + SHOW_IDLE_MIN,
               "s", "firmware state files (named at the constants)",
               note=f"introduction {SHOW_INTRO:g} s dark + presentation {SHOW_PRES:g} s + exit {SHOW_EXIT:g} s + idle {SHOW_IDLE_MIN:g} s (sound-board reset)")
        s.info("time per show that Q2 switches (0 < duty < 255: the ramp and the fade)", t_sw, "s", "derived from the code's UV profile",
               note=f"full on (no switching) {t_full:g} s; dark {cycle - t_sw - t_full:.0f} s")
        s.info("thermal capacity of Q2: the copper tab alone at the datasheet's smallest outline (DELIBERATELY LOW)", Q2_CTH, "J/K",
               "PM 6e outline (E 9.65, D 14.22, A1 1.14 mm, hole 4.08 mm); copper 3.45 J/(cm3 K) ASSUME",
               note="no source in the project files gives a capacity. Left out: the plastic body, the leads, the die, the board copper "
                    "(a whole TO-220 of about 2 g is about 1 J/K, from memory)")
        s.info("time constant, tab to air: (RthJA - RthJC) x that capacity", tau, "s", "IRLZ44N RthJA 62, RthJC 1.4 C/W",
               note=f"{tau / 2:.1f} s at half the capacity")
        a = q2_over_shows(counts, psw_hand, Q2_CTH, i_max)
        s.chk("(a) Q2 peak junction over back-to-back shows, section 6's hand switching bound", a["peak"], "<=", NF_TJ, "C",
              "IRLZ44N TJ max 175 C; TASK (gate)",
              f"switching {eng(psw_hand, 'W')} while 0 < duty < 255; peak in {show_phase(a['at'])}; first show "
              f"{a['first']:.1f} C, settled after {a['shows']} shows; heat averaged over a show {a['avg']:.2f} W")
        a_half = q2_over_shows(counts, psw_hand, Q2_CTH / 2, i_max)
        s.info("(a) the same with half the thermal capacity", a_half["peak"], "C", "IRLZ44N TJ max 175 C", "<=", NF_TJ,
               f"{Q2_CTH / 2:.3f} J/K; peak in {show_phase(a_half['at'])}")
        b = q2_over_shows(counts, Q2_PSW_SIM, Q2_CTH, i_max)
        s.chk("(b) Q2 peak junction over back-to-back shows, the simulation's switching loss", b["peak"], "<=", TJ_DESIGN, "C",
              "ASSUME (125 C design target); switching: tests/sim 2.26",
              f"switching {eng(Q2_PSW_SIM, 'W')} while 0 < duty < 255; peak in {show_phase(b['at'])}; first show "
              f"{b['first']:.1f} C, settled after {b['shows']} shows; heat averaged over a show {b['avg']:.2f} W")
        b_half = q2_over_shows(counts, Q2_PSW_SIM, Q2_CTH / 2, i_max)
        s.info("(b) the same with half the thermal capacity", b_half["peak"], "C", "ASSUME (125 C design target)", "<=", TJ_DESIGN,
               f"{Q2_CTH / 2:.3f} J/K; peak in {show_phase(b_half['at'])}")
        _, stuck_counts = show_counts(0.5)
        stuck_pk = q2_over_shows(stuck_counts, psw_hand, Q2_CTH, i_max)["peak"]
        s.neg("planted fault: the UV held at 50 % for the whole show, method (a)", stuck_pk, "<=", NF_TJ, "C", "IRLZ44N TJ max 175 C",
              "switching all show, no dark time: the check must see it")
        staff = {}
        _, sc = show_counts(gap=STAFF_GAP)
        for key, psw, lim, src in (("a", psw_hand, NF_TJ, "IRLZ44N TJ max 175 C"), ("b", Q2_PSW_SIM, TJ_DESIGN, "ASSUME (125 C design target)")):
            staff[key] = (q2_over_shows(sc, psw, Q2_CTH, i_max)["peak"], q2_over_shows(sc, psw, Q2_CTH / 2, i_max)["peak"])
            s.info(f"staff skip every dark part ({key}): cycle = presentation to the end of its fade + {STAFF_GAP:g} s dark", staff[key][0], "C",
                   src + "; staff gap ASSUME", "<=", lim, f"{staff[key][1]:.1f} C at half the capacity; not a visitor's show")
        verdict_a = "UNDER" if a["peak"] <= NF_TJ else "OVER"
        s.conclude(f"(a) with section 6's hand switching bound ({eng(psw_hand, 'W')}) Q2 peaks at {a['peak']:.1f} C over back-to-back "
                   f"shows, {verdict_a} 175 C ({a_half['peak']:.1f} C at half the capacity); the peak is in {show_phase(a['at'])}. "
                   f"The 319 C of 19.06 is a fixed duty held for ever; the show switches Q2 only {t_sw:g} s in every {cycle:.0f} s "
                   f"and the tab's capacity carries it through the fades.")
        s.conclude(f"(b) with the simulation's switching loss ({eng(Q2_PSW_SIM, 'W')}) the peak is {b['peak']:.1f} C, against the 125 C "
                   f"target ({b_half['peak']:.1f} C at half the capacity), in {show_phase(b['at'])}.")
        s.conclude(f"the capacity is deliberately low (copper tab only, {Q2_CTH:.2f} J/K) and nothing in the project files confirms it: "
                   f"a smaller real capacity raises the (a) peak (half gives {a_half['peak']:.1f} C). Staff skipping every dark part gives "
                   f"{staff['a'][0]:.1f} C by (a) ({staff['a'][1]:.1f} C at half the capacity): information, not a visitor's show. Staff "
                   "cutting every show inside its ramp would keep Q2 switching most of the time; that is not covered.")
        s.conclude("if (a) ever goes over 175 C (a longer fade, a light over 3.85 A, a lower measured capacity), the fix is a clip-on "
                   "TO-220 heatsink no taller than 25 mm (case/README.md: the lid's top is 34.63 mm above the board). Q2's tab is "
                   "its drain: the heatsink must touch nothing else. A thermometer on Q2's tab through a show settles it.")
        self.assertEqual(s.fails, [])


# =============================================================================
# 7. REPORT TEXT (static parts of RESULTS.md)
# =============================================================================
ASSUMPTIONS = [
    "Resistors are 1 % and 0.25 W (decisions.md section 2; this is a figure from the design notes, not checked against the bill of materials, which was deliberately not read). The 5 % used up to revision B.3 is compared at the end of the run.",
    "The Pico's 3.3 V rail is within 3 % of 3.3 V. Wall supplies are within 5 % of their nominal 12 V or 24 V.",
    "Pico pins on the sound-board lines are held to 3.63 V (the RP2040's highest supply voltage), a stricter figure than decisions.md's rail + 0.5 V = 3.8 V; a Pico 2 pin allows 5.5 V.",
    "RP2040 pins are left at the default 4 mA drive setting. Their output resistance (125 ohm low, 170 ohm high) is derived from the datasheet's VOL and VOH limits, not stated by it.",
    "Which Pico is fitted is not decided. RP2040 figures were read from its datasheet. Every Pico 2 (RP2350) figure (pull-up 32k to 86k, pull-down 36k to 113k, 5.5 V tolerant pins, erratum RP2350-E9) is taken from parts_mechanical.md section 8, which another helper read from the datasheet; that datasheet was not opened here.",
    "Pico 2 erratum current: 'about 120 uA' is the datasheet's typical figure, not a maximum. The pessimistic model takes it as a constant 120 uA at any pin voltage. The room above it is printed as an information line in section 2 (visitor button) and section 3 (level-shifter inputs, which include the UV switch line).",
    "The curve reading for a typical chip (peak about 115 uA near 1.3 V, nothing below about 1.2 V) is from parts_mechanical.md section 8.",
    "BAT85 (D5, D6) leakage is budgeted at 20 uA, the task's figure. The datasheet's only maximum is 2 uA at 25 V and 25 C; parts_mechanical.md extrapolates about 9 uA for 3 V at 60 C.",
    "The Pico itself draws at least 15 mA from its 3.3 V rail (the task's figure), so that the few milliamps a wrong voltage pushes into that rail are used up and do not lift it.",
    "The firmware debounces for 40 ms (the task's figure; the code was not read).",
    "A Pico pin driving HIGH should source under 1 mA: the limit is the task's, not a datasheet's.",
    "Pico current 0.10 A (0.30 A peak for a Pico W); sound board 0.10 A. The Pico datasheet could not be fetched (too large for the tool), so these are from memory or from parts_mechanical.md.",
    "The Pico has its own diode between VBUS and VSYS (from memory). USB VBUS is at most 5.25 V (from memory).",
    "The sound board's logic thresholds are the VS1000 chip's (0.7 and 0.3 of its I/O rail), and that rail is about 3.3 V. That the Mini uses this chip follows from the pin names on its schematic, and the 3.3 V from the guide calling TX '3.3 V logic'; neither is a direct statement. Its 100k pull-ups are taken as 5 % parts.",
    "The old trigger arrangement's 10k pull-up rail is not known (3.3 V or 5 V): both were run, and both fail the same way.",
    "D1 and D2 are BZX55C12 0.5 W zeners (decisions.md says only '12V zener, 0.5 W'; parts_mechanical.md names the BZX55C12). Their voltage at tens of microamps is taken as 11.0 V or more; the datasheet only guarantees no conduction below 9.1 V.",
    "F1 is a Bourns MF-R300. Its 23 C column is used where the brief says 25 C.",
    "F2 is taken as a Bourns MF-R500. decisions.md names no part: '5 A hold as the placeholder'.",
    "MOSFET on-resistance against temperature is read off the datasheets' typical curves by eye (about +/-0.05) and applied to the maximum 25 C figure.",
    "IRLZ44N on-resistance between its 4 V and 5 V rows: the 4 V figure (0.035 ohm) is used because the gate gets 4.7 to 5.2 V; the interpolated value is information only.",
    "MOSFET temperatures use the datasheet's 62 C/W free-air figure for a bare TO-220. Inside a small closed box the real figure can be worse. 125 C is used as a comfortable design target next to the 175 C limit.",
    "Q2 switching loss: gate plateau 2.6 V at 5 A (read off Fig. 3), drive current from U4's output-resistance rows, loss of half V x I x t per edge (an upper bound).",
    "Air inside the closed case is 40 C (25 C room plus about 15 C), from a rule of thumb: 8 W/m2K over a 160 x 110 x 45 mm box with the back face not counted. The case dimensions are a guess from the 150 x 100 mm board. 50 C is used for the fuse and for section 17 because the task names it; elsewhere it is information.",
    "Amplifier: output power from the TPA3116 datasheet's equation 2 with its typical 0.12 ohm per output transistor at 25 C; efficiency 85 % at full power and 70 % at a few watts; one channel in use; the 320-699 board is assumed to behave like the bare chip. Idle current is the chip's figure, not the board's.",
    "'Normal volume' for speech or music is taken as one eighth of the unclipped power (the usual test level for music, from memory). 'Sustained full power' is the 10 % distortion power, held continuously.",
    "The PC105-8 is 8 ohm (the task's statement); the 4 ohm case stands for the back-ordered PC105-4 or any other 4 ohm speaker.",
    "Regulator efficiency 85 % at light load (the datasheet tabulates only full load: 89 % minimum).",
    "C2's ESR is 0.1 ohm or more. decisions.md says 'general-purpose, NOT low-ESR' and fixes no part number; the task says 'tenths of an ohm'. Electrolytic capacitors are within 20 %.",
    "Other capacitance on the 5 V rail: 100 nF beside each of the 21 ring LEDs, 22 uF on the sound board, 47 uF on the Pico behind D3, C3 100 nF. None is in decisions.md; all are typical values from memory, and all are counted as low-ESR to be on the safe side.",
    "Plug-in inrush: at least 0.15 ohm in the loop (supply and cable 0.05, jack 0.01, fuse 0.02, C1's own resistance 0.07), 3 uH of cable inductance, 1000 uF of capacitors on the amplifier board (documented nowhere that was read). The supply's own current limit is ignored.",
    "LED1 is a green LED with 1.8 to 3.4 V forward voltage, 20 mA maximum, visible at 1 mA, passing almost nothing below about 1.7 V.",
    "SB560 thermal resistance 25 C/W is the datasheet's typical figure for 9.5 mm leads on a board.",
    "The WS2812B datasheet was read from Adafruit's hosted copy of the maker's PDF.",
    "1N5819 typical leakage: 40 uA at 5 V and 25 C, 0.6 mA at 75 C, read off Fig. 9. Its lowest forward drop is taken as 0.2 V.",
    "With the Pico socket empty, each sound-board line leaks 1 uA to ground (chip input and board); from memory, in no datasheet read here.",
    "Cables: up to 3 m, 100 pF per metre, 0.5 ohm in the ground wire; a button and its cable add up to 100 ohm (the brief's figure). Ring 3 takes one third of the lights' current.",
    "C4 is within 20 %. A mono-mix loss of up to 3 dB is acceptable.",
    "Amplifier input resistance is the TPA3116D2's own (9k to 60k per input, by gain setting). The board's volume pot sits in front of the chip and its value is unknown, so the real figure may be lower.",
    "Connector ratings are those of the parts read in parts_mechanical.md (Wurth DC jack 5 A 30 V, Phoenix 5.08 mm 17.5 A, Wurth 3.81 mm 10 A). Unbranded equivalents may be rated lower.",
    "Track widths use the IPC-2221 outer-layer formula from memory, 1 oz copper, 10 C rise.",
    "B.5 adapter: '12 V, at least 5 A / 60 W' is the figure from TODO.md under review, not a chosen part. A real adapter's own current limit (often 110 to 150 % of its rating) is not known.",
    "B.5 copper table: normal use takes the 4 ohm full-power case with capped lights plus a 5 A UV light (J7's rating, revision A's 'under 5 A'); the long-term and fault figures are the fuses' 23 C hold and trip currents.",
    "PLA softens at about 55 to 60 C (from memory).",
    "Section 19 (UV PWM at 25 kHz): C1's ripple-current rating is 1.79 A, the Panasonic EEUFR1V471 as listed by element14 and RS (conditions not confirmed; FR ratings are usually given at 100 kHz and 105 C). The Nichicon UVR1V471MPD that order/parts_to_buy.csv allowed until 2026-12-17 is listed at 650 mA by RS and Future Electronics (conditions not stated): too little at 25 kHz (19.27), so it was removed from the order list. C5's part is not chosen, so it has no rating.",
    "Section 19 ripple: the adapter lead is 0.06 ohm and 3 uH (section 16's figures); F1 and Q1 at their lowest, 0.02 + 0.02 ohm; C1's own resistance 0.07 ohm or, for a low-impedance part, 0.035 ohm; C5 22 uF with 0.5 ohm; the amplifier's own capacitor 0.8 to 1.2 mF with 0.07 to 0.15 ohm behind a 0.02 ohm jumper (none of these is documented for the real parts; the simulation uses the same figures).",
    "Section 19 D4: 5 uH of light wiring (as section 7), all its stored energy taken in D4 at every turn-off (an upper bound).",
    "Section 20 (Q2 over a real show): Q2's thermal capacity is NOT from any source in the project files. It is the copper tab alone at the IRLZ44N outline's smallest dimensions (parts_mechanical.md 6e: 9.65 x 14.22 mm less the 4.08 mm hole, 1.14 mm thick) times copper's 3.45 J/(cm3 K) (8.96 g/cm3 x 0.385 J/(g K), from memory): 0.49 J/K, deliberately low because the plastic body, the leads, the die and the board copper are left out (a whole TO-220 of about 2 g is about 1 J/K, from memory). Half of it is run as well.",
    "Section 20: one capacity on the tab, (RthJA - RthJC) from the tab to the air and RthJC above it with no capacity of its own (the datasheet's free-air and junction-to-case maxima, 62 and 1.4 C/W); 50 C air; the 3.85 A light as a fixed current; the same switching loss in every PWM period while 0 < duty < 255, also at the very bottom and top of the fades where the edges do not complete (an over-estimate there); (b) uses the switching loss the simulation measured at 3.85 A with Q2 at 99 C (tests/sim 2.26), copied as a constant.",
    "Section 20: the show's timing and UV profile are the button code's (state files in firmware_button/MagicMillipod, read 2026-12-17). The shortest repeat is a visitor pressing the moment ring 3 lights, 1.01 s after Idle starts; each state taken at its own DURATION (the code checks every 0.25 s, which can only lengthen it). Staff skipping the dark parts is information, with 5 s of dark between shows (an assumption: 3 or 4 presses and the code's 1.01 s resets).",
]

CANNOT_SHOW = [
    "Anything that depends on time beyond one RC time constant: switching edges, ringing, overshoot on the UV output, Q2's real gate waveform, class-D amplifier and 500 kHz regulator ripple on the rails, radio interference.",
    "The real plug-in pulse. Section 16 is peak = V / R with an assumed resistance; the supply's behaviour, the capacitors' real resistance and the cable decide the true figure.",
    "Power-up and power-down ramps: what U4's outputs do while its supply is between 0 and 4.5 V, how the sound board behaves in a brown-out, how long the Pico takes to boot, and the moment 12 V is pulled while the UV light is on.",
    "Back-powered parts: how the unpowered sound chip behaves when fed through its pins in USB-only mode, and D3's real leakage at 5 V when warm (the datasheet gives a maximum only at 40 V, and a typical curve). With R29 the bound in 12(a) is under 0.5 V at the 25 C maximum; a meter on TP2 with USB only confirms it.",
    "A wrong voltage on a button wire while the Pico is UNPOWERED: D5 or D6 then feeds the dead 3.3 V rail, and how far it rises is in no datasheet.",
    "Whether a bought Pico 2 carries the A2 chip, and that chip's real erratum current (the datasheet figure is typical, not a maximum).",
    "Real part spread beyond the tolerances listed, ageing, and counterfeit parts (IRF and IRLZ MOSFETs from marketplace sellers are often not genuine and can have several times the on-resistance).",
    "Real temperatures: the junction figures use the datasheet's free-air thermal resistance and a rule-of-thumb box model; section 20's show-by-show figure adds one thermal capacity that no project file confirms. Only a thermometer on the finished unit (Q2's tab through a show) settles Q2.",
    "The fuses in a real fault: whether the supply can deliver the current needed to open them, and how fast.",
    "Audio quality: hum from shared grounds, the start-up pop, hiss, the exact loudness; and how loud 'normal volume' really is in the exhibit.",
    "Signal quality on long ring cables (reflections, crosstalk from speaker or UV wires in the same bundle) and static discharge into the button and ring cables.",
    "The UV light itself: its voltage, current and whether it is inductive are still unknown (decisions.md section 6).",
    "Firmware behaviour: pin drive strengths, internal pull-ups, debounce, trigger pulse length, and whether trigger pins are driven HIGH or released.",
    "Wiring and layout errors: these checks take decisions.md section 2 as the circuit. Whether the netlist and the board match it is the wiring tests' job. The bill of materials was not read, so a part value that differs from decisions.md would not be caught here.",
    "A circuit simulation (ngspice) and a bench test would add all of the above. Neither was done here.",
]

GATING_NOTES = [
    "Pass/fail (gated): limits from a datasheet, decisions.md or the task, inside the operating envelope: 12 V supply within 5 %, 25 C room, 40 C inside the case, lights capped, cables up to 3 m. The fuse F1 is also gated at 40 C and 50 C because the task names those. 24 V and reversed supplies are gated against absolute maximum ratings.",
    "Information (not gated): faults, abuse, two things wrong at once, cap-removed cases, 50 C for the MOSFETs, and everything about the unknown UV light and the placeholder fuse F2.",
    "Revision B.5 (section 18): the J7 jack's voltage rating and J1B's rating against the 5 A design light are gated, with a negative control (F2 moved behind F1); the UV current limits, the adapter, F2 and the copper currents are information, because the UV light's current is unknown.",
    "Chosen with the number already known, and said so: (1) the amplifier board's 24 V limit is gated at nominal 24.0 V (0 % margin), the +5 % figure is information; (2) the inrush peak against the fuse's 40 A figure is information, because that figure is a fault rating and no pulse rating exists; (3) the ground-lift case with the brightness cap removed was pass/fail in the revision B file and is information here, like every other cap-removed case.",
    "Pico 2 figures (32k pull-up, 36k pull-down, constant 120 uA of erratum current) are gated wherever the design relies on a pin level, because decisions.md section 3 lists them.",
    "Section 19 (UV PWM at 25 kHz, added 2026-12-17), chosen with the numbers already known, and said so: Q2's junction at 25 kHz is INFORMATION here, because section 6's switching bound (maximum gate-drain charge at a 44 V swing, half V x I x t per edge) puts it far over both 125 C and 175 C, while the same bound was about 12 times the simulated switching energy at 1 kHz. The gated Q2 temperature at 25 kHz is in tests/sim (the model's measured edges). Gated here: both edges inside one period, the gate-drive power in R13, and C1's ripple current at the worst point of a 3.85 A fade with the amplifier plugged in, against a listing figure that is itself an assumption (a thin margin, shown on the line). The amplifier-unplugged and 5 A light cases are information.",
]


# =============================================================================
# 8. THE SWEEP OF DELIBERATELY WRONG VALUES
# =============================================================================
# Each entry re-runs every check with the named constants replaced. The entry is "caught" (MUT-OK) when at least
# one pass/fail check that passes in the real run then fails. A wrong value that nothing notices is MUT-MISS and
# makes the exit code non-zero. Afterwards every pass/fail check that NO entry made fail is listed.
MUTATIONS = [
    ("R1-R4 fitted as 100k instead of 10k", dict(R_TRIG_PU=100e3)),
    ("R19-R22 fitted as 22k instead of 1k", dict(R_TRIG_SER=22e3)),
    ("a Pico pin that sinks through 5 kohm instead of 125 ohm", dict(RP_ROUT_LOW=5e3)),
    ("sound board pull-ups 2.2k instead of 100k", dict(SFX_RPU=2.2e3)),
    ("sound board I/O rail 5.0 V instead of 3.3 V", dict(SFX_IOVDD=5.0)),
    ("Pico 3.3 V rail at 2.5 V", dict(V33=2.5)),
    ("Pico 3.3 V rail at 4.5 V", dict(V33=4.5)),
    ("Pico 3.3 V rail at 1.2 V", dict(V33=1.2)),
    ("a Pico pin rated to sink 10 uA", dict(RP_DRIVE=1e-5)),
    ("50 uA of leakage on every floating sound-board line", dict(LINE_LEAK=50e-6)),
    ("original Pico internal pulls 10k instead of 50k", dict(RP_RPULL_MIN=10e3)),
    ("Pico 2 reset pull-down 10k instead of 36k", dict(P2_RPD_MIN=10e3)),
    ("R26 fitted as 470 ohm instead of 10k", dict(R26=470.0)),
    ("R27 fitted as 10k instead of 2.2k", dict(R27=10e3)),
    ("C4 fitted as 10 uF instead of 100 nF", dict(C4=10e-6)),
    ("R29 left out (revision B.3)", dict(R29=1e12)),
    ("R29 fitted as 10k instead of 470 ohm", dict(R29=10e3)),
    ("R29 fitted as 47 ohm instead of 470 ohm", dict(R29=47.0)),
    ("D3 leaking 4 mA where 40 uA is typical", dict(D3_IR_TYP_25=4e-3)),
    ("D5 left out", dict(D5_FITTED=False)),
    ("D6 left out", dict(D6_FITTED=False)),
    ("a clamp diode that drops 0.6 V at any current", dict(D5_VF=[(1.0, 0.6)])),
    ("a Pico that draws only 0.5 mA from its 3.3 V rail", dict(PICO_I33_MIN=0.5e-3)),
    ("a clamp diode rated 1 mA", dict(D5_IF=1e-3)),
    ("resistors rated 0.001 W instead of 0.25 W", dict(R_WATT=0.001)),
    ("debounce time 1 ms instead of 40 ms", dict(DEBOUNCE=1e-3)),
    ("button cable and contact 1 kohm instead of 100 ohm", dict(BUTTON_R=1000.0)),
    ("R28 fitted as 10k instead of 2.2k", dict(R28=10e3)),
    ("Pico 2 erratum current 500 uA instead of 120 uA", dict(P2_E9_LEAK=500e-6)),
    ("Pico 2 internal pull-up 4.7k instead of 32k", dict(P2_RPU_MIN=4.7e3)),
    ("Pico 2 weakest pull-up 2 Mohm instead of 86k", dict(P2_RPU_MAX=2e6)),
    ("R14-R17 fitted as 10k (revision B.2)", dict(R_U4_PD=10e3)),
    ("R14-R17 fitted as 1k", dict(R_U4_PD=1e3)),
    ("R14-R17 fitted as 1 Mohm", dict(R_U4_PD=1e6)),
    ("R10-R12 fitted as 10 ohm instead of 330 ohm", dict(R_RING=10.0)),
    ("a Pico pin that only reaches 1.5 V when HIGH", dict(RP_VOH_MIN=1.5, RP_ROUT_HIGH=3000.0)),
    ("level shifter output 2 V short of its rail when HIGH", dict(U4_VOH_DROP_50UA=2.0)),
    ("level shifter output 2 V above ground when LOW", dict(U4_VOL_50UA=2.0)),
    ("level shifter output resistance 2 kohm", dict(U4_ROUT_HIGH=2000.0)),
    ("level shifter output rated 5 mA instead of 25 mA", dict(U4_IO_ABS=5e-3)),
    ("P-MOSFET gate rated 10 V instead of 20 V", dict(PF_VGS=10.0)),
    ("zeners D1/D2 of 25 V instead of 12 V", dict(ZENER_VZ_MAX=25.0, ZENER_VZ_MIN=24.0)),
    ("zeners that already conduct at 3 V", dict(ZENER_KNEE_MIN=3.0)),
    ("zeners rated 0.001 W instead of 0.5 W", dict(ZENER_P=0.001)),
    ("zener forward drop 25 V", dict(ZENER_VF_MAX=25.0)),
    ("P-MOSFETs with 0.2 ohm instead of 0.02 ohm", dict(PF_RDS=0.2)),
    ("P-MOSFETs rated 10 V instead of 55 V", dict(PF_VDS=10.0)),
    ("a P-MOSFET that is already on at 0 V of drive", dict(PF_VTH_MIN=-0.5)),
    ("P-MOSFET pulse rating 50 A instead of 260 A", dict(PF_IDM=50.0)),
    ("C1 rated 16 V instead of 35 V", dict(C1_V=16.0)),
    ("regulator rated 20 V in instead of 36 V", dict(REG_VIN_MAX=20.0)),
    ("fuse F1 rated 16 V instead of 30 V", dict(FUSE_VMAX=16.0)),
    ("DC jack rated 12 V and 1 A", dict(JACK_V=12.0, JACK_I=1.0)),
    ("amplifier chip and board rated 20 V", dict(AMP_CHIP_VABS=20.0, AMP_BOARD_VMAX=20.0)),
    ("N-MOSFET Q2 rated 20 V, gate rated 5 V", dict(NF_VDS=20.0, NF_VGS=5.0)),
    ("Q2 with 0.1 ohm instead of 0.035 ohm", dict(NF_RDS_4V=0.1)),
    ("Q2 threshold as low as 0.05 V", dict(NF_VTH_MIN=0.05)),
    ("Q2 gate leakage 1 mA", dict(NF_IGSS=1e-3)),
    ("air inside the case at 60 C instead of 40 C", dict(T_CASE=60.0)),
    ("room at 90 C", dict(T_ROOM=90.0)),
    ("D4 rated 20 V, 3 A, 2 A surge", dict(SB560_VRRM=20.0, SB560_IF=3.0, SB560_IFSM=2.0)),
    ("screw terminals rated 3 A, pluggable terminals 1 A", dict(TERM508_I=3.0, TERM381_I=1.0)),
    ("lights drawing 2 A with the cap in place", dict(LIGHTS_CAPPED=2.0)),
    ("a regulator rated 0.3 A", dict(REG_IOUT=0.3)),
    ("fuse F1 holding only 0.3 A", dict(FUSE_IHOLD={23: 0.3, 40: 0.3, 50: 0.3, 60: 0.3, 85: 0.2})),
    ("amplifier output transistors with no resistance, supply 15 V", dict(AMP_RDS=0.0, V12=15.0)),
    ("supplies 30 % high", dict(SUPPLY_TOL=0.30)),
    ("supply 40 % low", dict(V12=7.2)),
    ("R5/R6 fitted as 100k instead of 1k", dict(R_MIX=100e3)),
    ("sound board that needs a 5 kohm load or more", dict(SFX_LOAD_MIN=5000.0)),
    ("R25 fitted as 47 ohm instead of 1k", dict(R_LED1=47.0)),
    ("R25 fitted as 100k instead of 1k", dict(R_LED1=100e3)),
    ("D3 dropping 4 V", dict(D3_VF_0A1=4.0)),
    ("Pico VSYS limited to 4.5 V", dict(PICO_VSYS_MAX=4.5)),
    ("D3 rated 0.1 V and 10 mA", dict(D3_VRRM=0.1, D3_IF=0.01)),
    ("level shifter inputs rated 3.0 V", dict(U4_VI_REC_MAX=3.0)),
    ("5 V rail at 6 V", dict(V5_MAX=6.0)),
    ("5 V rail sagging to 4.0 V", dict(V5_MIN=4.0)),
    ("regulator needing 12 V in", dict(REG_VIN_MIN=12.0)),
    ("Pico 3V3 pin good for 1 mA, all pins together 1 mA", dict(PICO_3V3_LOAD_MAX=1e-3, RP_ITOTAL=1e-3)),
    ("5 ohm in the button cable's ground wire", dict(CABLE_GND_R=5.0)),
    ("ring cable of 1000 pF per metre", dict(CABLE_PF_PER_M=1000e-12)),
    ("C2 with 0.005 ohm ESR (a polymer part)", dict(C2_ESR_LOW=0.005)),
    ("C2 fitted as 4700 uF 4 V", dict(C2_F=4700e-6, C2_V=4.0)),
    ("470 uF of low-ESR capacitance on the Pico", dict(PICO_CAP=470e-6)),
    ("C5 fitted as 4.7 uF 16 V", dict(C5_F=4.7e-6, C5_V=16.0)),
    ("only 0.02 ohm in the plug-in loop", dict(INRUSH_R=0.02)),
    ("fuse F2 rated 16 V", dict(F2_VMAX=16.0)),
    ("LED1 rated 2 mA, needing 5 mA to be seen", dict(LED1_IMAX=2e-3, LED1_IMIN=5e-3)),
    ("sound chip that latches up at 1 uA of injected current", dict(SFX_INJ_TOTAL=1e-6)),
    ("WS2812B needing 0.95 x VDD for a HIGH and 0.01 x VDD for a LOW", dict(WS_VIH_FRAC=0.95, WS_VIL_FRAC=0.01)),
    ("level shifter thresholds VIH 3.0 V, VIL 0.0005 V", dict(U4_VIH=3.0, U4_VIL=0.0005)),
    ("Pico thresholds VIH 3.29 V, VIL 0.01 V", dict(RP_VIH=3.29, RP_VIL=0.01)),
    ("USB at 6 V", dict(USB_VBUS_MAX=6.0)),
    ("B.5: J1B screw terminal rated 5 A", dict(TERM508_I=5.0)),
    ("B.5: DC jacks J1 and J7 rated 20 V", dict(JACK_V=20.0)),
    ("UV PWM at 1 MHz (Q2's edges no longer fit in a period)", dict(UV_PWM_F=1e6)),
    ("C1 rated for 0.5 A of ripple current (a small general-purpose part)", dict(C1_RIPPLE=0.5)),
    ("planted fault in the code: the UV held at 50 % for the whole show (section 20)", dict(UV_STUCK=0.5)),
]
_CODE = None


def run_variant(overrides):
    """Re-run every check with some constants replaced. Returns ({check id: row}, problem text or '')."""
    import io
    global _CODE
    path = os.path.abspath(__file__)
    if _CODE is None:
        with open(path, encoding="utf-8") as fh:
            _CODE = compile(fh.read(), path, "exec")
    ns = {"__name__": "numbers_variant", "__file__": path, "__OVERRIDES__": dict(overrides), "__QUIET__": True}
    try:
        exec(_CODE, ns)
    except Exception as exc:                                   # the wrong value broke the file before any check ran
        return {}, f"{type(exc).__name__}: {exc}"
    suite = unittest.TestSuite()
    for name in sorted(k for k, v in ns.items() if isinstance(v, type) and issubclass(v, unittest.TestCase)):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(ns[name]))
    res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    problem = f"{len(res.errors)} section(s) stopped with an error" if res.errors else ""
    return {r["id"]: r for r in ns["ROWS"]}, problem


def mutation_sweep():
    """Runs MUTATIONS. Returns (list of result dicts, ids of gated checks that no entry made fail)."""
    say("")
    say("== Sweep of deliberately wrong values: each must make at least one pass/fail check fail ==")
    base = {r["id"]: r for r in ROWS}
    target = [r["id"] for r in ROWS if r["kind"] == "gate" and r["status"] == "PASS" and not r["id"].startswith("0.")]
    flipped_any = set()
    results = []
    for k, (text, overrides) in enumerate(MUTATIONS, 1):
        rows, problem = run_variant(overrides)
        flipped = [i for i in target if i in rows and rows[i]["kind"] == "gate" and rows[i]["qty"][:25] == base[i]["qty"][:25] and rows[i]["status"] == "FAIL"]
        flipped_any.update(flipped)
        caught = bool(flipped)
        results.append(dict(n=k, text=text, names=", ".join(sorted(overrides)), flipped=flipped, caught=caught, problem=problem))
        shown = ", ".join(flipped[:10]) + (f" and {len(flipped) - 10} more" if len(flipped) > 10 else "")
        say(f"[{'MUT-OK' if caught else 'MUT-MISS':<12}] M{k:02d} {text} ({', '.join(sorted(overrides))}) | "
            + (f"makes {len(flipped)} check(s) fail: {shown}" if caught else "NO pass/fail check noticed") + (f" | {problem}" if problem else ""))
    never = [i for i in target if i not in flipped_any]
    say(f"      {sum(r['caught'] for r in results)} of {len(results)} wrong values caught. "
        f"{len(target) - len(never)} of {len(target)} pass/fail checks (solver self-tests aside) were made to fail by at least one of them.")
    for i in never:
        say(f"      never made to fail: {i} {base[i]['qty']}")
    return results, never


def tolerance_comparison():
    """Runs every check again with the 5 % resistors used up to revision B.3 and lists the pass/fail lines
    whose margin is thin in either run and moves. Returns a dict for RESULTS.md."""
    say("")
    say(f"== Resistor tolerance: {R_TOL * 100:g} % (decisions.md section 2) against the {R_TOL_OLD * 100:g} % used up to revision B.3 ==")
    old, problem = run_variant({"R_TOL": R_TOL_OLD})
    moved, state = [], []
    thin_new = sum(1 for r in ROWS if r["kind"] == "gate" and r["thin"])
    thin_old = sum(1 for r in old.values() if r["kind"] == "gate" and r["thin"])
    for r in ROWS:
        o = old.get(r["id"])
        if r["kind"] != "gate" or o is None or o["kind"] != "gate" or o["qty"][:25] != r["qty"][:25]:
            continue
        if r["status"] != o["status"]:
            state.append((r, o))
        m1, m5 = r["margin"], o["margin"]
        if m1 is not None and m5 is not None and abs(m1 - m5) >= 0.0005 and (r["thin"] or o["thin"]):
            moved.append((r, o))
    for r, o in moved:
        what = "thin at both" if r["thin"] and o["thin"] else ("no longer thin" if o["thin"] else "thin only at the tighter tolerance")
        say(f"[TOL         ] {r['id']:<6} {r['qty']} | margin {r['margin'] * 100:+.1f}% at {R_TOL * 100:g} % | {o['margin'] * 100:+.1f}% at {R_TOL_OLD * 100:g} % | {what}")
    for r, o in state:
        say(f"[TOL-STATE   ] {r['id']:<6} {r['qty']} | {r['status']} at {R_TOL * 100:g} % | {o['status']} at {R_TOL_OLD * 100:g} %")
    say(f"      thin margins: {thin_new} at {R_TOL * 100:g} %, {thin_old} at {R_TOL_OLD * 100:g} %. {len(moved)} thin line(s) move; {len(state)} check(s) change between PASS and FAIL."
        + (f" ({problem})" if problem else ""))
    return dict(moved=moved, state=state, thin_new=thin_new, thin_old=thin_old)


def summary_line(result, sweep):
    gated = [r for r in ROWS if r["kind"] == "gate"]
    neg = [r for r in ROWS if r["kind"] == "neg"]
    info = [r for r in ROWS if r["kind"] == "info"]
    fails = [r for r in gated if r["status"] == "FAIL"]
    thin = [r for r in gated if r["thin"]]
    thin_nat = [r for r in thin if r["nat"]]
    neg_bad = [r for r in neg if r["status"] != "NEG-OK"]
    exceeds = [r for r in info if r["status"] == "INFO-EXCEEDS"]
    ok = result.wasSuccessful() and not fails and not neg_bad
    if sweep is None:
        sweep_txt = "Sweep of wrong values: skipped (--no-mutations). "
    else:
        results, never = sweep
        missed = [r for r in results if not r["caught"]]
        ok = ok and not missed
        sweep_txt = (f"Sweep: {len(results)} deliberately wrong values, {len(results) - len(missed)} caught; "
                     f"{len(never)} pass/fail check(s) never made to fail by any of them. ")
    line = (f"SUMMARY: {len(ROWS)} lines = {len(gated)} pass/fail checks ({len(gated) - len(fails)} PASS, {len(fails)} FAIL; "
            f"{len(thin)} pass with under 20 % margin, {len(thin_nat)} of those fixed by part ratings) "
            f"+ {len(neg)} negative controls ({len(neg) - len(neg_bad)} broke their limit as required) "
            f"+ {len(info)} information lines ({len(exceeds)} over their indicative limit). "
            f"{sweep_txt}"
            f"unittest: {result.testsRun} test groups, {len(result.failures)} failures, {len(result.errors)} errors. "
            f"RESULT: {'ALL PASS/FAIL CHECKS PASS' if ok else 'FAILED'} (exit code {0 if ok else 1}).")
    return ok, line, fails, thin, exceeds


def write_results(path, line, fails, thin, exceeds, sweep, tolcmp=None):
    import datetime

    def cell(t):
        return str(t).replace("|", "/")

    def lim(r):
        if r["op"] is None:
            return ""
        return ("exact " if r["op"] == "==" else r["op"] + " ") + eng(r["limit"], r["unit"])

    def mar(r):
        if r["margin"] is None:
            return ""
        return f"{r['margin'] * 100:+.1f} %" + ((" THIN (part ratings)" if r["nat"] else " THIN") if r["thin"] else "")

    def item(r, with_margin=False):
        t = f"- {r['id']} {r['qty']}: {eng(r['value'], r['unit'])} against {r['op']} {eng(r['limit'], r['unit'])}"
        if with_margin and r["margin"] is not None:
            t += f" (margin {r['margin'] * 100:.1f} %)"
        return t

    L = []
    L.append("# Numeric design checks: results (carrier board revision B.5)")
    L.append("")
    L.append(f"Written by `test_numbers.py --write-results` on {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} "
             f"with Python {sys.version.split()[0]}. Every table and list below is the output of that run, unedited.")
    L.append("")
    L.append("**These are hand calculations made repeatable. They are NOT a circuit simulation.** The real simulator (ngspice) is not installed and was not used. "
             "The file works out voltages and currents in the resistor networks exactly, compares them with datasheet limits, and does simple heat and RC arithmetic. "
             "It cannot see anything that happens in time (edges, ringing, power ramps, the real plug-in pulse). See 'What these calculations cannot show'.")
    L.append("")
    L.append("Run it again with `python3 -I tests/numbers/test_numbers.py` (exit code 0 only if every pass/fail check passes, every negative control breaks its limit, "
             "and every deliberately wrong value in the sweep is caught).")
    L.append("")
    L.append("- `PASS` / `FAIL`: a gated check. `THIN` after the margin means under 20 %. `THIN (part ratings)` means the small margin is fixed by the parts themselves, not by this circuit.")
    L.append("- `NEG-OK`: a negative control. A deliberately wrong value or the old arrangement was put through the same limit and broke it, as it must.")
    L.append("- `INFO`: information, not gated. `INFO-EXCEEDS` means the value is over its indicative limit: read these.")
    L.append("- Margin = distance from the limit as a share of the limit.")
    L.append(f"- `+tol` / `-tol` in a line: that resistor at the top or bottom of its tolerance, {R_TOL * 100:g} % (decisions.md section 2).")
    L.append("")
    L.append("## Summary")
    L.append("")
    L.append(line)
    L.append("")
    L.append("### FAIL")
    L.append("")
    L.extend([item(r) for r in fails] or ["None."])
    L.append("")
    L.append("### Passing with a thin margin (under 20 %) that depends on this design")
    L.append("")
    L.extend([item(r, True) for r in thin if not r["nat"]] or ["None."])
    L.append("")
    L.append("### Passing with a thin margin that is fixed by part ratings")
    L.append("")
    L.extend([item(r, True) for r in thin if r["nat"]] or ["None."])
    L.append("")
    L.append("### Information lines over their indicative limit (not gated)")
    L.append("")
    L.extend([item(r) for r in exceeds] or ["None."])
    L.append("")
    L.append("### What is pass/fail and what is information")
    L.append("")
    L.extend(f"- {g}" for g in GATING_NOTES)
    L.append("")
    L.append("## The checks, section by section")
    for sec in SECTIONS:
        L.append("")
        L.append(f"### {sec['num']}. {sec['title']}")
        L.append("")
        L.append("| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |")
        L.append("|---|---|---|---|---|---|---|---|")
        for r in sec["rows"]:
            L.append(f"| {r['id']} | {cell(r['qty'])} | {eng(r['value'], r['unit'])} | {lim(r)} | {mar(r)} | {r['status']} | {cell(r['src'])} | {cell(r['note'])} |")
        if sec["lines"]:
            L.append("")
            L.extend(f"- {cell(t)}" for t in sec["lines"])
        for title, header, trows in sec.get("tables", []):
            L.append("")
            L.append(f"#### {title}")
            L.append("")
            L.append("| " + " | ".join(cell(h) for h in header) + " |")
            L.append("|" + "---|" * len(header))
            L.extend("| " + " | ".join(cell(c) for c in r) + " |" for r in trows)
    L.append("")
    L.append("## Sweep of deliberately wrong values")
    L.append("")
    if sweep is None:
        L.append("Skipped in this run (`--no-mutations`).")
    else:
        results, never = sweep
        L.append("Every check was run again with one or two constants replaced by a wrong value. A wrong value is caught when at least one check that passes in the real run then fails.")
        L.append("")
        L.append("| # | Deliberately wrong value | Constants changed | Caught | Checks that then fail |")
        L.append("|---|---|---|---|---|")
        for r in results:
            shown = ", ".join(r["flipped"][:12]) + (f" and {len(r['flipped']) - 12} more" if len(r["flipped"]) > 12 else "")
            L.append(f"| M{r['n']:02d} | {cell(r['text'])} | {r['names']} | {'yes' if r['caught'] else 'NO'} | {shown}{' (' + r['problem'] + ')' if r['problem'] else ''} |")
        L.append("")
        L.append("### Pass/fail checks that no wrong value in the sweep made fail")
        L.append("")
        by_id = {r["id"]: r for r in ROWS}
        L.extend([f"- {i} {by_id[i]['qty']}" for i in never] or ["None: every pass/fail check outside the solver's self-tests was made to fail at least once."])
    L.append("")
    L.append("## Resistor tolerance: 1 % against 5 %")
    L.append("")
    if tolcmp is None:
        L.append("Skipped in this run (`--no-mutations`).")
    else:
        L.append(f"decisions.md section 2 now says 1 % resistors, and every corner above uses {R_TOL * 100:g} %. Every check was also run with the {R_TOL_OLD * 100:g} % used up to revision B.3. "
                 f"Thin margins: {tolcmp['thin_new']} at {R_TOL * 100:g} %, {tolcmp['thin_old']} at {R_TOL_OLD * 100:g} %. "
                 f"Checks that change between PASS and FAIL: {len(tolcmp['state'])}.")
        L.append("")
        L.append(f"| Check | Quantity | Margin at {R_TOL * 100:g} % | Margin at {R_TOL_OLD * 100:g} % | Thin |")
        L.append("|---|---|---|---|---|")
        for r, o in tolcmp["moved"]:
            what = "at both" if r["thin"] and o["thin"] else ("no longer" if o["thin"] else "only at the tighter tolerance")
            L.append(f"| {r['id']} | {cell(r['qty'])} | {r['margin'] * 100:+.1f} % | {o['margin'] * 100:+.1f} % | {what} |")
        if not tolcmp["moved"]:
            L.append("| | no thin margin depends on resistor tolerance | | | |")
        L.append("")
        L.append("Thin margins not in this table do not depend on resistor tolerance.")
    L.append("")
    L.append("## Assumptions (not confirmed from a datasheet)")
    L.append("")
    L.extend(f"{i}. {a}" for i, a in enumerate(ASSUMPTIONS, 1))
    L.append("")
    L.append("## What these calculations cannot show")
    L.append("")
    L.extend(f"- {c}" for c in CANNOT_SHOW)
    L.append("")
    L.append("## Where the limits come from")
    L.append("")
    L.extend(f"- **{k}**: {v}" for k, v in SOURCES.items())
    L.append("")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))


def main(argv):
    say("Carrier board revision B.5: numeric design checks. Hand calculations made repeatable; NOT a circuit simulation (ngspice was not used).")
    say("Line format: [status] number quantity | value | limit | margin | src | note.   THIN = margin under 20 %.")
    say(f"'tol' in a line = resistor tolerance, {R_TOL * 100:g} % (decisions.md section 2).")
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=0).run(suite)
    sweep = None if "--no-mutations" in argv else mutation_sweep()
    tolcmp = None if "--no-mutations" in argv else tolerance_comparison()
    ok, line, fails, thin, exceeds = summary_line(result, sweep)
    say("")
    say(line)
    if "--write-results" in argv:        # off unless asked for: this is the only thing the script ever writes
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "RESULTS.md")
        write_results(path, line, fails, thin, exceeds, sweep, tolcmp)
        print("wrote " + path)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
