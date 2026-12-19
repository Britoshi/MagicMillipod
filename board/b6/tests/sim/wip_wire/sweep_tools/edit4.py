import sys
p = sys.argv[1]
t = open(p, encoding="utf-8").read()
def rep(a, b, n=1):
    global t
    assert t.count(a) == n, (t.count(a), a[:80])
    t = t.replace(a, b)
rep('''                            ("method=gear itl4=100 abstol=1e-5 vntol=1e-5 reltol=5e-4", 1)]}
''', '''                            ("method=gear itl4=100 abstol=1e-5 vntol=1e-5 reltol=5e-4", 1)]}
# 2026-12-18, with the long gate wire in: some runs take no first step on any of those rungs. 0.1 pF (then 1 pF) from every node to
# ground, less than any real pad has, gets them through; the last two rungs, and the standing choice for circuit 5's wire runs.
OPTS_WIRE = OPTS_POWER + " cshunt=1e-13"
OPTS_LADDER[OPTS_POWER] += [(OPTS_WIRE, 1), (OPTS_POWER + " cshunt=1e-12", 1)]
OPTS_LADDER[OPTS_WIRE] = [(OPTS_WIRE, 4), (OPTS_POWER + " cshunt=1e-12", 1), (OPTS_POWER + " cshunt=1e-12", 4)]
''')
rep('''    """(time, Q8's VGS at its pads, at the die, U7's OUTB pin against GND): the wire lies between OUTB and the rest."""
    pads = [a - b for a, b in zip(s.pin("Q8.G"), s.pin("Q8.S"))]
    outb = s.vec.get("fw_u7_outb") or s.pin("U7.OUTB")
    return s.t(), pads, gate_int(s, "Q8", "PGND_FR"), outb
''', '''    """(time, VGS at Q8's pins, at the die, between the board nets FR_GATE and PGND_FR, U7's OUTB pin against GND). The source pin is
    inside the part of the switching loop that para_fr puts between it and PGND_FR; the gate wire lies between OUTB and Q8."""
    src = s.vec.get("l_q8_s") or s.pin("Q8.S")
    pins = [a - b for a, b in zip(s.pin("Q8.G"), src)]
    nets = [a - b for a, b in zip(s.pin("Q8.G"), s.pin("Q8.S"))]
    return s.t(), pins, gate_int(s, "Q8", "PGND_FR"), nets, s.vec.get("fw_u7_outb") or s.pin("U7.OUTB")
''')
rep("        pk, dip, hi, lo, ring = [], [], [], [], []\n", "        pk, dip, hi, lo, ring, net = [], [], [], [], [], []\n")
rep('''                             f".tran 0.5n {stop:.6g} 0 2n", tstop=stop, temp=60.0, para=para_fr(), opts=OPTS_POWER, iparams=ip, scale=sc,
''', '''                             f".tran 0.5n {stop:.6g} 0 0.5n", tstop=stop, temp=60.0, para=para_fr(), opts=OPTS_WIRE, iparams=ip, scale=sc,
''')
rep("                t, pads, die, outb = fr_gate(s)\n", "                t, pins, die, nets, outb = fr_gate(s)\n")
rep('''                pk.append((max(max(pads), max(die)), tag))
                dip.append((min(min(pads), min(die)), tag))
''', '''                pk.append((max(max(pins), max(die)), tag))
                dip.append((min(min(pins), min(die)), tag))
                net.append((max(nets), min(nets), tag))
''')
rep("max(pads[kb:]) if kb is not None else None, tag))", "max(pins[kb:]) if kb is not None else None, tag))")
rep("the highest (at its pads or at the die)", "the highest (at its pins or at the die)")
rep("the lowest (at its pads or at the die)", "the lowest (at its pins or at the die)")
rep('''                (">=", -20.0, "DS NTMFS5C628NL VGS +/-20 V (DEC 13)"), note=where(x))
''', '''                (">=", -20.0, "DS NTMFS5C628NL VGS +/-20 V (DEC 13)"), note=where(x))
        x = max(net)
        R.info("5.14n", C, f"{wt}: the same between the board nets FR_GATE and PGND_FR (through the 10 nH of switching loop ASSUMED in Q8's "
               "source), the highest", x[0], "V", ("<=", 15.0, "DEC 13: VGS <= 15 V, at the part"),
               note=f"lowest {fmt(min(n_[1] for n_ in net), 'V')}; {x[-1]}. The power loop's ring (about 134 MHz, 20 nH with D8's capacitance) across "
                    "that inductance, not seen at Q8's pins. It is why the return link must land on Q8's source pins")
''')
rep('''; at the pads {fmt(x[1], 'V')}" if x[1]''', '''; at the pins {fmt(x[1], 'V')}" if x[1]''')
rep('''            t, pads, die, _ = fr_gate(s)
            ks = [k for k in range(len(t)) if t[k] >= t_from]
            return max(die[k] for k in ks), max(pads[k] for k in ks)
''', '''            t, pins, die, _, _ = fr_gate(s)
            ks = [k for k in range(len(t)) if t[k] >= t_from]
            return max(die[k] for k in ks), max(pins[k] for k in ks)
''')
t = t.replace('''f"at the pads {fmt(b, 'V')}''', '''f"at the pins {fmt(b, 'V')}''')
rep('''".tran 1n 8u 0 5n", tstop=8e-6, temp=60.0, para=para_fr())''', '''".tran 1n 8u 0 5n", tstop=8e-6, temp=60.0, para=para_fr(), opts=OPTS_WIRE)''')
rep('''tstop=30e-3, temp=60.0, para=para_fr(), opts=OPTS_POWER, ic=ic)''', '''tstop=30e-3, temp=60.0, para=para_fr(), opts=OPTS_WIRE, ic=ic)''')
rep('''f".tran 1n {stop:.6g} 0 2n", tstop=stop, temp=60.0, para=para, opts=OPTS_POWER, scale=sc,''', '''f".tran 1n {stop:.6g} 0 2n", tstop=stop, temp=60.0, para=para, opts=OPTS_WIRE, scale=sc,''')
open(p, "w", encoding="utf-8").write(t)
