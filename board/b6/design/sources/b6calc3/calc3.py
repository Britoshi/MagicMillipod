# B.6 decisions.md revision 3: every new sum. Run: python3 calc3.py
# Sources: onsemi NTMFS5C628NL (Rev 3, Jan 2026), onsemi NTMFS4C08N (same SO-8FL case 488AA), Littelfuse ATOF 287 (09/27/2024),
# Vishay SB520-SB560, Panasonic FR-A sheet, TI LM74502, TI UCC27524A, Bourns MF-R, Waveform PN 3091. Figures as quoted in decisions.md.
import math

def hdr(s): print("\n=== " + s)

def interp(x, pts):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1: return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[0][1] if x < pts[0][0] else pts[-1][1]

def loginterp(x, pts):  # log-log interpolation
    lp = [(math.log10(a), math.log10(b)) for a, b in pts]
    return 10 ** interp(math.log10(x), lp)

# ---------------------------------------------------------------- A. NTMFS5C628NL figures
R10 = 2.4e-3              # max at VGS 10 V, 25 C, ID 50 A [fact]
K_DRIVE_76 = 1.1          # Fig. 3: about 1.1 x the 10 V figure at 7.6 V gate drive (rev 2 reading)
KT = [(25, 1.0), (50, 1.1), (75, 1.23), (100, 1.38), (125, 1.55), (150, 1.77), (175, 2.0)]   # Fig. 5, read (rev 2)
def k(T): return interp(T, KT)
QGD, QGS, QGTH = 4.5e-9, 12e-9, 6.0e-9      # at 50 A, 48 V [fact]
QSW = QGD + (QGS - QGTH)                    # 10.5 nC
RG_INT = 2.0                                # internal gate resistance not stated; 2 ohm taken (as rev 2)
ROH, ROL, RGATE = 7.5, 1.0, 10.0            # UCC27524A max ROH/ROL [fact], R9 = R14 = 10 ohm
CRSS = [(0, 500e-12), (5, 150e-12), (10, 100e-12), (20, 40e-12), (25, 28e-12), (30, 20e-12)]   # Fig. 7 read (rev 2)
def crss(v):
    for (a, ca), (b, cb) in zip(CRSS, CRSS[1:]):
        if a <= v <= b: return math.exp(math.log(ca) + (math.log(cb) - math.log(ca)) * (v - a) / (b - a))
    return CRSS[-1][1]
ZJC = [(1e-6, 0.009), (1e-5, 0.025), (1e-4, 0.07), (2e-4, 0.11), (5e-4, 0.18), (1e-3, 0.25), (1e-2, 0.7), (4.5e-2, 1.1), (0.1, 1.3), (1, 1.3)]  # Fig. 13 single pulse, read
def zjc(t): return loginterp(t, ZJC)

hdr("A. Thermal anchors (SO-8FL / DFN5 5x6, case 488AA)")
print("NTMFS5C628NL: RthJA 40 C/W on 650 mm2 of 2 oz [fact]; RthJC 1.3 C/W [fact]")
print("NTMFS4C08N (same case): RthJA 49.8 C/W on 1 in2 (645 mm2) of 1 oz; 164.6 C/W on the minimum recommended pad; RthJC 4.9 C/W [fact]")
print("Taken for Q3-Q5: 50 C/W on 645 mm2 of 1 oz on the top layer (the 49.8 C/W anchor; this part's RthJC is 3.6 C/W lower, kept as margin);"
      " the matching bottom-layer copper and thermal vias are not credited")
RTH_PAD = 50.0
RTH_MIN = 164.6

# ---------------------------------------------------------------- B. Q3, Q4, Q5 heat
hdr("B. Q3/Q4 (DC) and Q5 (25 kHz) at 8, 10.1 and 13.5 A continuous")
VSW = 12.24 + 0.6           # switched voltage: supply max + D4
F = 25e3
def q5_edges(Vdd, Vpl_on=2.8, Vpl_off=2.0):
    # turn-on slowed by a high plateau, turn-off slowed by a low one: plateau 2.0-2.8 V taken over parts and temperature
    ton = QSW / ((Vdd - Vpl_on) / (ROH + RGATE + RG_INT))
    toff = QSW / (Vpl_off / (ROL + RGATE + RG_INT))
    return ton, toff
