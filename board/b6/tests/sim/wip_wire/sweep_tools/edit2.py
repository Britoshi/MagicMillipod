import sys
p = sys.argv[1]
t = open(p, encoding="utf-8").read()
def rep(a, b, n=1):
    global t
    assert t.count(a) == n, (t.count(a), a[:80])
    t = t.replace(a, b)

# --- switch_world: a supply waveform (a plug-in) ---
rep('def switch_world(nl, ch, i_full, wave, vdd=7.6, lead_l=None, v_in=None, cable=True):',
    'def switch_world(nl, ch, i_full, wave, vdd=7.6, lead_l=None, v_in=None, cable=True, plug=None):')
rep('VDD, and the Mega pin driving the channel (wave: \'low\', \'high\' or a SPICE waveform). The other channel\'s pin is low."""',
    'VDD, and the Mega pin driving the channel (wave: \'low\', \'high\' or a SPICE waveform). The other channel\'s pin is low.\n'
    '    plug: a SPICE waveform for the fridge supply instead of its DC voltage."""')
rep('supply(w, "FR", "J3.centre", "J3.sleeve", v, R_CABLE_FR if cable else 0, L_CABLE_FR if cable else 0)',
    'supply(w, "FR", "J3.centre", "J3.sleeve", plug or v, R_CABLE_FR if cable else 0, L_CABLE_FR if cable else 0)')

