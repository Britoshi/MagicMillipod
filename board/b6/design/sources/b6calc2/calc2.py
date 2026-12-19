# B.6 decisions.md revision 2: every new sum. Run: python3 calc2.py
import math

def hdr(s): print("\n=== " + s)

# ---------------------------------------------------------------- A. over-voltage windows
# LM74502 (SNOSDE5A table 6.5): OV rising 1.165/1.25/1.333 V, falling 1.063/1.143/1.222 V, I(OV) <= 110 nA
def window(name, Rt, Rb, tol, tc_ppm=100, dT=35):
    t = tol + tc_ppm*1e-6*dT
    kmin = 1 + Rt*(1-t)/(Rb*(1+t)); knom = 1 + Rt/Rb; kmax = 1 + Rt*(1+t)/(Rb*(1-t))
    leak = 110e-9*Rt
    w = dict(kmin=kmin, knom=knom, kmax=kmax,
             trip_min=1.165*kmin, trip_typ=1.25*knom, trip_max=1.333*kmax+leak,
             rel_min=1.063*kmin, rel_typ=1.143*knom, rel_max=1.222*kmax+leak)
    print(f"{name}: {Rt/1e3:g}k/{Rb/1e3:g}k, tol {tol*100:g} % + {tc_ppm} ppm/K x {dT} K = {t*100:.2f} %  k = {knom:.3f} ({kmin:.3f}..{kmax:.3f})")
    print(f"   trip {w['trip_min']:.2f} / {w['trip_typ']:.2f} / {w['trip_max']:.2f} V   release {w['rel_min']:.2f} / {w['rel_typ']:.2f} / {w['rel_max']:.2f} V")
    return w
hdr("A. Over-voltage windows")
print("rev 1 (0.1 %, 25 ppm/K) for reference:")
window("SETUP r1", 100e3, 10e3, 0.001, 25)
window("UV r1", 113e3, 10e3, 0.001, 25)
window("FRIDGE r1", 243e3, 10e3, 0.001, 25)
print("rev 2 (1 %, 100 ppm/K):")
ws = window("SETUP", 113e3, 10e3, 0.01)
wu = window("UV", 113e3, 10e3, 0.01)
window("UV alt 115k", 115e3, 10e3, 0.01)
wf = window("FRIDGE", 255e3, 10e3, 0.01)
window("FRIDGE alt 249k", 249e3, 10e3, 0.01)
window("FRIDGE 255k at 0.1 %", 255e3, 10e3, 0.001, 25)
print(f"SETUP: release min - 12.24 = {ws['rel_min']-12.24:.2f} V; trip min - 12.24 = {ws['trip_min']-12.24:.2f} V; 21.6 - trip max = {21.6-ws['trip_max']:.2f} V; 18 V (U7 VDD rec. max) - trip max = {18-ws['trip_max']:.2f} V")
print(f"UV: trip min - (12.24+0.15) = {wu['trip_min']-12.39:.2f} V; release min - 12.24 = {wu['rel_min']-12.24:.2f} V; 21.6 - trip max = {21.6-wu['trip_max']:.2f} V")
print(f"FRIDGE: trip min - 26.4 = {wf['trip_min']-26.4:.2f} V; release min - 26.4 = {wf['rel_min']-26.4:.2f} V")
# can any tolerance keep FRIDGE trip max under D3's VBR min 31.1 V with release min >= 26.4 V?
r = 1.333/1.063
print(f"FRIDGE: trip max / release min >= {r:.3f} even with ideal resistors -> release 26.4 V forces trip max >= {26.4*r:.1f} V (> 31.1 V)")
print(f"VIN_SENSE at SETUP trip max: {ws['trip_max']*22/122:.2f} V")

