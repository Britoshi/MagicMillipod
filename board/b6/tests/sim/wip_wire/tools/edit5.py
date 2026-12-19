import sys
p = sys.argv[1]
t = open(p, encoding="utf-8").read()
def rep(a, b, n=1):
    global t
    assert t.count(a) == n, (t.count(a), a[:80])
    t = t.replace(a, b)
# one finer run (0.1 ns steps) for the net-level ring
rep('''            for n in GATE_COUNTS:
                t_end = t0 + n * COUNT
''', '''            for n, step in [(n, 0.5) for n in GATE_COUNTS] + [(4, 0.1)]:     # the 0.1 ns run resolves the power loop's ring (5.14n)
                t_end = t0 + n * COUNT
''')
rep('''f".tran 0.5n {stop:.6g} 0 0.5n", tstop=stop, temp=60.0, para=para_fr(), opts=OPTS_WIRE, iparams=ip, scale=sc,''',
    '''f".tran 0.1n {stop:.6g} 0 {step:g}n", tstop=stop, temp=60.0, para=para_fr(), opts=OPTS_WIRE, iparams=ip, scale=sc,''')
# row 41 with SETUP on, and NT2 in every run
rep('''    def pulses(t, p, cuts=()):
''', '''        with case("9.41s"):
            # the same loop with SETUP on (U7 powered, both lights LOW). C22 stands on PGND_FR and C15-C17 on PGND_UV, and both sleeves
            # go to drains, so the charge C22 shares comes back through NT1, NT2 and the fridge link: the link's drop lifts Q8's gate
            def ex7(w):
                for tag, pa, pb in (("c", "J12.centre", "J7.centre"), ("s", "J12.sleeve", "J7.sleeve")):
                    a_, b_ = w.n(pa), w.n(pb)
                    w.add(f"BW_L41{tag}", [pa, pb], f"I=V({a_},{b_})*50*0.5*(1+tanh((time-{t0})/1u))", dc=False)
            a = (("F", "J3", "S24", False), ("S", "J1", "S9", False))
            s = run("row 41: the kit lead J12 -> J7, S24 in J3, S9 in J1 (U7 on, both lights LOW)", a, t0 + 20e-3, extra=ex7,
                    sense=[("Q8", "D"), ("NT1", "1")])
            verdict("9.41s", 41, "kit lead looped J12 -> J7 with S24 in J3 and SETUP on, both lights off", s, a)
            t = s.t()
            vg = [x - y for x, y in zip(s.pin("Q8.G"), s.pin("Q8.S"))]
            vd = [x - y for x, y in zip(s.pin("Q8.D"), s.pin("Q8.S"))]
            iq, i2 = s.isense("Q8", "D"), isense0(s, "NT2", "1")
            on = integrate(t, [1.0 if x > 1.0 else 0.0 for x in vg])
            R.info("9.41t", C, "row 41 with SETUP on: Q8's gate-source voltage while C22 shares its charge, the highest", max(vg), "V",
                   ("<=", 1.0, "DEC 13: VGS(th) min about 1.0 V at 60 C"),
                   note=f"over 1.0 V for {fmt(on, 's')}; PGND_FR {fmt(min(netp(s, 'PGND_FR')), 'V')} at the lowest against GND; Q8 then carries "
                        f"{fmt(max(abs(x) for x in iq), 'A')} at most and takes {fmt(integrate(t, [abs(x * y) for x, y in zip(vd, iq)]), 'J')}. "
                        "No strip is on either lead, so nothing lights")
            e2 = integrate(t, [x * x for x in i2], t0 - 1e-3, t0 + 2e-3)
            R.info("9.41u", C, "row 41 with SETUP on: current through NT2 and the fridge link, the highest (a pulse; the 2 A rule is for steady "
                   "current)", max(abs(x) for x in i2), "A",
                   note=f"I2t {fmt(e2, 'A2s')}: about {e2 * CU_RHO * 1e-3 / ((FR_WIRE_RET_W * CU_T * 1e-6) ** 2 * 3.45e6):.2g} C in a {FR_WIRE_RET_W:g} mm "
                        "track of 1 oz (no heat lost)")

    def pulses(t, p, cuts=()):
''')
rep('''        R.floating(f"9.F{fn.__name__[:4]}", C, guarded(R, f"9.E{fn.__name__[:4]}", C, fn))
''', '''        R.floating(f"9.F{fn.__name__[:4]}", C, guarded(R, f"9.E{fn.__name__[:4]}", C, fn))
    if nt2:
        x = max(nt2, key=lambda r: r[2])
        R.check("9.NT2", C, f"NT2 and the fridge link, every one of circuit 9's {len(nt2)} runs: the highest steady current", x[2], "A",
                ("<=", 2.0, "DEC 11 row 31 / 17.4: NT1, NT2 and this link sized for 2 A"), note=f"in '{x[0]}' (mean of the run's last 20 %)")
        x = max(nt2, key=lambda r: r[1])
        R.info("9.NT2p", C, "the same: the highest pulse", x[1], "A", note=f"in '{x[0]}', I2t {fmt(x[3], 'A2s')}; runs over 1 A: "
               + ("; ".join(f"{r[0]} {fmt(r[1], 'A')}" for r in sorted(nt2, key=lambda r: -r[1]) if r[1] > 1.0) or "none"))
''')
open(p, "w", encoding="utf-8").write(t)