# --- circuit 5: the long gate wire ---
rep('''def c5_fr_switch(R, nl):
''', '''# The fridge gate wire (FR_WIRE_MM): two drivers. "Stiffest": VDD at U11's 8.4 V; DS UCC27524A ROL 0.15 ohm min and, for the
# turn-on edge, a pull-up of 1.5 x ROL (DS 8.2.2: the N-channel half helps); Q8's internal gate resistance, which no
# datasheet states, taken as 0 (R14 read as 8 ohm in front of the model's 2 ohm).
GATE_DRIVERS = (("typical driver, VDD 7.6 V", 7.6, None, None),
                ("stiffest driver, VDD 8.4 V", 8.4, {"U7": "roh=0.225 rol=0.15"}, {"R14": 0.8}))
GATE_COUNTS = (2, 3, 4, 6, 320)         # short pulses end while the wire still rings; 320 is D = 0.5
L_U7_GND = 5e-9                         # ASSUMED: U7's GND pin, bond wire and the copper NT1 and NT2 share at it (checks 5.22, 5.23 only)
VGS_OFF = ("<=", 1.0, "DEC 13: VGS(th) min about 1.0 V at 60 C")


def fr_gate(s):
    """(time, Q8's VGS at its pads, at the die, U7's OUTB pin against GND): the wire lies between OUTB and the rest."""
    pads = [a - b for a, b in zip(s.pin("Q8.G"), s.pin("Q8.S"))]
    outb = s.vec.get("fw_u7_outb") or s.pin("U7.OUTB")
    return s.t(), pads, gate_int(s, "Q8", "PGND_FR"), outb


def both_world(nl, wave_uv, vdd=7.6):
    """Both lights' paths with both supplies on: the UV strip drawing 13.5 A (short lead: square current), the fridge pin LOW."""
    w = World(nl, stop={"V8_REG"})
    supply(w, "UV", "J2.centre", "J2.sleeve", V_UV, R_CABLE_UV, L_CABLE_UV)
    supply(w, "FR", "J3.centre", "J3.sleeve", V_FR, R_CABLE_FR, L_CABLE_FR)
    strip(w, "UVS", "J7.centre", "J7.sleeve", 13.5, V_UV - R_PATH_UV * 13.5, V_UV_KNEE, N_UV_LED, L_LEAD_SHORT)
    strip(w, "FRS", "J12.centre", "J12.sleeve", I_FR, V_FR - R_PATH_FR * I_FR, V_FR_KNEE, N_FR_LED, L_LEAD_FR)
    mega_pin(w, "J14.D6", "UV", wave_uv)
    mega_pin(w, "J14.D7", "FR", "low")
    w.add("VW_V8", ["~v8", "0"], f"DC {vdd:.6g}")
    w.add("RW_V8", ["~v8", "U7.VDD"], "0.02")
    return w


def c5_fr_switch(R, nl):
''')
rep('''    for fn in (dc, sweep, edges):
        R.floating(f"5.F{fn.__name__[:2]}", C, guarded(R, f"5.E{fn.__name__[:2]}", C, fn))
''', '''    wire = fr_wire()
    l_w, r_w = sum(x[0] for x in wire.values()), sum(x[1] for x in wire.values())
    wt = f"gate wire {FR_WIRE_MM:g} mm"

    def wire_pulses():
        t0 = 2e-6
        pk, dip, hi, lo, ring = [], [], [], [], []
        times = {}
        for name, vdd, ip, sc in GATE_DRIVERS:
            for n in GATE_COUNTS:
                t_end = t0 + n * COUNT
                stop = t_end + 3e-6
                s = simulate(nl, f"FR {n}-count pulse, {name}, {wt}", switch_world(nl, "FR", I_FR, pwm(n, per=1.0), vdd, L_LEAD_FR),
                             f".tran 0.5n {stop:.6g} 0 2n", tstop=stop, temp=60.0, para=para_fr(), opts=OPTS_POWER, iparams=ip, scale=sc,
                             nodeset=op_guess("FR"))
                t, pads, die, outb = fr_gate(s)
                tag = f"{n} counts, {name}"
                pk.append((max(max(pads), max(die)), tag))
                dip.append((min(min(pads), min(die)), tag))
                hi.append((max(outb) - vdd, tag))
                lo.append((min(outb), tag))
                kb = next((k for k in range(len(t)) if t[k] >= t_end and die[k] <= 0.05), None)
                ring.append((max(die[kb:]) if kb is not None else None, max(pads[kb:]) if kb is not None else None, tag))
                if n == 320:
                    vds = [a - b for a, b in zip(s.pin("Q8.D"), s.pin("Q8.S"))]
                    rail = s.pin("C22.1")[0] - s.pin("C22.2")[0]
                    a, b = cross(t, vds, 0.9 * rail, t0, False), cross(t, vds, 0.1 * rail, t0, False)
                    c, d = cross(t, vds, 0.1 * rail, t_end, True), cross(t, vds, 0.9 * rail, t_end, True)
                    times[name] = (None if b is None else b - t0, None if None in (a, b) else b - a,
                                   None if d is None else d - t_end, None if None in (c, d) else d - c)
        where = lambda x: f"worst of {', '.join(str(n) for n in GATE_COUNTS)} counts with either driver (typical 7.6 V; stiffest 8.4 V): {x[-1]}"
        x = max(pk)
        R.check("5.14", C, f"{wt}: Q8's gate-source voltage, the highest (at its pads or at the die)", x[0], "V",
                ("<=", 15.0, "DEC 13: VGS <= 15 V (NTMFS5C628NL rating 20 V)"), note=where(x))
        x = min(dip)
        R.check("5.15", C, f"{wt}: Q8's gate-source voltage, the lowest (at its pads or at the die)", x[0], "V",
                (">=", -20.0, "DS NTMFS5C628NL VGS +/-20 V (DEC 13)"), note=where(x))
        x = min(lo)
        R.check("5.16", C, f"{wt}: U7's OUTB pin, the lowest", x[0], "V", (">=", -2.0, "DS UCC27524A 5.1: -2 V for pulses under 200 ns"),
                note=where(x))
        x = max(hi)
        R.check("5.17", C, f"{wt}: U7's OUTB pin above VDD, the highest", x[0], "V", ("<=", 0.3, "DS UCC27524A 5.1: VDD + 0.3 V"),
                note=where(x))
        x = max(ring, key=lambda r: math.inf if r[0] is None else r[0])
        R.check("5.18", C, f"{wt}, output LOW after Q8's own turn-off: highest VGS at the die once it has fallen to 50 mV (ring-back)", x[0],
                "V", VGS_OFF, note=where(x) + (f"; at the pads {fmt(x[1], 'V')}" if x[1] is not None else ""))
        ton, tf, toff, tr = times["typical driver, VDD 7.6 V"]
        R.info("5.24", C, f"{wt}: turn-on at 1.5 A, 7.6 V: from the Mega's edge to the drain at 10 %", ton, "s",
               note=f"the drain's own 90-10 % fall {fmt(tf, 's')}; U7's delay (up to 27 ns) not in it; DEC 4.4's hand figure for the edge: 39 ns")
        R.info("5.25", C, f"{wt}: turn-off at 1.5 A, 7.6 V: from the Mega's edge to the drain at 90 %", toff, "s",
               note=f"the drain's own 10-90 % rise {fmt(tr, 's')}; U7's delay not in it; DEC 4.4's hand figure for the edge: 57 ns")
        R.info("5.26", C, f"{wt} (go {FR_WIRE_GO_W:g} mm, return {FR_WIRE_RET_W:g} mm, {FR_WIRE_GAP:g} mm between centres): go-and-return inductance used",
               l_w, "H", note="; ".join(f"{p}.{q}: {fmt(v[0], 'H')}, {fmt(v[1], 'ohm')}" for (p, q), v in wire.items()))
        R.info("5.27", C, f"{wt}: resistance used, go and return together (copper at 20 C)", r_w, "ohm")

    def low_state():
        def read(s, t_from=0.0):
            t, pads, die, _ = fr_gate(s)
            ks = [k for k in range(len(t)) if t[k] >= t_from]
            return max(die[k] for k in ks), max(pads[k] for k in ks)
        # Q8's drain stepping to 26.4 V with a 1 us time constant (DEC 4.4's hard edge), its return on PGND_FR as S24's is; the
        # 24 V rail moves with it, so D8 carries nothing
        w = World(nl, stop={"V8_REG", "UV_DRV_OUT", "FR_SW", "FR_24V"})
        edge = f"EXP(0 {V_FR:.6g} 1e-7 1e-6 1 1)"
        w.add("VW_DRAIN", ["Q8.D", "Q8.S"], edge)
        w.add("VW_RAIL", ["C22.1", "Q8.S"], edge)
        mega_pin(w, "J14.D7", "FR", "low")
        mega_pin(w, "J14.D6", "UV", "low")
        w.add("VW_V8", ["~v8", "0"], "DC 7.6")
        w.add("RW_V8", ["~v8", "U7.VDD"], "0.02")
        s = simulate(nl, f"Q8 drain stepping to 26.4 V, output LOW, {wt}", w, ".tran 1n 8u 0 5n", tstop=8e-6, temp=60.0, para=para_fr())
        a, b = read(s)
        R.check("5.19", C, f"{wt}, output LOW (U7 on): Q8's drain stepping to {V_FR:g} V, time constant 1 us: highest VGS at the die", a, "V",
                VGS_OFF, note=f"at the pads {fmt(b, 'V')}; with U7 unpowered: 7.08")
        for cid, lab, ic in (("5.20", "S24's hard-edge plug-in on J3 (1 us), the dv/dt capacitor empty", None),
                             ("5.21", "S24's hard-edge re-plug on J3 (1 us), the dv/dt capacitor still charged", {"DVDT_FR": V_FR - 0.3})):
            w = switch_world(nl, "FR", I_FR, "low", 7.6, L_LEAD_FR, plug=f"PWL(0 0 1u 0 2u {V_FR:g})")
            s = simulate(nl, f"{lab}, {wt}", w, ".tran 10n 300u 0 20n", tstop=300e-6, temp=60.0, para=para_fr(), opts=OPTS_POWER, ic=ic)
            a, b = read(s)
            R.check(cid, C, f"{wt}, output LOW (U7 on): {lab}: highest VGS at the die", a, "V", VGS_OFF,
                    note=f"at the pads {fmt(b, 'V')}; FR_24V at the end of the 300 us {fmt(s.pin('C22.1')[-1] - s.pin('C22.2')[-1], 'V')}")
        per = 1 / F_PWM
        for cid, lnt, (name, vdd, ip, sc) in (("5.22", 1e-9, GATE_DRIVERS[0]), ("5.23", 10e-9, GATE_DRIVERS[1])):
            para = {**para_uv(), **para_fr(), ("U7", "GND"): L_U7_GND}
            stop = 2 * per
            s = simulate(nl, f"UV at 13.5 A, 25 kHz, D 0.5, Q8 LOW, NT1 {lnt * 1e9:g} nH, {wt}", both_world(nl, pwm(320), vdd),
                         f".tran 1n {stop:.6g} 0 2n", tstop=stop, temp=60.0, para=para, opts=OPTS_POWER, scale=sc,
                         iparams={**(ip or {}), "NT1": f"l={lnt:.3g}"}, nodeset={**op_guess("UV"), **op_guess("FR")}, sense=[("Q5", "D")])
            i5 = max(abs(x) for x in s.isense("Q5", "D"))
            a, b = read(s, 1e-6)
            R.check(cid, C, f"{wt}, output LOW: the UV strip switching 13.5 A at 25 kHz on the same driver (U7's GND pin "
                    f"{L_U7_GND * 1e9:g} nH ASSUMED, NT1 {lnt * 1e9:g} nH, {name}): highest Q8 VGS at the die", a, "V", VGS_OFF,
                    note=f"at the pads {fmt(b, 'V')}; Q5's drain current reached {fmt(i5, 'A')}. Only what comes through NT1 and U7's GND pin: "
                         "the magnetic field of the UV copper beside the wire is not in it")

    for fn in (dc, sweep, edges, wire_pulses, low_state):
        R.floating(f"5.F{fn.__name__[:2]}", C, guarded(R, f"5.E{fn.__name__[:2]}", C, fn))
''')