# ---------------------------------------------------------------- B. VIN_PROT at the worst load
hdr("B. VIN_PROT at worst load (9 V adapter at its minimum)")
Rds_s = 2.4e-3*1.2   # NTMFS5C628NL max at 10 V, x1.2 warm
def budget(V):
    I_U3 = 1.263*5/(0.89*V); I_U5 = 1.0*5/(0.89*V)
    # U11 input = Mega 0.200 (plan ceiling) + U7 0.0045 + R42 bleed 0.0084 + U11 ground current 0.030 near dropout (taken)
    I_U11 = 0.200 + 0.0045 + 0.0084 + 0.030
    I_U7 = 0.0   # U7 now sits behind U11
    I_misc = 45e-6 + V/123e3 + V/122e3
    return I_U3 + I_U5 + I_U11 + I_U7 + I_misc, (I_U3, I_U5, I_U11, I_U7, I_misc)
V = 8.28
for _ in range(20):
    I, parts = budget(V)
    V = 8.55 - I*(0.04 + 0.030 + 0.08 + 2*Rds_s)
print(f"I total = {I:.3f} A (U3 {parts[0]:.3f}, U5 {parts[1]:.3f}, U11 in {parts[2]:.3f}, misc {parts[4]*1e3:.2f} mA)")
print(f"U7 supply: 1 mA + (Q5 92 nC + Q8 42 nC) x 25 kHz = {1+134e-9*25e3*1e3:.1f} mA")
print(f"drops: cable {I*0.04:.3f}, J1 {I*0.03:.3f}, F1 (R1max 0.08) {I*0.08:.3f}, Q1+Q2 {I*2*Rds_s:.4f} V")
print(f"VIN_PROT min = {V:.2f} V; against OKI 7.0 V: margin {V-7.0:.2f} V; against adapter 2.0 A: {I/2*100:.0f} %; F1 hold at 60 C 2.04 A: {I/2.04*100:.0f} %")
VINPROT_MIN = V

# ---------------------------------------------------------------- C. VIN_MEGA and U11 (LM2937ES-8.0) heat
hdr("C. VIN_MEGA through U11 (LM2937ES-8.0) and D7 (1N5819)")
Vreg_min, Vreg_max = 7.6, 8.4                 # over temp and load [LM2937-8 table]
# dropout at 0.2 A: not stated. 0.25 V max at 50 mA, 1.0 V max at 500 mA. Straight line -> bound taken:
do_02 = 0.25 + (0.2-0.05)/(0.5-0.05)*(1.0-0.25)
print(f"dropout bound at 0.2 A (straight line between the two stated maxima) = {do_02:.2f} V; typical at 0.2 A 25 C (Fig. 1) 0.25 V")
# 1N5819 VF max: 0.34 V at 0.1 A, 0.6 V at 1 A (onsemi table); at 0.2 A: log interpolation
vf02 = 0.34 + (0.6-0.34)*math.log10(2)/math.log10(10)
print(f"D7 VF max at 0.2 A (log interpolation) = {vf02:.2f} V; at 0.1 A 0.34 V")
print(f"U11 keeps regulating at 0.2 A while its dropout <= {VINPROT_MIN-Vreg_min:.2f} V")
# back-feed: D7 reverse leakage into V8_REG with SETUP off, R42 1k bleed
for T in (25,50,60):
    ir = 1e-3*10**((T-25)/75)     # 1 mA at 25 C, 10 mA at 100 C (1N5819 max, at rated 40 V), log interpolation
    print(f"D7 leakage max at {T} C: {ir*1e3:.1f} mA -> V8_REG <= {ir*1e3:.1f} V on R42 1k (U7 UVLO on at 4.65 V max)")
