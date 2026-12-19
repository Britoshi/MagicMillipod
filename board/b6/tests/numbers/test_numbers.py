#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Carrier board revision B.6: independent second calculation of the figures in b6/design/decisions.md
(revision 3, with the "rev 3.1" scoping edit in section 13; revision 3.2, "no circuit change", changes none of the figures used).

WHAT THIS IS
    Every figure below is worked out again from the facts (b6/design/FACTS.md and the datasheet copies in
    b6/design/sources/) with formulas written for this file, then compared with the figure decisions.md prints.
    The circuit helper's own scripts (sources/b6calc, b6calc2, b6calc3) were NOT opened.

WHAT THIS IS NOT
    Not a circuit simulation (ngspice was not used). Two small time-stepped models are used: the gate of Q5/Q8
    being lifted through Crss (section 17) and the gate-charge timing of the minimum-duty table (section 14).
    The 25 kHz ripple split (section 12) is a steady-state harmonic sum.

HOW TO RUN (Python 3 standard library only)
    python3 -I test_numbers.py                  run everything, print every line
    python3 -I test_numbers.py --write-results  the same, and write RESULTS.md next to this file
    python3 -I test_numbers.py --no-planted     skip the planted-fault run
    Exit code 0 only if every gated line passes AND every planted fault is caught.

LINE FORMAT
    [STATUS] N.nn quantity | mine <my value> | doc <decisions.md figure> | band <+/- allowed> | dev <deviation> | src | note
    PASS / FAIL : gated comparison of my value with the document's figure, or a claim the document makes ("X < Y").
    INFO        : shown, not gated (the figure rests on something neither the facts nor the document state).