COSS_E = 2.5e-9             # energy-equivalent Coss at 12 V taken (1700 pF at 25 V [fact]; larger at lower VDS)
def q5_psw(I, Vdd=7.6, f=F):
    ton, toff = q5_edges(Vdd)
    return 0.5 * VSW * I * (ton + toff) * f + 0.5 * COSS_E * VSW ** 2 * f
def tj_iter(I, R, Ta, Rth, Pextra=0.0):
    T = Ta + 10
    for _ in range(200):
        Pc = I * I * R * k(T); P = Pc + Pextra; T = Ta + Rth * P
        if T > 400: return float('inf'), P, Pc
    return T, P, Pc
ton, toff = q5_edges(7.6)
ton84, toff84 = q5_edges(8.4)
print(f"Q5 edges (Qsw {QSW*1e9:.1f} nC): VDD 7.6 V t_on {ton*1e9:.0f} ns, t_off {toff*1e9:.0f} ns; VDD 8.4 V t_on {ton84*1e9:.0f} ns, t_off {toff84*1e9:.0f} ns")
res = {}
for I in (8.0, 10.1, 13.5):
    for Ta in (50, 60):
        for Rth, lab in ((RTH_PAD, "645 mm2 1 oz"), (40.0, "650 mm2 2 oz"), (RTH_MIN, "min pad")):
            T34, P34, _ = tj_iter(I, R10, Ta, Rth)
            Psw = q5_psw(I)
            T5, P5, Pc5 = tj_iter(I, R10 * K_DRIVE_76, Ta, Rth, Psw)
            res[(I, Ta, lab)] = (T34, P34, T5, P5, Psw)
            print(f"{I:5.1f} A, {Ta} C air, {lab:13s}: Q3/Q4 {P34:.2f} W -> Tj {T34:.0f} C;  Q5 {Pc5:.2f} W cond + {Psw:.2f} W sw = {P5:.2f} W -> Tj {T5:.0f} C")
# required RthJA for Tj <= 125 C at 13.5 A, 60 C air (and with a +10 C local board rise)
for extra, lab in ((0, ""), (10, " with +10 C local board rise")):
    Ta = 60 + extra
    P34 = 13.5 ** 2 * R10 * k(125); P5 = 13.5 ** 2 * R10 * K_DRIVE_76 * k(125) + q5_psw(13.5)
    print(f"Tj <= 125 C at 13.5 A, {Ta} C{lab}: Q3/Q4 need RthJA <= {(125-Ta)/P34:.0f} C/W ({P34:.2f} W), Q5 <= {(125-Ta)/P5:.0f} C/W ({P5:.2f} W)")
for I in (8.0, 10.1, 13.5):
    T34, P34, _ = tj_iter(I, R10, 70, RTH_PAD); T5, P5, _ = tj_iter(I, R10 * K_DRIVE_76, 70, RTH_PAD, q5_psw(I))
    print(f"sensitivity, {I} A, 60 C air + 10 C local board rise (70 C), 645 mm2: Q3/Q4 {T34:.0f} C, Q5 {T5:.0f} C")
tot = 2 * res[(13.5, 60, "645 mm2 1 oz")][1] + res[(13.5, 60, "645 mm2 1 oz")][3]
print(f"three FETs together at 13.5 A, 60 C air: {tot:.2f} W")

# ---------------------------------------------------------------- C. Q5 at 8 A by frequency
hdr("C. Q5 (NTMFS5C628NL) at 8 A by frequency, 645 mm2 1 oz (50 C/W), VDD 7.6 V")
for f in (1e3, 2e3, 4e3, 25e3):
    Psw = q5_psw(8, f=f)
    T50, P50, Pc = tj_iter(8, R10 * K_DRIVE_76, 50, RTH_PAD, Psw)
    T60, _, _ = tj_iter(8, R10 * K_DRIVE_76, 60, RTH_PAD, Psw)
    gd = 42e-9 * 8.4 * f
    print(f"{f/1e3:g} kHz: switching {Psw*1e3:.0f} mW, conduction {Pc*1e3:.0f} mW, Tj {T50:.1f} C (50 C air), {T60:.1f} C (60 C air); gate drive {gd*1e3:.1f} mW")

# ---------------------------------------------------------------- D. drain overshoot
hdr("D. Q5 drain overshoot (20 nH loop, not stated)")
def d4_vf(i): return 0.45 + 0.04 * i      # straight line through VF max 0.65 V at 5 A [fact]; above 5 A not stated
for I in (8.0, 10.1, 13.5):
    Ioff_fast = 2.8 / (ROL + RGATE + RG_INT)          # fastest current fall: high plateau
    tfall = (QGS - QGTH) / Ioff_fast                  # current falls while VGS goes plateau -> threshold
    Vos = 12.24 + d4_vf(I) + 20e-9 * I / tfall
    print(f"{I} A: current fall {tfall*1e9:.0f} ns, L di/dt {20e-9*I/tfall:.1f} V, D4 VF {d4_vf(I):.2f} V -> drain peak {Vos:.1f} V (limit 40 V)")