print(f"R42 at 8.4 V: {8.4/1e3*1e3:.1f} mA, {8.4**2/1e3*1e3:.0f} mW")
Vreg_low = min(Vreg_min, VINPROT_MIN - do_02)
print(f"VIN_MEGA min (a) regulated: {Vreg_min} - {vf02:.2f} = {Vreg_min-vf02:.2f} V")
print(f"VIN_MEGA min (b) dropout: {VINPROT_MIN:.2f} - {do_02:.2f} - {vf02:.2f} = {VINPROT_MIN-do_02-vf02:.2f} V -> the LDO still regulates, so (a) governs")
print(f"VIN_MEGA with the 1.0 V full-load dropout applied at 0.2 A (most pessimistic): {VINPROT_MIN-1.0-vf02:.2f} V")
print(f"VIN_MEGA max: {Vreg_max} - 0.20 (D7 at light load, warm; not stated, taken) = {Vreg_max-0.2:.2f} V")
for I_m in (0.1, 0.2):
    for Vm in (Vreg_max-0.2,):
        rise = (Vm-5)*I_m*110
        print(f"Mega LD1117 at VIN_MEGA {Vm:.1f} V, {I_m} A: +{rise:.0f} C -> {50+rise:.0f} C at 50 C air, {60+rise:.0f} C at 60 C")
def u11_heat(Vin, Iout, Iq, Vout=Vreg_min):
    return (Vin-Vout)*Iout + Vin*Iq
# U11 load = Mega (0.2 A ceiling / 0.1 A expected) + U7 6 mA + R42 bleed 8 mA
for Vin, Iout, Iq, tag in ((12.24,0.214,0.020,"12.24 V, 0.214 A, Iq 20 mA (table max at IOUT max)"),
                           (12.24,0.114,0.020,"12.24 V, 0.114 A (Mega 0.1 A)"),
                           (9.45,0.214,0.030,"9.45 V, 0.214 A, near dropout Iq 30 mA"),
                           (ws['trip_max'],0.214,0.020,"SETUP trip max, 0.214 A"),
                           (ws['trip_max'],0.114,0.020,"SETUP trip max, 0.114 A")):
    P = u11_heat(Vin, Iout, Iq)
    out = []
    for Rth, lab in ((41.8,"datasheet 41.8 C/W"),(50,"our board 50 C/W")):
        out.append(f"{lab}: {50+P*Rth:.0f} / {60+P*Rth:.0f} C")
    print(f"U11 at {tag}: P = {P:.2f} W; Tj (50 / 60 C air): " + "; ".join(out))

# ---------------------------------------------------------------- D. UV fuse 7.5 A ATOF (Littelfuse 287, rev 09/27/2024)
hdr("D. UV fuse")
# derating table, 7.5 A: -40:8, 0:7, 20:7, 65:6, 85:5, 110:5, 125:4 (A); 10 A: 10,10,10,8,7,6,5
def interp(T, pts):
    for (t0,v0),(t1,v1) in zip(pts, pts[1:]):
        if t0 <= T <= t1: return v0 + (v1-v0)*(T-t0)/(t1-t0)
f75 = [(-40,8),(0,7),(20,7),(65,6),(85,5),(110,5),(125,4)]
f10 = [(-40,10),(0,10),(20,10),(65,8),(85,7),(110,6),(125,5)]
for T in (50,60,65):
    print(f"ATOF 7.5 A max load at {T} C: {interp(T,f75):.2f} A (table in whole amps);  10 A: {interp(T,f10):.2f} A")
print(f"7.5 A: 110 % = {7.5*1.1:.2f} A (holds >= 100 h); 135 % = {7.5*1.35:.2f} A (0.75-600 s); 160 % = {7.5*1.6:.1f} A (0.25-50 s); 200 % = {7.5*2:.0f} A (0.15-5 s)")
print(f"13.5 A = {13.5/7.5*100:.0f} % of 7.5 A: above the 160 % row, so it opens within 50 s")
print(f"F2 heat: cold R 10.91 mOhm: at 6 A {36*10.91e-3:.2f} W, at 10.1 A {10.1**2*10.91e-3:.2f} W (cold figure; hot is higher, not stated); typ drop 116 mV at 7.5 A -> {0.116*7.5:.2f} W at rating")

# ---------------------------------------------------------------- E. copper, IPC-2221 outer layer
hdr("E. Copper (IPC-2221 outer layer: I = 0.048 dT^0.44 A^0.725, A in mil^2)")
def width_mm(I, dT, oz):
    A = (I/(0.048*dT**0.44))**(1/0.725); return A/(1.378*oz)*0.0254