COMPARISON RULE (fixed before any figure was compared, and the same for every line)
    band = max( the line's stated band , one unit in the last digit decisions.md printed )
    The printed-digit floor stops the document's own rounding from failing a line ("0.15 V" is +/-0.01 V).
    Stated bands:
      1 %        pure arithmetic on facts and stated picks
      +/-0.01 V  voltage margins (x - 9.45 V and so on): absolute, from the operands' printed precision
      2 %        values interpolated in a table (fuse derating, diode VF on a log scale)
      3 %        IPC-2221 widths (the 1 oz thickness, 1.378 mil, is a pick)
      5 %        the 25 kHz ripple split (harmonic sum; the model is the document's, the method is mine)
      10 %       gate charge at 7.6 to 8.4 V (a straight line between two datasheet points)
      20 %       figures decisions.md itself calls "about", "roughly" or "~"
      +/-1 C     temperatures from arithmetic alone; +/-2 C where Rds(on) is warmed by k(Tj) read off a curve;
                 +/-10 C where k(Tj) has to be extrapolated above 125 C (not stated anywhere)
      +/-5 ns    the minimum-duty table (gate-charge model from stated picks)
      +/-0.1 V   gate voltage lifted through Crss (Crss(V) shape fitted to three stated read-offs)
    "(pick)" after a quantity: the input is a decisions.md [pick] or "not stated" figure, used as stated.
    "(quoted)" in the source: a datasheet figure that decisions.md quotes but whose datasheet is NOT in sources/
    (NTMFS5C628NL, NTMFS4C08N, LM2937, LM2940, Littelfuse ATOF 287, SMBJ28CA, Panasonic FR, GlobTek jacks).

STABLE NUMBERS
    A later simulation helper reads RESULTS.md by check number (like B.5's tests/sim/run_sim.py). Never insert a
    line in the middle of a section or make a line conditional: append new lines at the end of their section.

PLANTED FAULTS
    The whole set of checks is run again on in-memory copies of the document's figures with one figure altered
    each time (a trip point, a temperature, a resistor value...). Each alteration must make at least one line that
    passes in the real run FAIL.
"""

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
k, M, m, u, n, p = 1e3, 1e6, 1e-3, 1e-6, 1e-9, 1e-12

# =============================================================================
# 1. SOURCES
# =============================================================================
SOURCES = {
    "DEC": ("b6/design/decisions.md revision 3 with the rev 3.1 edit in section 13; 'L123' = its line number in that 1722-line text. "
            "Revision 3.2 (2026-12-17, 'no circuit change': O7 decided, wording) was added while this file was written and moved later "
            "lines down by up to 17; every document figure used here was confirmed to be still printed in the 1739-line text"),
    "FACTS": "b6/design/FACTS.md",
    "LM74502": "TI LM74502 SNOSDE5A, sections 6.5, 6.6, 8.3.2 (Eq. 1), 8.3.3 (Eq. 2), 9.2.2.4: sources/b6ds/lm74502/lm74502.txt, read",
    "UCC27524A": "TI UCC27524A SLUSBP4C, sections 5.4, 5.5 (D package rows), 5.6: sources/b6ds/ucc27524a/ucc27524a.txt, read",
    "AHCT125": "TI SN74AHCT125 SCLS264R, recommended conditions and electrical table: sources/b6ds/sn74ahct125/sn74ahct125.txt, read",
    "1N5819": "onsemi 1N5817-19, electrical table: sources/ds/1n5819.txt, read",
    "1N4148": "Vishay 1N4148 81857, electrical table: sources/b6ds/d1n4148/v.txt, read",
    "BAT85": "Vishay BAT85S, electrical table: sources/ds/bat85.txt, read",
    "SB560": "Vishay SB520-SB560 88721, ratings and thermal table: sources/ds/sb560.txt, read",
    "MFR": "Bourns MF-R, electrical table and thermal derating table, rows MF-R185 and MF-R300: sources/ds/mfr.txt, read",
    "OKI": "Murata OKI-78SR, 5 V model rows: sources/ds/oki.txt, read",
    "GST18A": "Mean Well GST18A, GST18A09 column: sources/b6ds/gst18a/g.txt, read",
    "PN3091": "Waveform PN 3091 supply sheet: sources/b6ds/wf3091/cs3091.txt, read",
    "LD1117": "ST LD1117 DocID2572 Rev 38, Table 2: sources/megaresearch/ld1117.txt, read",
    "M2560": "Microchip ATmega2560 datasheet, section 31 DC characteristics and absolute maximums: sources/megaresearch/m2560.txt, read",
    "VS1000": "VLSI VS1000 datasheet, digital characteristics table: sources/ds/vs1000.txt, read",
    "WS2812B": "Worldsemi WS2812B: sources/ds/ws2812b.txt, read",
    "ATO": "Littelfuse ATO 32 V blade fuse sheet (2006, 257 series): sources/b6ds/ato/ato.txt, read. NOT the ATOF 287 sheet (absent)",
    "IPC2221": "IPC-2221 external-layer conductor formula I = 0.048 dT^0.44 A^0.725 (A in mil2), as decisions.md L407 states it",
    "QUOTED": "a datasheet figure quoted by decisions.md whose datasheet is not in sources/ (could not be confirmed here)",
}

# =============================================================================
# 2. FACTS read from the datasheet copies in sources/ (constants; the planted faults do not touch them)
# =============================================================================
LM_VOVR = (1.165, 1.25, 1.333)        # LM74502 6.5: OV rising min/typ/max
LM_VOVF = (1.063, 1.143, 1.222)       # LM74502 6.5: OV falling
LM_IOV = (12 * n, 50 * n, 110 * n)    # LM74502 6.5: OV input leakage 0 V < V(OV) < 5 V. Taken as flowing INTO the pin (pick)
LM_IGATE = (40 * u, 60 * u, 77 * u)   # LM74502 6.5: GATE peak source current
LM_ICP = (162 * u, 300 * u, 600 * u)  # LM74502 6.5: charge pump source current at V(VCAP)-V(VS) = 7 V
LM_VCAP_UVLOR = 6.5                   # LM74502 Eq. 1: V(VCAP_UVLOR) typical
LM_TDRV0 = 75 * u                     # LM74502 Eq. 1: 75 us term
LM_IREV = (100 * u, 150 * u)          # LM74502 6.5: VS leakage in reverse polarity typ/max
LM_IQ = 45 * u                        # LM74502 6.5: operating IQ typ
LM_CP_ON_MIN = 10.3                   # LM74502 6.5: charge pump turn-on voltage min
LM_CP_OFF_MAX = 13.9                  # LM74502 6.5: charge pump turn-off voltage max
UCC_ROH, UCC_ROL = 7.5, 1.0           # UCC27524A 5.5, OUTPUTS (D): ROH max 7.5 ohm, ROL max 1 ohm (U7 is the SOIC-8 D)
UCC_VON = (3.7, 4.65)                 # UCC27524A 5.5, UVLO (D), TJ -40..140 C: supply start threshold min/max
UCC_TD = 27 * n                       # UCC27524A 5.6: propagation delay max
UCC_VINH, UCC_VINL = 2.3, 1.0         # UCC27524A 5.5, INPUT (D): VIN_H max, VIN_L min
UCC_IVDD = 1.0 * m                    # UCC27524A 5.5: VDD static supply current max
UCC_RTH = 126.4                       # UCC27524A 5.4: RthJA, D package
AHCT_VIH = 2.0                        # SN74AHCT125: VIH min
AHCT_VOH_8MA = 3.8                    # SN74AHCT125: VOH at -8 mA, VCC 4.5 V, -40..85 C
AHCT_VOH_50UA = 4.4                   # SN74AHCT125: VOH at -50 uA, VCC 4.5 V
AHCT_II = 1 * u                       # SN74AHCT125: II max (also with VCC = 0, note 1)
AHCT_ICC = 20 * u                     # SN74AHCT125: ICC max, -40..85 C
AHCT_DICC = 1.5 * m                   # SN74AHCT125: delta ICC max (one input at 3.4 V)
D5819_VF = ((0.1, 0.34), (1.0, 0.60))  # 1N5819: max instantaneous VF at 0.1 A and 1 A
D5819_IR = ((25.0, 1.0 * m), (100.0, 10 * m))  # 1N5819: max IR at rated VR, TL 25 C and 100 C
D4148_IR25, D4148_IR150 = 25 * n, 50 * u   # 1N4148: IR at VR 20 V, 25 C and Tj 150 C
BAT85_VF = ((1 * m, 0.32), (10 * m, 0.40))  # BAT85: VF max at 1 mA and 10 mA
BAT85_IR = 2 * u                      # BAT85: IR max at 25 V
SB560_VF5, SB560_IFSM, SB560_RTH = 0.65, 220.0, 25.0   # SB560: VF max at 5 A; IFSM 8.3 ms; RthJA 9.5 mm leads
MFR300 = dict(hold23=3.00, hold50=2.31, hold60=2.04, trip=6.00, r1max=0.08, i_t=15.0, t_t=10.8)  # MF-R300 rows
MFR185 = dict(hold23=1.85, hold50=1.42, hold60=1.26, trip=3.70, r1max=0.11, i_t=9.25, t_t=8.7)   # MF-R185 rows
OKI_VIN_MIN, OKI_VOUT = 7.0, (4.8, 5.2)   # OKI-78SR-5/1.5: input 7-36 V; output voltage range
OKI_ILIM_MIN, OKI_CMAX, OKI_EFF = 2.5, 3300 * u, 0.89  # OKI: current limit inception min; max cap at ESR 0.01; efficiency at Vin nom
GST_TOL, GST_RIPPLE, GST_OVP, GST_OVL = 0.05, 80 * m, (1.10, 1.40), (1.10, 1.50)  # GST18A09 column
PN3091_V, PN3091_TOL, PN3091_OCP = 12.0, 0.02, 13.5   # Waveform PN 3091
LD1117_RTH = 110.0                    # LD1117 Table 2, SOT-223 RthJA
AVR_VIL, AVR_VIH, AVR_VOL20, AVR_IPIN = 0.3, 0.6, 0.9, 40 * m   # ATmega2560 section 31 (VCC 2.4-5.5 V)
VS_VOH, VS_VIL, VS_IOVDD_MAX, VS_IN_OVER = 0.7, 0.3, 3.6, 0.3   # VS1000: VOH 0.7 IOVDD at -1 mA; VIL 0.3 IOVDD; IOVDD max; input max IOVDD+0.3
WS_VDD_MAX, WS_VIH = 5.3, 0.7         # WS2812B: VDD 3.5-5.3 V; VIH 0.7 VDD
ATO_R = {7.5: 10.91 * m, 10: 7.70 * m}     # ATO 257 sheet: cold resistance
ATO_I2T = {7.5: 60.0, 10: 115.0}           # ATO 257 sheet: I2t
ATO_OPEN = {110: (100 * 3600.0, None), 135: (0.75, 600.0), 200: (0.15, 5.0), 350: (0.08, 0.5)}  # ATO 257: % rating -> min/max s

# Figures decisions.md quotes from datasheets that are NOT in sources/ ("(quoted)"): used as facts, not confirmable here.
NT_RDS10 = 2.4 * m                    # NTMFS5C628NL Rds(on) max at 10 V (DEC L462)
NT_K76 = 1.1                          # NTMFS5C628NL Rds at 7.6 V = 1.1 x the 10 V figure (Fig. 3) (DEC L436)
NT_KT = ((25.0, 1.00), (50.0, 1.10), (75.0, 1.23), (100.0, 1.38), (125.0, 1.55))  # Fig. 5 (DEC L462, L518); 25 C = 1 by definition
NT_QG = ((4.5, 24 * n), (10.0, 52 * n))   # Qg at 4.5 V and 10 V (DEC L435, L465)
NT_QGS, NT_QGD, NT_QGTH, NT_VPL50 = 12 * n, 4.5 * n, 6.0 * n, 3.0   # DEC L465
NT_CRSS0, NT_CRSS25, NT_CISS = 500 * p, 28 * p, 3600 * p           # DEC L464
NT_VTH = (1.2, 2.0)                   # DEC L463
NT_TC_VTH = -5 * m                    # DEC L463: about -5 mV/C
NT_RTHJC = 1.3                        # DEC L466
NT_RTH_2OZ = 40.0                     # DEC L466: 650 mm2 of 2 oz
NT_ZTH = {45 * m: 1.1, 0.45 * m: 0.17}   # DEC L467, L369 (Fig. 13 readings)
NT_IDSS = 10 * u                      # DEC L469
N4C08_RTH_1IN, N4C08_RTH_MIN = 49.8, 164.6   # NTMFS4C08N (DEC L468)
LM2937_VOUT = (7.6, 8.4)              # DEC L82
LM2937_DROP = ((0.05, 0.25), (0.5, 1.0))   # DEC L163: max dropout at 50 mA and 500 mA
LM2937_IGND_FULL = 20 * m             # DEC L177: "ground current 20 mA, the table maximum at full load"
LM2940_DROP = ((0.1, 0.2), (1.0, 1.0))     # DEC L199
ATOF_DERATE = {7.5: ((20.0, 7.0), (65.0, 6.0), (85.0, 5.0)), 10: ((20.0, 10.0), (65.0, 8.0), (85.0, 7.0))}  # DEC L383-384, L1342
ATOF_160 = (0.25, 50.0)               # DEC L392: 160 % opens in 0.25-50 s (not in the 2006 ATO sheet)
FR_RIPPLE, FR_ESR, FR_FREQ_FACTOR = 2.6, 0.018, 0.98   # Panasonic EEU-FR1V102 (DEC L323, L607)
GLOB_R, GLOB_PIN = 30 * m, {"C": 116.4, "L": 132.8}   # GlobTek 30 mOhm; pin at 10 A in 55 C air (DEC L564)
SMBJ_VBR_MIN, SMBJ_VC = 31.1, 45.4    # SMBJ28CA (DEC L68, L1207)
PJ063_R = 30 * m                      # PJ-063AH contact resistance max (DEC L155)

# =============================================================================
# 3. THE DOCUMENT'S FIGURES: one key per place decisions.md prints a figure. (printed text, scale to SI)
#    Part values and stated picks are here too, so the planted-fault run can swap them.
# =============================================================================
def _(s, sc=1.0):
    return (s, sc)


DOC = {
    # ---- inputs: part values and picks (decisions.md) ----
    "R1": _("113", k), "R2": _("10.0", k), "R6": _("113", k), "R7": _("10.0", k),   # L72-73, L314-315
    "R12": _("255", k), "R13": _("10.0", k),                                          # L642-643
    "R_TOL": _("1", 0.01), "R_TC": _("100", 1e-6), "R_DT": _("35"),                  # L29, L114: 1 % + 100 ppm/K x 35 K
    "C3": _("10", n), "C13": _("10", n), "C2": _("0.47", u), "C11": _("1", u),        # L74, L316, L71, L311
    "C4": _("100", u), "C5": _("22", u), "C7": _("22", u), "C34": _("22", u), "C35": _("1", u),  # L81, L226, L229, L84, L83
    "C_MEGA": _("47", u),                       # L102: the Mega's own input capacitor, "not stated"
    "C32": _("22", n), "R38": _("10", M), "C14": _("220", n), "R39": _("10", M),     # L79-80, L321-322
    "C33": _("33", n), "R41": _("10", M), "C22": _("220", u), "C23": _("1", u),      # L649-652
    "C_BULK": _("3000", u),                     # L323: C15-C17 3 x 1000 uF
    "R3": _("100", k), "R4": _("22", k),        # L1014-1015
    "R42": _("1", k), "R5": _("1", k), "R11": _("4.7", k), "R16": _("10", k),       # L85, L233, L331, L660
    "R15": _("10", k), "R10": _("10", k), "R9": _("10"), "R14": _("10"),             # L657, L328, L327, L656
    "R17": _("1", k), "R18": _("10", k), "R21": _("10", k),                          # L421-422, L985
    "R27": _("470", k), "R28": _("470", k), "R29": _("1", k),                        # L908-910
    "R31": _("10", k), "R32": _("4.7", k), "C28": _("100", n), "R26": _("330"),     # L946-948, L988
    "SFX_RPU": _("100", k),                     # FACTS s4: the sound board's 100k pull-ups
    "V9_MIN": _("8.55"), "V9_MAX": _("9.45"), "V9_CLAMP": _("12.6"),                 # L126, L128
    "V12_MAX": _("12.24"), "V24_MIN": _("21.6"), "V24_MAX": _("26.4"),               # L130-131
    "V24_NOM": _("24"), "V12_NOM": _("12.0"),
    "R_CABLE9": _("0.04"),                      # L154 (pick)
    "K_WARM": _("1.2"),                         # L157 (pick)
    "I_SETUP": _("1.78"),                       # L149, L256
    "I_MEGA": _("0.200"), "I_MEGA_EXP": _("0.1"), "I_U7_BOUND": _("0.005"),         # L177, L254, L435
    "IGND_DROP": _("30", m),                    # L168, L181 (pick near dropout)
    "RTH_U11": _("50"),                         # L177 (pick, sim)
    "D7_VF_LIGHT": _("0.2"),                    # L170 (not stated)
    "EFF": _("0.89"),                           # L248
    "I_RING_LED": _("60", m), "N_LED": _("21"), # L242: 3 rings x 7 x 60 mA
    "I_U4_LED1": _("0.003"),                    # L243
    "I_SFX": _("1.0"),                          # L245: "assume spikes of 1A"
    "I_U3_TYP": _("0.22"), "I_U5_TYP": _("0.4"),   # L244, L246
    "V_LED_RED": _("2.0"), "V_LED": _("2"),     # L233, L331, L660 (LED forward voltage taken)
    "RTH_PAD": _("50"),                         # L511: 645 mm2 of 1 oz (pick, from the NTMFS4C08N anchor)
    "RTH_SMALL": _("125"),                      # L466: small FETs (pick)
    "RG_INT": _("2"),                           # L490, L520 (not stated; 2 ohm taken)
    "VP_ON": _("2.8"), "VP_OFF": _("2.0"),      # L521 (pick)
    "VP_ON_LO": _("2.6"),                       # L808: Q5 plateau 2.6-2.8 V at 8 A
    "VP_Q8": _("2.4"),                          # L490 (pick)
    "VF_D4_SW": _("0.6"),                       # L519: 12.84 V = 12.24 V + 0.6 V
    "COSS_EQ": _("2.5", n),                     # L523 (taken)
    "L_LEAD": _("5", u), "V_DECAY": _("12.6"),  # L586
    "VF_A": _("0.45"), "VF_B": _("0.04"),       # L586: SB560 VF line (pick)
    "L_CAB": _("1", u), "R_CAB": _("42", m), "ESR_BULK": _("6", m),   # L598
    "L_LOOP": _("20", n), "L_ESL": _("5", n),   # L625, L621
    "L_LD": _("1", u), "I_LD": _("8"),          # L348
    "R_REPLUG": _("84", m),                     # L366, L1193
    "F_PWM_CLK": _("16", M), "TOP": _("639"), "DUTY_MIN": _("2"),   # L770, L832
    "L_FR": _("2", u),                          # L828
    "I_S24_LIM": _("1.5"),                      # L708: S24's limit about 1.5 A (assumed)
    "VF_BODY": _("0.7"),                        # body-diode drop for the "about" rows of section 11 (not stated; 23.3 = 24 - 0.7)
    "Q_CRSS_FR": _("2.9", n), "CGS": _("3.6", n),   # L498
    "TAU_HARD": _("1", u), "TAU_CABLE": _("44", u), # L499
    "VF_D8_135": _("1.0"),                      # L685: D8 VF taken as 1.0 V at 13.5 A
    # ---- section 2.1 (SETUP parts, inrush) ----
    "s21_cout": _("214", u), "s21_cout_r1": _("190", u), "s21_itarget": _("0.5"), "s21_cdvdt": _("23", n),  # L102-103
    "s21_inr_typ": _("0.58"), "s21_inr_max": _("0.75"), "s21_ramp945": _("3.5", m), "s21_ramp1224": _("4.5", m),  # L104
    "s21_tau38": _("0.22"), "s21_vcap_need": _("72", n),   # L100, L106
    "s21_r42_i": _("8.4", m), "s21_r42_p": _("71", m),     # L85
    # ---- section 2.2 (SETUP window) ----
    "s22_spread": _("1.35"), "s22_knom": _("12.30"), "s22_kmin": _("11.999"), "s22_kmax": _("12.609"),  # L114
    "s22_trip_min": _("13.98"), "s22_trip_typ": _("15.38"), "s22_trip_max": _("16.82"),  # L118
    "s22_rel_min": _("12.75"), "s22_rel_typ": _("14.06"), "s22_rel_max": _("15.42"),     # L119
    "s22_rpar": _("9.19", k), "s22_tau": _("92", u),                                     # L120
    "s22_m945": _("4.53"), "s22_m216": _("4.78"), "s22_m1224": _("1.74"), "s22_relm1224": _("0.51"),  # L127, L130, L132, L133
    "s22_vsense": _("3.03"), "s22_u11_p": _("2.3"),                                      # L138, L140
    "s22_tdrv_lo": _("5", m), "s22_tdrv_hi": _("19", m),                                 # L141
    "s22_a01_trip_lo": _("14.28"), "s22_a01_trip_hi": _("16.46"), "s22_a01_rel": _("13.03"),  # L143 (0.1 %)
    "s22_a100_rel": _("11.41"), "s22_a100_trip": _("12.50"),                             # L143 (100k at 1 %)
    "s22_r1_trip_lo": _("12.77"), "s22_r1_trip_hi": _("14.72"), "s22_r1_rel": _("11.65"),   # L122 (rev 1)
    # ---- section 2.3 ----
    "s23_d_cable": _("0.07"), "s23_d_j1": _("0.05"), "s23_d_f1": _("0.14"), "s23_d_fets": _("0.01"),  # L154-157
    "s23_vin_prot": _("8.27"), "s23_m7": _("1.27"),                                      # L158, L160
    "s23_drop02": _("0.50"), "s23_d7_02": _("0.42"), "s23_a": _("7.18"), "s23_b": _("7.36"),  # L163-166
    "s23_ma": _("0.18"), "s23_musb": _("0.58"), "s23_droplim": _("0.67"), "s23_full": _("6.85"), "s23_drop01": _("0.33"),  # L166-167
    "s23_vmega_max": _("8.2"),                                                            # L170
    "s23_mr_rise01": _("35"), "s23_mr50": _("85"), "s23_mr60": _("95"),                   # L173
    "s23_mr_rise02": _("70"), "s23_mr50_02": _("120"), "s23_mr60_02": _("130"),          # L174
    "s23_iout": _("0.214"),                                                               # L177
    "s23_p945": _("0.68"), "s23_t945_50": _("84"), "s23_t945_60": _("94"),               # L181
    "s23_p1224": _("1.24"), "s23_t1224_50": _("112"), "s23_t1224_60": _("122"),          # L182
    "s23_p1224b": _("0.77"), "s23_t1224b_50": _("89"), "s23_t1224b_60": _("99"),         # L183
    "s23_p1682": _("1.39"), "s23_t1682_50": _("119"), "s23_t1682_60": _("129"),          # L184
    "s23_lm40_drop": _("0.29"), "s23_lm40_vmega": _("7.56"), "s23_lm40_p": _("1.36"), "s23_lm40_tj": _("128"),  # L199-201
    "s22_u11_50": _("112"),                                                               # L134
    # ---- section 2.4 ----
    "s24_leak60": _("2.9", m), "s24_v8": _("2.9"), "s24_rev_on": _("15.7"), "s24_rev_off": _("23.3"),  # L212-214
    # ---- section 3 ----
    "s31_r5_i": _("3", m),                                                                # L233
    "s32_rings": _("1.26"), "s32_u3": _("1.263"), "s32_u3pct": _("84"), "s32_u5pct": _("67"),  # L242-246
    "s32_sfx_w": _("1.6"),                                                                 # L245
    "s32_in_u3": _("0.858"), "s32_in_u5": _("0.679"), "s32_in_u11": _("0.243"), "s32_u7": _("0.004"),  # L252-254
    "s32_ov_div": _("73", u), "s32_sense": _("68", u), "s32_misc": _("0.0002"), "s32_total": _("1.780"),  # L255-256
    "s32_adapt_pct": _("89"), "s32_f1_pct": _("87"), "s32_typ": _("0.5"), "s32_typ_u3": _("0.14"),  # L258-260
    "s32_ovl_lo": _("2.2"), "s32_ovl_hi": _("3.0"), "s32_onereg": _("2.26"), "s32_dip": _("4.6"),   # L265, L267, L271
    "s34_u6": _("3.0", m), "s34_pu": _("2.0", m), "s34_pd": _("2.4", m), "s34_total": _("7.4", m),  # L292-295
    "s34_pd_pair": _("0.45", m),                                                           # L294
    # ---- section 4.1 / 4.4 small figures ----
    "s41_r11_i": _("2.2", m), "s41_r11_p": _("22", m), "s41_r11_i24": _("4.7", m), "s41_r11_p24": _("103", m),  # L331
    "s44_ina": _("4.55"), "s44_qg8": _("42", n), "s44_u7_r3": _("3.1", m), "s44_u7_r2": _("4.3", m),  # L428, L435
    "s44_rds_q5": _("2.64", m), "s44_uvlo_clear": _("2.9"),                                # L436, L431
    # ---- section 4.2 (UV window, inrush) ----
    "s42_trip_min": _("13.98"), "s42_trip_typ": _("15.38"), "s42_trip_max": _("16.82"),  # L342
    "s42_rel_min": _("12.75"), "s42_rel_typ": _("14.06"), "s42_rel_max": _("15.42"),     # L343
    "s42_leak": _("0.012"),                                                               # L342
    "s42_m1224": _("1.74"), "s42_ld_e": _("32", u), "s42_ld_dv": _("0.15"), "s42_ld_left": _("1.59"),  # L348
    "s42_relm": _("0.51"), "s42_m216": _("4.78"),                                         # L349, L351
    "s42_a115_rel": _("12.96"), "s42_a115_trip": _("17.09"), "s42_a01_trip": _("16.46"),  # L350, L353
    "s42_tdrv_lo": _("5.2", m), "s42_tdrv_hi": _("19", m),                                # L354
    "s42_hot_pk": _("24.5"), "s42_fring": _("159", k), "s42_tau13": _("92", u),           # L356, L358
    "s42_c14": _("220", n), "s42_itarget": _("0.82"), "s42_inr_typ": _("0.82"), "s42_inr_max": _("1.05"),  # L360-364
    "s42_ramp": _("45", m), "s42_e": _("0.22"), "s42_pavg": _("5"),                       # L361-362
    "s42_ppk": _("10"), "s42_ppk77": _("12.9"), "s42_pdc": _("115"), "s42_dtj": _("11"),  # L363
    "s42_replug_win": _("7"), "s42_bound": _("899"), "s42_fig11": _("860"), "s42_dtj_replug": _("34"),  # L365, L368-370
    # ---- section 4.3 ----
    "s43_d75_50": _("6.33"), "s43_d75_60": _("6.11"), "s43_d10_50": _("8.67"), "s43_d10_60": _("8.22"),  # L383-384
    "s43_drop75_6": _("0.39"), "s43_drop10_6": _("0.28"), "s43_drop10_135": _("1.40"),   # L390
    "s43_75_hold": _("8.25"), "s43_75_135": _("10.1"), "s43_75_160": _("12"), "s43_75_pct135": _("180"),  # L393
    "s43_10_hold": _("11"), "s43_10_pct": _("135"), "s43_10_160": _("16"),                # L394
    "s43_cable_rms": _("0.14"),                                                           # L389
    "s43_jk_75_pct": _("101"), "s43_jk_75_w": _("3.1"), "s43_jk_10_pct": _("135"), "s43_jk_10_w": _("5.5"),  # L400
    "s43_pl_75_pct": _("126"), "s43_pl_75_w": _("3.1"), "s43_pl_10_pct": _("169"), "s43_pl_10_w": _("5.5"),  # L401
    "s43_w20_101": _("4.8"), "s43_w20_135": _("7.1"), "s43_w20_101_2": _("1.8"), "s43_w20_135_2": _("2.7"),  # L408
    "s43_w10_101_2": _("2.8"), "s43_w10_135_2": _("4.2"), "s43_6mm": _("17.5"),          # L409-410
    "s44_nt": _("0.78"), "s52_cu": _("0.70"),                                             # L425, L680
    # ---- section 4.4 (small FETs, edges, inrush with the NTMFS, coupling) ----
    "s44_q12_w": _("25", m), "s44_q12_t": _("63"), "s44_q67_w": _("6", m), "s44_q67_t": _("61"),  # L484-485
    "s44_q8_sw": _("49", m), "s44_q8_coss": _("18", m), "s44_q8_cond": _("7", m), "s44_q8_tot": _("73", m), "s44_q8_t": _("69"),  # L486
    "s44_df6_w": _("105", m), "s44_df6_t": _("73"), "s44_df135_w": _("0.83"), "s44_df135_t": _("164"), "s44_f1_t": _("13"),  # L487-488
    "s44_q8_ion": _("0.27"), "s44_q8_ton": _("39", n), "s44_q8_ioff": _("0.18"), "s44_q8_toff": _("57", n),  # L490
    "s44_qsw": _("10.5", n),                                                              # L490
    "s44_4c08_add": _("4"),                                                               # L468
    "s44_e_q1": _("16", m), "s44_ramp_fr": _("14.5", m), "s44_e_q6": _("77", m), "s44_pavg_q6": _("5.3"),  # L493
    "s44_fig11_10ms": _("120"), "s44_770": _("770"),                                     # L493-494
    "s44_vgs_1us": _("0.71"), "s44_vgs_44us": _("0.37"), "s44_vgs_first": _("9", m), "s44_vgs_47k": _("0.68"),  # L499, L501
    "s44_vth60": _("1.0"), "s44_cpl_margin": _("0.3"),                                    # L500
    "s44_rev2_csd": _("84"),                                                              # L444 (history; info only)
    # ---- section 4.5 ----
    "s45_q34_p125": _("0.68"), "s45_r34": _("96"), "s45_q5_p125": _("0.99"), "s45_r5": _("66"),  # L509
    "s45_r34_10": _("81"), "s45_r5_10": _("55"),                                          # L509
    "s45_pad_total": _("1935"),                                                           # L513
    "s45_minpad": _("179"), "s45_csw": _("16", p),                                        # L514-515
    "s45_ig_on": _("0.25"), "s45_ton": _("43", n), "s45_ton84": _("37", n), "s45_ig_off": _("0.15"), "s45_toff": _("68", n),  # L522
    "s45_vsw": _("12.84"),                                                                # L519
    "s45_top_1k": _("15999"), "s45_top_2k": _("7999"), "s45_top_4k": _("3999"), "s45_top_25k": _("639"),  # L530-533
    "s45_st_1k": _("16000"), "s45_st_2k": _("8000"), "s45_st_4k": _("4000"), "s45_st_25k": _("640"),
    "s45_sw_1k": _("6", m), "s45_sw_2k": _("12", m), "s45_sw_4k": _("24", m), "s45_sw_25k": _("148", m),
    "s45_cd_1k": _("195", m), "s45_cd_2k": _("195", m), "s45_cd_4k": _("195", m), "s45_cd_25k": _("201", m),
    "s45_t50_1k": _("60.0"), "s45_t50_2k": _("60.3"), "s45_t50_4k": _("61.0"), "s45_t50_25k": _("67.4"),
    "s45_t60_1k": _("70.5"), "s45_t60_2k": _("70.8"), "s45_t60_4k": _("71.4"), "s45_t60_25k": _("77.9"),
    "s45_gd_1k": _("0.4", m), "s45_gd_2k": _("0.7", m), "s45_gd_4k": _("1.4", m), "s45_gd_25k": _("8.8", m),
    "s45_q34_p8": _("0.18"), "s45_q34_t8_50": _("59"), "s45_q34_t8_60": _("69"),          # L541
    "s45_q5_p8": _("0.35"), "s45_q5_p8c": _("0.20"), "s45_q5_p8s": _("0.15"), "s45_q5_t8_50": _("67"), "s45_q5_t8_60": _("78"),
    "s45_q34_p101": _("0.29"), "s45_q34_t101_50": _("64"), "s45_q34_t101_60": _("75"),    # L542
    "s45_q5_p101": _("0.52"), "s45_q5_t101_50": _("76"), "s45_q5_t101_60": _("87"),
    "s45_q34_p135": _("0.54"), "s45_q34_t135_50": _("77"), "s45_q34_t135_60": _("89"),    # L543
    "s45_q5_p135": _("0.89"), "s45_q5_t135_50": _("95"), "s45_q5_t135_60": _("107"),
    "s45_sum": _("2.08"), "s45_loc_q34": _("100"), "s45_loc_q5": _("118"), "s45_2oz": _("96"),  # L546-547
    "s45_u7_w": _("0.03"), "s45_u7_dt": _("3"),                                           # L548
    "s45_j2_8": _("1.9"), "s45_j7_8": _("1.9"), "s45_f2_8_75": _("0.70"), "s45_f2_8_10": _("0.49"),  # L554-556
    "s45_uv_total8": _("5.4"), "s45_uv_total135": _("15"),                               # L559, L561
    "s45_pin_c": _("72"), "s45_pin_l": _("78"),                                           # L567
    "s44_q34_135_60": _("89"), "s44_q5_135_60": _("107"), "s44_q5_loc": _("118"), "s44_q5_2oz": _("96"),  # L452-453, L456
    "s46_135": _("107"), "s46_135_loc": _("118"), "s46_101": _("87"), "s46_8": _("78"),  # L578-580
    # ---- section 4.7 ----
    "s47_dec_6": _("2.4", u), "s47_dec_8": _("3.2", u), "s47_dec_101": _("4.0", u), "s47_dec_135": _("5.4", u),
    "s47_avg_6": _("0.18"), "s47_avg_8": _("0.32"), "s47_avg_101": _("0.51"), "s47_avg_135": _("0.90"),
    "s47_loss_6": _("0.11"), "s47_loss_8": _("0.21"), "s47_loss_101": _("0.36"), "s47_loss_135": _("0.73"),
    "s47_t50_6": _("53"), "s47_t50_8": _("55"), "s47_t50_101": _("59"), "s47_t50_135": _("68"),
    "s47_t60_6": _("63"), "s47_t60_8": _("65"), "s47_t60_101": _("69"), "s47_t60_135": _("78"),
    "s47_r2_avg1k": _("13", m), "s47_r2_w1k": _("8", m), "s47_r2_avg4k": _("51", m), "s47_r2_w4k": _("34", m),  # L595
    "s47_rms8": _("4.0"), "s47_fres": _("2.9", k),                                        # L598
    "s47_b1k": _("2.85"), "s47_c1k": _("2.91"), "s47_b2k": _("3.61"), "s47_c2k": _("1.97"),  # L602-603
    "s47_b4k": _("3.96"), "s47_c4k": _("1.06"), "s47_b25k": _("3.99"), "s47_c25k": _("0.14"), "s47_b25k_cap": _("1.33"),  # L604-605
    "s47_rating": _("2.55"),                                                              # L607
    "s47_tot_6": _("3.00"), "s47_tot_8": _("4.00"), "s47_tot_101": _("5.05"), "s47_tot_135": _("6.75"),  # L611-614
    "s47_cap_6": _("1.00"), "s47_cap_8": _("1.33"), "s47_cap_101": _("1.68"), "s47_cap_135": _("2.25"),
    "s47_pct_6": _("39"), "s47_pct_8": _("52"), "s47_pct_101": _("66"), "s47_pct_135": _("88"),
    "s47_rc": _("27", m), "s47_esr": _("48", m), "s47_spk8": _("1.4"), "s47_spk135": _("2.4"),  # L619-621
    "s47_tfall": _("28", n), "s47_ig": _("0.22"),                                         # L624
    "s47_os8": _("18.8"), "s47_os101": _("20.3"), "s47_os135": _("22.9"),                # L625
    "s47_tfall_esl": _("28", n),                                                          # L621
    # ---- section 5 ----
    "s51_cout": _("221", u), "s51_inr_typ": _("0.40"), "s51_inr_max": _("0.52"), "s51_ramp": _("15", m),  # L649
    "s51_c22_rms": _("0.41"),                                                             # L651
    "s51_r16_i": _("2.4", m), "s51_r16_p": _("60", m),                                    # L660
    "s52_kmin": _("25.821"), "s52_knom": _("26.50"), "s52_kmax": _("27.198"),            # L665
    "s52_trip_min": _("30.08"), "s52_trip_typ": _("33.12"), "s52_trip_max": _("36.28"),  # L666
    "s52_rel_min": _("27.45"), "s52_rel_typ": _("30.29"), "s52_rel_max": _("33.26"),     # L666
    "s52_r1_trip_lo": _("29.37"), "s52_r1_trip_hi": _("33.87"), "s52_r1_rel": _("26.80"), "s52_a243_rel": _("26.21"),  # L667
    "s52_m264": _("3.68"), "s52_relm": _("1.05"),                                         # L668-669
    "s52_ratio": _("1.254"), "s52_trip_floor": _("33.1"), "s52_a01_max": _("35.48"),     # L672-673
    "s52_q67": _("2.6", m), "s52_q8c": _("2.9", m), "s52_vsw": _("27"), "s52_q8sw": _("32", m),  # L676-677
    "s52_q8tot": _("53", m), "s52_t50": _("57"), "s52_t60": _("67"), "s52_d8": _("50", m), "s52_f3": _("0.11"),  # L677-679
    "s53_f4_t": _("4.1"), "s53_d8_w": _("13"), "s53_f4_w": _("0.1"),                     # L685, L687
    # ---- section 6 ----
    "s6_f": _("25.0", k), "s6_steps": _("640"),                                           # L770
    "s6_q5_1k": _("60.0"), "s6_q5_4k": _("61.0"), "s6_q5_25k": _("67.4"),                 # L774
    "s6_d4_1k": _("13", m), "s6_d4_4k": _("51", m), "s6_d4_25k": _("0.32"),              # L775
    "s6_cab_1k": _("2.91"), "s6_cab_4k": _("1.06"), "s6_cab_25k": _("0.14"),             # L777
    "s6_blk_1k": _("2.85"), "s6_blk_4k": _("3.96"), "s6_blk_25k": _("3.99"), "s6_blk_pct": _("52"),  # L778
    "s6_cam_1k": _("6"), "s6_cam_4k": _("1.5"), "s6_cam_25k": _("0.24"),                 # L779
    "s6_step_1k": _("0.006"), "s6_step_4k": _("0.025"), "s6_step_25k": _("0.156"),       # L781
    "s6_q5_more": _("0.15"), "s6_d4_more": _("0.2"), "s6_plus": _("8"),                   # L784
    "s6_count": _("62.5", n),                                                             # L788
    # ---- section 6.1 ----
    "s61_dmin_t": _("125", n), "s61_dmin_pct": _("0.31"),                                 # L832
    "s61_lead8": _("3.3", u), "s61_cnt8": _("52"), "s61_lead6": _("2.5", u), "s61_cnt6": _("39"),  # L827
    "s61_pct50": _("8"), "s61_fr": _("76", n), "s61_i2": _("0.3"),                        # L827-828, L839
    # ---- section 7 / 8 ----
    "s72_rx_low": _("0.45"),                                                              # L859
    "s73_rev": _("1.7"), "s73_ir": _("3", u), "s73_dbl": _("11.4"), "s73_l60": _("0.21", u), "s73_l85": _("0.96", u),  # L885-888
    "s73_dv": _("0.1"), "s73_pin": _("3.4"), "s73_x": _("3"),                             # L889
    "s73_i_low": _("33", u), "s73_vf25": _("0.44"), "s73_vf0": _("0.49"), "s73_vlow": _("0.64"),  # L893-895
    "s73_vil": _("0.99"), "s73_m": _("0.35"),                                             # L896
    "s74_voh": _("2.31"), "s74_vih_mega": _("3.0"), "s74_load": _("7", u), "s74_i_r29": _("5", m),  # L914-916
    "s74_act": _("2.72"), "s74_act_m": _("0.72"), "s74_a220": _("2.27"), "s74_a220_m": _("0.27"),  # L920-921
    "s74_unpl": _("0.47"), "s74_unpl1m": _("1"), "s74_load2": _("7", u),                  # L923, L925
    "s8_low": _("0.09"), "s8_vil": _("1.5"), "s8_filt": _("0.47", m),                     # L965-966
    "s8_i32": _("4.0", m), "s8_vf": _("0.36"), "s8_i31": _("1.9", m), "s8_itot": _("5.9", m),  # L968-969
    "s8_p31": _("36", m), "s8_p32": _("74", m), "s8_i12": _("1.4", m),                    # L970-971
    "s81_vih": _("3.64"), "s81_tau": _("71", n),                                          # L992-993
    "C_RINGCABLE": _("215", p),                                                           # L993: cable about 200 pF + 15 pF
    "s91_vs9_lo": _("1.49"), "s91_vs9_hi": _("1.70"), "s91_vs12": _("2.21"), "s91_vs_max": _("3.03"),  # L1019-1021
    # ---- section 11 ----
    "s11_r1_vp": _("8.27"), "s11_r1_vm": _("7.18"), "s11_r2_leak": _("150", u),          # L1106-1107
    "s11_r3_p": _("1.24"), "s11_r3_t50": _("112"), "s11_r3_t60": _("122"), "s11_r3_t50b": _("89"), "s11_r3_t60b": _("99"),  # L1108
    "s11_r3_mr": _("85"), "s11_r5": _("4.78"), "s11_r6_vs": _("26.4"), "s11_r9": _("9.45"), "s11_r11": _("4.78"),  # L1108-1116
    "s11_r13_trip": _("30.08"), "s11_r13_rel": _("27.45"), "s11_r16_trip": _("3.7"),    # L1118, L1121
    "s11_r18_v12": _("11.5"), "s11_r18_v9": _("8.8"), "s11_r18_d4_s9": _("2"), "s11_r18_d4_s12": _("13"),  # L1123
    "s11_r19_v": _("23.3"), "s11_r19_vmax": _("25.7"), "s11_r19_r11": _("120", m),        # L1124
    "s11_r20_w": _("0.75"), "s11_r21_e": _("77", m), "s11_r22_w": _("0.75"),              # L1125-1127
    "s11_r23_v": _("11.3"), "s11_r24_t": _("4.1"), "s11_r24_w": _("13"), "s11_r25_w": _("2"),  # L1128-1130
    "s11_r26_v8": _("2.9"), "s11_r27_rise": _("69"), "s11_r27_vin": _("11.3"), "s11_r28_on": _("15.7"),  # L1131-1133
    "s11_r31_i": _("1.4"), "s11_r31_w": _("0.78"),                                        # L1159-1160
    "s11_r41_loss": _("59", m), "s11_r41_t": _("50", m), "s11_r41_e": _("1.1"), "s11_r41_c": _("3.22", m),  # L1145
    "s11_two_lo": _("14.0"), "s11_two_hi": _("16.8"),                                     # L1155
    # ---- section 12 ----
    "s12_uv_slope": _("0.27", 1e3), "s12_replug_tau": _("0.25", m),                       # L1169 (V/ms -> V/s)
    "s12_q5_first": _("0.01"), "s12_q5_replug": _("0.11"), "s12_q5_44": _("0.26"), "s12_q5_1us": _("0.54"),  # L1169
    "s12_q5_s24": _("0.69"), "s12_margin": _("0.31"), "s12_vs24": _("23.3"),              # L1169
    # ---- section 13 (each limit row's own printed figure) ----
    "s13_setup_trip_lo": _("13.98"), "s13_setup_trip_hi": _("16.82"), "s13_setup_rel": _("12.75"),  # L1188
    "s13_uv_trip_lo": _("13.98"), "s13_uv_trip_hi": _("16.82"), "s13_uv_rel": _("12.75"), "s13_uv_ld": _("0.15"),  # L1189
    "s13_uv_cap": _("16.9"),                                                              # L1189 (rev 3.1)
    "s13_fr_trip_lo": _("30.08"), "s13_fr_trip_hi": _("36.28"), "s13_fr_rel": _("27.45"),  # L1190
    "s13_inr_setup": _("0.75"), "s13_inr_uv": _("1.05"), "s13_inr_fr": _("0.52"),         # L1193
    "s13_rc_setup": _("0.22"), "s13_rc_uv": _("2.2"), "s13_rc_fr": _("0.33"),
    "s13_e_q1": _("16", m), "s13_e_q6": _("77", m), "s13_e_q3": _("0.22"), "s13_i2t": _("2.7"), "s13_i2t_cab": _("42", m),
    "s13_vin_prot": _("8.27"), "s13_u11_tj": _("122"), "s13_u11_iout": _("0.214"),       # L1195-1196
    "s13_v8": _("2.9"), "s13_vm_lo": _("7.18"), "s13_vm_hi": _("8.2"),                   # L1197-1198
    "s13_5v": _("1.263"), "s13_5vsfx": _("1.0"), "s13_5vmega": _("7.4", m),               # L1199-1200
    "s13_btn_over": _("0.4"), "s13_btn_i": _("5", m),                                     # L1202
    "s13_sfx_vmax": _("3.6"), "s13_sfx_low": _("0.99"), "s13_sfx_leak": _("3", u),       # L1203
    "s13_vs_voh": _("2.31"), "s13_vs_vih": _("2.0"),                                      # L1204
    "s13_q5_vds": _("22.9"),                                                              # L1207
    "s13_q34_8": _("69"), "s13_q34_101": _("75"), "s13_q34_135": _("89"),                # L1207
    "s13_q5_8": _("78"), "s13_q5_101": _("87"), "s13_q5_135": _("107"), "s13_q5_vgs": _("0.69"),  # L1207
    "s13_small_lo": _("61"), "s13_small_hi": _("69"), "s13_small_add": _("4"), "s13_q8_vgs": _("0.71"),  # L1208
    "s13_d4": _("78"),                                                                    # L1209
    "s13_c_rating": _("2.55"), "s13_c_8_rms": _("4.0"), "s13_c_8": _("52"), "s13_c_101": _("66"),  # L1210
    "s13_c_135_rms": _("6.75"), "s13_c_135": _("88"),
    "s13_c22": _("0.41"),                                                                 # L1211
    "s13_f1": _("1.78"), "s13_f1_hold": _("2.04"), "s13_f2_75": _("6.11"), "s13_f2_10": _("8.22"), "s13_f34": _("1.26"),  # L1212
    "s13_f2_75_hold": _("8.25"), "s13_f2_75_open": _("10.1"), "s13_f2_10_hold": _("11"), "s13_f2_10_open": _("13.5"), "s13_f2_10_160": _("16"),  # L1213
    "s13_cu_w": _("4.2"), "s13_cu_rise": _("10"),                                         # L1214
    "s13_jk_75": _("10.1"), "s13_jk_10": _("13.5"),                                       # L1215
    "s13_top": _("639"), "s13_dmin_t": _("125", n),                                       # L1217-1218
    # ---- section 6.1 table (n: Q5 at 7.6 V lo-hi, Q5 at 8.4 V lo-hi, Q8 7.6 V, Q8 8.4 V), L812-821 ----
}
_Q61 = {1: (17, 26, 32, 40, 49, 61), 2: (112, 121, 126, 134, 141, 152), 3: (187, 196, 201, 209, 214, 226),
        4: (256, 265, 269, 277, 282, 294), 5: (321, 330, 335, 343, 348, 359), 6: (385, 394, 399, 407, 411, 423),
        7: (448, 457, 462, 470, 475, 486), 8: (511, 520, 525, 533, 538, 549), 9: (574, 583, 587, 596, 600, 612),
        10: (637, 645, 650, 658, 663, 674)}
for _n, _row in _Q61.items():
    for _i, _nm in enumerate(("q5_76_lo", "q5_76_hi", "q5_84_lo", "q5_84_hi", "q8_76", "q8_84")):
        DOC[f"s61_{_nm}_{_n}"] = _(str(_row[_i]), n)

# Datasheet figures as decisions.md quotes them (section 19 compares them with the copies in sources/)
DOC.update({
    "q_ovr_lo": _("1.165"), "q_ovr_ty": _("1.25"), "q_ovr_hi": _("1.333"),               # L110
    "q_ovf_lo": _("1.063"), "q_ovf_ty": _("1.143"), "q_ovf_hi": _("1.222"), "q_iov": _("110", n),  # L110
    "q_ig_lo": _("40", u), "q_ig_ty": _("60", u), "q_ig_hi": _("77", u),                 # L104
    "q_icp_lo": _("162", u), "q_icp_hi": _("600", u), "q_irev_lo": _("100", u), "q_irev_hi": _("150", u),  # L141, L208
    "q_iq": _("45", u), "q_cp_off": _("13.9"), "q_cp_on": _("10.3"),                    # L255, L96, L436
    "q_roh": _("7.5"), "q_rol": _("1"), "q_von_lo": _("3.7"), "q_von_hi": _("4.65"), "q_td": _("27", n),  # L418
    "q_vinh": _("2.3"), "q_vinl": _("1.0"), "q_ucc_rth": _("126"),                       # L418, L548
    "q_ahct_vih": _("2.0"), "q_ahct_voh": _("3.8"), "q_ahct_ii": _("1", u), "q_ahct_dicc": _("1.5", m),  # L906, L292
    "q_5819_vf01": _("0.34"), "q_5819_vf1": _("0.60"), "q_5819_ir25": _("1", m), "q_5819_ir100": _("10", m),  # L164, L213
    "q_4148_ir25": _("25", n), "q_4148_ir150": _("50", u),                                # L888
    "q_bat_vf1": _("0.32"), "q_bat_vf10": _("0.40"), "q_bat_ir": _("2", u),               # L965, L968
    "q_sb_vf": _("0.65"), "q_sb_ifsm": _("220"), "q_sb_rth": _("25"),                     # L329, L586, L596
    "q_f1_h23": _("3.00"), "q_f1_h50": _("2.31"), "q_f1_h60": _("2.04"), "q_f1_trip": _("6.0"), "q_f1_r": _("0.08"),
    "q_f1_t": _("10.8"), "q_f1_it": _("15"),                                              # L67
    "q_f3_h23": _("1.85"), "q_f3_h50": _("1.42"), "q_f3_h60": _("1.26"), "q_f3_trip": _("3.70"), "q_f3_t": _("8.7"),
    "q_f3_it": _("9.25"), "q_f3_r": _("0.11"),                                            # L637, L679
    "q_oki_vin": _("7"), "q_oki_vlo": _("4.8"), "q_oki_vhi": _("5.2"), "q_oki_ilim": _("2.5"), "q_oki_cmax": _("3300", u),
    "q_oki_eff": _("89"),                                                                 # L160, L225, L227
    "q_gst_tol": _("5"), "q_gst_rip": _("80", m), "q_gst_ovp_hi": _("140"), "q_gst_ovl_hi": _("150"),  # L126, L128, L265
    "q_pn_tol": _("2"), "q_pn_ocp": _("13.5"),                                            # L131, L374
    "q_ld_rth": _("110"), "q_avr_vil": _("0.3"), "q_avr_vih": _("0.6"), "q_avr_vol": _("0.9"), "q_avr_ipin": _("40", m),  # L172, L965, L914, L894, L438
    "q_vs_voh": _("0.7"), "q_vs_vil": _("0.3"), "q_vs_iovdd": _("3.6"),                   # L914, L896, FACTS s4
    "q_ws_vdd": _("5.3"), "q_ws_vih": _("0.7"),                                           # L270, L992
    "q_ato_r75": _("10.91", m), "q_ato_i2t75": _("60"), "q_ato_r10": _("7.70", m), "q_ato_i2t10": _("115"),  # L308
    "q_ato_135_lo": _("0.75"), "q_ato_135_hi": _("600"), "q_ato_200_lo": _("0.15"), "q_ato_200_hi": _("5"),
    "q_ato_350_lo": _("0.08"), "q_ato_350_hi": _("0.5"), "q_ato_110": _("100", 3600.0),  # L392
})

# =============================================================================
# 4. RECORDER
# =============================================================================
PLAIN_UNITS = ("C", "%", "x", "mm", "C/W", "counts", "A2s", "mil2")
A1 = ("rel", 0.01)
MARGIN = ("abs", 0.01)
INTERP = ("rel", 0.02)
IPC = ("rel", 0.03)
HARM = ("rel", 0.05)
QGB = ("rel", 0.10)
ABOUT = ("rel", 0.20)
T1, T2, T10 = ("abs", 1.0), ("abs", 2.0), ("abs", 10.0)
NS5 = ("abs", 5e-9)
CPL = ("abs", 0.10)
EXACT = ("abs", 0.0)


def eng(x, unit):
    if x is None:
        return "n/a"
    x = float(x)
    if math.isinf(x) or math.isnan(x):
        return "no finite value"
    if unit in PLAIN_UNITS or unit == "":
        return f"{x:.4g} {unit}".strip()
    if unit == "Cq":          # electric charge, printed with SI prefixes ("C" alone is degrees Celsius here)
        unit = "C"
    if x == 0:
        return f"0 {unit}"
    ax = abs(x)
    for scale, pre in ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p"), (1e-15, "f")):
        if ax >= scale * 0.99995:
            return f"{x / scale:.4g} {pre}{unit}"
    return f"{x:.3g} {unit}"


class Run:
    """One pass over every check with one table of document figures."""

    def __init__(self, doc, quiet=False):
        self.doc, self.quiet = doc, quiet
        self.rows, self.sections, self.out = [], [], []
        self.sec = None

    # document figures
    def v(self, key):
        s, sc = self.doc[key]
        return float(s) * sc

    def floor(self, key):
        """One unit in the last digit decisions.md printed (0 for inputs written in exponent form)."""
        s, sc = self.doc[key]
        s = s.strip().lstrip("+-")
        if "e" in s.lower():
            return 0.0
        dec = len(s.split(".")[1]) if "." in s else 0
        return (10.0 ** (-dec)) * sc

    def say(self, line=""):
        self.out.append(line)
        if not self.quiet:
            print(line)

    def section(self, num, title):
        self.sec = dict(num=num, title=title, rows=[], lines=[], n=0)
        self.sections.append(self.sec)
        self.say("")
        self.say(f"== {num}. {title} ==")

    def _row(self, status, qty, mine, unit, docv, doc_txt, band_txt, dev_txt, src, note, kind, band=None):
        s = self.sec
        s["n"] += 1
        cid = f"{s['num']}.{s['n']:02d}"
        row = dict(id=cid, status=status, qty=qty, mine=mine, unit=unit, docv=docv, doc_txt=doc_txt,
                   band_txt=band_txt, dev_txt=dev_txt, src=src, note=note, kind=kind, band=band)
        self.rows.append(row)
        s["rows"].append(row)
        parts = [f"[{status:<6}] {cid:<6} {qty}", "mine " + eng(mine, unit), "doc " + doc_txt]
        if band_txt:
            parts.append("band " + band_txt)
        if dev_txt:
            parts.append("dev " + dev_txt)
        parts.append("src " + src)
        if note:
            parts.append(note)
        self.say(" | ".join(parts))
        return status == "PASS"

    @staticmethod
    def _bandtxt(tol, band, unit):
        if tol[0] == "rel":
            return f"+/-{tol[1] * 100:g} % (+/-{eng(band, unit)})"
        return f"+/-{eng(band, unit)}"

    def cmp(self, qty, mine, key, unit, tol, src, note="", pick=False):
        """Gated: my value against the document's printed figure."""
        docv = self.v(key)
        fl = self.floor(key)
        band = max(tol[1] * abs(docv) if tol[0] == "rel" else tol[1], fl)
        dev = mine - docv
        if abs(dev) <= 1e-9 * abs(docv):
            dev = 0.0             # floating-point noise
        ok = abs(dev) <= band * (1 + 1e-9) + 1e-18
        dev_txt = (f"{dev / abs(docv) * 100:+.2f} %" if docv else "") + f" ({'+' if dev >= 0 else '-'}{eng(abs(dev), unit)})"
        return self._row("PASS" if ok else "FAIL", qty + (" (pick)" if pick else ""), mine, unit, docv,
                         eng(docv, unit) + f" [{key}]", self._bandtxt(tol, band, unit), dev_txt, src, note, "gate", band)

    def claim(self, qty, mine, op, limit, unit, src, note="", pick=False):
        """Gated: an inequality decisions.md asserts, tested with my value."""
        ok = {"<": mine < limit, "<=": mine <= limit, ">": mine > limit, ">=": mine >= limit}[op]
        return self._row("PASS" if ok else "FAIL", qty + (" (pick)" if pick else ""), mine, unit, limit,
                         f"claim: {op} {eng(limit, unit)}", "", "", src, note, "gate")

    def cons(self, qty, mine, key_here, key_there, unit, tol, src, note=""):
        """Gated: a figure decisions.md repeats (section 6, 11 or 13) must match my value AND the section it cites."""
        docv = self.v(key_here)
        fl = self.floor(key_here)
        band = max(tol[1] * abs(docv) if tol[0] == "rel" else tol[1], fl)
        dev = mine - docv
        if abs(dev) <= 1e-9 * abs(docv):
            dev = 0.0
        ok1 = abs(dev) <= band * (1 + 1e-9) + 1e-18
        there = self.v(key_there)
        same = abs(there - docv) <= max(fl, self.floor(key_there)) * (1 + 1e-9) + 1e-18
        txt = f"cited figure {eng(there, unit)} [{key_there}]: " + ("same" if same else "DIFFERENT")
        dev_txt = (f"{dev / abs(docv) * 100:+.2f} %" if docv else "") + f" ({'+' if dev >= 0 else '-'}{eng(abs(dev), unit)})"
        return self._row("PASS" if (ok1 and same) else "FAIL", qty, mine, unit, docv, eng(docv, unit) + f" [{key_here}]",
                         self._bandtxt(tol, band, unit), dev_txt, src, txt + (". " + note if note else ""), "gate", band)

    def info(self, qty, mine, unit, src, key=None, note=""):
        docv = self.v(key) if key else None
        return self._row("INFO", qty, mine, unit, docv, (eng(docv, unit) + f" [{key}]") if key else "-", "", "", src, note, "info")

    def note(self, text):
        self.sec["lines"].append(text)
        self.say("      note: " + text)


# =============================================================================
# 5. MODEL HELPERS (formulas written for this file)
# =============================================================================
def interp(points, x):
    """Piecewise straight line through the points; the end segments are extended beyond the ends."""
    pts = sorted(points)
    if x <= pts[0][0]:
        (x0, y0), (x1, y1) = pts[0], pts[1]
    elif x >= pts[-1][0]:
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
    else:
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= x <= x1:
                break
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def loginterp(points, x):
    """Straight line in log(x)."""
    (x0, y0), (x1, y1) = points
    return y0 + (y1 - y0) * math.log(x / x0) / math.log(x1 / x0)


def logy_interp(points, x):
    """Straight line in log(y) against x (leakage against temperature)."""
    (x0, y0), (x1, y1) = points
    return y0 * (y1 / y0) ** ((x - x0) / (x1 - x0))


def k_rds(tj):
    return interp(NT_KT, tj)


def fet_tj(ta, rth, p_fixed, amps, rds25):
    """Tj = Ta + RthJA (P_fixed + I^2 Rds25 k(Tj)), iterated. Returns (Tj, conduction loss, total loss)."""
    tj = ta
    for _i in range(500):
        pc = amps * amps * rds25 * k_rds(tj)
        new = ta + rth * (p_fixed + pc)
        if abs(new - tj) < 1e-10:
            tj = new
            break
        tj = new
    pc = amps * amps * rds25 * k_rds(tj)
    return tj, pc, p_fixed + pc


def ov_window(r_top, r_bot, tol, tc, dt, vth, ileak):
    """Over-voltage pin threshold referred to the input: V = Vth (1 + Rt/Rb) + I_leak Rt, leakage into the pin."""
    s = tol + tc * dt
    kmin = 1 + r_top * (1 - s) / (r_bot * (1 + s))
    knom = 1 + r_top / r_bot
    kmax = 1 + r_top * (1 + s) / (r_bot * (1 - s))
    lo = vth[0] * kmin + ileak[0] * r_top * (1 - s)
    ty = vth[1] * knom + ileak[1] * r_top
    hi = vth[2] * kmax + ileak[2] * r_top * (1 + s)
    return (lo, ty, hi), (kmin, knom, kmax), s


def qg_at(v):
    return interp(NT_QG, v)


def ipc_area(amps, dt):
    return (amps / (0.048 * dt ** 0.44)) ** (1 / 0.725)


OZ1_MIL = 1.378   # pick: 1 oz copper = 35 um = 1.378 mil


def ipc_width_mm(amps, dt):
    return ipc_area(amps, dt) / OZ1_MIL * 0.0254


def ipc_amps(width_mm, dt):
    return 0.048 * dt ** 0.44 * (width_mm / 0.0254 * OZ1_MIL) ** 0.725


def d4_model(amps, L, vdec, f, a, b):
    """The lead's current decays linearly from I to 0 through D4 in t = L I / V. Loss = f * integral of VF(i) i dt."""
    t = L * amps / vdec
    iavg = 0.5 * amps * t * f
    loss = f * t * (a * amps / 2 + b * amps * amps / 3)
    return t, iavg, loss


def ripple_split(amps, duty, f, L, rc, C, esr, nmax=4001):
    """Steady-state harmonic sum: the PWM current divides between the bulk capacitors and the supply cable."""
    sb = sc = 0.0
    for h in range(1, nmax + 1):
        a = 2 * amps / (h * math.pi) * abs(math.sin(h * math.pi * duty))
        if a < 1e-12:
            continue
        w = 2 * math.pi * f * h
        zs = complex(rc, w * L)
        zc = complex(esr, -1 / (w * C))
        ib = a * abs(zs / (zs + zc))
        ic = a * abs(zc / (zs + zc))
        sb += ib * ib / 2
        sc += ic * ic / 2
    return math.sqrt(sb), math.sqrt(sc)


def fully_on(T, vdd, vp, ron, roff, c1, qgd, c3):
    """Time the FET is past the end of its plateau for a gate pulse of length T (rise through ron, fall through roff).
    Gate charge curve: C1 up to the plateau, Qgd on the plateau, C3 above it."""
    t1 = ron * c1 * math.log(vdd / (vdd - vp))
    t2 = qgd * ron / (vdd - vp)
    if T <= t1 + t2:
        return 0.0
    vT = vdd - (vdd - vp) * math.exp(-(T - t1 - t2) / (ron * c3))
    t3 = roff * c3 * math.log(vT / vp)
    return (T - t1 - t2) + t3


def crss_fit(c0, v1, c1, vq, q):
    """Crss(V) = c0 / (1 + V/Vj)^m through Crss(0) = c0 and Crss(v1) = c1, with m chosen so that the charge from
    0 to vq is q (decisions.md quotes 500 pF at 0 V, 28 pF at 25 V and 2.9 nC from 0 to 26.4 V)."""
    def vj_of(mm):
        return v1 / ((c0 / c1) ** (1 / mm) - 1)

    def qq(mm):
        vj = vj_of(mm)
        return c0 * vj / (1 - mm) * ((1 + vq / vj) ** (1 - mm) - 1)
    lo, hi = 1.05, 8.0
    for _i in range(200):
        mid = (lo + hi) / 2
        if qq(mid) < q:
            lo = mid
        else:
            hi = mid
    mm = (lo + hi) / 2
    vj = vj_of(mm)
    return (lambda v: c0 / (1 + max(v, 0.0) / vj) ** mm), mm, vj, (lambda v: c0 * vj / (1 - mm) * ((1 + v / vj) ** (1 - mm) - 1))


def vgs_peak(crss, cgs, R, vf, kind, par):
    """Gate lifted through Crss while the drain rises to vf; the gate has Cgs to source and R to source.
    (Cgs + Crss) dVg/dt = Crss dVd/dt - Vg/R, midpoint steps. kind 'exp' (par = time constant) or 'ramp' (par = V/s)."""
    rc = R * cgs
    if kind == "exp":
        tend, dt = 8 * max(par, rc), min(par, rc) / 300
    else:
        tend, dt = min(vf / par, 40 * rc), rc / 300
    def dvd(t):
        if kind == "exp":
            return vf / par * math.exp(-t / par)
        return par if par * t < vf else 0.0

    def vd(t):
        if kind == "exp":
            return vf * (1 - math.exp(-t / par))
        return min(par * t, vf)

    def f(t, vg):
        c = crss(vd(t) - vg)
        return (c * dvd(t) - vg / R) / (cgs + c)
    vg = peak = t = 0.0
    while t < tend:
        k1 = f(t, vg)
        k2 = f(t + dt / 2, vg + k1 * dt / 2)
        vg += k2 * dt
        t += dt
        peak = max(peak, vg)
    return peak


# =============================================================================
# 6. THE CHECKS
# =============================================================================
def s01_setup_window(r):
    r.section(1, "SETUP over-voltage cut-off window (decisions.md 2.2): R1/R2, LM74502 OV pin")
    D = r.v
    (lo, ty, hi), (kmin, knom, kmax), s = ov_window(D("R1"), D("R2"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    (flo, fty, fhi), _k, _s = ov_window(D("R1"), D("R2"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVF, LM_IOV)
    src = "LM74502 6.5; DEC L110-119"
    r.cmp("resistor spread: tolerance + tempco x 35 K", s * 100, "s22_spread", "%", A1, "DEC L114", pick=True)
    r.cmp("k = 1 + R1/R2, nominal", knom, "s22_knom", "x", A1, "DEC L114")
    r.cmp("k lowest (R1 low, R2 high)", kmin, "s22_kmin", "x", A1, "DEC L114")
    r.cmp("k highest", kmax, "s22_kmax", "x", A1, "DEC L114")
    r.cmp("trip (rising), min: 1.165 V x k min + 12 nA x R1 min", lo, "s22_trip_min", "V", A1, src)
    r.cmp("trip, typ: 1.25 V x k + 50 nA x R1", ty, "s22_trip_typ", "V", A1, src)
    r.cmp("trip, max: 1.333 V x k max + 110 nA x R1 max", hi, "s22_trip_max", "V", A1, src)
    r.cmp("release (falling), min", flo, "s22_rel_min", "V", A1, src)
    r.cmp("release, typ", fty, "s22_rel_typ", "V", A1, src)
    r.cmp("release, max", fhi, "s22_rel_max", "V", A1, src)
    rp = D("R1") * D("R2") / (D("R1") + D("R2"))
    r.cmp("C3 filter: R1 || R2", rp, "s22_rpar", "ohm", A1, "DEC L120")
    r.cmp("C3 filter time constant", rp * D("C3"), "s22_tau", "s", A1, "DEC L120")
    r.cmp("margin: lowest trip - 9 V adapter maximum 9.45 V", lo - D("V9_MAX"), "s22_m945", "V", MARGIN, "DEC L127; GST18A +/-5 %")
    r.claim("9 V adapter's own OV clamp 12.6 V is below the lowest trip", D("V9_CLAMP"), "<", lo, "V", "DEC L128; GST18A 140 %")
    r.claim("9 V adapter's 12.6 V clamp is below the lowest release (switches back on)", D("V9_CLAMP"), "<", flo, "V", "DEC L128")
    r.cmp("margin: 21.6 V (24 V supply -10 %) - highest trip", D("V24_MIN") - hi, "s22_m216", "V", MARGIN, "DEC L130", pick=True)
    r.claim("D1 SMBJ28CA does not conduct at 26.4 V (VBR min 31.1 V, quoted)", D("V24_MAX"), "<", SMBJ_VBR_MIN, "V", "DEC L130; QUOTED")
    r.cmp("margin: lowest trip - 12.24 V (PN 3091 +2 %)", lo - D("V12_MAX"), "s22_m1224", "V", MARGIN, "DEC L132; PN3091")
    r.cmp("margin: lowest release - 12.24 V", flo - D("V12_MAX"), "s22_relm1224", "V", MARGIN, "DEC L133")
    r.cmp("VIN_SENSE at the highest trip: 16.82 V x R4/(R3+R4)", D("s22_trip_max") * D("R4") / (D("R3") + D("R4")), "s22_vsense", "V", A1, "DEC L138")
    p_u11 = (D("s22_trip_max") - LM2937_VOUT[0]) * (D("I_MEGA") + D("I_U7_BOUND") + LM2937_VOUT[1] / D("R42")) + D("s22_trip_max") * LM2937_IGND_FULL
    r.cmp("U11 loss at 16.82 V in, 0.2 A Mega ceiling (Vout 7.6 V, ground 20 mA)", p_u11, "s22_u11_p", "W", A1, "DEC L140; LM2937 QUOTED")
    t_lo = LM_TDRV0 + D("C2") * LM_VCAP_UVLOR / LM_ICP[2]
    t_hi = LM_TDRV0 + D("C2") * LM_VCAP_UVLOR / LM_ICP[0]
    r.cmp("U8 start: 75 us + C2 x 6.5 V / 600 uA", t_lo, "s22_tdrv_lo", "s", A1, "LM74502 Eq. 1; DEC L141")
    r.cmp("U8 start: 75 us + C2 x 6.5 V / 162 uA", t_hi, "s22_tdrv_hi", "s", A1, "LM74502 Eq. 1; DEC L141")
    (a_lo, _t, _h), _k, _s = ov_window(100e3, D("R2"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    (af_lo, _t, _h), _k, _s = ov_window(100e3, D("R2"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVF, LM_IOV)
    r.cmp("why not 100k: release min with R1 = 100k at 1 %", af_lo, "s22_a100_rel", "V", A1, "DEC L143")
    r.cmp("why not 100k: trip min with R1 = 100k at 1 %", a_lo, "s22_a100_trip", "V", A1, "DEC L143")
    # the rejected 0.1 % parts: their tempco is not stated; 25 ppm/K is tried and shown as information
    (b_lo, _t, b_hi), _k, _s = ov_window(D("R1"), D("R2"), 0.001, 25e-6, D("R_DT"), LM_VOVR, LM_IOV)
    (bf_lo, _t, _h), _k, _s = ov_window(D("R1"), D("R2"), 0.001, 25e-6, D("R_DT"), LM_VOVF, LM_IOV)
    nt = "tempco of the 0.1 % parts not stated; 25 ppm/K taken here, and it reproduces the figure"
    r.info("0.1 % parts (25 ppm/K taken): trip min", b_lo, "V", "DEC L143", "s22_a01_trip_lo", nt)
    r.info("0.1 % parts (25 ppm/K taken): trip max", b_hi, "V", "DEC L143", "s22_a01_trip_hi", nt)
    r.info("0.1 % parts (25 ppm/K taken): release min", bf_lo, "V", "DEC L143", "s22_a01_rel", nt)
    (c_lo, _t, c_hi), _k, _s = ov_window(100e3, D("R2"), 0.001, 25e-6, D("R_DT"), LM_VOVR, LM_IOV)
    (cf_lo, _t, _h), _k, _s = ov_window(100e3, D("R2"), 0.001, 25e-6, D("R_DT"), LM_VOVF, LM_IOV)
    r.info("rev 1 (100k/10k, 0.1 %, 25 ppm/K taken): trip min", c_lo, "V", "DEC L122", "s22_r1_trip_lo", nt)
    r.info("rev 1: trip max", c_hi, "V", "DEC L122", "s22_r1_trip_hi", nt)
    r.info("rev 1: release min", cf_lo, "V", "DEC L122", "s22_r1_rel", nt)
    r.note("OV pin leakage is taken as flowing into the pin (it raises the input voltage needed to trip); the minimum trip uses the 12 nA minimum.")


def s02_uv_window(r):
    r.section(2, "UV over-voltage cut-off window, load dump, hot plug (decisions.md 4.2): R6/R7")
    D = r.v
    (lo, ty, hi), (_kmin, _knom, _kmax), s = ov_window(D("R6"), D("R7"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    (flo, fty, fhi), _k, _s = ov_window(D("R6"), D("R7"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVF, LM_IOV)
    src = "LM74502 6.5; DEC L342-343"
    r.cmp("trip min", lo, "s42_trip_min", "V", A1, src)
    r.cmp("trip typ", ty, "s42_trip_typ", "V", A1, src)
    r.cmp("trip max", hi, "s42_trip_max", "V", A1, src)
    r.cmp("release min", flo, "s42_rel_min", "V", A1, src)
    r.cmp("release typ", fty, "s42_rel_typ", "V", A1, src)
    r.cmp("release max", fhi, "s42_rel_max", "V", A1, src)
    r.cmp("leakage term at trip max: 110 nA x R6", LM_IOV[2] * D("R6"), "s42_leak", "V", A1, "DEC L342")
    r.cmp("margin: lowest trip - 12.24 V", lo - D("V12_MAX"), "s42_m1224", "V", MARGIN, "DEC L348")
    e = 0.5 * D("L_LD") * D("I_LD") ** 2
    r.cmp("load dump energy: 1/2 x 1 uH x 8 A^2", e, "s42_ld_e", "J", A1, "DEC L348", pick=True)
    dv = math.sqrt(2 * e / D("C_BULK"))
    r.cmp("load dump rise sqrt(2E/C) into 3000 uF (as the document models it)", dv, "s42_ld_dv", "V", A1, "DEC L348")
    r.cmp("trip margin left after the load dump", lo - D("V12_MAX") - dv, "s42_ld_left", "V", MARGIN, "DEC L348")
    r.cmp("margin: lowest release - 12.24 V", flo - D("V12_MAX"), "s42_relm", "V", MARGIN, "DEC L349")
    r.cmp("margin: 21.6 V - highest trip", D("V24_MIN") - hi, "s42_m216", "V", MARGIN, "DEC L351")
    (a_lo, _t, a_hi), _k, _s = ov_window(115e3, D("R7"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    (af_lo, _t, _h), _k, _s = ov_window(115e3, D("R7"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVF, LM_IOV)
    r.cmp("with 115k: release min", af_lo, "s42_a115_rel", "V", A1, "DEC L350")
    r.cmp("with 115k: trip max", a_hi, "s42_a115_trip", "V", A1, "DEC L350")
    (_b, _t, b_hi), _k, _s = ov_window(D("R6"), D("R7"), 0.001, 25e-6, D("R_DT"), LM_VOVR, LM_IOV)
    r.info("0.1 % parts (25 ppm/K taken): slow-ramp peak = trip max", b_hi, "V", "DEC L353", "s42_a01_trip", "tempco of 0.1 % parts not stated")
    r.cmp("U9 start: 75 us + C12 x 6.5 V / 600 uA", LM_TDRV0 + D("C2") * LM_VCAP_UVLOR / LM_ICP[2], "s42_tdrv_lo", "s", A1, "LM74502 Eq. 1; DEC L354")
    r.cmp("U9 start: 75 us + C12 x 6.5 V / 162 uA", LM_TDRV0 + D("C2") * LM_VCAP_UVLOR / LM_ICP[0], "s42_tdrv_hi", "s", A1, "LM74502 Eq. 1; DEC L354")
    r.cmp("hot-plug ring peak, at most 2 x 12.24 V", 2 * D("V12_MAX"), "s42_hot_pk", "V", A1, "DEC L356")
    r.claim("hot-plug peak below D2's VBR min 31.1 V", 2 * D("V12_MAX"), "<", SMBJ_VBR_MIN, "V", "DEC L356; QUOTED")
    r.cmp("cable ring frequency 1/(2 pi sqrt(1 uH x C11))", 1 / (2 * math.pi * math.sqrt(D("L_LD") * D("C11"))), "s42_fring", "Hz", A1, "DEC L358", pick=True)
    r.cmp("C13 filter time constant (R6 || R7) x C13", D("R6") * D("R7") / (D("R6") + D("R7")) * D("C13"), "s42_tau13", "s", A1, "DEC L358")
    r.note("The load-dump line reproduces the document's own model (the 32 uJ charging 3 mF from 0 V). Charging capacitors already at 12.24 V gives only E/(C V) = 0.9 mV: the document's 0.15 V is a safe over-estimate.")


def s03_fridge_window(r):
    r.section(3, "FRIDGE over-voltage cut-off window (decisions.md 5.2): R12/R13")
    D = r.v
    (lo, ty, hi), (kmin, knom, kmax), s = ov_window(D("R12"), D("R13"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    (flo, fty, fhi), _k, _s = ov_window(D("R12"), D("R13"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVF, LM_IOV)
    src = "LM74502 6.5; DEC L665-666"
    r.cmp("k nominal 1 + R12/R13", knom, "s52_knom", "x", A1, src)
    r.cmp("k lowest", kmin, "s52_kmin", "x", A1, src)
    r.cmp("k highest", kmax, "s52_kmax", "x", A1, src)
    r.cmp("trip min", lo, "s52_trip_min", "V", A1, src)
    r.cmp("trip typ", ty, "s52_trip_typ", "V", A1, src)
    r.cmp("trip max", hi, "s52_trip_max", "V", A1, src)
    r.cmp("release min", flo, "s52_rel_min", "V", A1, src)
    r.cmp("release typ", fty, "s52_rel_typ", "V", A1, src)
    r.cmp("release max", fhi, "s52_rel_max", "V", A1, src)
    r.cmp("margin: lowest trip - 26.4 V (24 V +10 %)", lo - D("V24_MAX"), "s52_m264", "V", MARGIN, "DEC L668", pick=True)
    r.cmp("margin: lowest release - 26.4 V", flo - D("V24_MAX"), "s52_relm", "V", MARGIN, "DEC L669")
    (_a, _t, _h), _k, _s = ov_window(243e3, D("R13"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    (af_lo, _t, _h), _k, _s = ov_window(243e3, D("R13"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVF, LM_IOV)
    r.cmp("with 243k at 1 %: release min", af_lo, "s52_a243_rel", "V", A1, "DEC L667")
    ratio = LM_VOVR[2] / LM_VOVF[0]
    r.cmp("LM74502's own spread: trip max / release min = 1.333 / 1.063", ratio, "s52_ratio", "x", A1, "DEC L672")
    r.cmp("release held at 26.4 V forces trip max >= 26.4 x that ratio", D("V24_MAX") * ratio, "s52_trip_floor", "V", A1, "DEC L672")
    r.claim("so the trip max is above D3's VBR min 31.1 V (why 0.1 % cannot help)", D("V24_MAX") * ratio, ">", SMBJ_VBR_MIN, "V", "DEC L672; QUOTED")
    (_b, _t, b_hi), _k, _s = ov_window(D("R12"), D("R13"), 0.001, 25e-6, D("R_DT"), LM_VOVR, LM_IOV)
    r.info("0.1 % parts (25 ppm/K taken): trip max", b_hi, "V", "DEC L673", "s52_a01_max", "tempco of 0.1 % parts not stated")
    (c_lo, _t, c_hi), _k, _s = ov_window(243e3, D("R13"), 0.001, 25e-6, D("R_DT"), LM_VOVR, LM_IOV)
    (cf_lo, _t, _h), _k, _s = ov_window(243e3, D("R13"), 0.001, 25e-6, D("R_DT"), LM_VOVF, LM_IOV)
    r.info("rev 1 (243k, 0.1 %, 25 ppm/K taken): trip min", c_lo, "V", "DEC L667", "s52_r1_trip_lo")
    r.info("rev 1: trip max", c_hi, "V", "DEC L667", "s52_r1_trip_hi")
    r.info("rev 1: release min", cf_lo, "V", "DEC L667", "s52_r1_rel")


def s04_inrush(r):
    r.section(4, "Inrush at first plug-in, ramp time, dv/dt bleed (decisions.md 2.1, 4.2, 4.4, 5.1, 13)")
    D = r.v
    cout = D("C4") + D("C5") + D("C7") + D("C34") + D("C35") + D("C_MEGA")
    r.cmp("SETUP C_OUT = C4 + C5 + C7 + C34 + C35 + Mega 47 uF", cout, "s21_cout", "F", A1, "DEC L102", pick=True)
    r.cmp("SETUP Cdvdt for 0.5 A: 60 uA x 190 uF / 0.5 A (Eq. 2)", LM_IGATE[1] * D("s21_cout_r1") / D("s21_itarget"), "s21_cdvdt", "F", A1, "LM74502 Eq. 2; DEC L103")
    i_typ = LM_IGATE[1] * cout / D("C32")
    i_max = LM_IGATE[2] * cout / D("C32")
    r.cmp("SETUP inrush typ: I_GATE 60 uA x C_OUT / C32", i_typ, "s21_inr_typ", "A", A1, "LM74502 Eq. 2; DEC L104")
    r.cmp("SETUP inrush max: I_GATE 77 uA", i_max, "s21_inr_max", "A", A1, "DEC L104")
    r.info("SETUP inrush at I_GATE min 40 uA", LM_IGATE[0] * cout / D("C32"), "A", "LM74502 6.5")
    r.cmp("SETUP ramp at 9.45 V: V x C32 / 60 uA", D("V9_MAX") * D("C32") / LM_IGATE[1], "s21_ramp945", "s", A1, "DEC L104")
    r.cmp("SETUP ramp at 12.24 V", D("V12_MAX") * D("C32") / LM_IGATE[1], "s21_ramp1224", "s", A1, "DEC L104")
    r.cmp("C32 bleed R38 x C32", D("R38") * D("C32"), "s21_tau38", "s", A1, "DEC L100")
    r.cmp("VCAP rule: 10 x two NTMFS gates (Ciss 3.6 nF, quoted)", 10 * 2 * NT_CISS, "s21_vcap_need", "F", A1, "LM74502 9.2.2.4; DEC L106")
    r.claim("C2 0.47 uF meets the VCAP rule", D("C2"), ">=", 10 * 2 * NT_CISS, "F", "DEC L106")
    r.cmp("Q1 energy on a plug-in: 1/2 x C_OUT x 12.24^2", 0.5 * cout * D("V12_MAX") ** 2, "s44_e_q1", "J", A1, "DEC L493")
    # UV
    cuv = D("C_BULK")
    r.cmp("UV C14 for 0.82 A: 60 uA x 3000 uF / 0.82 A", LM_IGATE[1] * cuv / D("s42_itarget"), "s42_c14", "F", A1, "DEC L360")
    ui_typ, ui_max = LM_IGATE[1] * cuv / D("C14"), LM_IGATE[2] * cuv / D("C14")
    r.cmp("UV inrush typ", ui_typ, "s42_inr_typ", "A", A1, "DEC L361")
    r.cmp("UV inrush max (77 uA)", ui_max, "s42_inr_max", "A", A1, "DEC L364")
    ramp = D("V12_MAX") * D("C14") / LM_IGATE[1]
    r.cmp("UV ramp 12.24 V x C14 / 60 uA", ramp, "s42_ramp", "s", A1, "DEC L361")
    e = 0.5 * cuv * D("V12_MAX") ** 2
    r.cmp("UV charging energy 1/2 x 3 mF x 12.24^2 (Q3)", e, "s42_e", "J", A1, "DEC L362")
    r.cmp("Q3 average over the ramp", e / ramp, "s42_pavg", "W", A1, "DEC L362")
    r.cmp("Q3 peak at the start of the ramp: 12.24 V x inrush typ", D("V12_MAX") * ui_typ, "s42_ppk", "W", A1, "DEC L363")
    r.cmp("Q3 peak at I_GATE 77 uA", D("V12_MAX") * ui_max, "s42_ppk77", "W", A1, "DEC L363")
    r.cmp("Q3 DC limit at Tc 25 C: (175 - 25) / RthJC 1.3 (quoted)", (175 - 25) / NT_RTHJC, "s42_pdc", "W", A1, "DEC L363; QUOTED")
    r.cmp("Q3 rise over case: peak x ZthJC(45 ms) 1.1 C/W (quoted)", D("V12_MAX") * ui_typ * NT_ZTH[45 * m], "s42_dtj", "C", T1, "DEC L363; QUOTED")
    r.cmp("UV dv/dt bleed R39 x C14", D("R39") * D("C14"), "s13_rc_uv", "s", A1, "DEC L1193")
    r.cmp("re-plug window: about 3 x R39 C14", 3 * D("R39") * D("C14"), "s42_replug_win", "s", ABOUT, "DEC L365")
    r.cmp("bound: all 0.22 J in Q3 within 250 us", e / 250e-6, "s42_bound", "W", A1, "DEC L370")
    r.cmp("Fig. 11 500 us line: 66 A x 13 V (quoted reading)", 66 * 13, "s42_fig11", "W", ABOUT, "DEC L368; QUOTED")
    i2t = D("V12_MAX") ** 2 * cuv / (2 * D("R_REPLUG"))
    r.cmp("F2 I2t on a UV re-plug: V^2 C / (2 R), R = 2 x 42 mOhm", i2t, "s13_i2t", "A2s", A1, "DEC L1193", pick=True)
    r.claim("that I2t is under the 7.5 A part's 60 A2s", i2t, "<", ATO_I2T[7.5], "A2s", "ATO; DEC L1193")
    # FRIDGE
    cfr = D("C22") + D("C23")
    r.cmp("FRIDGE C_OUT = C22 + C23", cfr, "s51_cout", "F", A1, "DEC L649")
    r.cmp("FRIDGE inrush typ 60 uA x C_OUT / C33", LM_IGATE[1] * cfr / D("C33"), "s51_inr_typ", "A", A1, "DEC L649")
    r.cmp("FRIDGE inrush max (77 uA)", LM_IGATE[2] * cfr / D("C33"), "s51_inr_max", "A", A1, "DEC L649")
    framp = D("V24_MAX") * D("C33") / LM_IGATE[1]
    r.cmp("FRIDGE ramp 26.4 V x C33 / 60 uA (5.1 says 15 ms)", framp, "s51_ramp", "s", A1, "DEC L649")
    r.cmp("FRIDGE ramp (4.4 says 14.5 ms)", framp, "s44_ramp_fr", "s", A1, "DEC L493")
    ef = 0.5 * cfr * D("V24_MAX") ** 2
    r.cmp("Q6 energy 1/2 x 221 uF x 26.4^2", ef, "s44_e_q6", "J", A1, "DEC L493")
    r.cmp("Q6 average over the ramp", ef / framp, "s44_pavg_q6", "W", A1, "DEC L493")
    r.cmp("Fig. 11 10 ms line: about 9 A x 13 V (quoted reading)", 9 * 13, "s44_fig11_10ms", "W", ABOUT, "DEC L493; QUOTED")
    r.cmp("re-plug: 77 mJ in 100 us", ef / 100e-6, "s44_770", "W", ABOUT, "DEC L494")
    r.cmp("FRIDGE dv/dt bleed R41 x C33", D("R41") * D("C33"), "s13_rc_fr", "s", A1, "DEC L1193")
    r.cmp("SETUP dv/dt bleed (13 restates 0.22 s)", D("R38") * D("C32"), "s13_rc_setup", "s", A1, "DEC L1193")
    r.info("Q3 re-plug rise over case, 89 mJ in 0.45 ms x ZthJC 0.17 C/W (quoted)", 89e-3 / 0.45e-3 * NT_ZTH[0.45 * m], "C", "DEC L369; QUOTED", "s42_dtj_replug",
           "the 40-89 mJ re-plug figures themselves come from a transient model this file does not rebuild")


def s05_setup_feed(r):
    r.section(5, "SETUP feed: VIN_PROT, VIN_MEGA, U11 heat, the Mega's regulator (decisions.md 2.3)")
    D = r.v
    i = D("I_SETUP")
    rf = 2 * NT_RDS10 * D("K_WARM")
    r.cmp("adapter cable drop 0.04 ohm x 1.78 A", D("R_CABLE9") * i, "s23_d_cable", "V", A1, "DEC L154", pick=True)
    r.cmp("J1 contact drop 30 mOhm x 1.78 A", PJ063_R * i, "s23_d_j1", "V", A1, "DEC L155; QUOTED")
    r.cmp("F1 drop R1max 0.08 ohm x 1.78 A", MFR300["r1max"] * i, "s23_d_f1", "V", A1, "MFR; DEC L156")
    r.cmp("Q1 + Q2 drop 2 x 2.4 mOhm x 1.2 x 1.78 A", rf * i, "s23_d_fets", "V", A1, "DEC L157", pick=True)
    rtot = D("R_CABLE9") + PJ063_R + MFR300["r1max"] + rf

    def i_in(v):   # my own budget at VIN_PROT = v (section 3.2's loads)
        i_u3 = (D("N_LED") * D("I_RING_LED") + D("I_U4_LED1")) * 5 / (D("EFF") * v)
        i_u5 = D("I_SFX") * 5 / (D("EFF") * v)
        i_u7 = UCC_IVDD + (92 * n + qg_at(8.0)) * 25e3
        i_u11 = D("I_MEGA") + i_u7 + LM2937_VOUT[1] / D("R42") + D("IGND_DROP")
        return i_u3 + i_u5 + i_u11 + LM_IQ + v / (D("R1") + D("R2")) + v / (D("R3") + D("R4"))
    v = 8.0
    for _i in range(100):
        v = D("V9_MIN") - i_in(v) * rtot
    r.cmp("VIN_PROT, solved with the load budget at the same voltage", v, "s23_vin_prot", "V", A1, "DEC L158")
    r.info("current drawn at that VIN_PROT", i_in(v), "A", "this file", "I_SETUP")
    r.cmp("margin over the OKI's 7 V minimum", v - OKI_VIN_MIN, "s23_m7", "V", MARGIN, "OKI; DEC L160")
    drop02 = interp(LM2937_DROP, 0.2)
    vf02 = loginterp(D5819_VF, 0.2)
    r.cmp("U11 dropout at 0.2 A, straight line between 0.25 V @ 50 mA and 1.0 V @ 500 mA", drop02, "s23_drop02", "V", A1, "DEC L163; LM2937 QUOTED", pick=True)
    r.cmp("D7 1N5819 VF at 0.2 A, log line between 0.34 V @ 0.1 A and 0.60 V @ 1 A", vf02, "s23_d7_02", "V", INTERP, "1N5819; DEC L164")
    a = LM2937_VOUT[0] - vf02
    b = v - drop02 - vf02
    r.cmp("VIN_MEGA (a) U11 regulating: 7.6 V - D7", a, "s23_a", "V", A1, "DEC L165")
    r.cmp("VIN_MEGA (b) U11 in dropout: VIN_PROT - dropout - D7", b, "s23_b", "V", A1, "DEC L166")
    r.claim("(b) above (a), so U11 still regulates", b, ">", a, "V", "DEC L166")
    r.cmp("VIN_MEGA min - 7.0 V", min(a, b) - 7.0, "s23_ma", "V", MARGIN, "DEC L166; FACTS s5")
    r.cmp("VIN_MEGA min - 6.6 V USB switch-over", min(a, b) - 6.6, "s23_musb", "V", MARGIN, "DEC L166; FACTS s5")
    r.cmp("dropout U11 may have at 0.2 A and still regulate: VIN_PROT - 7.6 V", v - LM2937_VOUT[0], "s23_droplim", "V", MARGIN, "DEC L167")
    r.cmp("VIN_MEGA if the 1.0 V full-load dropout applied at 0.2 A", v - 1.0 - vf02, "s23_full", "V", A1, "DEC L167")
    r.cmp("U11 dropout bound at 0.1 A (same line)", interp(LM2937_DROP, 0.1), "s23_drop01", "V", A1, "DEC L167")
    r.cmp("VIN_MEGA max: 8.4 V - 0.2 V (D7 at light load, not stated)", LM2937_VOUT[1] - D("D7_VF_LIGHT"), "s23_vmega_max", "V", A1, "DEC L170", pick=True)
    vm = D("s23_vmega_max")
    for ia, kr, k50, k60 in ((0.1, "s23_mr_rise01", "s23_mr50", "s23_mr60"), (0.2, "s23_mr_rise02", "s23_mr50_02", "s23_mr60_02")):
        rise = (vm - 5.0) * ia * LD1117_RTH
        r.cmp(f"Mega LD1117 rise at {vm:g} V and {ia:g} A: (VIN - 5) I x 110 C/W", rise, kr, "C", T1, "LD1117; DEC L173-174")
        r.cmp(f"Mega LD1117 at {ia:g} A in 50 C air", 50 + rise, k50, "C", T1, "DEC L173-174")
        r.cmp(f"Mega LD1117 at {ia:g} A in 60 C air", 60 + rise, k60, "C", T1, "DEC L173-174")
    iout = D("I_MEGA") + D("I_U7_BOUND") + LM2937_VOUT[1] / D("R42")
    r.cmp("U11 output: Mega 0.2 A + U7 5 mA + R42 at 8.4 V", iout, "s23_iout", "A", A1, "DEC L177")
    iout_b = iout - D("I_MEGA") + D("I_MEGA_EXP")
    rows = ((D("V9_MAX"), iout, D("IGND_DROP"), "s23_p945", "s23_t945_50", "s23_t945_60", "9.45 V in, 0.2 A, ground 30 mA"),
            (D("V12_MAX"), iout, LM2937_IGND_FULL, "s23_p1224", "s23_t1224_50", "s23_t1224_60", "12.24 V in, 0.2 A, ground 20 mA"),
            (D("V12_MAX"), iout_b, LM2937_IGND_FULL, "s23_p1224b", "s23_t1224b_50", "s23_t1224b_60", "12.24 V in, 0.1 A, ground 20 mA"),
            (D("s22_trip_max"), iout_b, LM2937_IGND_FULL, "s23_p1682", "s23_t1682_50", "s23_t1682_60", "16.82 V in, 0.1 A, ground 20 mA"))
    for vin, io, ig, kp, k50, k60, txt in rows:
        pw = (vin - LM2937_VOUT[0]) * io + vin * ig
        r.cmp(f"U11 loss, {txt}: (Vin - 7.6 V) Iout + Vin Ignd", pw, kp, "W", A1, "DEC L179-184", pick=True)
        r.cmp(f"U11 Tj, {txt}, 50 C air, 50 C/W", 50 + D("RTH_U11") * pw, k50, "C", T1, "DEC L179-184", pick=True)
        r.cmp(f"U11 Tj, {txt}, 60 C air", 60 + D("RTH_U11") * pw, k60, "C", T1, "DEC L179-184", pick=True)
    r.cons("2.2 repeats: U11 at 12.24 V in 50 C air", 50 + D("RTH_U11") * ((D("V12_MAX") - 7.6) * iout + D("V12_MAX") * LM2937_IGND_FULL), "s22_u11_50", "s23_t1224_50", "C", T1, "DEC L134")
    d40 = interp(LM2940_DROP, 0.2)
    r.cmp("backup LM2940: dropout at 0.2 A, straight line 0.2 V @ 0.1 A to 1 V @ 1 A", d40, "s23_lm40_drop", "V", A1, "DEC L199; LM2940 QUOTED")
    r.cmp("backup LM2940: VIN_MEGA in dropout", v - d40 - vf02, "s23_lm40_vmega", "V", A1, "DEC L199")
    p40 = (D("V12_MAX") - LM2937_VOUT[0]) * iout + D("V12_MAX") * D("IGND_DROP")
    r.cmp("backup LM2940 loss at 12.24 V, 0.214 A, ground 30 mA, Vout at its 7.6 V minimum (as the main table)", p40, "s23_lm40_p", "W", A1, "DEC L201",
          "the document computes this row with Vout = 8 V, the main table with 7.6 V")
    r.cmp("backup LM2940 Tj in 60 C air, 50 C/W", 60 + D("RTH_U11") * p40, "s23_lm40_tj", "C", T1, "DEC L201")
    p40b = (D("V12_MAX") - 8.0) * iout + D("V12_MAX") * D("IGND_DROP")
    r.info("backup LM2940 loss with Vout = 8.0 V (the document's own choice for this row)", p40b, "W", "DEC L201")


def s06_backfeed(r):
    r.section(6, "Reverse plug and back-feed: D7 leakage, R42, V8_REG (decisions.md 2.4)")
    D = r.v
    leak60 = logy_interp(D5819_IR, 60.0)
    r.cmp("D7 reverse leakage at 60 C, log line between 1 mA @ 25 C and 10 mA @ 100 C", leak60, "s24_leak60", "A", INTERP, "1N5819; DEC L213")
    v8 = leak60 * D("R42")
    r.cmp("V8_REG = leakage x R42", v8, "s24_v8", "V", INTERP, "DEC L214")
    r.claim("V8_REG under U7's lowest start threshold 3.7 V", v8, "<", UCC_VON[0], "V", "UCC27524A 5.5; DEC L214")
    r.claim("V8_REG with R42 at +1 % still under 3.7 V", v8 * 1.01, "<", UCC_VON[0], "V", "UCC27524A 5.5")
    r.cmp("D7 reverse with SETUP on: 23.3 V - 7.6 V", D("s24_rev_off") - LM2937_VOUT[0], "s24_rev_on", "V", A1, "DEC L212")
    r.claim("D7 reverse with SETUP off, 23.3 V, under its 40 V rating", D("s24_rev_off"), "<", 40.0, "V", "1N5819")
    r.cmp("R42 current at 8.4 V", LM2937_VOUT[1] / D("R42"), "s21_r42_i", "A", A1, "DEC L85")
    r.cmp("R42 power at 8.4 V", LM2937_VOUT[1] ** 2 / D("R42"), "s21_r42_p", "W", A1, "DEC L85")
    r.cmp("reversed SETUP: U8 reverse leakage, maximum", LM_IREV[1], "s11_r2_leak", "A", A1, "LM74502 6.5; DEC L1107")


def s07_budgets(r):
    r.section(7, "5 V rails and the VIN_PROT budget (decisions.md 3.1, 3.2, 3.4, 4.4)")
    D = r.v
    rings = D("N_LED") * D("I_RING_LED")
    u3 = rings + D("I_U4_LED1")
    r.cmp("rings: 21 WS2812B x 60 mA", rings, "s32_rings", "A", A1, "DEC L242")
    r.cmp("U3 output", u3, "s32_u3", "A", A1, "DEC L244")
    r.cmp("U3 share of 1.5 A", u3 / 1.5 * 100, "s32_u3pct", "%", A1, "DEC L244")
    r.cmp("U5 share of 1.5 A", D("I_SFX") / 1.5 * 100, "s32_u5pct", "%", A1, "DEC L246")
    r.cmp("sound board at 1.35 W into 8 ohm: 1.35 / 0.85", 1.35 / 0.85, "s32_sfx_w", "W", A1, "DEC L245", pick=True)
    vp = D("s23_vin_prot")
    i_u3 = u3 * 5 / (D("EFF") * vp)
    i_u5 = D("I_SFX") * 5 / (D("EFF") * vp)
    r.cmp("U3 input current: 1.263 A x 5 V / (0.89 x 8.27 V)", i_u3, "s32_in_u3", "A", A1, "DEC L252")
    r.cmp("U5 input current", i_u5, "s32_in_u5", "A", A1, "DEC L253")
    i_u7 = UCC_IVDD + (92 * n + qg_at(8.0)) * 25e3
    r.cmp("U7 in that budget: 1 mA + (92 + 42) nC x 25 kHz", i_u7, "s32_u7", "A", A1, "DEC L254")
    i_u11 = D("I_MEGA") + i_u7 + LM2937_VOUT[1] / D("R42") + D("IGND_DROP")
    r.cmp("U11 input: Mega 0.2 + U7 + R42 + ground 30 mA", i_u11, "s32_in_u11", "A", A1, "DEC L254")
    r.cmp("U8's OV divider at 9 V: 9 / (R1 + R2)", 9.0 / (D("R1") + D("R2")), "s32_ov_div", "A", A1, "DEC L255")
    r.cmp("VIN_SENSE divider at 8.27 V", vp / (D("R3") + D("R4")), "s32_sense", "A", A1, "DEC L255")
    misc = LM_IQ + 9.0 / (D("R1") + D("R2")) + vp / (D("R3") + D("R4"))
    r.cmp("U8 IQ + both dividers", misc, "s32_misc", "A", A1, "DEC L255")
    total = i_u3 + i_u5 + i_u11 + misc
    r.cmp("total from VIN_PROT", total, "s32_total", "A", A1, "DEC L256")
    r.cmp("against the adapter's 2.0 A", total / 2.0 * 100, "s32_adapt_pct", "%", A1, "DEC L258")
    r.cmp("against F1's hold at 60 C (MF-R300 2.04 A)", total / MFR300["hold60"] * 100, "s32_f1_pct", "%", A1, "MFR; DEC L259")
    typ = D("I_U3_TYP") * 5 / (D("EFF") * vp) + D("I_U5_TYP") * 5 / (D("EFF") * vp) + D("I_MEGA_EXP")
    r.cmp("typical total (0.22 A rings, 0.4 A sound, 0.1 A Mega)", typ, "s32_typ", "A", ABOUT, "DEC L260")
    r.info("its U3 term", D("I_U3_TYP") * 5 / (D("EFF") * vp), "A", "DEC L260", "s32_typ_u3", "the document writes 0.14")
    r.cmp("adapter overload low end 110 % x 2 A", GST_OVL[0] * 2.0, "s32_ovl_lo", "A", A1, "GST18A; DEC L265")
    r.cmp("adapter overload high end 150 % x 2 A", GST_OVL[1] * 2.0, "s32_ovl_hi", "A", A1, "GST18A; DEC L265")
    r.cmp("one regulator for both: 1.263 + 1.0 A", u3 + D("I_SFX"), "s32_onereg", "A", A1, "DEC L267")
    r.cmp("+5V_SFX after a 1 A spike: 4.8 V - 0.2 V", OKI_VOUT[0] - 0.2, "s32_dip", "V", A1, "DEC L271; OKI load step (QUOTED)")
    r.cmp("LED1 current (5 - 2.0) / R5", (5 - D("V_LED_RED")) / D("R5"), "s31_r5_i", "A", A1, "DEC L233")
    r.cmp("NTMFS Qg at 8 V, straight line 24 nC @ 4.5 V to 52 nC @ 10 V (quoted)", qg_at(8.0), "s44_qg8", "Cq", A1, "DEC L435; QUOTED")
    r.cmp("U7 supply, rev 3: 1 mA + (42 + 42) nC x 25 kHz", UCC_IVDD + 2 * qg_at(8.0) * 25e3, "s44_u7_r3", "A", A1, "DEC L435")
    r.cmp("U7 supply, rev 2: 1 mA + (92 + 42) nC x 25 kHz", i_u7, "s44_u7_r2", "A", A1, "DEC L435")
    r.claim("both under the 5 mA bound kept in U11's load", i_u7, "<=", D("I_U7_BOUND"), "A", "DEC L435")
    u6 = AHCT_ICC * 2 + 2 * AHCT_DICC
    r.cmp("+5V_MEGA: U6 ICC (0.04 mA taken) + 2 x delta ICC 1.5 mA", 0.04e-3 + 2 * AHCT_DICC, "s34_u6", "A", A1, "AHCT125; DEC L292")
    r.cmp("+5V_MEGA: four 10k pull-ups pressed", 4 * 5.0 / 10e3, "s34_pu", "A", A1, "DEC L293")
    r.cmp("R17 + R18 at 5 V", 5.0 / (D("R17") + D("R18")), "s34_pd_pair", "A", A1, "DEC L294")
    pd = 3 * 5.0 / D("R21") + 2 * 5.0 / (D("R17") + D("R18"))
    r.cmp("+5V_MEGA: pull-downs R21-R23 + two R17/R18-type pairs", pd, "s34_pd", "A", A1, "DEC L294")
    r.cmp("+5V_MEGA total", 0.04e-3 + 2 * AHCT_DICC + 4 * 5.0 / 10e3 + pd, "s34_total", "A", A1, "DEC L295")
    r.note(f"U6 ICC from the sheet is at most 20 uA (2 x 20 uA = {eng(u6 - 2 * AHCT_DICC, 'A')} for the pair of figures); the document's 0.04 mA is above it, which is safe.")


def s08_fuses(r):
    r.section(8, "Fuses, let-through bands, connector heat (decisions.md 4.3, 4.5, 5.2, 5.3)")
    D = r.v
    for part, kk in ((7.5, "s43_d75"), (10, "s43_d10")):
        for t in (50, 60):
            r.cmp(f"ATOF {part:g} A allowed load at {t} C: straight line in Littelfuse's table (quoted)", interp(ATOF_DERATE[part], t), f"{kk}_{t}", "A", INTERP,
                  "DEC L383-384; ATOF QUOTED", pick=True)
    r.claim("7.5 A part holds the 6.0 A reel at 60 C", 6.0, "<=", interp(ATOF_DERATE[7.5], 60), "A", "DEC L387")
    r.cmp("F2 7.5 A drop at 6 A: 10.91 mOhm x 36", ATO_R[7.5] * 36, "s43_drop75_6", "W", A1, "ATO; DEC L390")
    r.cmp("F2 10 A drop at 6 A: 7.70 mOhm x 36", ATO_R[10] * 36, "s43_drop10_6", "W", A1, "ATO; DEC L390")
    r.cmp("F2 10 A drop at 13.5 A", ATO_R[10] * 13.5 ** 2, "s43_drop10_135", "W", A1, "ATO; DEC L390")
    r.cmp("F2 7.5 A at 8 A", ATO_R[7.5] * 64, "s45_f2_8_75", "W", A1, "ATO; DEC L556")
    r.cmp("F2 10 A at 8 A", ATO_R[10] * 64, "s45_f2_8_10", "W", A1, "ATO; DEC L556")
    r.cmp("7.5 A part: 110 % (holds at least 100 h)", 1.10 * 7.5, "s43_75_hold", "A", A1, "ATO; DEC L393")
    r.cmp("7.5 A part: 135 %", 1.35 * 7.5, "s43_75_135", "A", A1, "ATO; DEC L393")
    r.cmp("7.5 A part: 160 %", 1.60 * 7.5, "s43_75_160", "A", A1, "DEC L393; ATOF QUOTED")
    r.cmp("13.5 A as a share of 7.5 A", 13.5 / 7.5 * 100, "s43_75_pct135", "%", A1, "DEC L393")
    r.cmp("10 A part: 110 %", 1.10 * 10, "s43_10_hold", "A", A1, "ATO; DEC L394")
    r.cmp("13.5 A as a share of 10 A", 13.5 / 10 * 100, "s43_10_pct", "%", A1, "DEC L394")
    r.cmp("10 A part: 160 %", 1.60 * 10, "s43_10_160", "A", A1, "DEC L394")
    jr = 2 * GLOB_R / 2   # one jack-and-plug pair: 30 mOhm max per pair, as the document takes it
    r.cmp("J2/J7 at 10.1 A: share of their 10 A", 10.1 / 10 * 100, "s43_jk_75_pct", "%", A1, "DEC L400")
    r.cmp("J2/J7 contact heat at 10.1 A, 30 mOhm", 10.1 ** 2 * jr, "s43_jk_75_w", "W", A1, "DEC L400; GlobTek QUOTED")
    r.cmp("J2/J7 at 13.5 A: share of 10 A", 13.5 / 10 * 100, "s43_jk_10_pct", "%", A1, "DEC L400")
    r.cmp("J2/J7 contact heat at 13.5 A", 13.5 ** 2 * jr, "s43_jk_10_w", "W", A1, "DEC L400")
    r.cmp("8 A plugs at 10.1 A: share", 10.1 / 8 * 100, "s43_pl_75_pct", "%", A1, "DEC L401")
    r.cmp("8 A plugs at 10.1 A: heat", 10.1 ** 2 * jr, "s43_pl_75_w", "W", A1, "DEC L401")
    r.cmp("8 A plugs at 13.5 A: share", 13.5 / 8 * 100, "s43_pl_10_pct", "%", A1, "DEC L401")
    r.cmp("8 A plugs at 13.5 A: heat", 13.5 ** 2 * jr, "s43_pl_10_w", "W", A1, "DEC L401")
    r.cmp("J2 contacts at 8 A", 64 * jr, "s45_j2_8", "W", A1, "DEC L554")
    r.cmp("J7 contacts at 8 A", 64 * jr, "s45_j7_8", "W", A1, "DEC L555")
    r.cmp("F1 trip time at 13.5 A, scaled as I2t from 10.8 s at 15 A", MFR300["t_t"] * (MFR300["i_t"] / 13.5) ** 2, "s44_f1_t", "s", A1, "MFR; DEC L488")
    r.cmp("F4 trip time at 13.5 A, scaled from 8.7 s at 9.25 A", MFR185["t_t"] * (MFR185["i_t"] / 13.5) ** 2, "s53_f4_t", "s", A1, "MFR; DEC L685")
    r.cmp("D8 at 13.5 A, VF taken as 1.0 V", 13.5 * D("VF_D8_135"), "s53_d8_w", "W", A1, "DEC L685", pick=True)
    r.cmp("F3 at 1 A: 1 A^2 x R1max 0.11 ohm", 1.0 * MFR185["r1max"], "s52_f3", "W", A1, "MFR; DEC L679")
    r.cmp("F4 at 1 A", 1.0 * MFR185["r1max"], "s53_f4_w", "W", A1, "MFR; DEC L687")
    r.claim("F3/F4 hold 1 A at 60 C (MF-R185 1.26 A)", 1.0, "<", MFR185["hold60"], "A", "MFR; DEC L687")
    for jack, key in (("C", "s45_pin_c"), ("L", "s45_pin_l")):
        rise = (GLOB_PIN[jack] - 55.0) * (6.0 / 10.0) ** 2
        r.cmp(f"JACK-{jack} centre pin at 6.0 A in 50 C air, rise at 10 A / 55 C scaled by I^2", 50 + rise, key, "C", T1, "DEC L567; GlobTek QUOTED", pick=True)
    fets8 = D("s45_q34_p8") * 2 + D("s45_q5_p8")
    tot8 = 64 * jr * 2 + ATO_R[7.5] * 64 + fets8 + D("s47_loss_8")
    r.cmp("UV section heat at 8 A: J2 + J7 + F2 (7.5 A) + FETs + D4", tot8, "s45_uv_total8", "W", A1, "DEC L559")
    tot135 = 13.5 ** 2 * jr * 2 + ATO_R[10] * 13.5 ** 2 + 2.1 + 0.73
    r.cmp("UV section heat at 13.5 A (10 A fuse): two pairs + F2 + 2.1 W FETs + 0.73 W D4", tot135, "s45_uv_total135", "W", A1, "DEC L561")


def s09_copper(r):
    r.section(9, "Copper widths, IPC-2221 outer layer, 1 oz (decisions.md 4.3, 4.4, 5.2, 11)")
    for amps, dt, key, txt in ((10.1, 20, "s43_w20_101", "10.1 A, one layer, 20 C rise"),
                               (13.5, 20, "s43_w20_135", "13.5 A, one layer, 20 C rise"),
                               (10.1 / 2, 20, "s43_w20_101_2", "10.1 A over two layers, 20 C rise, each layer"),
                               (13.5 / 2, 20, "s43_w20_135_2", "13.5 A over two layers, 20 C rise, each layer"),
                               (10.1 / 2, 10, "s43_w10_101_2", "10.1 A over two layers, 10 C rise, each layer"),
                               (13.5 / 2, 10, "s43_w10_135_2", "13.5 A over two layers, 10 C rise, each layer"),
                               (2.0, 10, "s44_nt", "NT1/NT2: 2 A, 10 C rise"),
                               (2.5, 20, "s52_cu", "fridge: 2.5 A, 20 C rise")):
        r.cmp("width for " + txt, ipc_width_mm(amps, dt), key, "mm", IPC, "IPC2221; DEC L408-410, L425, L680", pick=True)
    r.cmp("6 mm on both layers at a 10 C rise carries", 2 * ipc_amps(6.0, 10), "s43_6mm", "A", IPC, "IPC2221; DEC L410")
    r.cons("13 repeats: UV copper at least 4.2 mm each layer", ipc_width_mm(13.5 / 2, 10), "s13_cu_w", "s43_w10_135_2", "mm", IPC, "DEC L1214")
    r.claim("the 4.2 mm fills hold the 20 C rise that 13 sets (they are sized for 10 C)", ipc_width_mm(13.5 / 2, 20), "<=", r.v("s13_cu_w"), "mm", "DEC L1214")
    r.note("1 oz is taken as 1.378 mil (35 um). With 1.4 mil every width is 1.6 % smaller.")


def s10_uv_fets(r):
    r.section(10, "Q3, Q4, Q5 losses and junction temperatures, 645 mm2 drain copper (decisions.md 4.4, 4.5, 4.6)")
    D = r.v
    rds5 = NT_RDS10 * NT_K76
    r.cmp("Q5 Rds at 7.6 V drive: 2.4 mOhm x 1.1 (quoted Fig. 3)", rds5, "s44_rds_q5", "ohm", A1, "DEC L436; QUOTED")
    qsw = NT_QGD + (NT_QGS - NT_QGTH)
    r.cmp("switching charge Qgd + (Qgs - Qg(th))", qsw, "s44_qsw", "Cq", A1, "DEC L490, L520; QUOTED")
    ron = UCC_ROH + D("R9") + D("RG_INT")
    roff = UCC_ROL + D("R9") + D("RG_INT")
    ig_on = (7.6 - D("VP_ON")) / ron
    ig_off = D("VP_OFF") / roff
    t_on, t_off = qsw / ig_on, qsw / ig_off
    r.cmp("Q5 turn-on gate current (7.6 - 2.8) / (7.5 + 10 + 2)", ig_on, "s45_ig_on", "A", A1, "UCC27524A ROH; DEC L522", pick=True)
    r.cmp("Q5 turn-on time", t_on, "s45_ton", "s", A1, "DEC L522", pick=True)
    r.cmp("Q5 turn-on time at VDD 8.4 V", qsw / ((8.4 - D("VP_ON")) / ron), "s45_ton84", "s", A1, "DEC L522", pick=True)
    r.cmp("Q5 turn-off gate current 2.0 / (1 + 10 + 2)", ig_off, "s45_ig_off", "A", A1, "UCC27524A ROL; DEC L522", pick=True)
    r.cmp("Q5 turn-off time", t_off, "s45_toff", "s", A1, "DEC L522", pick=True)
    vsw = D("V12_MAX") + D("VF_D4_SW")
    r.cmp("switched voltage 12.24 V + 0.6 V (D4)", vsw, "s45_vsw", "V", A1, "DEC L519", pick=True)

    def psw(amps, f):
        return 0.5 * vsw * amps * (t_on + t_off) * f + 0.5 * D("COSS_EQ") * vsw ** 2 * f
    for f, tag in ((1e3, "1k"), (2e3, "2k"), (4e3, "4k"), (25e3, "25k")):
        top = D("F_PWM_CLK") / f - 1
        r.cmp(f"{tag}Hz: TOP at 16 MHz, prescaler 1", top, f"s45_top_{tag}", "counts", A1, "FACTS s5; DEC L530-533")
        r.cmp(f"{tag}Hz: steps", top + 1, f"s45_st_{tag}", "counts", A1, "DEC L530-533")
        ps = psw(8.0, f)
        r.cmp(f"Q5 at 8 A, {tag}Hz: switching loss incl. Coss (2.5 nF taken)", ps, f"s45_sw_{tag}", "W", A1, "DEC L530-533", pick=True)
        tj50, pc50, _pt = fet_tj(50, D("RTH_PAD"), ps, 8.0, rds5)
        tj60, _pc, _pt = fet_tj(60, D("RTH_PAD"), ps, 8.0, rds5)
        r.cmp(f"Q5 at 8 A, {tag}Hz: conduction loss at its 50 C-air Tj", pc50, f"s45_cd_{tag}", "W", A1, "DEC L530-533; k(Tj) QUOTED")
        r.cmp(f"Q5 at 8 A, {tag}Hz: Tj in 50 C air (50 C/W)", tj50, f"s45_t50_{tag}", "C", T2, "DEC L530-533", pick=True)
        r.cmp(f"Q5 at 8 A, {tag}Hz: Tj in 60 C air", tj60, f"s45_t60_{tag}", "C", T2, "DEC L530-533", pick=True)
        r.cmp(f"{tag}Hz: gate-drive power Qg(8.4 V) x 8.4 V x f", qg_at(8.4) * 8.4 * f, f"s45_gd_{tag}", "W", QGB, "DEC L530-533; QUOTED")
    for amps, tag in ((8.0, "8"), (10.1, "101"), (13.5, "135")):
        t50, _pc, p50 = fet_tj(50, D("RTH_PAD"), 0.0, amps, NT_RDS10)
        t60, _pc, _p = fet_tj(60, D("RTH_PAD"), 0.0, amps, NT_RDS10)
        r.cmp(f"Q3/Q4 at {amps:g} A DC: loss (50 C air)", p50, f"s45_q34_p{tag}", "W", A1, "DEC L541-543; k(Tj) QUOTED")
        r.cmp(f"Q3/Q4 at {amps:g} A: Tj in 50 C air", t50, f"s45_q34_t{tag}_50", "C", T2, "DEC L541-543", pick=True)
        r.cmp(f"Q3/Q4 at {amps:g} A: Tj in 60 C air", t60, f"s45_q34_t{tag}_60", "C", T2, "DEC L541-543", pick=True)
        ps = psw(amps, 25e3)
        q50, qc50, qp50 = fet_tj(50, D("RTH_PAD"), ps, amps, rds5)
        q60, _qc, _qp = fet_tj(60, D("RTH_PAD"), ps, amps, rds5)
        r.cmp(f"Q5 at {amps:g} A, 25 kHz: loss (50 C air)", qp50, f"s45_q5_p{tag}", "W", A1, "DEC L541-543")
        if tag == "8":
            r.cmp("Q5 at 8 A: conduction part", qc50, "s45_q5_p8c", "W", A1, "DEC L541")
            r.cmp("Q5 at 8 A: switching part", ps, "s45_q5_p8s", "W", A1, "DEC L541")
        r.cmp(f"Q5 at {amps:g} A: Tj in 50 C air", q50, f"s45_q5_t{tag}_50", "C", T2, "DEC L541-543", pick=True)
        r.cmp(f"Q5 at {amps:g} A: Tj in 60 C air", q60, f"s45_q5_t{tag}_60", "C", T2, "DEC L541-543", pick=True)
    p34_125 = 13.5 ** 2 * NT_RDS10 * k_rds(125)
    p5_125 = psw(13.5, 25e3) + 13.5 ** 2 * rds5 * k_rds(125)
    r.cmp("Q3/Q4 loss at Tj 125 C, 13.5 A", p34_125, "s45_q34_p125", "W", A1, "DEC L509")
    r.cmp("RthJA Q3/Q4 may have for Tj 125 C in 60 C air", 65 / p34_125, "s45_r34", "C/W", A1, "DEC L509")
    r.cmp("Q5 loss at Tj 125 C, 13.5 A, 25 kHz", p5_125, "s45_q5_p125", "W", A1, "DEC L509")
    r.cmp("RthJA Q5 may have", 65 / p5_125, "s45_r5", "C/W", A1, "DEC L509")
    r.cmp("same, Q3/Q4 with a 10 C local rise", 55 / p34_125, "s45_r34_10", "C/W", A1, "DEC L509")
    r.cmp("same, Q5 with a 10 C local rise", 55 / p5_125, "s45_r5_10", "C/W", A1, "DEC L509")
    r.cmp("top copper for three FETs: 3 x 645 mm2", 3 * 645, "s45_pad_total", "mm", A1, "DEC L513")
    tmin, _pc, _p = fet_tj(60, N4C08_RTH_MIN, psw(10.1, 25e3), 10.1, rds5)
    r.cmp("Q5 on the minimum pad (164.6 C/W, quoted), 10.1 A, 60 C air; k(Tj) extrapolated above 125 C", tmin, "s45_minpad", "C", T10, "DEC L514; QUOTED")
    r.cmp("UV_SW copper to the bottom layer: eps0 x 4.5 x 645 mm2 / 1.6 mm", 8.854e-12 * 4.5 * 645e-6 / 1.6e-3, "s45_csw", "F", ("rel", 0.10), "DEC L515",
          pick=True, note="FR-4 er 4.5 taken; 4.3-4.7 moves it 4 %")
    _t, _c, p34 = fet_tj(60, D("RTH_PAD"), 0.0, 13.5, NT_RDS10)
    _t, _c, p5 = fet_tj(60, D("RTH_PAD"), psw(13.5, 25e3), 13.5, rds5)
    r.cmp("three FETs together at 13.5 A (60 C air)", 2 * p34 + p5, "s45_sum", "W", A1, "DEC L546")
    tq, _c, _p = fet_tj(70, D("RTH_PAD"), 0.0, 13.5, NT_RDS10)
    t5, _c, _p = fet_tj(70, D("RTH_PAD"), psw(13.5, 25e3), 13.5, rds5)
    r.cmp("Q3/Q4 at 13.5 A with a 10 C local rise (70 C)", tq, "s45_loc_q34", "C", T2, "DEC L546", pick=True)
    r.cmp("Q5 at 13.5 A with a 10 C local rise", t5, "s45_loc_q5", "C", T2, "DEC L546", pick=True)
    t2oz, _c, _p = fet_tj(60, NT_RTH_2OZ, psw(13.5, 25e3), 13.5, rds5)
    r.cmp("Q5 at 13.5 A on onsemi's 40 C/W (2 oz, quoted)", t2oz, "s45_2oz", "C", T2, "DEC L547; QUOTED")
    gd = qg_at(8.4) * 8.4 * 25e3
    u7w = 2 * gd + UCC_IVDD * 8.4
    r.cmp("U7: two gate drives + 1 mA x 8.4 V", u7w, "s45_u7_w", "W", QGB, "DEC L548")
    r.cmp("U7 rise at 126 C/W", u7w * UCC_RTH, "s45_u7_dt", "C", T1, "UCC27524A 5.4; DEC L548")
    q5_135_60 = fet_tj(60, D("RTH_PAD"), psw(13.5, 25e3), 13.5, rds5)[0]
    r.cons("4.4 table repeats: Q3/Q4 at 13.5 A, 60 C", fet_tj(60, D("RTH_PAD"), 0.0, 13.5, NT_RDS10)[0], "s44_q34_135_60", "s45_q34_t135_60", "C", T2, "DEC L452")
    r.cons("4.4 table repeats: Q5 at 13.5 A, 60 C", q5_135_60, "s44_q5_135_60", "s45_q5_t135_60", "C", T2, "DEC L453")
    r.cons("4.4 table repeats: Q5 with the 10 C local rise", t5, "s44_q5_loc", "s45_loc_q5", "C", T2, "DEC L453")
    r.cons("4.4 repeats: Q5 on 2 oz", t2oz, "s44_q5_2oz", "s45_2oz", "C", T2, "DEC L456")
    r.cons("4.6 repeats: every FET at 13.5 A, 60 C", q5_135_60, "s46_135", "s45_q5_t135_60", "C", T2, "DEC L578")
    r.cons("4.6 repeats: with the 10 C local rise", t5, "s46_135_loc", "s45_loc_q5", "C", T2, "DEC L578")
    r.cons("4.6 repeats: at 10.1 A", fet_tj(60, D("RTH_PAD"), psw(10.1, 25e3), 10.1, rds5)[0], "s46_101", "s45_q5_t101_60", "C", T2, "DEC L579")
    r.cons("4.6 repeats: at 8 A", fet_tj(60, D("RTH_PAD"), psw(8.0, 25e3), 8.0, rds5)[0], "s46_8", "s45_q5_t8_60", "C", T2, "DEC L580")
    r.note("k(Tj) is a straight line through the document's Fig. 5 readings (1.10 / 1.23 / 1.38 / 1.55 at 50 / 75 / 100 / 125 C, 1.00 at 25 C), extended beyond 125 C with the last slope.")
    r.note("Gate-drive power is taken at the 8.4 V end (Qg 43.9 nC from the stated straight line); the document's 8.8 mW is 42 nC x 8.4 V x 25 kHz.")


def small_fet_minpad(D):
    """Q1/Q2 at 3 A and 6 A, Q6/Q7 at 1.5 A, Q8 at 1.5 A (25 kHz): Tj on 164.6 C/W minus Tj on 125 C/W, 60 C air.
    Returns (largest rise, hottest Tj on 164.6 C/W)."""
    rth = D("RTH_SMALL")
    ron = UCC_ROH + D("R14") + D("RG_INT")
    roff = UCC_ROL + D("R14") + D("RG_INT")
    qsw = NT_QGD + (NT_QGS - NT_QGTH)
    psw = 0.5 * (D("V24_MAX") + D("VF_A") + D("VF_B") * 1.5) * 1.5 * (qsw / ((7.6 - D("VP_Q8")) / ron) + qsw / (D("VP_Q8") / roff)) * 25e3
    cases = ((0.0, 3.0, NT_RDS10), (0.0, 1.5, NT_RDS10), (psw + D("s44_q8_coss"), 1.5, NT_RDS10 * NT_K76), (0.0, 6.0, NT_RDS10))
    extra = hot = 0.0
    for pf, amps, rds in cases:
        a = fet_tj(60, rth, pf, amps, rds)[0]
        b = fet_tj(60, N4C08_RTH_MIN, pf, amps, rds)[0]
        extra, hot = max(extra, b - a), max(hot, b)
    return extra, hot


def s11_small_fets(r):
    r.section(11, "Q1, Q2, Q6, Q7, Q8: guards and the fridge switch (decisions.md 4.4, 5.2)")
    D = r.v
    rth = D("RTH_SMALL")
    t, _c, pw = fet_tj(60, rth, 0.0, 3.0, NT_RDS10)
    r.cmp("Q1/Q2 at 3.0 A (adapter overload): loss", pw, "s44_q12_w", "W", A1, "DEC L484")
    r.cmp("Q1/Q2 at 3.0 A: Tj, 125 C/W, 60 C air", t, "s44_q12_t", "C", T2, "DEC L484", pick=True)
    t, _c, pw = fet_tj(60, rth, 0.0, 1.5, NT_RDS10)
    r.cmp("Q6/Q7 at 1.5 A: loss", pw, "s44_q67_w", "W", A1, "DEC L485")
    r.cmp("Q6/Q7 at 1.5 A: Tj", t, "s44_q67_t", "C", T2, "DEC L485", pick=True)
    ron = UCC_ROH + D("R14") + D("RG_INT")
    roff = UCC_ROL + D("R14") + D("RG_INT")
    qsw = NT_QGD + (NT_QGS - NT_QGTH)
    ion = (7.6 - D("VP_Q8")) / ron
    ioff = D("VP_Q8") / roff
    ton, toff = qsw / ion, qsw / ioff
    r.cmp("Q8 turn-on gate current (7.6 - 2.4) / 19.5 ohm", ion, "s44_q8_ion", "A", A1, "DEC L490", pick=True)
    r.cmp("Q8 turn-on time", ton, "s44_q8_ton", "s", A1, "DEC L490", pick=True)
    r.cmp("Q8 turn-off gate current 2.4 / 13 ohm", ioff, "s44_q8_ioff", "A", A1, "DEC L490", pick=True)
    r.cmp("Q8 turn-off time", toff, "s44_q8_toff", "s", A1, "DEC L490", pick=True)
    vsw = D("V24_MAX") + (D("VF_A") + D("VF_B") * 1.5)
    psw = 0.5 * vsw * 1.5 * (ton + toff) * 25e3
    r.cmp("Q8 at 1.5 A, 25 kHz, 26.4 V + D8: switching", psw, "s44_q8_sw", "W", A1, "DEC L486", pick=True)
    r.info("Q8 Coss loss with Coss 1.7 nF at 25 V (quoted): 1/2 C V^2 f", 0.5 * 1700 * p * vsw ** 2 * 25e3, "W", "DEC L464; QUOTED", "s44_q8_coss",
           "the document's 18 mW needs about 2.0 nF; the energy-equivalent Coss at 27 V is not stated anywhere")
    pcoss = D("s44_q8_coss")
    t8, pc8, pt8 = fet_tj(60, rth, psw + pcoss, 1.5, NT_RDS10 * NT_K76)
    r.cmp("Q8 at 1.5 A: conduction (7.6 V drive)", pc8, "s44_q8_cond", "W", A1, "DEC L486")
    r.cmp("Q8 at 1.5 A: total, with the document's 18 mW Coss term", pt8, "s44_q8_tot", "W", A1, "DEC L486")
    r.cmp("Q8 at 1.5 A: Tj, 125 C/W, 60 C air", t8, "s44_q8_t", "C", T2, "DEC L486", pick=True)
    t, _c, pw = fet_tj(60, rth, 0.0, 6.0, NT_RDS10)
    r.cmp("Q1/Q2 double fault at 6 A: loss", pw, "s44_df6_w", "W", A1, "DEC L487")
    r.cmp("Q1/Q2 double fault at 6 A: Tj", t, "s44_df6_t", "C", T2, "DEC L487", pick=True)
    extra, hot = small_fet_minpad(D)
    r.cmp("NTMFS4C08N minimum pad (164.6 C/W) instead of 125: largest extra Tj over the table's cases (13.5 A excepted)", extra, "s44_4c08_add", "C", T1, "DEC L468; QUOTED",
          note="first written for Q8 alone (2.9 C, a FAIL); corrected to the largest over the table's cases, as L468 says: the 6 A double fault")
    r.claim("on that pad every one of those cases stays under 80 C", hot, "<", 80.0, "C", "DEC L468")
    t, _c, pw = fet_tj(60, rth, 0.0, 13.5, NT_RDS10)
    r.cmp("Q1/Q2 at 13.5 A until F1 trips: loss; k(Tj) extrapolated above 125 C", pw, "s44_df135_w", "W", ("rel", 0.10), "DEC L488",
          note="10 % band: k(Tj) above 125 C is not stated")
    r.cmp("Q1/Q2 at 13.5 A: Tj if it lasted", t, "s44_df135_t", "C", T10, "DEC L488")
    # fridge at 1 A
    _t, pc, _pt = fet_tj(50, rth, 0.0, 1.0, NT_RDS10)
    r.cmp("Q6/Q7 at 1 A: 1 A^2 x 2.4 mOhm x 1.1", 1.0 * NT_RDS10 * 1.1, "s52_q67", "W", A1, "DEC L676")
    r.cmp("Q8 at 1 A: 1 A^2 x 2.64 mOhm x 1.1", 1.0 * NT_RDS10 * NT_K76 * 1.1, "s52_q8c", "W", A1, "DEC L676")
    v1 = D("V24_MAX") + (D("VF_A") + D("VF_B") * 1.0)
    r.cmp("Q8 at 1 A: switched voltage 26.4 V + D8", v1, "s52_vsw", "V", A1, "DEC L677")
    psw1 = 0.5 * v1 * 1.0 * (ton + toff) * 25e3
    r.cmp("Q8 at 1 A: switching", psw1, "s52_q8sw", "W", A1, "DEC L677")
    tot1 = psw1 + pcoss + 1.0 * NT_RDS10 * NT_K76 * 1.1
    r.cmp("Q8 at 1 A: total with the 18 mW Coss term", tot1, "s52_q8tot", "W", A1, "DEC L677")
    r.cmp("Q8 at 1 A: Tj in 50 C air, 125 C/W", 50 + rth * tot1, "s52_t50", "C", T1, "DEC L677")
    r.cmp("Q8 at 1 A: Tj in 60 C air", 60 + rth * tot1, "s52_t60", "C", T1, "DEC L677")
    t_fr = D("L_FR") * 1.0 / D("V24_MAX")
    d8 = 0.5 * 1.0 * t_fr * 25e3 * (D("VF_A") + D("VF_B") * 1.0)
    r.claim("D8 at 1 A (2 uH lead, freewheel triangle): under 50 mW", d8, "<", D("s52_d8"), "W", "DEC L678", pick=True)


def s12_d4_bulk(r):
    r.section(12, "D4 freewheel, bulk capacitors C15-C17, UV_12V ripple, Q5 overshoot (decisions.md 4.7, 6)")
    D = r.v
    L, vd, a, b = D("L_LEAD"), D("V_DECAY"), D("VF_A"), D("VF_B")
    r.claim("SB560 VF line 0.45 + 0.04 I passes through its 0.65 V max at 5 A", a + b * 5, "<=", SB560_VF5, "V", "SB560; DEC L586")
    for amps, tag in ((6.0, "6"), (8.0, "8"), (10.1, "101"), (13.5, "135")):
        t, iav, loss = d4_model(amps, L, vd, 25e3, a, b)
        r.cmp(f"D4 at {amps:g} A: decay L I / 12.6 V", t, f"s47_dec_{tag}", "s", A1, "DEC L590-593", pick=True)
        r.cmp(f"D4 at {amps:g} A: average current at 25 kHz", iav, f"s47_avg_{tag}", "A", A1, "DEC L590-593")
        r.cmp(f"D4 at {amps:g} A: loss, VF(i) x i over the decaying triangle", loss, f"s47_loss_{tag}", "W", A1, "DEC L590-593")
        r.cmp(f"D4 at {amps:g} A: Tj in 50 C air (25 C/W)", 50 + SB560_RTH * loss, f"s47_t50_{tag}", "C", T1, "SB560; DEC L590-593")
        r.cmp(f"D4 at {amps:g} A: Tj in 60 C air", 60 + SB560_RTH * loss, f"s47_t60_{tag}", "C", T1, "DEC L590-593")
    _t, i1, l1 = d4_model(8.0, L, vd, 1e3, a, b)
    _t, i4, l4 = d4_model(8.0, L, vd, 4e3, a, b)
    r.cmp("D4 at 8 A, 1 kHz: average current", i1, "s47_r2_avg1k", "A", A1, "DEC L595")
    r.cmp("D4 at 8 A, 1 kHz: loss (rev 3 VF line)", l1, "s47_r2_w1k", "W", A1, "DEC L595", "the document keeps rev 2's figure")
    r.cmp("D4 at 8 A, 4 kHz: average current", i4, "s47_r2_avg4k", "A", A1, "DEC L595")
    r.cmp("D4 at 8 A, 4 kHz: loss (rev 3 VF line)", l4, "s47_r2_w4k", "W", A1, "DEC L595",
          "the document keeps rev 2's figure: 51 mA x a flat 0.6 V = 31 mW (and 13 mA x 0.6 V = 8 mW at 1 kHz)")
    r.cmp("PWM ripple current at D = 0.5, 8 A: I sqrt(D(1-D))", 8 * math.sqrt(0.25), "s47_rms8", "A", A1, "DEC L598")
    fres = 1 / (2 * math.pi * math.sqrt(D("L_CAB") * D("C_BULK")))
    r.cmp("cable / bulk resonance 1/(2 pi sqrt(1 uH x 3 mF))", fres, "s47_fres", "Hz", A1, "DEC L598", pick=True)
    split = {}
    for f, tag in ((1e3, "1k"), (2e3, "2k"), (4e3, "4k"), (25e3, "25k")):
        bulk, cab = ripple_split(8.0, 0.5, f, D("L_CAB"), D("R_CAB"), D("C_BULK"), D("ESR_BULK"))
        split[tag] = (bulk, cab)
        r.cmp(f"8 A, D = 0.5, {tag}Hz: ripple in the bulk capacitors (harmonic sum)", bulk, f"s47_b{tag}", "A", HARM, "DEC L602-605", pick=True)
        r.cmp(f"8 A, D = 0.5, {tag}Hz: ripple in the supply cable", cab, f"s47_c{tag}", "A", HARM, "DEC L602-605", pick=True)
    r.cmp("25 kHz: per capacitor", split["25k"][0] / 3, "s47_b25k_cap", "A", HARM, "DEC L605")
    rating = FR_RIPPLE * FR_FREQ_FACTOR
    r.cmp("C15-C17 rating at 25 kHz: 2.6 A x 0.98 (quoted)", rating, "s47_rating", "A", A1, "DEC L607; Panasonic FR QUOTED")
    for amps, tag in ((6.0, "6"), (8.0, "8"), (10.1, "101"), (13.5, "135")):
        tot = amps * 0.5
        r.cmp(f"{amps:g} A at D = 0.5: total ripple", tot, f"s47_tot_{tag}", "A", A1, "DEC L611-614")
        r.cmp(f"{amps:g} A: per capacitor", tot / 3, f"s47_cap_{tag}", "A", A1, "DEC L611-614")
        r.cmp(f"{amps:g} A: share of the 2.55 A rating", tot / 3 / rating * 100, f"s47_pct_{tag}", "%", A1, "DEC L611-614")
    r.cmp("UV_12V ripple, capacitive: 8 A x 0.25 / (25 kHz x 3 mF)", 8 * 0.25 / (25e3 * D("C_BULK")), "s47_rc", "V", A1, "DEC L619")
    r.cmp("UV_12V ripple, ESR: 8 A x 6 mOhm", 8 * D("ESR_BULK"), "s47_esr", "V", A1, "DEC L620", pick=True)
    ig = D("VP_ON") / (UCC_ROL + D("R9") + D("RG_INT"))
    tf = (NT_QGS - NT_QGTH) / ig
    r.cmp("Q5 current fall: gate current 2.8 V / 13 ohm", ig, "s47_ig", "A", A1, "DEC L624", pick=True)
    r.cmp("Q5 current fall time (Qgs - Qg(th)) / that current", tf, "s47_tfall", "s", A1, "DEC L624")
    r.cmp("spike 5 nH x 8 A / fall time", D("L_ESL") * 8 / tf, "s47_spk8", "V", A1, "DEC L621", pick=True)
    r.cmp("spike at 13.5 A", D("L_ESL") * 13.5 / tf, "s47_spk135", "V", A1, "DEC L621", pick=True)
    for amps, key in ((8.0, "s47_os8"), (10.1, "s47_os101"), (13.5, "s47_os135")):
        pk = D("V12_MAX") + (a + b * amps) + D("L_LOOP") * amps / tf
        r.cmp(f"Q5 drain peak at {amps:g} A: 12.24 + VF(D4) + 20 nH x I / t_fall", pk, key, "V", A1, "DEC L625", pick=True)
    r.claim("Q5 drain peak at 13.5 A under 40 V", D("V12_MAX") + (a + b * 13.5) + D("L_LOOP") * 13.5 / tf, "<", 40.0, "V", "DEC L625")
    r.cons("4.3 repeats: cable ripple at 8 A, 25 kHz", split["25k"][1], "s43_cable_rms", "s47_c25k", "A", HARM, "DEC L389")
    r.note("Ripple split: odd harmonics of the 8 A square current (4001 terms), divided between 1 uH + 42 mOhm (cable) and 3 mF + 6 mOhm (bulk), the document's model.")


def s13_pwm(r):
    r.section(13, "Dimming frequency and the coarse bottom of the fade (decisions.md 6, 6.1 text)")
    D = r.v
    f = D("F_PWM_CLK") / (D("TOP") + 1)
    r.cmp("PWM frequency 16 MHz / (TOP + 1)", f, "s6_f", "Hz", A1, "FACTS s5; DEC L770")
    r.cmp("steps TOP + 1", D("TOP") + 1, "s6_steps", "counts", A1, "DEC L770")
    r.cmp("one count = 1 / 16 MHz", 1 / D("F_PWM_CLK"), "s6_count", "s", A1, "DEC L788")
    for fq, tag in ((1e3, "1k"), (4e3, "4k"), (f, "25k")):
        r.cmp(f"camera flicker in 1/60 s, 1/(f t), {tag}Hz", 1 / (fq / 60) * 100, f"s6_cam_{tag}", "%", A1, "DEC L779")
        r.cmp(f"first fade step 1/steps, {tag}Hz", 1 / (D("F_PWM_CLK") / fq) * 100, f"s6_step_{tag}", "%", A1, "DEC L781")
    r.cmp("DUTY_MIN 2 counts: time", D("DUTY_MIN") / D("F_PWM_CLK"), "s61_dmin_t", "s", A1, "DEC L832")
    r.cmp("DUTY_MIN 2 counts: share", D("DUTY_MIN") / (D("TOP") + 1) * 100, "s61_dmin_pct", "%", A1, "DEC L832")
    t8 = D("L_LEAD") * 8 / D("V12_MAX")
    t6 = D("L_LEAD") * 6 / D("V12_MAX")
    r.cmp("UV lead: 8 A needs L I / V with 12.24 V across 5 uH", t8, "s61_lead8", "s", A1, "DEC L827", pick=True)
    r.cmp("that many counts", t8 * D("F_PWM_CLK"), "s61_cnt8", "counts", A1, "DEC L827")
    r.cmp("6 A needs", t6, "s61_lead6", "s", A1, "DEC L827")
    r.cmp("that many counts", t6 * D("F_PWM_CLK"), "s61_cnt6", "counts", A1, "DEC L827")
    r.cmp("50 counts as a share of 640", 50 / (D("TOP") + 1) * 100, "s61_pct50", "%", A1, "DEC L827")
    r.cmp("fridge lead 2 uH: 1 A builds in", D("L_FR") * 1.0 / D("V24_MAX"), "s61_fr", "s", A1, "DEC L828", pick=True)
    r.cmp("strip current after a 2-count pulse: 12.24 V x 125 ns / 5 uH", D("V12_MAX") * D("DUTY_MIN") / D("F_PWM_CLK") / D("L_LEAD"), "s61_i2", "A", A1, "DEC L839")
    # 25 kHz against 1 kHz, the document's "cost" sentence (L784)
    rds5 = NT_RDS10 * NT_K76
    ron = UCC_ROH + D("R9") + D("RG_INT")
    roff = UCC_ROL + D("R9") + D("RG_INT")
    qsw = NT_QGD + (NT_QGS - NT_QGTH)
    tsw = qsw / ((7.6 - D("VP_ON")) / ron) + qsw / (D("VP_OFF") / roff)
    vsw = D("V12_MAX") + D("VF_D4_SW")

    def psw(fq):
        return 0.5 * vsw * 8 * tsw * fq + 0.5 * D("COSS_EQ") * vsw ** 2 * fq
    r.cmp("Q5 switching at 25 kHz minus at 1 kHz, 8 A", psw(25e3) - psw(1e3), "s6_q5_more", "W", A1, "DEC L784")
    _t, _i, l25 = d4_model(8.0, D("L_LEAD"), D("V_DECAY"), 25e3, D("VF_A"), D("VF_B"))
    _t, _i, l1 = d4_model(8.0, D("L_LEAD"), D("V_DECAY"), 1e3, D("VF_A"), D("VF_B"))
    r.cmp("D4 at 25 kHz minus at 1 kHz, 8 A", l25 - l1, "s6_d4_more", "W", A1, "DEC L784")
    t25 = fet_tj(50, D("RTH_PAD"), psw(25e3), 8.0, rds5)[0]
    t1 = fet_tj(50, D("RTH_PAD"), psw(1e3), 8.0, rds5)[0]
    r.claim("Q5 Tj rise from 1 kHz to 25 kHz is at most 8 C", t25 - t1, "<=", D("s6_plus"), "C", "DEC L784")
    r.cons("6 table repeats: Q5 at 8 A, 1 kHz, 50 C", t1, "s6_q5_1k", "s45_t50_1k", "C", T2, "DEC L774")
    r.cons("6 table repeats: Q5 at 8 A, 4 kHz", fet_tj(50, D("RTH_PAD"), psw(4e3), 8.0, rds5)[0], "s6_q5_4k", "s45_t50_4k", "C", T2, "DEC L774")
    r.cons("6 table repeats: Q5 at 8 A, 25 kHz", t25, "s6_q5_25k", "s45_t50_25k", "C", T2, "DEC L774")
    r.cons("6 table repeats: D4 average, 1 kHz", d4_model(8.0, D("L_LEAD"), D("V_DECAY"), 1e3, D("VF_A"), D("VF_B"))[1], "s6_d4_1k", "s47_r2_avg1k", "A", A1, "DEC L775")
    r.cons("6 table repeats: D4 average, 4 kHz", d4_model(8.0, D("L_LEAD"), D("V_DECAY"), 4e3, D("VF_A"), D("VF_B"))[1], "s6_d4_4k", "s47_r2_avg4k", "A", A1, "DEC L775")
    r.cons("6 table repeats: D4 average, 25 kHz", d4_model(8.0, D("L_LEAD"), D("V_DECAY"), 25e3, D("VF_A"), D("VF_B"))[1], "s6_d4_25k", "s47_avg_8", "A", A1, "DEC L775")
    for fq, tag, kb, kc in ((1e3, "1k", "s47_b1k", "s47_c1k"), (4e3, "4k", "s47_b4k", "s47_c4k"), (25e3, "25k", "s47_b25k", "s47_c25k")):
        bulk, cab = ripple_split(8.0, 0.5, fq, D("L_CAB"), D("R_CAB"), D("C_BULK"), D("ESR_BULK"))
        r.cons(f"6 table repeats: cable ripple, {tag}Hz", cab, f"s6_cab_{tag}", kc, "A", HARM, "DEC L777")
        r.cons(f"6 table repeats: bulk ripple, {tag}Hz", bulk, f"s6_blk_{tag}", kb, "A", HARM, "DEC L778")
    r.cons("6 table repeats: bulk share at 8 A", 4.0 / 3 / (FR_RIPPLE * FR_FREQ_FACTOR) * 100, "s6_blk_pct", "s47_pct_8", "%", A1, "DEC L778")


def s14_min_duty(r):
    r.section(14, "Minimum-duty table: time each FET is fully on for an n-count gate pulse (decisions.md 6.1)")
    D = r.v
    ron = UCC_ROH + D("R9") + D("RG_INT")
    roff = UCC_ROL + D("R9") + D("RG_INT")
    c1 = NT_QGS / NT_VPL50            # charge to the plateau scaled from 12 nC at 3.0 V: a 4 nF slope
    c3 = (NT_QG[1][1] - NT_QG[0][1]) / (NT_QG[1][0] - NT_QG[0][0])   # above the plateau: the 24-52 nC line, 5.09 nF
    cnt = 1 / D("F_PWM_CLK")
    for nn in range(1, 11):
        T = nn * cnt
        for vdd, tag in ((7.6, "76"), (8.4, "84")):
            hi = fully_on(T, vdd, D("VP_ON_LO"), ron, roff, c1, NT_QGD, c3)
            lo = fully_on(T, vdd, D("VP_ON"), ron, roff, c1, NT_QGD, c3)
            r.cmp(f"n = {nn}, Q5 (NTMFS, 8 A), VDD {vdd:g} V, plateau 2.8 V", lo, f"s61_q5_{tag}_lo_{nn}", "s", NS5, "DEC L812-821", pick=True)
            r.cmp(f"n = {nn}, Q5, VDD {vdd:g} V, plateau 2.6 V", hi, f"s61_q5_{tag}_hi_{nn}", "s", NS5, "DEC L812-821", pick=True)
    q8_n1 = {}
    for nn in (1, 2, 3, 10):
        T = nn * cnt
        for vdd, tag in ((7.6, "76"), (8.4, "84")):
            q8 = fully_on(T, vdd, D("VP_Q8"), ron, roff, c1, NT_QGD, c3)
            # rev 3.3 (main agent): INFO, not gated. decisions.md 6.1 now says the Q8 column rests on a
            # plateau the datasheet does not state and that the simulation sets it; what 6.1 claims is
            # that Q8 is fully on from 1 count, which is gated below.
            r.info(f"n = {nn}, Q8 (NTMFS), VDD {vdd:g} V, plateau 2.4 V (the 4.4 pick for Q8) (pick)", q8, "s", "DEC L812-821", f"s61_q8_{tag}_{nn}",
                   "Q8's plateau is not stated; 6.1 leaves these figures to the simulation (rev 3.3)")
            if nn == 1:
                q8_n1[vdd] = q8
    for vdd in (7.6, 8.4):
        r.claim(f"Q8 is fully on at DUTY_MIN's neighbour, 1 count, VDD {vdd:g} V (6.1: fully on from 1 count)", q8_n1[vdd], ">", 0.0, "s", "DEC 6.1")
    r.note("Model: gate charged through ROH 7.5 + 10 + 2 ohm and discharged through ROL 1 + 10 + 2 ohm; charge to the plateau 12 nC x Vp / 3.0 V; plateau 4.5 nC; above it the 24-52 nC straight line (5.09 nF). Fully-on time = time past the end of the plateau, plus the fall back to it after the pulse. U7's delay cancels.")
    r.note("Q8's gate-charge curve for this table is not stated in rev 3 (it is rev 2's calc2 section J); the plateau used here is the 2.4 V that section 4.4 picks for Q8.")


def s15_logic(r):
    r.section(15, "Sound-board lines, U6, buttons, ring data, small resistors (decisions.md 4.1, 4.4, 5.1, 7.2-7.4, 8, 8.1, 9.1)")
    D = r.v
    v33 = 3.3
    r.cmp("pull-low diode reverse when the Mega drives HIGH: 5 - 3.3 V", 5 - v33, "s73_rev", "V", A1, "DEC L885")
    vmax = VS_IOVDD_MAX
    r.cmp("leakage that keeps the pin at 3.6 V or less: (3.6 - 3.3) / 100k", (vmax - v33) / D("SFX_RPU"), "s73_ir", "A", A1, "VS1000; DEC L887")
    dbl = (150 - 25) / math.log2(D4148_IR150 / D4148_IR25)
    r.cmp("1N4148 leakage doubles every ... C (25 nA @ 25 C to 50 uA @ 150 C)", dbl, "s73_dbl", "C", A1, "1N4148; DEC L888")
    l60 = logy_interp(((25.0, D4148_IR25), (150.0, D4148_IR150)), 60.0)
    l85 = logy_interp(((25.0, D4148_IR25), (150.0, D4148_IR150)), 85.0)
    r.cmp("1N4148 leakage at 60 C", l60, "s73_l60", "A", INTERP, "1N4148; DEC L888")
    r.cmp("1N4148 leakage at 85 C", l85, "s73_l85", "A", INTERP, "1N4148; DEC L888")
    r.cmp("pin rise 0.96 uA x 100k", l85 * D("SFX_RPU"), "s73_dv", "V", A1, "DEC L889")
    r.cmp("pin at most 3.3 V + that", v33 + l85 * D("SFX_RPU"), "s73_pin", "V", A1, "DEC L889")
    r.cmp("margin on the leakage: 3 uA / 0.96 uA", (vmax - v33) / D("SFX_RPU") / l85, "s73_x", "x", A1, "DEC L889")
    r.cmp("Mega LOW: diode current 3.3 V / 100k", v33 / D("SFX_RPU"), "s73_i_low", "A", A1, "DEC L893")
    r.cmp("1N4148 VF at 33 uA, 25 C: 0.43 V @ 28 uA (Fig. 2, quoted) + 2 x 26 mV x ln(33/28)", 0.43 + 2 * 0.0257 * math.log(33 / 28), "s73_vf25", "V", INTERP, "DEC L895", pick=True)
    r.cmp("at 0 C, -2 mV/C", D("s73_vf25") + 25 * 0.002, "s73_vf0", "V", A1, "DEC L895", pick=True)
    r.cmp("LOW at the sound board: + 0.15 V for the unstated maximum", D("s73_vf25") + 25 * 0.002 + 0.15, "s73_vlow", "V", A1, "DEC L895", pick=True)
    r.cmp("VS1000 VIL 0.3 x 3.3 V", VS_VIL * v33, "s73_vil", "V", A1, "VS1000; DEC L896")
    r.cmp("margin", VS_VIL * v33 - (D("s73_vf25") + 0.05 + 0.15), "s73_m", "V", MARGIN, "DEC L896")
    r.cmp("RX LOW at the VS1000 through the board's own 1N4148", 0.0 + D("s73_vf25"), "s72_rx_low", "V", ABOUT, "DEC L859")
    r.cmp("VS1000 VOH 0.7 x 3.3 V at -1 mA", VS_VOH * v33, "s74_voh", "V", A1, "VS1000; DEC L914")
    r.cmp("Mega VIH 0.6 x 5 V", AVR_VIH * 5, "s74_vih_mega", "V", A1, "M2560; DEC L914")
    r.claim("VS1000 VOH (2.31 V) clears U6's VIH 2.0 V", VS_VOH * v33, ">=", AHCT_VIH, "V", "AHCT125; DEC L915")
    r.claim("U6 VOH at -8 mA, VCC 4.5 V (3.8 V) clears the Mega's VIH at VCC 4.5 V", AHCT_VOH_8MA, ">=", AVR_VIH * 4.5, "V", "AHCT125; M2560")
    r.claim("U6 VOH at -50 uA, VCC 4.5 V (4.4 V) clears the Mega's VIH at VCC 5.5 V (U6 and the Mega share +5V_MEGA)", AHCT_VOH_50UA, ">=", AVR_VIH * 5.5, "V", "AHCT125; M2560")
    r.cmp("load on the VS1000 TX: 3.3 V / 470k", v33 / D("R27"), "s74_load", "A", A1, "DEC L915")
    r.cmp("a wrong OUTPUT on D19/A0 into the buffer: 5 V / 1k", 5.0 / D("R29"), "s74_i_r29", "A", A1, "DEC L916")
    r.claim("that is under the 40 mA pin limit", 5.0 / D("R29"), "<", AVR_IPIN, "A", "M2560")
    act = v33 * D("R28") / (D("R28") + D("SFX_RPU"))
    r.cmp("undriven ACT: 3.3 x 470k / (470k + 100k)", act, "s74_act", "V", A1, "DEC L920")
    r.cmp("above VIH by", act - AHCT_VIH, "s74_act_m", "V", MARGIN, "DEC L920")
    a220 = v33 * 220e3 / (220e3 + D("SFX_RPU"))
    r.cmp("with 220k", a220, "s74_a220", "V", A1, "DEC L921")
    r.cmp("above VIH by", a220 - AHCT_VIH, "s74_a220_m", "V", MARGIN, "DEC L921")
    r.cmp("sound board unplugged: 1 uA x 470k", AHCT_II * D("R28"), "s74_unpl", "V", A1, "AHCT125; DEC L923")
    r.cmp("with 1M", AHCT_II * 1e6, "s74_unpl1m", "V", A1, "DEC L923")
    r.cmp("load on the VS1000 TX (7.4 repeats)", v33 / D("R27"), "s74_load2", "A", A1, "DEC L925")
    # buttons
    r.cmp("pressed: 4.7k x 20 uA (warm BAT85, assumed)", D("R32") * 20e-6, "s8_low", "V", A1, "DEC L965", pick=True)
    r.cmp("Mega VIL 0.3 x 5 V", AVR_VIL * 5, "s8_vil", "V", A1, "M2560; DEC L965")
    r.cmp("filter 4.7k x 100 nF", D("R32") * D("C28"), "s8_filt", "s", A1, "DEC L966")
    vf = D("s8_vf")
    i32 = (24 - 5 - vf) / D("R32")
    vf_mine = loginterp(BAT85_VF, i32)
    r.cmp("BAT85 VF at that current, log line 0.32 V @ 1 mA to 0.40 V @ 10 mA", vf_mine, "s8_vf", "V", ("abs", 0.02), "BAT85; DEC L968",
          note="+/-0.02 V: the document does not say how it read 0.36 V between the two points")
    i32m = (24 - 5 - vf_mine) / D("R32")
    r.cmp("24 V on BTN_EXT: R32 current (24 - 5 - VF) / 4.7k", i32m, "s8_i32", "A", A1, "DEC L968")
    r.claim("pin under VCC + 0.4 V (13) with that current", vf_mine, "<", D("s13_btn_over"), "V", "DEC L1202")
    r.claim("pin under VCC + 0.5 V (ATmega absolute maximum)", vf_mine, "<", 0.5, "V", "M2560")
    i31 = (24 - 5) / D("R31")
    r.cmp("R31 current (24 - 5) / 10k", i31, "s8_i31", "A", A1, "DEC L969")
    r.cmp("total into +5V_MEGA", i31 + i32m, "s8_itot", "A", A1, "DEC L969")
    r.cmp("R31 power", (24 - 5) ** 2 / D("R31"), "s8_p31", "W", A1, "DEC L970")
    r.cmp("R32 power", i32m ** 2 * D("R32"), "s8_p32", "W", A1, "DEC L970")
    vf12 = loginterp(BAT85_VF, 1.4e-3)
    r.cmp("12 V on the wire: R32 current", (12 - 5 - vf12) / D("R32"), "s8_i12", "A", A1, "DEC L971")
    r.cmp("WS2812B VIH at 5.2 V: 0.7 x 5.2", WS_VIH * OKI_VOUT[1], "s81_vih", "V", A1, "WS2812B; DEC L992")
    r.claim("U4 VOH 3.8 V min (VCC 4.5 V, -8 mA) clears VIH at VDD 4.8 V (0.7 x 4.8 = 3.36 V)", AHCT_VOH_8MA, ">=", WS_VIH * OKI_VOUT[0], "V", "AHCT125; WS2812B")
    r.cmp("ring data edge 330 ohm x 215 pF", D("R26") * D("C_RINGCABLE"), "s81_tau", "s", A1, "DEC L993", pick=True)
    r.cmp("UV PWM HIGH at INA: 5 x 10k / 11k", 5 * D("R18") / (D("R17") + D("R18")), "s44_ina", "V", A1, "DEC L428")
    r.claim("INA above UCC27524A VIN_H max 2.3 V", 5 * D("R18") / (D("R17") + D("R18")), ">", UCC_VINH, "V", "UCC27524A 5.5")
    r.cmp("V8_REG's 7.6 V minimum clears U7's 4.65 V UVLO max by", LM2937_VOUT[0] - UCC_VON[1], "s44_uvlo_clear", "V", MARGIN, "UCC27524A; DEC L431")
    r.cmp("R11 (LED2) at 12.24 V: (12.24 - 2) / 4.7k", (D("V12_MAX") - D("V_LED")) / D("R11"), "s41_r11_i", "A", A1, "DEC L331", pick=True)
    r.cmp("R11 power at 12.24 V", (D("V12_MAX") - D("V_LED")) ** 2 / D("R11"), "s41_r11_p", "W", A1, "DEC L331")
    r.cmp("R11 with 24 V into UV OUT: current", (24 - D("V_LED")) / D("R11"), "s41_r11_i24", "A", A1, "DEC L331")
    r.cmp("R11 with 24 V into UV OUT: power", (24 - D("V_LED")) ** 2 / D("R11"), "s41_r11_p24", "W", A1, "DEC L331")
    r.cmp("R16 (LED3) at 26.4 V: current", (D("V24_MAX") - D("V_LED")) / D("R16"), "s51_r16_i", "A", A1, "DEC L660")
    r.cmp("R16 power", (D("V24_MAX") - D("V_LED")) ** 2 / D("R16"), "s51_r16_p", "W", A1, "DEC L660")
    k_s = D("R4") / (D("R3") + D("R4"))
    r.cmp("VIN_SENSE at VIN_PROT 8.27 V", D("s23_vin_prot") * k_s, "s91_vs9_lo", "V", A1, "DEC L1019")
    r.cmp("VIN_SENSE at 9.45 V", D("V9_MAX") * k_s, "s91_vs9_hi", "V", A1, "DEC L1019")
    r.cmp("VIN_SENSE at 12.24 V", D("V12_MAX") * k_s, "s91_vs12", "V", A1, "DEC L1020")
    r.cmp("VIN_SENSE at 16.82 V", D("s22_trip_max") * k_s, "s91_vs_max", "V", A1, "DEC L1021")
    r.info("a Mega pin driving Q5's gate through 10 ohm: 5 V / 10 ohm (pin resistance not stated)", 5.0 / D("R9"), "A", "DEC L438",
           note="the document says 'up to 50 mA'; with only the 10 ohm the bound is 0.5 A. Either way over the 40 mA pin limit, so the conclusion stands")


def s16_misplug(r):
    r.section(16, "Mis-plug matrix: every calculated figure in the Number column (decisions.md 11)")
    D = r.v
    vbody = D("VF_BODY")
    r.cons("row 1: VIN_PROT", D("s23_vin_prot"), "s11_r1_vp", "s23_vin_prot", "V", A1, "DEC L1106")
    r.cons("row 1: VIN_MEGA min", LM2937_VOUT[0] - loginterp(D5819_VF, 0.2), "s11_r1_vm", "s23_a", "V", A1, "DEC L1106")
    iout = D("I_MEGA") + D("I_U7_BOUND") + LM2937_VOUT[1] / D("R42")
    p = (D("V12_MAX") - 7.6) * iout + D("V12_MAX") * LM2937_IGND_FULL
    pb = (D("V12_MAX") - 7.6) * (iout - D("I_MEGA") + D("I_MEGA_EXP")) + D("V12_MAX") * LM2937_IGND_FULL
    r.cons("row 3: U11 loss at 12.24 V, 0.2 A", p, "s11_r3_p", "s23_p1224", "W", A1, "DEC L1108")
    r.cons("row 3: U11 Tj 50 C air", 50 + D("RTH_U11") * p, "s11_r3_t50", "s23_t1224_50", "C", T1, "DEC L1108")
    r.cons("row 3: U11 Tj 60 C air", 60 + D("RTH_U11") * p, "s11_r3_t60", "s23_t1224_60", "C", T1, "DEC L1108")
    r.cons("row 3: at 0.1 A, 50 C", 50 + D("RTH_U11") * pb, "s11_r3_t50b", "s23_t1224b_50", "C", T1, "DEC L1108")
    r.cons("row 3: at 0.1 A, 60 C", 60 + D("RTH_U11") * pb, "s11_r3_t60b", "s23_t1224b_60", "C", T1, "DEC L1108")
    r.cons("row 3: Mega regulator 50 C air, 0.1 A", 50 + (D("s23_vmega_max") - 5) * 0.1 * LD1117_RTH, "s11_r3_mr", "s23_mr50", "C", T1, "DEC L1108")
    (lo, _t, hi), _k, _s = ov_window(D("R1"), D("R2"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    r.cons("row 5: margin to 21.6 V", D("V24_MIN") - hi, "s11_r5", "s22_m216", "V", MARGIN, "DEC L1110")
    r.claim("row 6: VS at -26.4 V within the -65 V rating", -D("V24_MAX"), ">", -65.0, "V", "LM74502; DEC L1111")
    r.cmp("row 9: 9 V on the UV strip, at most the adapter maximum", 9.0 * (1 + GST_TOL), "s11_r9", "V", A1, "GST18A; DEC L1114")
    (ulo, _t, uhi), _k, _s = ov_window(D("R6"), D("R7"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    r.cons("row 11: margin to 21.6 V", D("V24_MIN") - uhi, "s11_r11", "s42_m216", "V", MARGIN, "DEC L1116")
    (flo, _t, _h), _k, _s = ov_window(D("R12"), D("R13"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    (fflo, _t, _h), _k, _s = ov_window(D("R12"), D("R13"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVF, LM_IOV)
    r.cons("row 13: fridge trip min", flo, "s11_r13_trip", "s52_trip_min", "V", A1, "DEC L1118")
    r.cons("row 13: fridge release min", fflo, "s11_r13_rel", "s52_rel_min", "V", A1, "DEC L1118")
    r.cmp("row 16: F3 trips at", MFR185["trip"], "s11_r16_trip", "A", A1, "MFR; DEC L1121")
    r.cmp("row 18: S12 charges C15-C17 through Q5's body diode, 12.24 V - 0.7 V", D("V12_MAX") - vbody, "s11_r18_v12", "V", ("abs", 0.3), "DEC L1123", pick=True,
          note="+/-0.3 V: body-diode drop not stated")
    r.cmp("row 18: S9, 9.45 V - 0.7 V", D("V9_MAX") - vbody, "s11_r18_v9", "V", ("abs", 0.3), "DEC L1123", pick=True)
    r.cmp("row 18: S9 reversed hiccups at up to 3 A through D4: 3 A x VF(3 A)", 3.0 * (D("VF_A") + D("VF_B") * 3.0), "s11_r18_d4_s9", "W", ABOUT, "DEC L1123")
    r.cmp("row 18: S12 reversed, 13.5 A through D4 (VF line extended)", 13.5 * (D("VF_A") + D("VF_B") * 13.5), "s11_r18_d4_s12", "W", A1, "DEC L1123")
    r.cmp("row 19: C15-C17 charged by S24 through Q5's body diode, 24 V - 0.7 V", D("V24_NOM") - vbody, "s11_r19_v", "V", A1, "DEC L1124", pick=True)
    r.cmp("row 19: at the assumed 26.4 V", D("V24_MAX") - vbody, "s11_r19_vmax", "V", A1, "DEC L1124", pick=True)
    r.claim("row 19: under the capacitors' 35 V", D("V24_MAX") - vbody, "<", 35.0, "V", "DEC L1124")
    r.cmp("row 19: R11 at the row's own 25.7 V: (25.7 - 2)^2 / 4.7k", (D("V24_MAX") - vbody - D("V_LED")) ** 2 / D("R11"), "s11_r19_r11", "W", A1, "DEC L1124")
    r.claim("row 19: R11 under 0.25 W at 25.7 V", (D("V24_MAX") - vbody - D("V_LED")) ** 2 / D("R11"), "<", 0.25, "W", "DEC L29")
    r.cmp("row 20: S24's 1.5 A x 0.5 V", D("I_S24_LIM") * 0.5, "s11_r20_w", "W", A1, "DEC L1125")
    r.cmp("row 21: C22 charge 1/2 x 220 uF x 26.4^2", 0.5 * D("C22") * D("V24_MAX") ** 2, "s11_r21_e", "J", A1, "DEC L1126")
    r.cmp("row 22: 1.5 A x 0.5 V", D("I_S24_LIM") * 0.5, "s11_r22_w", "W", A1, "DEC L1127")
    r.cmp("row 23: S12 charges C22 through F4 and Q8's body diode, 12.24 V - 0.7 V", D("V12_MAX") - vbody, "s11_r23_v", "V", ("abs", 0.3), "DEC L1128", pick=True)
    r.cons("row 24: F4 trips within", MFR185["t_t"] * (MFR185["i_t"] / 13.5) ** 2, "s11_r24_t", "s53_f4_t", "s", A1, "DEC L1129")
    r.cons("row 24: D8 heat at 13.5 A, VF 1.0 V", 13.5 * D("VF_D8_135"), "s11_r24_w", "s53_d8_w", "W", A1, "DEC L1129")
    r.claim("row 25: S9 reversed on bare wires: 3 A x VF(3 A) at most 2 W", 3.0 * (D("VF_A") + D("VF_B") * 3.0), "<=", D("s11_r25_w"), "W", "DEC L1130")
    r.cons("row 26: V8_REG at 60 C", logy_interp(D5819_IR, 60.0) * D("R42"), "s11_r26_v8", "s24_v8", "V", INTERP, "DEC L1131")
    r.cmp("row 27: Mega regulator rise (11.3 - 5) x 0.1 x 110", (D("s11_r27_vin") - 5) * 0.1 * LD1117_RTH, "s11_r27_rise", "C", T1, "LD1117; DEC L1132")
    r.cons("row 28: D7 reverse with SETUP on", D("s24_rev_off") - LM2937_VOUT[0], "s11_r28_on", "s24_rev_on", "V", A1, "DEC L1133")
    i12 = (1.263 * 5 + 1.0 * 5) / (D("EFF") * D("V12_NOM")) + D("s32_in_u11")
    r.cmp("row 31: board return current from 12 V (5 V loads + U11 input)", i12, "s11_r31_i", "A", ABOUT, "DEC L1159")
    r.cons("row 31: NT1 width for 2 A, 10 C rise", ipc_width_mm(2.0, 10), "s11_r31_w", "s44_nt", "mm", IPC, "DEC L1160")
    cs = D("C22") + D("C23")
    cb = D("C_BULK") + 4.7e-6
    ser = cs * cb / (cs + cb)
    r.cmp("row 41: charge-sharing loss C22 -> C15-C17 at 24 V: 1/2 Cs V^2", 0.5 * ser * D("V24_NOM") ** 2, "s11_r41_loss", "J", ABOUT, "DEC L1145", pick=True)
    r.info("row 41: the same at the row's own 26.4 V", 0.5 * ser * D("V24_MAX") ** 2, "J", "DEC L1145", "s11_r41_loss", "the 59 mJ is the 24 V figure")
    vshare = D("V24_MAX") * cs / (cs + cb)
    r.cmp("row 41: S24 then charges both to 26.4 V at 1.5 A", (cs + cb) * (D("V24_MAX") - vshare) / D("I_S24_LIM"), "s11_r41_t", "s", ABOUT, "DEC L1145", pick=True)
    r.cmp("row 41: stored at most 1/2 x 3.22 mF x 26.4^2", 0.5 * D("s11_r41_c") * D("V24_MAX") ** 2, "s11_r41_e", "J", A1, "DEC L1145")
    r.cmp("row 41: C15-C18 + C22 + C23", D("C_BULK") + 4.7e-6 + cs, "s11_r41_c", "F", A1, "DEC L1145")
    r.cons("two supplies: S12 sees at most the UV trip window, low end", ulo, "s11_two_lo", "s42_trip_min", "V", A1, "DEC L1155")
    r.cons("two supplies: high end", uhi, "s11_two_hi", "s42_trip_max", "V", A1, "DEC L1155")


def s17_coupling(r):
    r.section(17, "Drain-to-gate coupling at plug-in, U7 unpowered (decisions.md 4.4, 12)")
    D = r.v
    crss, mm, vj, qof = crss_fit(NT_CRSS0, 25.0, NT_CRSS25, D("V24_MAX"), D("Q_CRSS_FR"))
    r.info("Crss(V) fit: c0 / (1 + V/Vj)^m, exponent m", mm, "x", "this file; DEC L464, L498", note=f"Vj = {vj:.3g} V; passes 500 pF @ 0 V, 28 pF @ 25 V, 2.9 nC @ 26.4 V")
    cgs = D("CGS")
    q8 = {}
    for tag, kind, par in (("1us", "exp", D("TAU_HARD")), ("44us", "exp", D("TAU_CABLE")),
                           ("first", "ramp", LM_IGATE[1] / D("C33"))):
        q8[tag] = vgs_peak(crss, cgs, D("R15"), D("V24_MAX"), kind, par)
    r.cmp("Q8: FR_24V to 26.4 V with a 1 us time constant, peak VGS", q8["1us"], "s44_vgs_1us", "V", CPL, "DEC L499", pick=True)
    r.cmp("Q8: 44 us (cable-limited re-plug)", q8["44us"], "s44_vgs_44us", "V", CPL, "DEC L499", pick=True)
    r.cmp("Q8: first-plug-in ramp (I_GATE / C33)", q8["first"], "s44_vgs_first", "V", ("abs", 0.0), "DEC L499",
          note="band = the printed digit only: a +/-0.1 V band could not fail on a 9 mV figure")
    q47 = vgs_peak(crss, cgs, 4.7e3, D("V24_MAX"), "exp", D("TAU_HARD"))
    r.cmp("Q8 with R15 = 4.7k, 1 us", q47, "s44_vgs_47k", "V", CPL, "DEC L501")
    r.claim("Q8 1 us peak cannot exceed Q/Cgs = 2.9 nC / 3.6 nF", q8["1us"], "<=", D("Q_CRSS_FR") / cgs, "V", "charge bound")
    vth60 = NT_VTH[0] + NT_TC_VTH * (60 - 25)
    r.cmp("VGS(th) min at 60 C: 1.2 V - 5 mV/C x 35 C", vth60, "s44_vth60", "V", ("rel", 0.05), "DEC L500; QUOTED")
    r.cmp("Q8 margin to it, 1 us case", vth60 - q8["1us"], "s44_cpl_margin", "V", CPL, "DEC L500")
    # Q5 (UV_SW to 12.24 V)
    vuv = D("V12_MAX")
    slope = vuv / (vuv * D("C14") / LM_IGATE[1])
    r.cmp("UV first-plug-in slope I_GATE / C14", slope, "s12_uv_slope", "V/s", A1, "DEC L1169")
    r.cmp("Q5 re-plug edge 84 mOhm x 3 mF", D("R_REPLUG") * D("C_BULK"), "s12_replug_tau", "s", A1, "DEC L1169", pick=True)
    q5 = {}
    for tag, kind, par, v in (("first", "ramp", slope, vuv), ("replug", "exp", D("R_REPLUG") * D("C_BULK"), vuv),
                              ("44", "exp", D("TAU_CABLE"), vuv), ("1us", "exp", D("TAU_HARD"), vuv), ("s24", "exp", D("TAU_HARD"), D("s12_vs24"))):
        q5[tag] = vgs_peak(crss, cgs, D("R10"), v, kind, par)
    r.cmp("Q5: first-plug-in ramp", q5["first"], "s12_q5_first", "V", ("abs", 0.0), "DEC L1169",
          note="band = the printed digit only; the document's 0.01 V is an upper figure, this model gives about 1.3 mV")
    r.cmp("Q5: 0.25 ms re-plug edge", q5["replug"], "s12_q5_replug", "V", CPL, "DEC L1169", pick=True)
    r.cmp("Q5: 44 us edge", q5["44"], "s12_q5_44", "V", CPL, "DEC L1169", pick=True)
    r.cmp("Q5: 1 us edge", q5["1us"], "s12_q5_1us", "V", CPL, "DEC L1169", pick=True)
    r.cmp("Q5: S24 in J7 (23.3 V), 1 us", q5["s24"], "s12_q5_s24", "V", CPL, "DEC L1169", pick=True)
    r.claim("Q5 S24 case cannot exceed Q(23.3 V)/Cgs", q5["s24"], "<=", qof(D("s12_vs24")) / cgs, "V", "charge bound")
    r.cmp("Q5 margin to 1.0 V at 60 C, worst case", vth60 - q5["s24"], "s12_margin", "V", CPL, "DEC L1169")
    r.note("Gate node: (Cgs + Crss) dVg/dt = Crss dVd/dt - Vg/R, with Cgs 3.6 nF (as the document takes it) and Crss(V) fitted to the three read-offs the document quotes (Fig. 7 is not in sources/).")


def s18_limits(r):
    r.section(18, "Section 13 limit rows: each estimate against my value and against the section it cites")
    D = r.v
    (lo, _t, hi), _k, _s = ov_window(D("R1"), D("R2"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    (flo, _t, _h), _k, _s = ov_window(D("R1"), D("R2"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVF, LM_IOV)
    r.cons("SETUP trip min", lo, "s13_setup_trip_lo", "s22_trip_min", "V", A1, "DEC L1188")
    r.cons("SETUP trip max", hi, "s13_setup_trip_hi", "s22_trip_max", "V", A1, "DEC L1188")
    r.cons("SETUP release min", flo, "s13_setup_rel", "s22_rel_min", "V", A1, "DEC L1188")
    (ulo, _t, uhi), _k, _s = ov_window(D("R6"), D("R7"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    (uflo, _t, _h), _k, _s = ov_window(D("R6"), D("R7"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVF, LM_IOV)
    r.cons("UV trip min", ulo, "s13_uv_trip_lo", "s42_trip_min", "V", A1, "DEC L1189")
    r.cons("UV trip max", uhi, "s13_uv_trip_hi", "s42_trip_max", "V", A1, "DEC L1189")
    r.cons("UV release min", uflo, "s13_uv_rel", "s42_rel_min", "V", A1, "DEC L1189")
    r.cons("UV load dump", math.sqrt(2 * 0.5 * D("L_LD") * D("I_LD") ** 2 / D("C_BULK")), "s13_uv_ld", "s42_ld_dv", "V", A1, "DEC L1189")
    r.claim("rev 3.1: UV_12V fed through J2 stays under 16.9 V (it can reach the trip max)", uhi, "<=", D("s13_uv_cap"), "V", "DEC L1189")
    r.claim("rev 3.1: rows 19 and 41, up to 26.4 V on C15-C17, under their 35 V", D("V24_MAX"), "<", 35.0, "V", "DEC L1189")
    (fl, _t, fh), _k, _s = ov_window(D("R12"), D("R13"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVR, LM_IOV)
    (ffl, _t, _h), _k, _s = ov_window(D("R12"), D("R13"), D("R_TOL"), D("R_TC"), D("R_DT"), LM_VOVF, LM_IOV)
    r.cons("FRIDGE trip min", fl, "s13_fr_trip_lo", "s52_trip_min", "V", A1, "DEC L1190")
    r.cons("FRIDGE trip max", fh, "s13_fr_trip_hi", "s52_trip_max", "V", A1, "DEC L1190")
    r.cons("FRIDGE release min", ffl, "s13_fr_rel", "s52_rel_min", "V", A1, "DEC L1190")
    cout = D("C4") + D("C5") + D("C7") + D("C34") + D("C35") + D("C_MEGA")
    r.cons("inrush SETUP at I_GATE max", LM_IGATE[2] * cout / D("C32"), "s13_inr_setup", "s21_inr_max", "A", A1, "DEC L1193")
    r.cons("inrush UV at I_GATE max", LM_IGATE[2] * D("C_BULK") / D("C14"), "s13_inr_uv", "s42_inr_max", "A", A1, "DEC L1193")
    r.cons("inrush FRIDGE at I_GATE max", LM_IGATE[2] * (D("C22") + D("C23")) / D("C33"), "s13_inr_fr", "s51_inr_max", "A", A1, "DEC L1193")
    r.cons("R x C SETUP", D("R38") * D("C32"), "s13_rc_setup", "s21_tau38", "s", A1, "DEC L1193")
    r.cons("energy Q1", 0.5 * cout * D("V12_MAX") ** 2, "s13_e_q1", "s44_e_q1", "J", A1, "DEC L1193")
    r.cons("energy Q6", 0.5 * (D("C22") + D("C23")) * D("V24_MAX") ** 2, "s13_e_q6", "s44_e_q6", "J", A1, "DEC L1193")
    r.cons("energy Q3", 0.5 * D("C_BULK") * D("V12_MAX") ** 2, "s13_e_q3", "s42_e", "J", A1, "DEC L1193")
    r.cmp("F2 re-plug cable 2 x 42 mOhm", 2 * D("R_CAB"), "R_REPLUG", "ohm", A1, "DEC L1193")
    r.cons("VIN_PROT", D("s23_vin_prot"), "s13_vin_prot", "s23_vin_prot", "V", A1, "DEC L1195")
    iout = D("I_MEGA") + D("I_U7_BOUND") + LM2937_VOUT[1] / D("R42")
    r.cons("U11 output current", iout, "s13_u11_iout", "s23_iout", "A", A1, "DEC L1196")
    r.cons("U11 Tj at 12.24 V, 0.214 A, 60 C air", 60 + D("RTH_U11") * ((D("V12_MAX") - 7.6) * iout + D("V12_MAX") * LM2937_IGND_FULL),
           "s13_u11_tj", "s23_t1224_60", "C", T1, "DEC L1196")
    r.cons("V8_REG with SETUP off, 60 C", logy_interp(D5819_IR, 60.0) * D("R42"), "s13_v8", "s24_v8", "V", INTERP, "DEC L1197")
    r.cons("VIN_MEGA low end", LM2937_VOUT[0] - loginterp(D5819_VF, 0.2), "s13_vm_lo", "s23_a", "V", A1, "DEC L1198")
    r.cons("VIN_MEGA high end", LM2937_VOUT[1] - D("D7_VF_LIGHT"), "s13_vm_hi", "s23_vmega_max", "V", A1, "DEC L1198")
    r.cons("+5V worst", D("N_LED") * D("I_RING_LED") + D("I_U4_LED1"), "s13_5v", "s32_u3", "A", A1, "DEC L1199")
    r.cmp("+5V_SFX worst", D("I_SFX"), "s13_5vsfx", "A", A1, "DEC L1199")
    pd = 3 * 5.0 / D("R21") + 2 * 5.0 / (D("R17") + D("R18"))
    r.cons("+5V_MEGA worst", 0.04e-3 + 2 * AHCT_DICC + 4 * 5.0 / 10e3 + pd, "s13_5vmega", "s34_total", "A", A1, "DEC L1200")
    i32 = (24 - 5 - loginterp(BAT85_VF, 4e-3)) / D("R32")
    r.claim("button clamp current with 24 V under 5 mA", i32, "<=", D("s13_btn_i"), "A", "DEC L1202")
    r.cmp("sound-board pin limit IOVDD + 0.3 V", VS_IOVDD_MAX, "s13_sfx_vmax", "V", A1, "VS1000; DEC L1203", note="the document's 3.6 V is 3.3 V + 0.3 V; the sheet's IOVDD max is also 3.6 V")
    r.cons("sound-board LOW limit 0.3 x 3.3 V", VS_VIL * 3.3, "s13_sfx_low", "s73_vil", "V", A1, "DEC L1203")
    r.cons("1N4148 leakage limit (3 uA)", (VS_IOVDD_MAX - 3.3) / D("SFX_RPU"), "s13_sfx_leak", "s73_ir", "A", A1, "DEC L1203")
    r.cons("VS1000 VOH", VS_VOH * 3.3, "s13_vs_voh", "s74_voh", "V", A1, "DEC L1204")
    r.cmp("U6 VIH", AHCT_VIH, "s13_vs_vih", "V", A1, "AHCT125; DEC L1204")
    ig = D("VP_ON") / (UCC_ROL + D("R9") + D("RG_INT"))
    tf = (NT_QGS - NT_QGTH) / ig
    r.cons("Q5 VDS peak at 13.5 A", D("V12_MAX") + D("VF_A") + D("VF_B") * 13.5 + D("L_LOOP") * 13.5 / tf, "s13_q5_vds", "s47_os135", "V", A1, "DEC L1207")
    rds5 = NT_RDS10 * NT_K76
    ron = UCC_ROH + D("R9") + D("RG_INT")
    roff = UCC_ROL + D("R9") + D("RG_INT")
    qsw = NT_QGD + (NT_QGS - NT_QGTH)
    tsw = qsw / ((7.6 - D("VP_ON")) / ron) + qsw / (D("VP_OFF") / roff)
    vsw = D("V12_MAX") + D("VF_D4_SW")
    for amps, tag in ((8.0, "8"), (10.1, "101"), (13.5, "135")):
        ps = 0.5 * vsw * amps * tsw * 25e3 + 0.5 * D("COSS_EQ") * vsw ** 2 * 25e3
        r.cons(f"Q3/Q4 Tj at {amps:g} A, 60 C air", fet_tj(60, D("RTH_PAD"), 0.0, amps, NT_RDS10)[0], f"s13_q34_{tag}", f"s45_q34_t{tag}_60", "C", T2, "DEC L1207")
        r.cons(f"Q5 Tj at {amps:g} A, 60 C air", fet_tj(60, D("RTH_PAD"), ps, amps, rds5)[0], f"s13_q5_{tag}", f"s45_q5_t{tag}_60", "C", T2, "DEC L1207")
    crss, _m, _vj, _q = crss_fit(NT_CRSS0, 25.0, NT_CRSS25, D("V24_MAX"), D("Q_CRSS_FR"))
    r.cons("Q5 VGS from drain coupling, worst", vgs_peak(crss, D("CGS"), D("R10"), D("s12_vs24"), "exp", D("TAU_HARD")), "s13_q5_vgs", "s12_q5_s24", "V", CPL, "DEC L1207")
    r.cons("Q8 VGS from drain coupling, worst", vgs_peak(crss, D("CGS"), D("R15"), D("V24_MAX"), "exp", D("TAU_HARD")), "s13_q8_vgs", "s44_vgs_1us", "V", CPL, "DEC L1208")
    r.cons("small FETs: lowest estimate (Q6/Q7 at 1.5 A)", fet_tj(60, D("RTH_SMALL"), 0.0, 1.5, NT_RDS10)[0], "s13_small_lo", "s44_q67_t", "C", T2, "DEC L1208")
    ion = (7.6 - D("VP_Q8")) / (UCC_ROH + D("R14") + D("RG_INT"))
    ioff = D("VP_Q8") / (UCC_ROL + D("R14") + D("RG_INT"))
    ps8 = 0.5 * (D("V24_MAX") + D("VF_A") + D("VF_B") * 1.5) * 1.5 * (qsw / ion + qsw / ioff) * 25e3
    t8, _c, pt8 = fet_tj(60, D("RTH_SMALL"), ps8 + D("s44_q8_coss"), 1.5, rds5)
    r.cons("small FETs: highest estimate (Q8 at 1.5 A)", t8, "s13_small_hi", "s44_q8_t", "C", T2, "DEC L1208")
    r.cons("small FETs: extra on the 164.6 C/W pad", small_fet_minpad(D)[0], "s13_small_add", "s44_4c08_add", "C", T1, "DEC L1208")
    _t, _i, l135 = d4_model(13.5, D("L_LEAD"), D("V_DECAY"), 25e3, D("VF_A"), D("VF_B"))
    r.cons("D4 Tj at 13.5 A, 60 C", 60 + SB560_RTH * l135, "s13_d4", "s47_t60_135", "C", T1, "DEC L1209")
    rating = FR_RIPPLE * FR_FREQ_FACTOR
    r.cons("C15-C17 rating per capacitor", rating, "s13_c_rating", "s47_rating", "A", A1, "DEC L1210")
    r.cons("C15-C17 total ripple at 8 A", 4.0, "s13_c_8_rms", "s47_tot_8", "A", A1, "DEC L1210")
    r.cons("share at 8 A", 4.0 / 3 / rating * 100, "s13_c_8", "s47_pct_8", "%", A1, "DEC L1210")
    r.claim("share at 8 A under the 80 % limit", 4.0 / 3 / rating * 100, "<=", 80.0, "%", "DEC L1210")
    r.cons("share at 10.1 A", 5.05 / 3 / rating * 100, "s13_c_101", "s47_pct_101", "%", A1, "DEC L1210")
    r.cons("total ripple at 13.5 A", 6.75, "s13_c_135_rms", "s47_tot_135", "A", A1, "DEC L1210")
    r.cons("share at 13.5 A", 6.75 / 3 / rating * 100, "s13_c_135", "s47_pct_135", "%", A1, "DEC L1210")
    r.info("C22 ripple at 1 A, 25 kHz (the fridge cable and C22's ESR are not stated: not rebuilt)", 1.0 * 0.5, "A", "DEC L651, L1211", "s13_c22",
           "0.5 A is the whole ripple current; the document's 0.41 A is C22's share in a model it does not state")
    r.cons("F1 worst steady load", D("s32_total"), "s13_f1", "s32_total", "A", A1, "DEC L1212")
    r.cmp("F1 hold at 60 C", MFR300["hold60"], "s13_f1_hold", "A", A1, "MFR; DEC L1212")
    r.cons("F2 7.5 A at 60 C", interp(ATOF_DERATE[7.5], 60), "s13_f2_75", "s43_d75_60", "A", INTERP, "DEC L1212")
    r.cons("F2 10 A at 60 C", interp(ATOF_DERATE[10], 60), "s13_f2_10", "s43_d10_60", "A", INTERP, "DEC L1212")
    r.cmp("F3/F4 hold at 60 C", MFR185["hold60"], "s13_f34", "A", A1, "MFR; DEC L1212")
    r.cons("F2 7.5 A holds", 1.10 * 7.5, "s13_f2_75_hold", "s43_75_hold", "A", A1, "DEC L1213")
    r.cons("F2 7.5 A opens (135 %)", 1.35 * 7.5, "s13_f2_75_open", "s43_75_135", "A", A1, "DEC L1213")
    r.cons("F2 10 A holds", 1.10 * 10, "s13_f2_10_hold", "s43_10_hold", "A", A1, "DEC L1213")
    r.cmp("F2 10 A opens 13.5 A (135 %)", 1.35 * 10, "s13_f2_10_open", "A", A1, "DEC L1213")
    r.cons("F2 10 A, 160 %", 1.60 * 10, "s13_f2_10_160", "s43_10_160", "A", A1, "DEC L1213")
    r.cmp("UV copper rise the 4.2 mm fills are sized for", 10.0, "s13_cu_rise", "C", T1, "DEC L1214")
    r.cons("jacks over rating, 7.5 A fuse, up to", 1.35 * 7.5, "s13_jk_75", "s43_75_135", "A", A1, "DEC L1215")
    r.cmp("jacks over rating, 10 A fuse, up to", 1.35 * 10, "s13_jk_10", "A", A1, "DEC L1215")
    r.cons("TOP for 25 kHz", D("F_PWM_CLK") / 25e3 - 1, "s13_top", "s45_top_25k", "counts", A1, "DEC L1217")
    r.cons("DUTY_MIN time", D("DUTY_MIN") / D("F_PWM_CLK"), "s13_dmin_t", "s61_dmin_t", "s", A1, "DEC L1218")


def s19_quoted_facts(r):
    r.section(19, "Datasheet figures as decisions.md quotes them, against the copies in sources/")
    E = EXACT
    for i, nm in enumerate(("lo", "ty", "hi")):
        r.cmp(f"LM74502 V(OVR) {nm}", LM_VOVR[i], f"q_ovr_{nm}", "V", E, "LM74502 6.5")
    for i, nm in enumerate(("lo", "ty", "hi")):
        r.cmp(f"LM74502 V(OVF) {nm}", LM_VOVF[i], f"q_ovf_{nm}", "V", E, "LM74502 6.5")
    r.cmp("LM74502 I(OV) max", LM_IOV[2], "q_iov", "A", E, "LM74502 6.5")
    for i, nm in enumerate(("lo", "ty", "hi")):
        r.cmp(f"LM74502 I(GATE) {nm}", LM_IGATE[i], f"q_ig_{nm}", "A", E, "LM74502 6.5")
    r.cmp("LM74502 charge pump current min", LM_ICP[0], "q_icp_lo", "A", E, "LM74502 6.5")
    r.cmp("LM74502 charge pump current max", LM_ICP[2], "q_icp_hi", "A", E, "LM74502 6.5")
    r.cmp("LM74502 reverse leakage typ", LM_IREV[0], "q_irev_lo", "A", E, "LM74502 6.5")
    r.cmp("LM74502 reverse leakage max", LM_IREV[1], "q_irev_hi", "A", E, "LM74502 6.5")
    r.cmp("LM74502 IQ typ", LM_IQ, "q_iq", "A", E, "LM74502 6.5")
    r.cmp("LM74502 charge pump turn-off max", LM_CP_OFF_MAX, "q_cp_off", "V", E, "LM74502 6.5")
    r.cmp("LM74502 charge pump turn-on min", LM_CP_ON_MIN, "q_cp_on", "V", E, "LM74502 6.5")
    r.cmp("UCC27524A ROH max (D)", UCC_ROH, "q_roh", "ohm", E, "UCC27524A 5.5")
    r.cmp("UCC27524A ROL max (D)", UCC_ROL, "q_rol", "ohm", E, "UCC27524A 5.5")
    r.cmp("UCC27524A VON min", UCC_VON[0], "q_von_lo", "V", E, "UCC27524A 5.5")
    r.cmp("UCC27524A VON max", UCC_VON[1], "q_von_hi", "V", E, "UCC27524A 5.5")
    r.cmp("UCC27524A propagation delay max", UCC_TD, "q_td", "s", E, "UCC27524A 5.6")
    r.cmp("UCC27524A VIN_H max (D)", UCC_VINH, "q_vinh", "V", E, "UCC27524A 5.5")
    r.cmp("UCC27524A VIN_L min (D)", UCC_VINL, "q_vinl", "V", E, "UCC27524A 5.5")
    r.cmp("UCC27524A RthJA (D)", UCC_RTH, "q_ucc_rth", "C/W", E, "UCC27524A 5.4")
    r.cmp("AHCT125 VIH", AHCT_VIH, "q_ahct_vih", "V", E, "AHCT125")
    r.cmp("AHCT125 VOH at -8 mA", AHCT_VOH_8MA, "q_ahct_voh", "V", E, "AHCT125")
    r.cmp("AHCT125 II", AHCT_II, "q_ahct_ii", "A", E, "AHCT125")
    r.cmp("AHCT125 delta ICC", AHCT_DICC, "q_ahct_dicc", "A", E, "AHCT125")
    r.cmp("1N5819 VF at 0.1 A", D5819_VF[0][1], "q_5819_vf01", "V", E, "1N5819")
    r.cmp("1N5819 VF at 1 A", D5819_VF[1][1], "q_5819_vf1", "V", E, "1N5819")
    r.cmp("1N5819 IR at 25 C", D5819_IR[0][1], "q_5819_ir25", "A", E, "1N5819")
    r.cmp("1N5819 IR at 100 C", D5819_IR[1][1], "q_5819_ir100", "A", E, "1N5819")
    r.cmp("1N4148 IR at 25 C", D4148_IR25, "q_4148_ir25", "A", E, "1N4148")
    r.cmp("1N4148 IR at 150 C", D4148_IR150, "q_4148_ir150", "A", E, "1N4148")
    r.cmp("BAT85 VF at 1 mA", BAT85_VF[0][1], "q_bat_vf1", "V", E, "BAT85")
    r.cmp("BAT85 VF at 10 mA", BAT85_VF[1][1], "q_bat_vf10", "V", E, "BAT85")
    r.cmp("BAT85 IR at 25 V", BAT85_IR, "q_bat_ir", "A", E, "BAT85")
    r.cmp("SB560 VF at 5 A", SB560_VF5, "q_sb_vf", "V", E, "SB560")
    r.cmp("SB560 IFSM", SB560_IFSM, "q_sb_ifsm", "A", E, "SB560")
    r.cmp("SB560 RthJA", SB560_RTH, "q_sb_rth", "C/W", E, "SB560")
    for kk, key in (("hold23", "q_f1_h23"), ("hold50", "q_f1_h50"), ("hold60", "q_f1_h60"), ("trip", "q_f1_trip"), ("r1max", "q_f1_r"), ("t_t", "q_f1_t"), ("i_t", "q_f1_it")):
        r.cmp(f"MF-R300 {kk}", MFR300[kk], key, "", E, "MFR")
    for kk, key in (("hold23", "q_f3_h23"), ("hold50", "q_f3_h50"), ("hold60", "q_f3_h60"), ("trip", "q_f3_trip"), ("t_t", "q_f3_t"), ("i_t", "q_f3_it"), ("r1max", "q_f3_r")):
        r.cmp(f"MF-R185 {kk}", MFR185[kk], key, "", E, "MFR")
    r.cmp("OKI input minimum", OKI_VIN_MIN, "q_oki_vin", "V", E, "OKI")
    r.cmp("OKI output min", OKI_VOUT[0], "q_oki_vlo", "V", E, "OKI")
    r.cmp("OKI output max", OKI_VOUT[1], "q_oki_vhi", "V", E, "OKI")
    r.cmp("OKI current limit inception min", OKI_ILIM_MIN, "q_oki_ilim", "A", E, "OKI")
    r.cmp("OKI maximum capacitive load (ESR >= 0.01 ohm)", OKI_CMAX, "q_oki_cmax", "F", E, "OKI")
    r.cmp("OKI efficiency at Vin nominal", OKI_EFF * 100, "q_oki_eff", "%", E, "OKI")
    r.cmp("GST18A09 tolerance", GST_TOL * 100, "q_gst_tol", "%", E, "GST18A")
    r.cmp("GST18A09 ripple", GST_RIPPLE, "q_gst_rip", "V", E, "GST18A")
    r.cmp("GST18A over-voltage clamp, high end", GST_OVP[1] * 100, "q_gst_ovp_hi", "%", E, "GST18A")
    r.cmp("GST18A overload, high end", GST_OVL[1] * 100, "q_gst_ovl_hi", "%", E, "GST18A")
    r.cmp("PN 3091 tolerance", PN3091_TOL * 100, "q_pn_tol", "%", E, "PN3091")
    r.cmp("PN 3091 over-current shut-off", PN3091_OCP, "q_pn_ocp", "A", E, "PN3091")
    r.cmp("LD1117 SOT-223 RthJA", LD1117_RTH, "q_ld_rth", "C/W", E, "LD1117")
    r.cmp("ATmega2560 VIL (x VCC)", AVR_VIL, "q_avr_vil", "x", E, "M2560")
    r.cmp("ATmega2560 VIH (x VCC)", AVR_VIH, "q_avr_vih", "x", E, "M2560")
    r.cmp("ATmega2560 VOL at 20 mA", AVR_VOL20, "q_avr_vol", "V", E, "M2560")
    r.cmp("ATmega2560 DC current per pin", AVR_IPIN, "q_avr_ipin", "A", E, "M2560")
    r.cmp("VS1000 VOH (x IOVDD)", VS_VOH, "q_vs_voh", "x", E, "VS1000")
    r.cmp("VS1000 VIL (x IOVDD)", VS_VIL, "q_vs_vil", "x", E, "VS1000")
    r.cmp("VS1000 IOVDD max", VS_IOVDD_MAX, "q_vs_iovdd", "V", E, "VS1000")
    r.cmp("WS2812B VDD max", WS_VDD_MAX, "q_ws_vdd", "V", E, "WS2812B")
    r.cmp("WS2812B VIH (x VDD)", WS_VIH, "q_ws_vih", "x", E, "WS2812B")
    r.cmp("ATO 7.5 A cold resistance", ATO_R[7.5], "q_ato_r75", "ohm", E, "ATO")
    r.cmp("ATO 7.5 A I2t", ATO_I2T[7.5], "q_ato_i2t75", "A2s", E, "ATO")
    r.cmp("ATO 10 A cold resistance", ATO_R[10], "q_ato_r10", "ohm", E, "ATO")
    r.cmp("ATO 10 A I2t", ATO_I2T[10], "q_ato_i2t10", "A2s", E, "ATO")
    r.cmp("ATO 135 %: min opening time", ATO_OPEN[135][0], "q_ato_135_lo", "s", E, "ATO")
    r.cmp("ATO 135 %: max", ATO_OPEN[135][1], "q_ato_135_hi", "s", E, "ATO")
    r.cmp("ATO 200 %: min", ATO_OPEN[200][0], "q_ato_200_lo", "s", E, "ATO")
    r.cmp("ATO 200 %: max", ATO_OPEN[200][1], "q_ato_200_hi", "s", E, "ATO")
    r.cmp("ATO 350 %: min", ATO_OPEN[350][0], "q_ato_350_lo", "s", E, "ATO")
    r.cmp("ATO 350 %: max", ATO_OPEN[350][1], "q_ato_350_hi", "s", E, "ATO")
    r.cmp("ATO 110 %: carries at least", ATO_OPEN[110][0], "q_ato_110", "s", E, "ATO")
    r.note("Not checkable here (sheet not in sources/): NTMFS5C628NL, NTMFS4C08N, LM2937, LM2940, ATOF 287 derating table and its 160 % row, SMBJ28CA, Panasonic FR, GlobTek jacks and thermal note, Same Sky jacks and plugs (PDFs in dl1/ not parsed), Keystone 3557-2, Nichicon UHE.")


SECTIONS = (s01_setup_window, s02_uv_window, s03_fridge_window, s04_inrush, s05_setup_feed, s06_backfeed, s07_budgets,
            s08_fuses, s09_copper, s10_uv_fets, s11_small_fets, s12_d4_bulk, s13_pwm, s14_min_duty, s15_logic,
            s16_misplug, s17_coupling, s18_limits, s19_quoted_facts)


def run_all(doc, quiet=False):
    r = Run(doc, quiet)
    for fn in SECTIONS:
        fn(r)
    return r


# =============================================================================
# 7. PLANTED FAULTS: one document figure altered per run; each must make a passing line FAIL
# =============================================================================
PLANTED = [
    ("2.2 SETUP trip min written 0.3 V high (13.98 -> 14.28 V)", {"s22_trip_min": _("14.28")}),
    ("4.5 Q5 Tj at 13.5 A in 60 C air written 10 C low (107 -> 97 C)", {"s45_q5_t135_60": _("97")}),
    ("R1 fitted as 100k instead of 113k (part value swapped)", {"R1": _("100", k)}),
    ("5.2 fridge release min written 0.3 V low (27.45 -> 27.15 V)", {"s52_rel_min": _("27.15")}),
    ("C32 (SETUP Cdvdt) fitted as 33 nF instead of 22 nF", {"C32": _("33", n)}),
    ("4.7 C15-C17 share at 13.5 A written 78 % instead of 88 %", {"s47_pct_135": _("78")}),
    ("2.3 VIN_PROT written 8.47 V instead of 8.27 V", {"s23_vin_prot": _("8.47")}),
    ("4.3 copper width for 13.5 A, two layers, 10 C rise written 3.2 mm", {"s43_w10_135_2": _("3.2")}),
    ("6 Timer4 TOP written 799 instead of 639", {"TOP": _("799")}),
    ("R28 fitted as 220k instead of 470k (part value swapped)", {"R28": _("220", k)}),
    ("3.2 VIN_PROT total written 1.680 A instead of 1.780 A", {"s32_total": _("1.680")}),
    ("13 limit row: Q5 estimate at 13.5 A written 117 C instead of 107 C", {"s13_q5_135": _("117")}),
    ("4.7 D4 Tj at 13.5 A in 60 C air written 68 C (the 50 C figure) instead of 78 C", {"s47_t60_135": _("68")}),
]


def planted_run(base):
    say_lines = []
    base_status = {r["id"]: r for r in base.rows}
    results = []
    for i, (text, alter) in enumerate(PLANTED, 1):
        d2 = dict(DOC)
        d2.update(alter)
        rr = run_all(d2, quiet=True)
        flipped = [x["id"] for x in rr.rows if x["kind"] == "gate" and x["status"] == "FAIL"
                   and base_status.get(x["id"], {}).get("status") == "PASS" and base_status[x["id"]]["qty"][:25] == x["qty"][:25]]
        results.append(dict(n=i, text=text, keys=", ".join(sorted(alter)), flipped=flipped, caught=bool(flipped)))
        shown = ", ".join(flipped[:10]) + (f" and {len(flipped) - 10} more" if len(flipped) > 10 else "")
        say_lines.append(f"[{'CAUGHT' if flipped else 'MISSED':<6}] P{i:02d} {text} ({', '.join(sorted(alter))}) | "
                         + (f"{len(flipped)} passing line(s) now FAIL: {shown}" if flipped else "NO passing line noticed it"))
    return results, say_lines


# =============================================================================
# 8. REPORT
# =============================================================================
ASSUMPTIONS = [
    "The over-voltage pin's leakage (12/50/110 nA) is taken as flowing into the pin, so it raises the input voltage at which the pin trips; the minimum trip and release use the 12 nA minimum (the document uses none there; the effect is 1.3 mV).",
    "Rds(on) against temperature: straight lines through the document's Fig. 5 readings, extended above 125 C with the 100-125 C slope (not stated anywhere). The 13.5 A double fault and the minimum-pad case depend on that extension, so those lines carry a +/-10 C band.",
    "U11 dissipation is (Vin - 7.6 V) x Iout + Vin x Iground in every row (7.6 V is the lowest output, the worst case), with Iout = Mega + 5 mA (U7 bound) + R42 at 8.4 V.",
    "Gate charge between 4.5 V and 10 V is the straight line through 24 nC and 52 nC that the document states; the gate-drive power is taken at 8.4 V.",
    "The minimum-duty model charges the gate in three stages (4 nF to the plateau, 4.5 nC on it, 5.09 nF above it). Q8 uses the 2.4 V plateau that section 4.4 picks for Q8; Q5 the 2.6-2.8 V of section 6.1.",
    "Crss(V) is a power law c0/(1+V/Vj)^m fitted to the three figures the document quotes (500 pF at 0 V, 28 pF at 25 V, 2.9 nC from 0 to 26.4 V). Fig. 7 itself is not in sources/.",
    "The 25 kHz ripple split uses the document's own model (cable 1 uH and 42 mOhm, bulk 3 mF and 6 mOhm) with 4001 harmonics of the 8 A square current.",
    "Body-diode drop for the 'about' figures of section 11 rows 18, 19 and 23 is 0.7 V (the document's 23.3 V = 24 V - 0.7 V); not stated anywhere.",
    "IPC-2221: 1 oz copper = 1.378 mil.",
    "1N4148 VF at 33 uA: 0.43 V at 28 uA (Fig. 2, as the document reads it) plus an ideality of 2 times 25.7 mV per e-fold of current.",
    "BAT85 VF between its 1 mA and 10 mA maximums: straight line in log(current).",
    "Section 11 row 41's 59 mJ is checked at the nominal 24 V (it reproduces only there); the row's own 26.4 V figure is shown as information.",
]

CANNOT = [
    "Datasheets not in sources/ (decisions.md quotes them; nothing here confirms the quotes): NTMFS5C628NL (Rds(on), Fig. 3, 5, 7, 11, 13, gate charge, capacitances), NTMFS4C08N, LM2937 and LM2940, the Littelfuse ATOF 287 derating table and its 160 % row, SMBJ28CA, Panasonic FR, GlobTek jacks and their thermal note, Keystone 3557-2, Nichicon UHE1H221MPD. The Same Sky PDFs in dl1/ were not parsed (no PDF tools in the standard library).",
    "Q3's re-plug energy (40-89 mJ, 164-204 W, 0.24-0.45 ms) comes from a transient model of the source, cable, gate and a square-law FET that this file does not rebuild.",
    "C22's 0.41 A share of the fridge ripple: the fridge cable and C22's ESR are not stated, so the split cannot be rebuilt.",
    "Q8's Coss loss (18 mW): the energy-equivalent Coss at 27 V is not stated; the totals that include it use the document's 18 mW.",
    "The ring cap's 0.22 A typical (section 3.2) comes from B.5's code, not read here. Cost and stock figures (section 15b) are not numbers to recompute.",
    "The rev 1 and rev 2 history figures for the CSD18536KCS/CSD18532KCS (sections 4.4, 6.1 middle column) are history and were not rechecked.",
    "Anything in time beyond the two small models: real switching edges, ringing, plug-in transients, the supplies' own behaviour, the reel's real current, real copper temperatures. The simulation step and the bench decide those.",
]


def summary(base, planted):
    g = [x for x in base.rows if x["kind"] == "gate"]
    fails = [x for x in g if x["status"] == "FAIL"]
    info = [x for x in base.rows if x["kind"] == "info"]
    ok = not fails
    txt = (f"SUMMARY: {len(base.rows)} lines = {len(g)} gated checks ({len(g) - len(fails)} PASS, {len(fails)} FAIL) "
           f"+ {len(info)} information lines. ")
    if planted is None:
        txt += "Planted faults: skipped. "
    else:
        caught = sum(1 for p in planted if p["caught"])
        ok = ok and caught == len(planted)
        txt += f"Planted faults: {len(planted)} altered figures, {caught} caught. "
    txt += f"RESULT: {'ALL GATED CHECKS PASS' if not fails else 'SOME GATED CHECKS FAIL'} (exit code {0 if ok else 1})."
    return ok, txt, fails, info


def write_results(path, base, line, fails, info, planted):
    import datetime

    def cell(t):
        return str(t).replace("|", "/")
    L = []
    L.append("# Numeric design checks: results (carrier board revision B.6, decisions.md revision 3, with the 3.1 and 3.2 edits)")
    L.append("")
    L.append(f"Written by `test_numbers.py --write-results` on {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} with Python {sys.version.split()[0]}. "
             "Every table and list below is the output of that run, unedited.")
    L.append("")
    L.append("**An independent second calculation.** Each figure decisions.md prints is worked out again from FACTS.md and the datasheet copies in "
             "b6/design/sources/, with formulas written for this file (the circuit helper's scripts in sources/b6calc*/ were not opened), and compared with the printed figure. "
             "It is not a circuit simulation.")
    L.append("")
    L.append("Run it again with `python3 -I b6/tests/numbers/test_numbers.py` (exit code 0 only if every gated line passes and every planted fault is caught).")
    L.append("")
    L.append("- `PASS` / `FAIL`: gated. My value against the document's figure within the band, or a claim the document makes (\"X < Y\") tested with my value. "
             "Lines that repeat a figure (sections 6, 11, 13 of decisions.md) also FAIL if the repeat differs from the section it cites.")
    L.append("- `INFO`: not gated: the figure rests on something neither the facts nor the document state.")
    L.append("- Band = max(the line's stated band, one unit in the last digit decisions.md printed). Stated bands: 1 % arithmetic; +/-0.01 V margins; 2 % table "
             "interpolation; 3 % IPC-2221; 5 % ripple harmonic sum; 10 % gate charge; 20 % where the document says 'about'; +/-1 C arithmetic temperatures, +/-2 C through "
             "k(Tj), +/-10 C where k(Tj) is extrapolated above 125 C; +/-5 ns minimum-duty table; +/-0.1 V Crss coupling. Exact for quoted datasheet figures (section 19).")
    L.append("- `(pick)` after a quantity: it rests on a decisions.md [pick] or 'not stated' figure, used as the document states it. `QUOTED` in the source: a datasheet "
             "figure decisions.md quotes from a sheet that is not in sources/.")
    L.append("- The document figure's key (in brackets) is the name in the script's DOC table; decisions.md line numbers are in the Source column.")
    L.append("")
    L.append("## Summary")
    L.append("")
    L.append(line)
    L.append("")
    L.append("### FAIL")
    L.append("")
    if fails:
        for x in fails:
            L.append(f"- {x['id']} {x['qty']}: mine {eng(x['mine'], x['unit'])} against {x['doc_txt']}" + (f", band {x['band_txt']}, deviation {x['dev_txt']}" if x['band_txt'] else "")
                     + (f". {x['note']}" if x['note'] else ""))
    else:
        L.append("None.")
    L.append("")
    L.append("### Planted faults")
    L.append("")
    if planted is None:
        L.append("Skipped in this run (`--no-planted`).")
    else:
        L.append("Each run alters one figure in an in-memory copy of the document's figures and repeats every check. Caught = at least one line that passes in the real run then FAILS.")
        L.append("")
        L.append("| # | Altered figure | Key | Caught | Lines that then fail |")
        L.append("|---|---|---|---|---|")
        for pz in planted:
            shown = ", ".join(pz["flipped"][:12]) + (f" and {len(pz['flipped']) - 12} more" if len(pz["flipped"]) > 12 else "")
            L.append(f"| P{pz['n']:02d} | {cell(pz['text'])} | {pz['keys']} | {'yes' if pz['caught'] else 'NO'} | {shown} |")
    L.append("")
    L.append("## The checks, section by section")
    for sec in base.sections:
        L.append("")
        L.append(f"### {sec['num']}. {sec['title']}")
        L.append("")
        L.append("| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |")
        L.append("|---|---|---|---|---|---|---|---|")
        for x in sec["rows"]:
            dtxt = x["doc_txt"] + (f" ({x['band_txt']})" if x["band_txt"] else "")
            L.append(f"| {x['id']} | {cell(x['qty'])} | {eng(x['mine'], x['unit'])} | {cell(dtxt)} | {cell(x['dev_txt'])} | {x['status']} | {cell(x['src'])} | {cell(x['note'])} |")
        if sec["lines"]:
            L.append("")
            L.extend(f"- {cell(t)}" for t in sec["lines"])
    L.append("")
    L.append("## Assumptions made here (not stated by the facts or the document)")
    L.append("")
    L.extend(f"{i}. {a}" for i, a in enumerate(ASSUMPTIONS, 1))
    L.append("")
    L.append("## What this file could not check")
    L.append("")
    L.extend(f"- {c}" for c in CANNOT)
    L.append("")
    L.append("## Where the figures come from")
    L.append("")
    L.extend(f"- **{kk}**: {vv}" for kk, vv in SOURCES.items())
    L.append("")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))


def main(argv):
    print("Carrier board B.6: independent second calculation of decisions.md revision 3. Not a circuit simulation.")
    print("Line format: [status] number quantity | mine | doc [key] | band | dev | src | note")
    base = run_all(DOC)
    planted = None
    if "--no-planted" not in argv:
        planted, lines = planted_run(base)
        print("")
        print("== Planted faults: one document figure altered per run ==")
        for ln in lines:
            print(ln)
    ok, line, fails, info = summary(base, planted)
    print("")
    print(line)
    if "--write-results" in argv:
        path = os.path.join(HERE, "RESULTS.md")
        write_results(path, base, line, fails, info, planted)
        print("wrote " + path)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