# ---------------------------------------------------------------- E. D4
hdr("E. D4 (SB560) freewheel at 25 kHz, 5 uH lead (not stated), RthJA 25 C/W (9.5 mm leads) [fact]")
for I in (6.0, 8.0, 10.1, 13.5):
    T = 5e-6 * I / 12.6
    E = 0.45 * I * T / 2 + 0.04 * I * I * T / 3
    P = E * 25e3; Iavg = 0.5 * I * T * 25e3
    print(f"{I} A: decay {T*1e6:.1f} us, average {Iavg:.2f} A, loss {P:.2f} W, Tj {50+25*P:.0f} C (50 C air) / {60+25*P:.0f} C (60 C air)")

# ---------------------------------------------------------------- F. bulk capacitors
hdr("F. C15-C17 (EEU-FR1V102) ripple, D = 0.5, all 25 kHz ripple in the bulk capacitors")
rating = 2.6 * 0.98
print(f"rating 2.6 A rms (100 kHz, 105 C) x 0.98 (10 kHz factor, 390-1000 uF; 25 kHz lies between 10 k and 100 k) = {rating:.2f} A")
for I in (6.0, 8.0, 10.1, 13.5):
    tot = I * 0.5; each = tot / 3
    print(f"{I} A: {tot:.2f} A rms total, {each:.2f} A each = {each/rating*100:.0f} % of {rating:.2f} A")

# ---------------------------------------------------------------- G. UV guard with NTMFS: VCAP, first plug-in, re-plug
hdr("G. UV guard Q3/Q4 = NTMFS5C628NL")
print(f"VCAP: C12 0.47 uF against 10 x 2 x 3.6 nF = {10*2*3.6:.0f} nF: met")
Cout = 3e-3
for ig in (40e-6, 60e-6, 77e-6):
    I = ig * Cout / 220e-9; t = 12.24 * 220e-9 / ig
    print(f"first plug-in, I_GATE {ig*1e6:.0f} uA: inrush {I:.2f} A, ramp {t*1e3:.0f} ms; Q3 energy 0.5 C V^2 = {0.5*Cout*12.24**2:.2f} J, peak power {12.24*I:.1f} W")
Ppk = 12.24 * 60e-6 * Cout / 220e-9
print(f"first plug-in, junction over case: peak {Ppk:.1f} W x ZthJC(45 ms) {zjc(0.045):.2f} C/W = {Ppk*zjc(0.045):.0f} C (case rise [sim])")
# re-plug model: dv/dt capacitor still charged (D17 off); gate charged by I_GATE; Q3 a square-law FET; source 12.24 V behind R and L
def replug(ig, Vt, R=0.084, L=1e-6, C11=1e-6, dt=2e-9, Vs=12.24):
    Kf = 50.0 / (3.0 - Vt) ** 2      # 50 A at the 3.0 V plateau [fact], square law
    Cgs_tot = 2 * 3.4e-9 + 500e-12   # Q3 + Q4 gate-source, plus Q4's Cgd (Q4 VDS ~ 0, moves with VGS)
    Vd = 0.0; Iin = 0.0; Vo = 0.0; Vgs = 0.0; E = 0.0; Ppk = 0.0; t = 0.0; tp = []
    while t < 4e-3:
        vds = max(Vd - Vo, 0.0); vov = Vgs - Vt
        if vov <= 0: Id = 0.0
        elif vds >= vov: Id = Kf * vov * vov
        else: Id = Kf * (2 * vov * vds - vds * vds)
        cgd = crss(vds)
        dVo = Id / Cout * dt
        dIin = (Vs - R * Iin - Vd) / L * dt
        dVd = (Iin - Id) / C11 * dt
        dVgs = (ig * dt - cgd * (dVo - dVd)) / (Cgs_tot + cgd)
        if Vgs + dVgs > 11.0: dVgs = 11.0 - Vgs
        Vo += dVo; Iin += dIin; Vd += dVd; Vgs += dVgs
        P = vds * Id; E += P * dt; Ppk = max(Ppk, P)
        if P > 0: tp.append((t, P))
        t += dt
        if Vo > Vs - 0.05 and t > 1e-4: break
    # duration holding 90 % of the energy
    acc = 0.0; t10 = t90 = None
    for tt, P in tp:
        acc += P * dt
        if t10 is None and acc >= 0.05 * E: t10 = tt
        if t90 is None and acc >= 0.95 * E: t90 = tt
    return E, Ppk, (t90 - t10) if t10 is not None and t90 is not None else 0.0, Vgs