def amps(w_mm, dT, oz):
    A = w_mm/0.0254*1.378*oz; return 0.048*dT**0.44*A**0.725
for I in (10.1, 13.5):
    print(f"{I} A: one layer 1 oz {width_mm(I,20,1):.1f} mm (20 C rise) / {width_mm(I,10,1):.1f} mm (10 C); split on two layers 1 oz: {width_mm(I/2,20,1):.1f} mm each (20 C) / {width_mm(I/2,10,1):.1f} mm each (10 C); 2 oz one layer {width_mm(I,20,2):.1f} mm (20 C)")
print(f"6 mm fill, 1 oz, per layer: {amps(6,20,1):.1f} A (20 C) / {amps(6,10,1):.1f} A (10 C); both layers: {2*amps(6,10,1):.1f} A at 10 C")
print(f"4.2 mm fill, 1 oz, both layers: {2*amps(4.2,10,1):.1f} A at 10 C rise, {2*amps(4.2,20,1):.1f} A at 20 C")
print(f"NT1/NT2 2 A, 1 oz: {width_mm(2,10,1):.2f} mm (10 C) / {width_mm(2,20,1):.2f} mm (20 C)")

# ---------------------------------------------------------------- F. small FET NTMFS5C628NL
hdr("F. NTMFS5C628NL (Q1, Q2, Q6, Q7, Q8)")
R10 = 2.4e-3                         # max at 10 V, 25 C
curve = [(25,1.0),(50,1.1),(75,1.23),(100,1.38),(125,1.55),(150,1.77),(175,2.0)]   # Fig. 5, read
def k(T):
    for (t0,k0),(t1,k1) in zip(curve,curve[1:]):
        if t0<=T<=t1: return k0+(k1-k0)*(T-t0)/(t1-t0)
    return curve[-1][1]
def tj(I, R, Ta, Rth, Pextra=0):
    T = Ta+5
    for _ in range(100):
        P = I*I*R*k(T)+Pextra; T = Ta+Rth*P
    return T, P
for lab, I, R in (("SETUP guard, adapter overload 3.0 A", 3.0, R10),
                  ("FRIDGE guard, supply limit 1.5 A", 1.5, R10),
                  ("SETUP guard, S12 in SETUP + fault, F1 trip region 6 A", 6.0, R10),
                  ("SETUP guard, S12 + short, 13.5 A (<= ~13 s until F1 trips)", 13.5, R10)):
    for Rth, rl in ((40,"40 C/W (650 mm2 2 oz)"),(125,"125 C/W (min pad, taken)")):
        T60,P = tj(I,R,60,Rth)
        print(f"{lab}: P = {P*1e3:.0f} mW, Tj at 60 C air with {rl}: {T60:.0f} C")
print(f"F1 MF-R300 time to trip at 13.5 A <= {10.8*(15/13.5)**2:.0f} s (scaled from 10.8 s at 15 A)")
# Q8 switching at 25 kHz, 26.4 V + D8, 1.5 A
def q8(Vdd, I=1.5, V=26.4+0.6, f=25e3):
    Rg = 2.0  # internal RG not stated; 2 ohm taken
    Vpl = 2.4
    Qsw = 4.5e-9 + (12e-9-6e-9)   # Qgd + (Qgs - Qg(th)) at 50 A: conservative for 1.5 A
    ton = Qsw/((Vdd-Vpl)/(7.5+10+Rg)); toff = Qsw/(Vpl/(1.0+10+Rg))
    Esw = 0.5*V*I*(ton+toff); Psw = Esw*f
    Pcoss = 0.5*2e-9*V*V*f
    Pc = I*I*R10*1.1*1.1   # x1.1 for 7.6-8 V drive (Fig. 3), x1.1 warm
    return ton, toff, Psw, Pcoss, Pc
