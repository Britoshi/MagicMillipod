import sys
p = sys.argv[1]
t = open(p, encoding="utf-8").read()
def rep(a, b, n=1):
    global t
    assert t.count(a) == n, (t.count(a), a[:80])
    t = t.replace(a, b)

rep('''LIBNGSPICE = "/Applications/KiCad/KiCad.app/Contents/Frameworks/libngspice.0.dylib"
''', '''LIBNGSPICE = "/Applications/KiCad/KiCad.app/Contents/Frameworks/libngspice.0.dylib"

# THE LONG GATE WIRE OF THE FRIDGE SWITCH Q8: its length in mm, one way. PUT THE REAL ROUTED LENGTH HERE once the board is routed.
# FR_DRV_OUT (U7 OUTB to R14, which stands at Q8) and its return, the PGND_FR link from Q8's source to NT2 at U7's GND pin.
# Source: b6/design/AREA_BUDGET.md section 6 draws it about 155 mm long; 1.5 times that stands here until it is routed.
# 0 takes the wire out (the simulation as it was before 2026-12-18). It is in every circuit that holds U7's OUTB or NT2 (build()).
FR_WIRE_MM = 1.5 * 155.0
FR_WIRE_GO_W, FR_WIRE_RET_W, FR_WIRE_GAP, CU_T = 0.4, 1.0, 2.2, 0.035   # mm: the two widths, centre to centre, 1 oz copper (same source)
CU_RHO = 1.724e-5               # ohm mm, copper at 20 C (the least damping; +16 % at 60 C)
''')
rep('''def build(nl, world, scale=None, iparams=None, sense=(), closed=(), cards=None, para=None):
    """Collect every fitted electrical part reachable from the outside world's nets (walking through
    parts, stopping at GND) and return (element lines, DC edges, list of part refs)."""
''', '''def fr_wire(mm=None):
    """The fridge gate wire as {(part, pin): (henries, ohms)} in series with that pin; mm None = FR_WIRE_MM.
    Two parallel flat tracks, current out on one and back on the other, d between centres:
        L = mu0 / (2 pi) x length x [ln(d / g_go) + ln(d / g_ret)],  g = 0.2235 (width + thickness)
    (g: the geometric mean radius of a flat strip with an even current; mu0 / (2 pi) = 0.2 nH/mm). Each track gets its own
    ln term, so the sum is the go-and-return loop, and a current in the return link alone puts that link's share into Q8's
    gate loop. R = rho x length / (width x thickness). The copper fills beside the route, which lower L, are left out."""
    mm = FR_WIRE_MM if mm is None else mm
    if mm <= 0:
        return {}
    leg = lambda w: (0.2e-9 * mm * math.log(FR_WIRE_GAP / (0.2235 * (w + CU_T))), CU_RHO * mm / (w * CU_T))
    return {("U7", "OUTB"): leg(FR_WIRE_GO_W), ("NT2", "1"): leg(FR_WIRE_RET_W)}


def build(nl, world, scale=None, iparams=None, sense=(), closed=(), cards=None, para=None):
    """Collect every fitted electrical part reachable from the outside world's nets (walking through
    parts, stopping at GND) and return (element lines, DC edges, list of part refs)."""
    wire = fr_wire()
''')
rep('''            base = node(net) if net is not None else f"nc_{_ref.lower()}_{pin.lower()}"
''', '''            base = node(net) if net is not None else f"nc_{_ref.lower()}_{pin.lower()}"
            if (_ref, pin) in wire and net is not None and net not in stop:     # the net's name stays at its Q8 end
                s = f"fw_{_ref.lower()}_{pin.lower()}"
                lines.append(f"LF_{_ref}_{pin} {base} {s}_m {wire[(_ref, pin)][0]:.6g}")
                lines.append(f"RF_{_ref}_{pin} {s}_m {s} {wire[(_ref, pin)][1]:.6g}")
                edges.extend([(base, f"{s}_m"), (f"{s}_m", s)])
                base = s
''')
open(p, "w", encoding="utf-8").write(t)
