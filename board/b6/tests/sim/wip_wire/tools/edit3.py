import sys
p = sys.argv[1]
t = open(p, encoding="utf-8").read()
def rep(a, b, n=1):
    global t
    assert t.count(a) == n, (t.count(a), a[:80])
    t = t.replace(a, b)
rep('''            raise SimError("ngSpice_Init failed")
''', '''            raise SimError("ngSpice_Init failed")
        # ngspice rewrites every node called "gnd" to the global ground, a subcircuit's own gnd pin included, so a model whose
        # GND stands on PGND_UV or PGND_FR (U9, U10) was read against node 0 instead. This keeps the pin (self-check M.72).
        self._cmd("set no_auto_gnd")
''')
rep('''                cmp=("two", 0.01, 0))

    guarded(R, "M.a", C, mosfet)
''', '''                cmp=("two", 0.01, 0))
        v = op(["VDD vdd 0 12", "VG g 0 1", "VA a 0 1", "IL vdd o 10m", "X1 vdd a g a nc vdd o vdd UCC27524A"])
        R.check("M.72", C, "a model's own gnd pin is connected: UCC27524A with its GND at 1 V, output LOW at 10 mA", v["o"][0], "V", None,
                hand_value=(1.005, "1 V + 10 mA x ROL 0.5 ohm"), cmp=("two", 0.01, 0),
                note="it read 5 mV until 2026-12-18: ngspice joined every pin named gnd to node 0")

    guarded(R, "M.a", C, mosfet)
''')
# plug-in runs long enough for the controller to come up (about 10 ms) and FR_24V to rise
rep('''".tran 10n 300u 0 20n", tstop=300e-6, temp=60.0, para=para_fr(), opts=OPTS_POWER, ic=ic)''',
    '''".tran 1u 30m 0 1u", tstop=30e-3, temp=60.0, para=para_fr(), opts=OPTS_POWER, ic=ic)''')
rep('''                    note=f"at the pads {fmt(b, 'V')}; FR_24V at the end of the 300 us {fmt(s.pin('C22.1')[-1] - s.pin('C22.2')[-1], 'V')}")
''', '''                    note=f"at the pads {fmt(b, 'V')}; FR_24V up to {fmt(s.pin('C22.1')[-1] - s.pin('C22.2')[-1], 'V')} at the end (30 ms)")
''')
open(p, "w", encoding="utf-8").write(t)