for Vdd in (7.6, 8.4):
    ton,toff,Psw,Pcoss,Pc = q8(Vdd)
    P = Psw+Pcoss+Pc
    print(f"Q8 at VDD {Vdd} V: t_on {ton*1e9:.0f} ns, t_off {toff*1e9:.0f} ns, switching {Psw*1e3:.0f} mW + Coss {Pcoss*1e3:.0f} mW + conduction {Pc*1e3:.0f} mW = {P*1e3:.0f} mW -> Tj {60+125*P:.0f} C at 60 C air (125 C/W)")

# ---------------------------------------------------------------- G. UV path at 10.1 A
hdr("G. UV path at what a 7.5 A fuse lets through (10.1 A continuous, 13.5 A < 50 s)")
R36 = 1.65e-3
c36 = [(25,1.0),(50,1.1),(75,1.22),(100,1.38),(125,1.55),(150,1.73),(175,1.9)]
def k36(T):
    for (t0,k0),(t1,k1) in zip(c36,c36[1:]):
        if t0<=T<=t1: return k0+(k1-k0)*(T-t0)/(t1-t0)
    return c36[-1][1]
def tj36(I,Psw,Ta,Rth=62):
    T=Ta+10
    for _ in range(100):
        Pc=I*I*R36*k36(T); T=Ta+Rth*(Pc+Psw)
    return T, Pc
for I in (10.1, 13.5):
    for Ta in (50,60):
        T,Pc = tj36(I,0,Ta); print(f"Q3/Q4 DC {I} A, {Ta} C air: P {Pc:.2f} W, Tj {T:.0f} C")
def q5_sw(I, Vdd):
    Vpl=2.6; Qsw=15e-9
    ton=Qsw/((Vdd-Vpl)/(7.5+10+1.4)); toff=Qsw/(Vpl/(1.0+10+1.4))
    V=12.24+0.6
    return 0.5*V*I*(ton+toff)*25e3 + 0.5*2.5e-9*V*V*25e3, ton, toff
for I in (8, 10.1):
    for Vdd in (7.6, 8.4):
        Psw,ton,toff = q5_sw(I,Vdd)
        for Ta in (50,60):
            T,Pc = tj36(I,Psw,Ta)
            print(f"Q5 {I} A 25 kHz VDD {Vdd}: t_on {ton*1e9:.0f} ns t_off {toff*1e9:.0f} ns Psw {Psw*1e3:.0f} mW, {Ta} C air: Tj {T:.0f} C")
L=5e-6
for I in (8,10.1):
    td=L*I/12.6; Iavg=0.5*I*td*25e3
    print(f"D4 at {I} A: decay {td*1e6:.1f} us, average {Iavg:.2f} A, loss ~{Iavg*0.6:.2f} W")
print(f"C15-C17 ripple at 10.1 A, D 0.5: {10.1*0.5:.2f} A rms total, {10.1*0.5/3:.2f} A each ({10.1*0.5/3/2.6*100:.0f} % of 2.6 A)")
for I in (8,10.1):
    print(f"J2/J7 contact heat at {I} A with 30 mOhm max: {I*I*0.03:.1f} W each")

# ---------------------------------------------------------------- H. inrush, first plug-in and re-plug
hdr("H. Inrush")
Cs = (100+22+22+22+1+47)*1e-6
print(f"SETUP C_OUT = {Cs*1e6:.0f} uF; first plug-in with C32 22 nF: {60e-6*Cs/22e-9:.2f} A typ, {77e-6*Cs/22e-9:.2f} A at I_GATE max 77 uA; ramp {9.45*22e-9/60e-6*1e3:.1f} ms (9.45 V), {12.24*22e-9/60e-6*1e3:.1f} ms (12.24 V)")
Cf = 221e-6
print(f"FRIDGE first plug-in with C33 33 nF: {60e-6*Cf/33e-9:.2f} A typ, {77e-6*Cf/33e-9:.2f} A max; ramp {26.4*33e-9/60e-6*1e3:.1f} ms")
print(f"energy into Q1 at first plug-in: {0.5*Cs*12.24**2*1e3:.0f} mJ over {12.24*22e-9/60e-6*1e3:.1f} ms; Q6: {0.5*Cf*26.4**2*1e3:.0f} mJ over {26.4*33e-9/60e-6*1e3:.1f} ms")
# re-plug: Cdvdt still charged (D16-D18 block), so the output slews at I_GATE / Cgd of the input-side FET.
def replug(name, C, V, Qlo, Qhi, Rsrc):
    tmin = Qlo/77e-6; tmax = Qhi/40e-6
    Ihi = C*V/tmin; Ilo = C*V/tmax
    print(f"{name}: swing charge {Qlo*1e9:.1f}-{Qhi*1e9:.1f} nC -> ramp {tmin*1e6:.0f}-{tmax*1e6:.0f} us; gate-limited current {Ilo:.0f}-{Ihi:.0f} A; source limit V/R = {V/Rsrc:.0f} A (R {Rsrc} ohm, not stated); energy in the input FET <= {0.5*C*V*V*1e3:.0f} mJ")