# --- circuit 9: NT2 in every run, row 41 with SETUP on ---
rep('''    def run(title, adapters, stop, pins=None, strips=(), links=(), extra=None, mega5=5.0, mvin=0.1, loads=None, temp=25.0,
''', '''    nt2 = []                            # (run, highest, steady, I2t) of the current through NT2 and the PGND_FR link, every run

    def run(title, adapters, stop, pins=None, strips=(), links=(), extra=None, mega5=5.0, mvin=0.1, loads=None, temp=25.0,
''')
rep('''            sen = [(r_, p_) for r_, p_ in list(SENSE) + list(sense) if nl''', '''            sen = [(r_, p_) for r_, p_ in list(SENSE) + list(sense) + [("NT2", "1")] if nl''')
rep('''                              + (f", the slow ramp x{slow:g}" if slow != 1 else ""))
                return s_
''', '''                              + (f", the slow ramp x{slow:g}" if slow != 1 else ""))
                t_, i_ = s_.t(), isense0(s_, "NT2", "1")
                nt2.append((title, max(abs(x) for x in i_), abs(integrate(t_, i_, 0.8 * t_[-1], t_[-1])) / (0.2 * t_[-1]),
                            integrate(t_, [x * x for x in i_])))
                return s_
''')
open(p, "w", encoding="utf-8").write(t)