print("re-plug (C14 still charged), source 12.24 V behind 84 mOhm and 1 uH (cable, not stated), C_OUT 3 mF from 0 V:")
worst = None
for ig in (40e-6, 77e-6):
    for Vt in (1.2, 2.0):
        E, Ppk, dur, vg = replug(ig, Vt)
        Pav = E / dur if dur > 0 else 0
        dT = Pav * zjc(dur) if dur > 0 else 0
        print(f"  I_GATE {ig*1e6:.0f} uA, Vth {Vt} V: Q3 energy {E*1e3:.0f} mJ over {dur*1e6:.0f} us (90 %), average {Pav:.0f} W, peak {Ppk:.0f} W;"
              f" junction over case {dT:.0f} C (ZthJC {zjc(dur):.3f} C/W)")
        if worst is None or E > worst[0]: worst = (E, Ppk, dur, Pav, dT)
print(f"  worst: {worst[0]*1e3:.0f} mJ, {worst[3]:.0f} W average over {worst[2]*1e6:.0f} us. Fig. 11 at about 13 V: 500 us line about 66 A (about 860 W) at Tc 25 C (rev 2 reading)")
print(f"  bound 0.5 C V^2 = {0.5*Cout*12.24**2:.2f} J; if all of it fell on Q3 within 250 us: {0.5*Cout*12.24**2/250e-6:.0f} W average")

# ---------------------------------------------------------------- H. Q5 drain-to-gate coupling, U7 unpowered, R10 10k
hdr("H. Q5 gate kick through Crss when UV_SW rises with U7 unpowered (R10 = 10k)")
def kick(tau_s, R, V, Cgs=3.6e-9):
    dt = tau_s / 2000; t = 0; vg = 0; vd = 0; pk = 0
    while t < 8 * tau_s + 10 * R * Cgs:
        vd_new = V * (1 - math.exp(-(t + dt) / tau_s)); dvd = vd_new - vd
        c = crss(vd)
        vg += (c * dvd - vg / R * dt) / (Cgs + c)
        vd = vd_new; t += dt; pk = max(pk, vg)
    return pk
for V in (12.24, 23.3):
    row = [f"tau {tau*1e6:g} us: {kick(tau, 10e3, V):.2f} V" for tau in (1e-6, 44e-6, 250e-6, 45e-3 / 5)]
    print(f"step to {V} V -> " + "; ".join(row))
print("VGS(th) min 1.2 V at 25 C, -5 mV/C -> about 1.0 V at 60 C")

# ---------------------------------------------------------------- I. lowest ten steps
hdr("I. Lowest ten 62.5 ns steps: fully-on time for Q5 (NTMFS at 8 A) and Q8 (NTMFS at 1.5 A)")
def simulate(Vdd, Vg_of_Q, Ron, Roff, Qon, n, dt=0.1e-9):
    Q = 0; t = 0; Tg = n * 62.5e-9; fullt = 0
    while True:
        Vg = Vg_of_Q(Q)
        dQ = (Vdd - Vg) / Ron * dt if t < Tg else -Vg / Roff * dt
        Q = max(0, Q + dQ); t += dt
        if Q >= Qon: fullt += dt
        if t > Tg and Q <= 0.5e-9: break
        if t > 5e-6: break
    return fullt
def make_curve(Vpl, Qpl_start, Qpl_len, slope_nc_per_v=5.07e-9):
    def f(Q):
        if Q < Qpl_start: return Vpl * Q / Qpl_start
        if Q < Qpl_start + Qpl_len: return Vpl
        return Vpl + (Q - Qpl_start - Qpl_len) / slope_nc_per_v
    return f, Qpl_start + Qpl_len