replug("SETUP re-plug (9.45 V)", Cs, 9.45, 2.1e-9, 4.5e-9, 0.15)
replug("SETUP re-plug (12.24 V)", Cs, 12.24, 2.3e-9, 4.5e-9, 0.15)
replug("FRIDGE re-plug (26.4 V)", Cf, 26.4, 3.2e-9, 4.5e-9, 0.2)
replug("UV re-plug (12.24 V, CSD18536KCS)", 3000e-6, 12.24, 2.5e-9, 14e-9, 0.083)
print(f"UV re-plug: F2 I2t ~ I^2 tau/2 = {147**2*0.083*3e-3/2:.1f} A2s vs 60 A2s melting (7.5 A)")
# reset time of the dv/dt capacitors through the 10M bleeders
for n,c in (("SETUP C32 22 nF",22e-9),("UV C14 220 nF",220e-9),("FRIDGE C33 33 nF",33e-9)):
    print(f"{n}: R x C = {10e6*c:.2f} s; 3 tau = {3*10e6*c:.1f} s")

# ---------------------------------------------------------------- I. Q8 drain-gate coupling (partial power)
hdr("I. Q8 drain-to-gate coupling, U7 unpowered, R15 10k")
Qstep = 2.2e-9 + 1.0e-9     # integral of Crss 0..26.4 V from Fig. 7 (about 500 pF at 0 V, 100 pF at 10 V, 28 pF at 25 V)
Cgs = 3.6e-9
print(f"hard 26.4 V step: dVGS = {Qstep*1e9:.1f} nC / {Cgs*1e9:.1f} nF = {Qstep/Cgs:.2f} V; VGS(th) min 1.2 V at 25 C, -5 mV/C -> {1.2-0.005*35:.2f} V at 60 C")
print(f"same with Qgd 4.5 nC (datasheet, 48 V swing): {4.5e-9/Cgs:.2f} V")
print(f"controlled ramp 26.4 V in 14.5 ms: Crss 500 pF x {26.4/14.5:.2f} V/ms = {500e-12*26.4/14.5e-3*1e9:.2f} nA -> {500e-12*26.4/14.5e-3*1e4*1e6:.1f} uV on 10k")

# ---------------------------------------------------------------- J. lowest duty steps against switching times
hdr("J. Lowest ten 62.5 ns steps against Q5 and Q8 switching")
def simulate(Vdd, segs, Ron, Roff, Qon, n, dt=0.1e-9):
    # segs: function Q -> VGS ; Qon: charge at which the FET is fully on (end of plateau)
    Q=0; t=0; Tg=n*62.5e-9; on=0; Qpk=0; fullt=0
    while True:
        Vg = segs(Q)
        if t < Tg: dQ = (Vdd-Vg)/Ron*dt
        else: dQ = -Vg/Roff*dt
        Q = max(0, Q+dQ); t += dt; Qpk=max(Qpk,Q)
        if Q >= Qon: fullt += dt
        if t > Tg and Q <= 0.5e-9: break
        if t > 5e-6: break
    return fullt, Qpk
