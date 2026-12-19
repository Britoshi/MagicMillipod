import sys
p = sys.argv[1]
t = open(p, encoding="utf-8").read()
def rep(a, b, n=1):
    global t
    assert t.count(a) == n, (t.count(a), a[:80])
    t = t.replace(a, b)
rep('''    nt2 = []                            # (run, highest, steady, I2t) of the current through NT2 and the PGND_FR link, every run
''', '''    nt2 = []                            # (run, highest, steady, I2t) of the current through NT2 and the PGND_FR link, every run
    start = []                          # (run, net, volts): the net furthest from 0 V at the start of each power-up
    NETS = sorted({n_ for p_ in nl["parts"].values() for n_ in p_["pins"].values() if n_ and n_ != "GND"})
''')
rep('''                              opts=OPTS_POWER, sense=sen, iparams=iparams)
                s_.variant''', '''                              opts=OPTS_POWER, sense=sen, iparams=iparams, nodeset={n_: 0.0 for n_ in NETS})
                if not live:
                    start.append((title,) + max(((n_, s_.net(n_)[0]) for n_ in NETS if node(n_) in s_.vec),
                                                key=lambda x: abs(x[1])))
                s_.variant''')
rep('''    if nt2:
        x = max(nt2, key=lambda r: r[2])
''', '''    if start:
        x = max(start, key=lambda r: abs(r[2]))
        R.check("9.ST", C, f"every one of circuit 9's {len(start)} power-ups starts from 0 V: the furthest any net is from it", abs(x[2]), "V",
                ("<=", 5.1, "only the Mega's own 5 V is on at t = 0"), note=f"{x[1]} at {fmt(x[2], 'V')} in '{x[0]}'")
    if nt2:
        x = max(nt2, key=lambda r: r[2])
''')
open(p, "w", encoding="utf-8").write(t)