# Q5 at 8 A: plateau 2.6 V (between Vth 1.2-2.0 V and the 3.0 V plateau at 50 A); charge to the plateau scaled from 12 nC at 3.0 V; plateau 4.5 nC (the 48 V figure, so long)
cases = [("Q5 8 A, plateau 2.6 V", make_curve(2.6, 12e-9 * 2.6 / 3.0, 4.5e-9)),
         ("Q5 8 A, plateau 2.8 V", make_curve(2.8, 12e-9 * 2.8 / 3.0, 4.5e-9)),
         ("Q8 1.5 A (rev 2 curve)", make_curve(2.4, 7e-9, 4.5e-9, 5.1e-9))]
for name, (fc, Qon) in cases:
    for Vdd in (7.6, 8.4):
        row = [f"{n}:{simulate(Vdd, fc, ROH + RGATE + RG_INT, ROL + RGATE + RG_INT, Qon, n)*1e9:.0f}" for n in range(1, 11)]
        print(f"{name}, VDD {Vdd} V (ns fully on, n = 1..10): " + "  ".join(row))
print(f"strip current through a 5 uH lead: {5e-6*8/12.24*1e6:.1f} us = {5e-6*8/12.24/62.5e-9:.0f} counts to 8 A; {5e-6*6/12.24/62.5e-9:.0f} counts to 6 A")

# ---------------------------------------------------------------- J. F2: 7.5 A or 10 A ATOF
hdr("J. F2 (Littelfuse ATOF 287): 7.5 A or 10 A by the measured reel current")
f75 = [(-40, 8), (0, 7), (20, 7), (65, 6), (85, 5), (110, 5), (125, 4)]
f10 = [(-40, 10), (0, 10), (20, 10), (65, 8), (85, 7), (110, 6), (125, 5)]
for T in (50, 60, 65):
    print(f"max allowed load at {T} C (straight line between table points): 7.5 A part {interp(T, f75):.2f} A; 10 A part {interp(T, f10):.2f} A")
for r, Rc in ((7.5, 10.91e-3), (10.0, 7.70e-3)):
    print(f"{r} A: 110 % {1.1*r:.2f} A (>= 100 h); 135 % {1.35*r:.2f} A (0.75-600 s); 160 % {1.6*r:.1f} A (0.25-50 s); 200 % {2*r:.0f} A (0.15-5 s);"
          f" 13.5 A = {13.5/r*100:.0f} %; cold R {Rc*1e3:.2f} mOhm: {6**2*Rc:.2f} W at 6 A, {8**2*Rc:.2f} W at 8 A, {13.5**2*Rc:.2f} W at 13.5 A (cold figure)")
for I in (8.0, 10.0, 10.1, 13.5):
    print(f"jack/plug contact at {I} A, 30 mOhm max: {I*I*0.03:.1f} W per contact pair; {I/8*100:.0f} % of an 8 A part, {I/10*100:.0f} % of a 10 A part")

# ---------------------------------------------------------------- K. mis-plug numbers (J12 now a 5.5 mm barrel socket)
hdr("K. Mis-plug numbers")
print(f"F4 (MF-R185) at 13.5 A: trips within about {8.7*(9.25/13.5)**2:.1f} s (scaled from 8.7 s at 9.25 A); hold 1.26 A at 60 C, trip 3.7 A (23 C)")
print(f"D8 (SB560) at 13.5 A (VF taken {d4_vf(13.5):.2f} V): {13.5*d4_vf(13.5):.1f} W for that time [sim]; at S24's assumed 1.5 A limit: {1.5*0.5:.2f} W")
print(f"C22 charge at 26.4 V: {0.5*220e-6*26.4**2*1e3:.0f} mJ through Q8's body diode (IS 120 A rated)")
print("UV cut-off window (rev 2, unchanged): trip 13.98-16.82 V, release >= 12.75 V -> S24 back-fed into S12 through the UV guard stops at <= 16.82 V")

# ---------------------------------------------------------------- L. U7 supply with an NTMFS in Q5
hdr("L. U7 supply current")
qg8 = 24e-9 + (8.0 - 4.5) / (10 - 4.5) * (52e-9 - 24e-9)
print(f"NTMFS gate charge at 8 V (straight line between 24 nC at 4.5 V and 52 nC at 10 V) = {qg8*1e9:.0f} nC")
print(f"U7: 1 mA + (Q5 {qg8*1e9:.0f} + Q8 {qg8*1e9:.0f}) nC x 25 kHz = {1+2*qg8*25e3*1e3:.1f} mA (rev 2: 4.3 mA with the CSD18536KCS in Q5)")
print(f"gate-drive power: {2*qg8*8.4*25e3*1e3:.0f} mW in U7 and R9/R14 (rev 2: 27 mW)")