def q5_V(Q):   # CSD18536KCS at 8 A, 12 V: Qg(th) 17 nC at ~2.2 V, plateau 2.6 V from 18 to 32 nC, then 10.8 nC/V (Fig. 4-4)
    if Q < 17e-9: return 2.2*Q/17e-9
    if Q < 18e-9: return 2.2+0.4*(Q-17e-9)/1e-9
    if Q < 32e-9: return 2.6
    return 2.6+(Q-32e-9)/10.8e-9
def q8_V(Q):   # NTMFS5C628NL at 1.5 A: to plateau 2.4 V at ~7 nC, plateau 4.5 nC, then ~5.1 nC/V (Fig. 8)
    if Q < 7e-9: return 2.4*Q/7e-9
    if Q < 11.5e-9: return 2.4
    return 2.4+(Q-11.5e-9)/5.1e-9
for name, f, Ron, Roff, Qon in (("Q5", q5_V, 7.5+10+1.4, 1.0+10+1.4, 32e-9), ("Q8", q8_V, 7.5+10+2.0, 1.0+10+2.0, 11.5e-9)):
    for Vdd in (7.6, 8.4):
        row=[]
        for n in range(1,11):
            ft,Qpk = simulate(Vdd, f, Ron, Roff, Qon, n)
            row.append(f"{n}:{ft*1e9:.0f}")
        print(f"{name} VDD {Vdd} V, fully-on time (ns) for gate pulse n x 62.5 ns -> " + "  ".join(row))
print(f"strip current build-up through a 5 uH lead: L I / V = {5e-6*8/12.24*1e6:.1f} us = {5e-6*8/12.24/62.5e-9:.0f} steps (8 A); {5e-6*6/12.24*1e6:.1f} us = {5e-6*6/12.24/62.5e-9:.0f} steps (6 A)")
print(f"fridge strip, 2 uH lead (not stated), 1 A at 26.4 V: {2e-6*1/26.4*1e9:.0f} ns = {2e-6*1/26.4/62.5e-9:.1f} steps")

# ---------------------------------------------------------------- K. Q8 coupling, numeric: FR_24V rises as 26.4 (1 - e^-t/tau_s)
hdr("K. Q8 gate kick through Crss when FR_24V rises with U7 unpowered (R15 to ground)")
# Crss(VDS) read from NTMFS5C628NL Fig. 7 (VGS = 0): 0 V 500 pF, 5 V 150, 10 V 100, 20 V 40, 25 V 28 (table), 30 V 20
pts = [(0,500e-12),(5,150e-12),(10,100e-12),(20,40e-12),(25,28e-12),(30,20e-12)]
def crss(v):
    for (a,ca),(b,cb) in zip(pts,pts[1:]):
        if a<=v<=b: return math.exp(math.log(ca)+(math.log(cb)-math.log(ca))*(v-a)/(b-a))
    return pts[-1][1]
Qtot = 0; v=0; dv=0.01
while v < 26.4: Qtot += crss(v)*dv; v += dv
print(f"Crss charge 0 -> 26.4 V (Fig. 7 read): {Qtot*1e9:.2f} nC")
def kick(tau_s, R, Cgs=3.6e-9, V=26.4, Ta=60):
    dt = tau_s/2000; t=0; vg=0; vd=0; pk=0
    while t < 8*tau_s + 10*R*Cgs:
        vd_new = V*(1-math.exp(-(t+dt)/tau_s)); dvd = vd_new-vd
        c = crss(vd)
        # charge balance at the gate: (Cgs + Crss) dvg = Crss dvd - vg/R dt
        vg += (c*dvd - vg/R*dt)/(Cgs+c)
        vd = vd_new; t += dt; pk = max(pk, vg)
    return pk
for R in (10e3, 4.7e3):
    row = []
    for tau in (1e-6, 5e-6, 20e-6, 44e-6, 100e-6, 1e-3):
        row.append(f"tau {tau*1e6:g} us: {kick(tau,R):.2f} V")
    print(f"R15 = {R/1e3:g}k -> " + "; ".join(row))
print("VGS(th) min 1.2 V at 25 C; -5 mV/C -> about 1.0 V at 60 C")
