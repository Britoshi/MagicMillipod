#!/usr/bin/env python3
"""Route the power copper of the MagicMillipod carrier (rev B.5), headless, from the unrouted board.

One command (from anywhere):
    python3 kicad/route/route_power.py            # re-runs itself under KiCad's Python if needed
    python3 kicad/route/route_power.py --selftest # also proves the gates fail on a bad board
    python3 kicad/route/route_power.py --check-necks BOARD   # zone-neck and GND-return gates only, on any board

Reads   kicad/build/unrouted.kicad_pcb  (never written)
Writes  kicad/route/power_routed.kicad_pcb (+ .kicad_pro, .kicad_dru, fp-lib-table beside it),
        kicad/route/drc.json, kicad/route/*.svg, kicad/route/*.png
Exit 0 only if the DRC gate (check_drc()), the zone-neck gate (neck_gate()) and the ground-return gate
(gnd_return_gate(), a resistor-grid solve of both GND pours with KiCad's ngspice) pass.

Every coordinate below is in mm, origin top-left, y down (the board's own frame). Pad positions are read
from the board at run time; corridor coordinates (the x or y a track runs along) are fixed numbers chosen
from the placement and are re-checked by DRC on every run.
"""
import json
import math
import os
import shutil
import subprocess
import sys
from array import array

KICAD_PY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
try:
    import pcbnew  # noqa: E402
except ImportError:  # plain python3: re-run under KiCad's own interpreter
    if os.path.exists(KICAD_PY) and os.path.realpath(sys.executable) != os.path.realpath(KICAD_PY):
        os.execv(KICAD_PY, [KICAD_PY] + sys.argv)
    sys.exit("pcbnew not importable and KiCad's Python not found at " + KICAD_PY)

HERE = os.path.dirname(os.path.abspath(__file__))
KDIR = os.path.dirname(HERE)                       # ROOT/kicad
SRC = os.path.join(KDIR, "build", "unrouted.kicad_pcb")
SRC_BASE = os.path.splitext(SRC)[0]
OUT = os.path.join(HERE, "power_routed.kicad_pcb")
CLI = shutil.which("kicad-cli") or "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"

F, B = pcbnew.F_Cu, pcbnew.B_Cu
mm = pcbnew.FromMM
to_mm = pcbnew.ToMM

# Widths (mm). Class minimums from NETCLASSES.md; wider where the room allows.
W_IN = 5.30      # PWR_IN  (VIN_RAW), 8 A class (RESULTS.md 18.24)
W12 = 2.00       # PWR12 class 1.40; 2.00 where there is room
W12N = 1.40      # PWR12 where it squeezes between pads
W_UV = 2.80      # UV class
W_SPK = 0.95     # SPK class
W5 = 1.50        # PWR5 class 0.65; 1.50 on the long east run
W5M = 1.00       # PWR5 medium
W5S = 0.80       # PWR5 small branches
W5E = 0.65       # PWR5 along the west board edge (between the edge and D3, no room for more)
VIA_D, VIA_DRILL = 0.80, 0.40   # power-class via
AMPS_PER_VIA = 1.0              # assumed current per 0.8/0.4 mm via (see README)

ROUTED_NETS = ["VIN_RAW", "VIN_FUSED", "+12V", "UV_PSU_P", "UV_LIGHT_P", "UV_LIGHT_N",
               "SPK_P", "SPK_N", "+5V"]
CLASS_MIN = {"VIN_RAW": 5.30, "VIN_FUSED": 1.40, "+12V": 1.40, "UV_PSU_P": 2.80,
             "UV_LIGHT_P": 2.80, "UV_LIGHT_N": 2.80, "SPK_P": 0.95, "SPK_N": 0.95, "+5V": 0.65, "GND": 1.00}

board = None
added = []          # every item this script adds (all locked)


def V(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def net(name):
    n = board.FindNet(name)
    if n is None:
        sys.exit("net %s missing from the board" % name)
    return n


def pad(ref, num, want_net, index=0):
    """Centre (x, y) in mm of pad <num> of <ref>; asserts its net. index picks among same-numbered pads."""
    fp = board.FindFootprintByReference(ref)
    if fp is None:
        sys.exit("footprint %s missing" % ref)
    pads = sorted([p for p in fp.Pads() if p.GetNumber() == num],
                  key=lambda p: (p.GetPosition().x, p.GetPosition().y))
    if len(pads) <= index:
        sys.exit("%s pad %s (#%d) missing" % (ref, num, index))
    p = pads[index]
    if p.GetNetname() != want_net:
        sys.exit("%s pad %s is on net %s, expected %s" % (ref, num, p.GetNetname(), want_net))
    return (round(to_mm(p.GetPosition().x), 4), round(to_mm(p.GetPosition().y), 4))


def off(pt, dx, dy):
    return (pt[0] + dx, pt[1] + dy)


def track(netname, layer, width, pts):
    n = net(netname)
    for a, b in zip(pts, pts[1:]):
        if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
            continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(V(*a))
        t.SetEnd(V(*b))
        t.SetWidth(mm(width))
        t.SetLayer(layer)
        t.SetNet(n)
        t.SetLocked(True)
        board.Add(t)
        added.append(t)


def via(netname, x, y):
    v = pcbnew.PCB_VIA(board)
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(F, B)
    v.SetPosition(V(x, y))
    v.SetWidth(mm(VIA_D))
    v.SetDrill(mm(VIA_DRILL))
    v.SetNet(net(netname))
    v.SetLocked(True)
    board.Add(v)
    added.append(v)


def zone(netname, layer, pts, priority, name):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net(netname))
    z.SetZoneName(name)
    z.SetAssignedPriority(priority)            # GND pours are priority 0
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)   # solid: no thermal spokes on a power path
    z.SetLocalClearance(mm(0.2))
    z.SetMinThickness(mm(0.25))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        o.Append(mm(x), mm(y))
    z.SetLocked(True)
    board.Add(z)
    added.append(z)
    return z


def via_row(netname, pts):
    for x, y in pts:
        via(netname, x, y)


def pad_entry(netname, ref, num, sy, width=W_UV, clear=0.2, margin=0.05, b_vias=3):
    """Leave pad <ref>.<num> vertically (sy = +1 south, -1 north) at full <width>: returns the first point
    where a <width> track's round end keeps <clear>+<margin> from every other-net pad (pads taken as their
    bounding boxes, which over-states round and oval pads), and adds a locked zone of the same net that
    joins that point to the pad. The zone fill keeps 0.2 mm from the neighbouring pads.

    Between two neighbouring TO-220 legs that F.Cu zone is only about 2.7 mm wide, under the 2.765 mm IPC
    width for 5 A. So the same rectangle is also poured on B.Cu (the pad is plated through, so its B.Cu side
    carries current too) and joined to the track by <b_vias> vias in a row across the track, 0.9 mm past
    where it starts. The two layers in parallel give about 5.4 mm at the neck; the vias carry B.Cu's share."""
    px, py = pad(ref, num, netname)
    others = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == netname or not p.IsOnLayer(F):
                continue
            bb = p.GetEffectivePolygon(F, pcbnew.ERROR_OUTSIDE).BBox()
            r = (to_mm(bb.GetX()), to_mm(bb.GetY()), to_mm(bb.GetRight()), to_mm(bb.GetBottom()))
            if r[0] < px + 6 and r[2] > px - 6 and r[1] < py + 6 and r[3] > py - 6:
                others.append(r)

    def gap(x, y):
        g = 1e9
        for x0, y0, x1, y1 in others:
            dx = max(x0 - x, 0, x - x1)
            dy = max(y0 - y, 0, y - y1)
            g = min(g, math.hypot(dx, dy))
        return g
    d = 0.0
    while gap(px, py + sy * d) < width / 2 + clear + margin:
        d += 0.02
        if d > 5:
            sys.exit("pad_entry %s.%s: no clear exit" % (ref, num))
    end = (px, round(py + sy * d, 3))
    h = width / 2
    y_far, y_near = py - sy * 1.2, end[1] + sy * (1.6 if b_vias else 0.6)
    rect = [(px - h, y_far), (px + h, y_far), (px + h, y_near), (px - h, y_near)]
    zone(netname, F, rect, 12, "%s pad entry %s.%s" % (netname, ref, num))
    if b_vias:
        # B.Cu: from the leg's centre (the pad's own copper covers the rest) to just past the vias, the least
        # GND pour given up
        zone(netname, B, [(px - h, py), (px + h, py), (px + h, y_near), (px - h, y_near)], 12,
             "%s pad entry %s.%s B.Cu" % (netname, ref, num))
        pitch = (width - VIA_D) / (b_vias - 1)
        via_row(netname, [(px - h + VIA_D / 2 + i * pitch, end[1] + sy * 0.9) for i in range(b_vias)])
    return end


# ----------------------------------------------------------------------------------------------------------
# The routes. Topology (see README.md for the why):
#   12 V input  : J1.1-F1.1 one 5.3 mm track; J1B.1 joins J1.1 by a VIN_RAW zone west of C5 and J1B.1 joins
#                 F2.1 (the UV fuse, rev B.5) by a VIN_RAW zone strip along the south edge (5.3 mm does not fit
#                 in either place; each zone path is gated at its own current, see NECK_PATHS).
#   VIN_FUSED   : zone from F1.2 over the north side of Q1.3 into Q1.2 (Q1.3's +12V leaves to the south).
#   +12V        : Q1.3 south, east along y 79.6 to C1.1 (branch to D1.1), south leg to U3.3 (branch C5.1);
#                 C1.1 north then east along y 70.6, north at x 72.4 (east of H7), west along y 44.4 under
#                 J10, north at x 43.4 west of J10/J2, into J2.1 from the west: innermost of the J2/J10 group.
#                 TP1 is fed on B.Cu from C5.1 (pad to pad, no via) because the VIN_RAW zone cuts it off.
#   SPK pair    : J10 east (SPK_P starts on B.Cu at J10.1, crosses under SPK_N, 3 vias up), outside +12V,
#                 down x 74.6/76.1, east along y 65.0/66.5, down x 93/94.5 east of Q2, west under Q2's legs
#                 (y 81.3/82.8), down to J11.
#   UV loop     : all F.Cu, short: F2.2 -> Q3.2 (UV_PSU_P), Q3.3 -> J7.1 centre (UV_LIGHT_P, branches to D2.1
#                 and D4.1), J7.2 sleeve -> D4.2 -> Q2.2 (UV_LIGHT_N). UV_LIGHT_N leaves Q2.2 north (round Q2's
#                 legs) so the SPK pair can pass under Q2.
#   +5V         : U3.5 east to C2/R29, across F2 between its two holes named 2 and its lead 1, down between F2
#                 and J7, along the south edge under J7/J11/J4/J5/J6,
#                 branches up to J4.1/J5.1/J6.1, U4.14+C3.1 and R25.1. West: U3.5 -> 2 vias -> B.Cu under the
#                 VIN_RAW zone -> 2 vias -> TP2 -> north past J1 -> J9.2 corridor (y 69.3) and the west board
#                 edge (x 0.87) to D3.2 and U2.1.
# ----------------------------------------------------------------------------------------------------------
def route_all():
    # ---------------- VIN_RAW ----------------
    j1_1 = pad("J1", "1", "VIN_RAW")
    f1_1 = pad("F1", "1", "VIN_RAW")
    j1b_1 = pad("J1B", "1", "VIN_RAW")
    f2_1 = pad("F2", "1", "VIN_RAW")
    # 5.3 mm from J1.1 to F1.1. The track ends 0.9 mm short of F1.1's centre (still inside its 2.0 mm pad) so
    # its round end does not reach east and squeeze the VIN_FUSED zone that passes north of Q1.3.
    L = math.hypot(f1_1[0] - j1_1[0], f1_1[1] - j1_1[1])
    f1_end = (f1_1[0] - 0.9 * (f1_1[0] - j1_1[0]) / L, f1_1[1] - 0.9 * (f1_1[1] - j1_1[1]) / L)
    track("VIN_RAW", F, W_IN, [j1_1, f1_end])
    # One zone: west corridor J1.1 -> (east of J1.3, west of F1.2) -> jog west above C5 -> down between TP2 and
    # C5.2 -> J1B.1 -> strip along the south edge under J1B.2, U3, C2.2 -> F2.1 (rev B.5: F2 stands north-south
    # where W1 was, lead 1 at the south end). Fill keeps 0.2 mm off everything else; its narrowest necks are
    # measured and printed after the fill.
    zone("VIN_RAW", F, [
        (12.60, 74.90), (15.95, 74.90), (15.95, 84.00), (11.15, 84.00), (11.15, 92.85), (14.80, 92.85),
        (14.80, 96.00), (18.30, 96.00), (18.30, 93.15), (44.70, 93.15), (44.70, 96.15), (49.30, 96.15),
        (49.30, 94.20), (60.30, 94.20), (60.30, 99.90), (9.60, 99.90), (7.85, 96.50), (7.85, 80.60),
        (12.60, 80.60)], 10, "VIN_RAW input + F2 feed")
    assert f2_1 and j1b_1

    # ---------------- VIN_FUSED ----------------
    pad("F1", "2", "VIN_FUSED")
    pad("Q1", "2", "VIN_FUSED")
    zone("VIN_FUSED", F, [
        (16.30, 76.60), (16.30, 79.40), (20.95, 79.40), (20.95, 75.00), (23.55, 75.00), (23.55, 76.50),
        (25.95, 76.50), (25.95, 72.20), (18.60, 72.20), (18.60, 76.60)], 11, "VIN_FUSED F1-Q1")

    # ---------------- +12V ----------------
    q1_3 = pad("Q1", "3", "+12V")
    u3_3 = pad("U3", "3", "+12V")
    c5_1 = pad("C5", "1", "+12V")
    d1_1 = pad("D1", "1", "+12V")
    c1_1 = pad("C1", "1", "+12V")
    j2_1 = pad("J2", "1", "+12V")
    tp1 = pad("TP1", "1", "+12V")
    y12 = 79.60
    track("+12V", F, W12, [q1_3, (q1_3[0], y12), (c1_1[0] - (y12 - c1_1[1]), y12), c1_1])   # Q1 -> C1
    track("+12V", F, W12N, [(d1_1[0], y12), d1_1])                                    # branch to D1
    xs = q1_3[0] - 0.63
    track("+12V", F, W12, [(q1_3[0], y12), (xs, y12 + 0.63), (xs, u3_3[1] - 0.63), (xs + 0.63, u3_3[1]), u3_3])
    track("+12V", F, W12N, [(xs, c5_1[1]), c5_1])                                     # branch to C5
    # C5.2 (GND): hemmed in on F.Cu by the VIN_RAW zone and C5.1/+12V. Since 2026-12-16 kicad/board_setup.json
    # lists C5 "-" as a solid zone connection, so both GND pours join it solidly (no thermal spokes to starve);
    # the 1.00 mm GND stub that used to stand here as a second spoke is gone.
    track("+12V", B, W12N, [c5_1, (c5_1[0], 86.00), (c5_1[0] - 1.30, 87.30), (tp1[0] + 1.60, 87.30), tp1])
    # C1 -> J2 (amplifier supply), F.Cu all the way
    yA, xA, yJ, xW = 70.60, 72.40, 44.40, 43.40
    track("+12V", F, W12, [c1_1, (c1_1[0], yA + 1.40)])
    track("+12V", F, W12N, [(c1_1[0], yA + 1.40), (c1_1[0] + 1.40, yA), (xA - 1.50, yA), (xA, yA - 1.50)])
    track("+12V", F, W12, [(xA, yA - 1.50), (xA, yJ + 0.70)])
    track("+12V", F, W12, [(xA, yJ + 0.70), (xA - 0.70, yJ), (49.20, yJ)])                # 2.0 east of J10
    track("+12V", F, W12N, [(49.20, yJ), (xW + 0.70, yJ), (xW, yJ - 0.70)])               # 1.4 past J10.2
    track("+12V", F, W12, [(xW, yJ - 0.70), (xW, j2_1[1] + 0.70), (xW + 0.70, j2_1[1]), j2_1])

    # ---------------- SPK pair ----------------
    j10_1 = pad("J10", "1", "SPK_P")
    j10_2 = pad("J10", "2", "SPK_N")
    j11_1 = pad("J11", "1", "SPK_P")
    j11_2 = pad("J11", "2", "SPK_N")
    yN1, yP1 = 40.90, 42.60          # east run out of J10
    xP1, xN1 = 74.60, 76.10          # first descent
    yN2, yP2 = 65.00, 66.50          # east run under the amp's south edge
    xP2, xN2 = 94.15, 95.55          # second descent: east of Q2's heatsink area (x <= 93.615), west of R16.2
    yP3, yN3 = 81.30, 82.80          # west run under Q2's legs
    xP4, xN4 = 86.13, j11_2[0]       # final descent to J11
    yP5 = 89.33                      # SPK_P jog west over J11.2 to J11.1
    track("SPK_N", F, W_SPK, [
        j10_2, (j10_2[0] + 2.25, j10_2[1]), (j10_2[0] + 2.25 + (j10_2[1] - yN1), yN1),
        (xN1 - 1.0, yN1), (xN1, yN1 + 1.0), (xN1, yN2 - 1.5), (xN1 + 1.5, yN2), (xN2 - 1.0, yN2), (xN2, yN2 + 1.0),
        (xN2, yN3 - 1.0), (xN2 - 1.0, yN3), (xN4 + 1.0, yN3), (xN4, yN3 + 1.0), j11_2])
    vx = [51.50, 52.70, 53.90]                                   # SPK_P comes up to F.Cu here
    track("SPK_P", B, W_SPK, [j10_1, (j10_1[0], yP1 - 5.0), (j10_1[0] + 5.0, yP1), (vx[-1], yP1)])
    via_row("SPK_P", [(x, yP1) for x in vx])
    track("SPK_P", F, W_SPK, [
        (vx[0], yP1), (xP1 - 0.6, yP1), (xP1, yP1 + 0.6), (xP1, yP2 - 2.5), (xP1 + 2.5, yP2), (xP2 - 1.0, yP2),
        (xP2, yP2 + 1.0), (xP2, yP3 - 1.0), (xP2 - 1.0, yP3), (xP4 + 1.0, yP3), (xP4, yP3 + 1.0), (xP4, yP5 - 0.5),
        (xP4 - 0.5, yP5), (j11_1[0] + 0.5, yP5), (j11_1[0], yP5 + 0.5), j11_1])

    # ---------------- UV loop ----------------
    # rev B.5: F2.1 is on VIN_RAW (fed by the zone above); W1 and UV_PSU_RAW are gone. J7 is the UV OUT jack:
    # pin 1 (centre) = UV_LIGHT_P, pin 2 (sleeve) = UV_LIGHT_N, pin 3 (switch contact) not connected.
    q3_2 = pad("Q3", "2", "UV_PSU_P")
    f2_2a = pad("F2", "2", "UV_PSU_P", 0)          # sorted by (x, y): the north hole (y 85.09) first
    f2_2b = pad("F2", "2", "UV_PSU_P", 1)
    f2_n, f2_s = sorted([f2_2a, f2_2b], key=lambda q: q[1])
    # TO-220 legs: 2.05 mm pads on a 2.54 mm pitch leave 0.49 mm between pads, so no 2.8 mm track fits
    # between two legs. The middle legs (Q3.2, Q2.2) are therefore entered through a small zone that fills
    # between the neighbouring legs to 0.2 mm (2.63 mm of copper, measured and printed after the fill), and
    # the 2.8 mm track starts where its round end clears the neighbouring legs.
    s0 = pad_entry("UV_PSU_P", "Q3", "2", +1)
    k = 1.50                                        # 45 deg turn west onto F2's north hole's row
    track("UV_PSU_P", F, W_UV, [s0, (q3_2[0], f2_n[1] - k), (q3_2[0] - k, f2_n[1]), f2_n, f2_s])
    q3_3 = pad("Q3", "3", "UV_LIGHT_P")
    d4_1 = pad("D4", "1", "UV_LIGHT_P")
    d2_1 = pad("D2", "1", "UV_LIGHT_P")
    j7_1 = pad("J7", "1", "UV_LIGHT_P")
    yL = q3_3[1] - 0.24                 # 80.40: east along the legs' row, clear of Q3.2
    xL = 75.10
    track("UV_LIGHT_P", F, W_UV, [off(q3_3, 0.72, -0.24), (xL - 1.1, yL), (d4_1[0], yL - (d4_1[0] - xL + 1.1)), d4_1])
    track("UV_LIGHT_P", F, W_UV, [(72.90, yL), (72.90, d2_1[1] + 1.78), d2_1])
    track("UV_LIGHT_P", F, W_UV, [(j7_1[0], yL), j7_1])          # straight down to the jack's centre pin
    q2_2 = pad("Q2", "2", "UV_LIGHT_N")
    d4_2 = pad("D4", "2", "UV_LIGHT_N")
    j7_2 = pad("J7", "2", "UV_LIGHT_N")
    yNn, xNn = 76.00, 81.90             # north of Q2's legs; the 45 deg turn must clear Q2.1's top corner
    yS = 93.20                          # west to the sleeve pad, south of J7.3 (the unconnected switch pad)
    s1 = pad_entry("UV_LIGHT_N", "Q2", "2", -1)
    track("UV_LIGHT_N", F, W_UV, [s1, (q2_2[0], yNn + 1.4), (q2_2[0] - 1.4, yNn), (xNn + 1.6, yNn),
                                  (xNn, yNn + 1.6), (xNn, d4_2[1] - (xNn - d4_2[0])), d4_2,
                                  (d4_2[0], yS - 1.4), (d4_2[0] - 1.4, yS), (j7_2[0] + (yS - j7_2[1]), yS), j7_2])

    # ---------------- +5V ----------------
    u3_5 = pad("U3", "5", "+5V")
    c2_1 = pad("C2", "1", "+5V")
    r29_1 = pad("R29", "1", "+5V")
    j4_1 = pad("J4", "1", "+5V")
    j5_1 = pad("J5", "1", "+5V")
    j6_1 = pad("J6", "1", "+5V")
    u4_14 = pad("U4", "14", "+5V")
    c3_1 = pad("C3", "1", "+5V")
    r25_1 = pad("R25", "1", "+5V")
    tp2 = pad("TP2", "1", "+5V")
    j9_2 = pad("J9", "2", "+5V")
    d3_2 = pad("D3", "2", "+5V")
    u2_1 = pad("U2", "1", "+5V")
    y5 = u3_5[1]                                   # 92.08
    # east: U3.5 -> C2.1, R29.1 branch, C2.1 -> across F2's column between its north holes (UV_PSU_P) and its
    # lead 1 (VIN_RAW) -> down between F2 and J7 -> south edge
    f2_s2 = max((pad("F2", "2", "UV_PSU_P", i) for i in (0, 1)), key=lambda q: q[1])
    f2_in = pad("F2", "1", "VIN_RAW")
    yx = round((f2_s2[1] + f2_in[1]) / 2, 3)       # 92.71: 0.49 mm from either F2 pad at 1.5 mm
    xa, xw, ys = 53.00, 63.00, 97.90               # turn after R29.2; descent west of J7; south-edge run
    track("+5V", F, W5, [u3_5, (c2_1[0] - (y5 - c2_1[1]), y5), c2_1, (xa, c2_1[1]), (xa + (yx - c2_1[1]), yx),
                         (xw - 1.4, yx), (xw, yx + 1.4), (xw, ys - 1.4), (xw + 1.4, ys)])
    track("+5V", F, W5M, [(r29_1[0], y5), r29_1])
    xr = 141.20                                    # up to R25, west of H4's keep-out
    track("+5V", F, W5, [(xw + 1.4, ys), (xr - 1.0, ys), (xr, ys - 1.0)])
    track("+5V", F, W5M, [(xr, ys - 1.0), (xr, r25_1[1] + (r25_1[0] - xr)), r25_1])
    for p in (j4_1, j5_1, j6_1):
        track("+5V", F, 1.20, [(p[0], ys), p])
    xu = 112.85                                    # between TP3/D5 and U4.1/R14/J5
    track("+5V", F, W5S, [(xu, ys), (xu, u4_14[1])])
    track("+5V", F, W5S, [c3_1, (xu, c3_1[1]), u4_14])
    # west: U3.5 -> vias -> B.Cu under the VIN_RAW zone -> vias -> TP2 -> north
    xv = tp2[0]
    track("+5V", F, W5M, [u3_5, (14.00, y5)])
    via_row("+5V", [(14.00, y5), (15.20, y5)])
    track("+5V", B, W5M, [(15.20, y5), (xv, y5), (xv, y5 - 1.20)])
    via_row("+5V", [(xv, y5), (xv, y5 - 1.20)])
    P = (xv - 2.0, 70.50)                          # junction west of J1
    track("+5V", F, W5S, [(xv, y5), tp2, (xv, 79.20), (xv - 2.0, 77.20), P])
    yc = 69.30                                     # corridor between the Pico's bottom row and J9 / J1 / F1
    track("+5V", F, W5S, [P, (P[0] + (P[1] - yc), yc), (j9_2[0] - 1.0, yc), (j9_2[0], yc + 1.0), j9_2])
    xe = 0.87                                      # west board edge strip, 0.545 mm copper-to-edge
    track("+5V", F, W5E, [P, (xe, P[1] - (P[0] - xe)), (xe, d3_2[1] + (d3_2[0] - xe)), d3_2])
    track("+5V", F, W5S, [d3_2, (d3_2[0], u2_1[1] + 1.70), (d3_2[0] + 1.70, u2_1[1]), u2_1])


# ----------------------------------------------------------------------------------------------------------
# Set-up, fill, checks
# ----------------------------------------------------------------------------------------------------------
def copy_inputs(dst_pcb):
    """Board + the project/rules files KiCad pairs with it (same base name, same folder), all taken from the
    same build/ run as the board: unrouted.kicad_pro carries the net classes, unrouted.kicad_dru the
    per-class minimum widths."""
    for f in (SRC, SRC_BASE + ".kicad_pro", SRC_BASE + ".kicad_dru"):
        if not os.path.exists(f):
            sys.exit("missing input " + f)
    base = os.path.splitext(dst_pcb)[0]
    shutil.copyfile(SRC, dst_pcb)
    with open(SRC_BASE + ".kicad_pro") as f:
        pro = json.load(f)
    pro.setdefault("meta", {})["filename"] = os.path.basename(base) + ".kicad_pro"
    with open(base + ".kicad_pro", "w") as f:
        json.dump(pro, f, indent=2)
    shutil.copyfile(SRC_BASE + ".kicad_dru", base + ".kicad_dru")
    # library table: ${KIPRJMOD}/../MagicMillipod.pretty resolves from route/ exactly as it does from build/
    lib = os.path.join(KDIR, "build", "fp-lib-table")
    if os.path.exists(lib):
        shutil.copyfile(lib, os.path.join(os.path.dirname(dst_pcb), "fp-lib-table"))


def fill_and_save(path):
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(path)


def ipc_width(amps, dt=10.0):
    """Track width (mm) for <amps> on an outer layer, 1 oz copper (1.378 mil), <dt> C rise: IPC-2221
    I = 0.048 x dT^0.44 x A^0.725 (A in square mils), the formula kicad/NETCLASSES.md uses (5 A -> 2.765 mm)."""
    area = (amps / (0.048 * dt ** 0.44)) ** (1 / 0.725)
    return area / 1.378 * 0.0254


# Every current path that runs through a power zone, with the worst current that can flow along it
# (tests/numbers/RESULTS.md and kicad/NETCLASSES.md). Zones listed together are on different layers, in
# parallel: their necks add up, and the vias joining them must carry the B.Cu share.
#   (zones, anchors per zone, worst current A, where that current comes from)
# Anchors: "REF.PAD" (all pads with that number), "TRACKS" (the net's tracks on that layer, as one piece of
# copper), "VIAS" (the net's vias inside the zone, as one piece).
NECK_PATHS = [
    # rev B.5: one 12 V input for board + amplifier + UV light (tests/numbers/RESULTS.md section 18, table
    # "VIN_RAW currents for copper sizing"). The input carries F1's 3 A + F2's 5 A = 8 A (18.24, hold at 23 C), but
    # it splits at the inlet pad: from J1.1 the 5.3 mm track takes F1's share and this zone F2's; from J1B.1 the
    # strip takes F2's share and the J1B-J1 leg F1's. So no stretch of the zone carries the 8 A.
    (["VIN_RAW input + F2 feed"], [["J1.1", "J1B.1"]], 5.0,
     "J1 feeding: the UV current (F2 holds 5 A, RESULTS.md 18.26) runs J1 -> this leg -> J1B -> the strip -> F2; "
     "J1B feeding: only the board current (F1 holds 3 A, 18.25) runs J1B -> this leg -> J1 -> F1"),
    (["VIN_RAW input + F2 feed"], [["J1B.1", "F2.1"]], 5.0,
     "the UV current from either input (F2 holds 5 A, RESULTS.md 18.26)"),
    (["VIN_FUSED F1-Q1"], [["F1.2", "Q1.2"]], 3.0,
     "board current through F1 (3 A hold, RESULTS.md 13.25 and 18.25); the UV current never passes F1"),
    (["UV_PSU_P pad entry Q3.2", "UV_PSU_P pad entry Q3.2 B.Cu"], [["Q3.2", "TRACKS"], ["Q3.2", "VIAS"]], 5.0,
     "UV current, 5 A hold (RESULTS.md 13.24, 18.26)"),
    (["UV_LIGHT_N pad entry Q2.2", "UV_LIGHT_N pad entry Q2.2 B.Cu"], [["Q2.2", "TRACKS"], ["Q2.2", "VIAS"]], 5.0,
     "UV current, 5 A hold (RESULTS.md 13.24, 18.27)"),
    # The UV light's return: Q2's source to the input's ground pin, in the two GND pours in parallel (RESULTS.md
    # 18.27, row 4 of that table: "Q2 source to ground", 5 A). Both ends are plated-through pads joined solidly
    # to both pours (board_setup.json solid_zone_pins), so each layer carries its share pad to pad and no via is
    # needed. These two rows check the widest SINGLE corridor for the UV share only (5 A). The whole input ground
    # return (row 1: 8 A to J1B.2, 5 A to J1.2), with parallel corridors, both layers and the stitching vias, is
    # gated by gnd_return_gate() below (a resistor-grid solve of both pours).
    (["GND pour F.Cu", "GND pour B.Cu"], [["Q2.3", "J1.2"], ["Q2.3", "J1.2"]], 5.0,
     "UV return only, 5 A, J1 feeding (RESULTS.md 18.27)", "pad to pad"),
    (["GND pour F.Cu", "GND pour B.Cu"], [["Q2.3", "J1B.2"], ["Q2.3", "J1B.2"]], 5.0,
     "UV return only, 5 A, J1B feeding (RESULTS.md 18.27)", "pad to pad"),
]


def zone_anchor(z, fill, name):
    """(sample points, count) of one anchor inside the zone's fill on the zone's layer."""
    layer, nc = z.GetLayer(), z.GetNetCode()
    pts, count = [], 0
    if name == "TRACKS":
        for t in board.GetTracks():
            if t.GetNetCode() == nc and t.Type() == pcbnew.PCB_TRACE_T and t.GetLayer() == layer:
                a, b = t.GetStart(), t.GetEnd()
                n = max(1, int(to_mm(t.GetLength()) / 0.2))
                pts += [pcbnew.VECTOR2I(int(a.x + (b.x - a.x) * i / n), int(a.y + (b.y - a.y) * i / n))
                        for i in range(n + 1)]
    elif name == "VIAS":
        for t in board.GetTracks():
            if t.GetNetCode() == nc and t.Type() == pcbnew.PCB_VIA_T and fill.Contains(t.GetPosition()):
                pts.append(t.GetPosition())
                count += 1
    else:
        # a plated-through pad takes or gives its current at the drill wall (the lead), so the anchor is a ring
        # just outside the hole: the copper between the hole and the zone (inside the pad, between neighbouring
        # legs) is part of the path being measured. A pad without a hole is anchored on its outline.
        ref, num = name.split(".")
        fp = board.FindFootprintByReference(ref)
        for p in (fp.Pads() if fp else []):
            if p.GetNumber() == num and p.GetNetCode() == nc and p.IsOnLayer(layer):
                count += 1
                if p.GetDrillSizeX() > 0:
                    h = p.GetEffectiveHoleShape()
                    a, b, rr = h.GetSeg().A, h.GetSeg().B, h.GetWidth() / 2 + mm(0.05)
                    n = max(1, int(to_mm((b - a).EuclideanNorm()) / 0.25))
                    for i in range(n + 1):
                        cx, cy = a.x + (b.x - a.x) * i / n, a.y + (b.y - a.y) * i / n
                        pts += [pcbnew.VECTOR2I(int(cx + rr * math.cos(k * math.pi / 12)),
                                                int(cy + rr * math.sin(k * math.pi / 12))) for k in range(24)]
                else:
                    poly = p.GetEffectivePolygon(layer, pcbnew.ERROR_INSIDE)
                    pts += [p.GetPosition()] + [poly.CVertex(i) for i in range(poly.TotalVertices())]
    return [q for q in pts if fill.Contains(q)], count


def joined(fill, anchors, r):
    """True if a strip of copper 2r wide inside <fill> links all <anchors> (lists of points): the fill eroded by
    r (= the centres of every disk of radius r that fits) has one connected piece that comes within r of each
    anchor. An anchor touching several pieces bridges them (it is copper itself)."""
    s = pcbnew.SHAPE_POLY_SET(fill)
    # KiCad stores a zone fill FRACTURED: every hole is joined to the outline by a zero-width cut. Eroding that
    # as it is opens each cut into a 2r-wide gap and splits a big pour (the GND pours, with hundreds of pad
    # holes) along the cut lines, so the neck came out far too small. Rebuild the real holes first.
    s.Unfracture()
    if r > 0:
        s.Deflate(mm(r), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.005))
    comps = []
    for i in range(s.OutlineCount()):
        c = s.UnitSet(i)
        if r > 0:
            c.Inflate(mm(r), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.005))
        comps.append(c)
    groups = []
    for pts in anchors:
        hit = {i for i, c in enumerate(comps) for q in pts if c.Contains(q)}
        if not hit:
            return False
        groups.append(hit)
    merged = set(groups[0])
    grew = True
    while grew:
        grew = False
        for g in groups:
            if g & merged and not g <= merged:
                merged |= g
                grew = True
    return all(g <= merged for g in groups)


def neck_of(fill, anchors):
    """Widest strip (mm) of the fill that still links the anchors (binary search on joined())."""
    if not anchors or not all(anchors) or not joined(fill, anchors, 0.0):
        return 0.0
    lo, hi = 0.0, 5.0
    for _ in range(18):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if joined(fill, anchors, mid) else (lo, mid)
    return 2 * lo


def neck_gate(verbose=True):
    """For each current path through a power zone: shrink the zone's fill by half the IPC width needed for
    that path's worst current and check the path's pads are still joined (one layer), or check the layers'
    necks add up to that width and the stitching vias carry the B.Cu share (zones in parallel). Every
    power zone must be on some path. Returns (rows, problems)."""
    power = {z.GetZoneName() for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() != "GND"}
    zones = {z.GetZoneName(): z for z in board.Zones() if not z.GetIsRuleArea()}
    problems, rows, seen = [], [], set()
    for names, anchor_sets, amps, why, *how in NECK_PATHS:
        pad_to_pad = "pad to pad" in how
        need = ipc_width(amps)
        necks, vias = [], 0
        for zn, anames in zip(names, anchor_sets):
            z = zones.get(zn)
            if z is None:
                problems.append("zone '%s' missing" % zn)
                necks.append(0.0)
                continue
            seen.add(zn)
            fill = z.GetFilledPolysList(z.GetLayer())
            anchors = []
            for an in anames:
                pts, cnt = zone_anchor(z, fill, an)
                anchors.append(pts)
                if an == "VIAS":
                    vias = cnt
            necks.append(neck_of(fill, anchors))
            if len(names) == 1 and not joined(fill, anchors, need / 2):
                problems.append("%s: %s not joined at %.3f mm" % (zn, " - ".join(anames), need))
        total = sum(necks)
        b_share = amps * necks[1] / total if len(necks) > 1 and total > 0 else 0.0
        ok = total + 1e-9 >= need and (len(necks) == 1 or pad_to_pad or b_share <= vias * AMPS_PER_VIA)
        if not ok:
            problems.append("%s: %s neck %.2f mm < %.3f mm needed for %.2f A%s" % (
                names[0], " - ".join(anchor_sets[0]), total, need, amps,
                "" if len(necks) == 1 or pad_to_pad else " (or %d vias for %.2f A)" % (vias, b_share)))
        rows.append((names, anchor_sets[0], necks, total, amps, need, None if pad_to_pad else vias, b_share, ok, why))
    for zn in power:
        if zn not in seen:
            problems.append("power zone '%s' is on no current path in NECK_PATHS" % zn)
    if verbose:
        print("\nPower zone necks against the IPC-2221 width (1 oz, 10 C rise) for each path's worst current:")
        for names, ends, necks, total, amps, need, vias, b_share, ok, why in rows:
            lay = " + ".join("%.2f" % n for n in necks)
            print("  %-27s %-15s neck %-11s = %.2f mm, %.1f A needs %.3f mm%s  %s" % (
                names[0], " - ".join(ends), lay, total, amps, need,
                "; %d vias carry %.2f A" % (vias, b_share) if len(necks) > 1 and vias is not None
                else ("; pad to pad, B.Cu carries %.2f A" % b_share if len(necks) > 1 else ""), "OK" if ok else "FAIL"))
        for p in problems:
            print("  FAIL " + p)
    return rows, problems


# ----------------------------------------------------------------------------------------------------------
# The 12 V input's ground return (RESULTS.md 18.24 row 1): a resistor-grid solve of both GND pours
# ----------------------------------------------------------------------------------------------------------
# The return current enters GND at a few pads and leaves at the input's ground pin. Both pours carry it, in
# parallel, joined by the plated holes of the GND pads and vias, so no single corridor tells the story (the widest
# single B.Cu corridor to J1B.2 is under the 5.29 mm 8 A needs). So the copper of both layers is cut into a grid,
# every grid step is a resistor, every GND via and plated GND pad joins the layers through its hole wall, and
# ngspice (KiCad's own, KLU solver) gives the current everywhere. The gate then asks, per layer, whether the copper
# anywhere carries more current per mm of width than an IPC-2221 track of the needed width does (see
# gnd_return_gate()).
GND_PITCH = 0.5          # mm, grid pitch. The copper is shrunk by half a pitch first, so it is never overstated
CU_RHO = 1.72e-8         # ohm m, copper at 20 C
CU_T = 0.035             # mm, 1 oz outer copper (the thickness ipc_width() uses)
PLATE_T = 0.020          # mm, hole-wall plating (IPC-6012 class 2 average); a soldered lead only adds to it
GND_UV_ENTRY = "Q2.3"    # Q2's source: the UV light's return (5 A, RESULTS.md 18.26/18.27) enters GND here
# where the board current (F1's 3 A hold, RESULTS.md 18.25) can enter GND: the amplifier's supply ground J2.2
# (J10 carries only the speaker pair SPK_P/SPK_N), the regulator U3's GND pin, and C1's and C2's minus pads.
# Its split between them is not known, so each takes the whole 3 A in turn (the worst of the four counts).
GND_BOARD_ENTRIES = ["J2.2", "U3.4", "C1.2", "C2.2"]
UV_AMPS, BOARD_AMPS = 5.0, 3.0
# the input's ground pin, and the most current that returns to it
GND_SINKS = [("J1B.2", 8.0, "J1B screw terminal: UV 5 A + board 3 A, F2 and F1 hold currents together "
                            "(RESULTS.md 18.24 row 1)"),
             ("J1.2", 5.0, "J1 DC jack: at most 5 A in all, the jack's rating (RESULTS.md 18.20)")]
LIBNGSPICE = [os.path.join(KICAD_PY.split("/Python.framework")[0], "libngspice.0.dylib"),
              os.path.join(os.path.dirname(os.path.realpath(sys.executable)).split("/Python.framework")[0],
                           "libngspice.0.dylib")]


def gnd_scenarios():
    """(sink pad, total A, {source pad: A}, label) for every case the gate checks."""
    out = []
    for k in GND_BOARD_ENTRIES:
        out.append(("J1B.2", UV_AMPS + BOARD_AMPS, {GND_UV_ENTRY: UV_AMPS, k: BOARD_AMPS},
                    "UV %g A + board %g A at %s" % (UV_AMPS, BOARD_AMPS, k)))
    out.append(("J1.2", 5.0, {GND_UV_ENTRY: 5.0}, "UV 5 A"))
    for k in GND_BOARD_ENTRIES:
        out.append(("J1.2", 5.0, {GND_UV_ENTRY: 5.0 - BOARD_AMPS, k: BOARD_AMPS},
                    "UV %g A + board %g A at %s" % (5.0 - BOARD_AMPS, BOARD_AMPS, k)))
    return out


class NgSpice:
    """The smallest driver for KiCad's shared ngspice library (as tests/sim/run_sim.py drives it)."""
    _one = None

    @classmethod
    def get(cls):
        if cls._one is None:
            cls._one = cls()
        return cls._one

    def __init__(self):
        import ctypes
        from ctypes import CFUNCTYPE, POINTER, Structure, c_bool, c_char_p, c_double, c_int, c_short, c_void_p

        class VecInfo(Structure):
            _fields_ = [("v_name", c_char_p), ("v_type", c_int), ("v_flags", c_short),
                        ("v_realdata", POINTER(c_double)), ("v_compdata", c_void_p), ("v_length", c_int)]
        lib_path = next((p for p in LIBNGSPICE if os.path.exists(p)), None)
        if lib_path is None:
            raise RuntimeError("KiCad's ngspice library not found (looked for %s)" % ", ".join(LIBNGSPICE))
        self.out = []
        send = CFUNCTYPE(c_int, c_char_p, c_int, c_void_p)
        quit_ = CFUNCTYPE(c_int, c_int, c_bool, c_bool, c_int, c_void_p)
        data = CFUNCTYPE(c_int, c_void_p, c_int, c_int, c_void_p)
        init = CFUNCTYPE(c_int, c_void_p, c_int, c_void_p)
        bg = CFUNCTYPE(c_int, c_bool, c_int, c_void_p)
        self._cb = (send(lambda s, i, p: self.out.append(s.decode(errors="replace")) or 0), send(lambda s, i, p: 0),
                    quit_(lambda st, u, q, i, p: self.out.append("stderr ngspice exit request %d" % st) or 0),
                    data(), init(), bg(lambda r, i, p: 0))
        lib = ctypes.CDLL(lib_path)
        lib.ngSpice_Init.argtypes = [send, send, quit_, data, init, bg, c_void_p]
        lib.ngSpice_Command.argtypes = [c_char_p]
        lib.ngSpice_Circ.argtypes = [POINTER(c_char_p)]
        lib.ngGet_Vec_Info.restype = POINTER(VecInfo)
        lib.ngGet_Vec_Info.argtypes = [c_char_p]
        lib.ngSpice_CurPlot.restype = c_char_p
        if lib.ngSpice_Init(*self._cb, None) != 0:
            raise RuntimeError("ngSpice_Init failed")
        self.lib, self.c_char_p = lib, c_char_p

    def solve(self, lines, sources, names):
        """Load the netlist; for each source in turn (1 A, the others 0) run an operating point and return
        {source: [voltage of each name]} (name "0" is ground)."""
        import re
        lib = self.lib
        self.out.clear()
        lib.ngSpice_Command(b"destroy all")
        arr = (self.c_char_p * (len(lines) + 2))(*[s.encode() for s in lines], b".end", None)
        if lib.ngSpice_Circ(arr) != 0:
            raise RuntimeError("ngSpice_Circ failed: " + " | ".join(self.out[-3:]))
        res = {}
        try:
            for s in sources:
                for s2 in sources:
                    lib.ngSpice_Command(("alter %s dc=%d" % (s2, 1 if s2 == s else 0)).encode())
                self.out.clear()
                lib.ngSpice_Command(b"op")
                bad = [m for m in self.out if re.search(r"error|singular|fatal|fail|abort|cannot|not found", m, re.I)]
                if bad:
                    raise RuntimeError("ngspice: " + " | ".join(bad[:3]))
                plot = (lib.ngSpice_CurPlot() or b"").decode()
                v = []
                for n in names:
                    if n == "0":
                        v.append(0.0)
                        continue
                    info = lib.ngGet_Vec_Info(("%s.%s" % (plot, n)).encode())
                    if not info or not info.contents.v_realdata:
                        raise RuntimeError("ngspice gave no voltage for node %s" % n)
                    v.append(info.contents.v_realdata[0])
                res[s] = v
        finally:
            lib.ngSpice_Command(b"remcirc")
            lib.ngSpice_Command(b"destroy all")
        return res


def gnd_copper(layer, erode, cut=None):
    """Every piece of GND copper on <layer> (pour fill, pads, tracks, via rings) as one polygon set, shrunk by
    <erode> mm, minus cut[layer] (a SHAPE_POLY_SET, for the self-test) if given."""
    ps = pcbnew.SHAPE_POLY_SET()
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.IsOnLayer(layer):
            f = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(layer))
            f.Unfracture()
            ps.BooleanAdd(f)
    extra = pcbnew.SHAPE_POLY_SET()
    for p in board.GetPads():
        if p.GetNetname() == "GND" and p.IsOnLayer(layer):
            p.TransformShapeToPolygon(extra, layer, 0, mm(0.005), pcbnew.ERROR_INSIDE)
    for t in board.GetTracks():
        if t.GetNetname() == "GND" and (t.Type() == pcbnew.PCB_VIA_T or t.GetLayer() == layer):
            t.TransformShapeToPolygon(extra, layer, 0, mm(0.005), pcbnew.ERROR_INSIDE)
    ps.BooleanAdd(extra)
    if cut and layer in cut:
        ps.BooleanSubtract(cut[layer])
    if erode > 0:
        ps.Deflate(mm(erode), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.005))
    return ps


def raster_cells(ps, h, W, H):
    """Grid cells (row * W + column) whose centre (column * h, row * h) lies inside <ps> (even-odd)."""
    rows = [[] for _ in range(H)]
    for oi in range(ps.OutlineCount()):
        for c in [ps.Outline(oi)] + [ps.Hole(oi, k) for k in range(ps.HoleCount(oi))]:
            n = c.PointCount()
            pts = [(to_mm(c.CPoint(k).x), to_mm(c.CPoint(k).y)) for k in range(n)]
            for k in range(n):
                (x1, y1), (x2, y2) = pts[k], pts[k - 1]
                if y1 == y2:
                    continue
                if y1 > y2:
                    x1, y1, x2, y2 = x2, y2, x1, y1
                s = (x2 - x1) / (y2 - y1)
                for r in range(max(0, math.ceil(y1 / h)), min(H - 1, math.ceil(y2 / h) - 1) + 1):
                    rows[r].append(x1 + (r * h - y1) * s)
    cells = set()
    for r, xs in enumerate(rows):
        xs.sort()
        for a in range(0, len(xs) - 1, 2):
            for col in range(max(0, math.ceil(xs[a] / h)), min(W - 1, math.floor(xs[a + 1] / h)) + 1):
                cells.add(r * W + col)
    return cells


def gnd_pad(name):
    ref, num = name.split(".")
    fp = board.FindFootprintByReference(ref)
    ps = [p for p in (fp.Pads() if fp else []) if p.GetNumber() == num]
    if len(ps) != 1 or ps[0].GetNetname() != "GND":
        raise RuntimeError("pad %s missing or not on GND" % name)
    return ps[0]


def gnd_return_gate(verbose=True, cut=None, scenarios=None, pitch=GND_PITCH):
    """Solve the ground return on both GND pours and judge it against the IPC-2221 width (1 oz, 10 C rise).

    Copper: each layer's GND copper, shrunk by half a pitch (so the grid never overstates it), sampled at the grid
    points; neighbouring points on one layer are joined by 1 square of copper. Each GND via and plated GND pad joins
    the layers through its hole wall (plating only: rho x board thickness / (pi x drill x 20 um)). A terminal pad
    (where current enters or leaves) is taken at its hole, where the lead brings the current, as one node on both
    layers.

    Criterion, per scenario (sink, total current I, where it enters): the IPC width W = ipc_width(I) is what one
    track carrying I needs, so such a track has I / W amps per mm of width. On each layer, the RMS current density
    (amps per mm of width) over every square W wide (the copper cells in it; terminal pad lands left out, the
    current must crowd into the pin there) must not exceed I / W. Equivalently, I / (worst RMS density), the
    "equivalent width", must be at least W. Two layers carrying I/2 each through necks w wide count as 2w, as in
    neck_gate(). Why a square W wide: the copper heats the board by J^2 x sheet resistance per area, and the heat
    spreads in copper and FR4 over far more than W, so copper that, square by square, is loaded no more than the
    IPC track runs no hotter than that track. Also: no 0.8/0.4 GND via may carry more than AMPS_PER_VIA.
    Returns (rows, problems); any solver error is a problem (the gate fails)."""
    scenarios = scenarios or gnd_scenarios()
    problems, rows = [], []
    h = pitch
    try:
        bb = board.GetBoardEdgesBoundingBox()
        W, H = int(to_mm(bb.GetRight()) / h) + 2, int(to_mm(bb.GetBottom()) / h) + 2
        cells = [raster_cells(gnd_copper(L, h / 2, cut), h, W, H) for L in (F, B)]
        node = {}
        for li in (0, 1):
            for c in sorted(cells[li]):
                node[(li, c)] = len(node)
        N = len(node)
        thick = to_mm(board.GetDesignSettings().GetBoardThickness())

        def nearest(li, x, y, rr):
            best = None
            for j in range(int((y - rr) / h), int((y + rr) / h) + 2):
                for i in range(int((x - rr) / h), int((x + rr) / h) + 2):
                    k = node.get((li, j * W + i))
                    if k is not None:
                        d = math.hypot(i * h - x, j * h - y)
                        if d <= rr and (best is None or (d, k) < best):
                            best = (d, k)
            return best[1] if best else None

        # terminals: the cells inside each terminal pad's hole, both layers, become one node; the pad's land is
        # left out of the density check
        sinks = sorted({s for s, _, _, _ in scenarios}, key=lambda s: [k for k, _, _ in GND_SINKS].index(s))
        sources = sorted({p for _, _, mix, _ in scenarios for p in mix})
        terms = [sinks[0]] + sorted(set(sources + sinks[1:]))
        term_of, groups, excl = {}, {}, [set(), set()]
        for tn in terms:
            p = gnd_pad(tn)
            hole = p.GetEffectiveHoleShape()
            ax, ay = to_mm(hole.GetSeg().A.x), to_mm(hole.GetSeg().A.y)
            bx, by = to_mm(hole.GetSeg().B.x), to_mm(hole.GetSeg().B.y)
            rr = to_mm(hole.GetWidth()) / 2 + 0.05
            got = []
            for li, L in ((0, F), (1, B)):
                land = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(land, L, 0, mm(0.005), pcbnew.ERROR_OUTSIDE)
                lb = land.BBox()
                for j in range(int(to_mm(lb.GetY()) / h), int(to_mm(lb.GetBottom()) / h) + 2):
                    for i in range(int(to_mm(lb.GetX()) / h), int(to_mm(lb.GetRight()) / h) + 2):
                        k = node.get((li, j * W + i))
                        if k is None:
                            continue
                        x, y = i * h, j * h
                        if land.Contains(pcbnew.VECTOR2I(mm(x), mm(y))):
                            excl[li].add(j * W + i)
                        vx, vy = bx - ax, by - ay
                        l2 = vx * vx + vy * vy
                        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((x - ax) * vx + (y - ay) * vy) / l2))
                        if math.hypot(x - ax - t * vx, y - ay - t * vy) <= rr:
                            got.append(k)
                if not got:          # a hole smaller than the grid: its nearest copper point on this layer
                    k = nearest(li, to_mm(p.GetPosition().x), to_mm(p.GetPosition().y), rr + h)
                    if k is not None:
                        got.append(k)
            if not got:
                raise RuntimeError("terminal %s has no copper on the grid" % tn)
            for k in got:
                term_of[k] = tn
            groups[tn] = got
        # resistors (in squares of copper): grid steps, then the holes that join the layers
        links = []
        for (li, c), k in node.items():
            e = node.get((li, c + 1))
            if e is not None and (c + 1) % W:
                links.append((k, e, 1.0))
            s = node.get((li, c + W))
            if s is not None:
                links.append((k, s, 1.0))
        vias = []
        holes = [(t.GetPosition(), t.GetDrillValue(), t.GetWidth(F), True) for t in board.GetTracks()
                 if t.GetNetname() == "GND" and t.Type() == pcbnew.PCB_VIA_T]
        holes += [(p.GetPosition(), min(p.GetDrillSizeX(), p.GetDrillSizeY()), min(p.GetDrillSizeX(), p.GetDrillSizeY()), False)
                  for p in board.GetPads() if p.GetNetname() == "GND" and p.GetDrillSizeX() > 0
                  and p.IsOnLayer(F) and p.IsOnLayer(B)]
        for pos, drill, dia, is_via in holes:
            x, y, d = to_mm(pos.x), to_mm(pos.y), to_mm(drill)
            a, b = nearest(0, x, y, to_mm(dia) / 2 + h), nearest(1, x, y, to_mm(dia) / 2 + h)
            if a is None or b is None:
                continue
            R = thick * CU_T / (math.pi * d * PLATE_T)
            links.append((a, b, R))
            if is_via and to_mm(drill) < 0.5:
                vias.append((x, y, a, b, R))
        # keep what is joined to the first sink; every terminal must be on it
        adj = [[] for _ in range(N)]
        for a, b, _ in links:
            adj[a].append(b)
            adj[b].append(a)
        seen = bytearray(N)
        stack = list(groups[sinks[0]])
        for k in stack:
            seen[k] = 1
        while stack:
            k = stack.pop()
            nxt = adj[k] + (groups[term_of[k]] if k in term_of else [])
            for q in nxt:
                if not seen[q]:
                    seen[q] = 1
                    stack.append(q)
        for tn in terms:
            if not any(seen[k] for k in groups[tn]):
                raise RuntimeError("%s is not joined to %s by GND copper" % (tn, sinks[0]))
        names = ["n%d" % k for k in range(N)]
        for k, tn in term_of.items():
            names[k] = "0" if tn == sinks[0] else "t_" + tn.replace(".", "_").lower()
        lines = ["* MagicMillipod GND return, %.2f mm grid, 1 ohm = 1 square of copper" % h, ".options klu"]
        for m, (a, b, R) in enumerate(links):
            if seen[a] and names[a] != names[b]:
                lines.append("r%d %s %s %.6g" % (m, names[a], names[b], R))
        isrc = {tn: "i_" + tn.replace(".", "_").lower() for tn in terms[1:]}
        lines += ["%s 0 t_%s dc 0" % (isrc[tn], tn.replace(".", "_").lower()) for tn in terms[1:]]
        idx = [k for k in range(N) if seen[k]]
        volts = NgSpice.get().solve(lines, [isrc[tn] for tn in terms[1:]], [names[k] for k in idx])
        unit = {tn: array("d", [0.0]) * N for tn in terms[1:]}
        for tn in terms[1:]:
            V = unit[tn]
            for k, v in zip(idx, volts[isrc[tn]]):
                V[k] = v
        # Kirchhoff check: each unit solve must deliver 1 A into the grounded sink
        sink_nodes = set(groups[sinks[0]])
        for tn in terms[1:]:
            V = unit[tn]
            into = sum((V[b] if a in sink_nodes else V[a]) / R for a, b, R in links
                       if seen[a] and (a in sink_nodes) != (b in sink_nodes))
            if abs(into - 1.0) > 1e-3:
                raise RuntimeError("solve for %s delivers %.6f A to %s, not 1 A" % (tn, into, sinks[0]))
    except Exception as e:      # the gate cannot be judged: it fails
        problems.append("GND return: the solve failed: %s" % e)
        if verbose:
            print("\nGND return (resistor grid on both pours): FAIL, %s" % e)
        return rows, problems

    rs_mohm = CU_RHO / (CU_T * 1e-3) * 1e3      # sheet resistance, milliohm per square
    W1 = W + 1
    for sink, I, mix, label in scenarios:
        phi = array("d", [0.0]) * N
        for s, a in mix.items():
            if s != sinks[0]:
                V = unit[s]
                for k in idx:
                    phi[k] += a * V[k]
        if sink != sinks[0]:
            V, tot = unit[sink], sum(mix.values())
            for k in idx:
                phi[k] -= tot * V[k]
        need = ipc_width(I)
        n = max(1, int(need / h + 1e-9))
        n -= 1 - n % 2                              # odd, n x pitch <= the IPC width
        half = n // 2
        worst, raw = (0.0, None), (0.0, None)
        for li in (0, 1):
            J2 = array("d", [0.0]) * (W * H)
            cnt = array("d", [0.0]) * (W * H)
            for c in cells[li]:
                k = node[(li, c)]
                if not seen[k] or c in excl[li]:
                    continue
                v, comp = phi[k], []
                for step in (1, W):
                    d = []
                    for sgn in (1, -1):
                        q = node.get((li, c + sgn * step))
                        if q is not None and seen[q] and (step == W or (c + (sgn > 0)) % W):
                            d.append((v - phi[q]) * sgn)
                    comp.append(sum(d) / len(d) / h if d else 0.0)
                J2[c] = comp[0] ** 2 + comp[1] ** 2
                cnt[c] = 1.0
                if J2[c] > raw[0]:
                    raw = (J2[c], (li, c))
            P = array("d", [0.0]) * (W1 * (H + 1))
            Q = array("d", [0.0]) * (W1 * (H + 1))
            for j in range(H):
                ps_, qs_ = 0.0, 0.0
                for i in range(W):
                    ps_ += J2[j * W + i]
                    qs_ += cnt[j * W + i]
                    P[(j + 1) * W1 + i + 1] = P[j * W1 + i + 1] + ps_
                    Q[(j + 1) * W1 + i + 1] = Q[j * W1 + i + 1] + qs_
            for c in cells[li]:
                if not cnt[c]:
                    continue
                j, i = divmod(c, W)
                i0, i1, j0, j1 = max(0, i - half), min(W, i + half + 1), max(0, j - half), min(H, j + half + 1)
                s = P[j1 * W1 + i1] - P[j0 * W1 + i1] - P[j1 * W1 + i0] + P[j0 * W1 + i0]
                m = Q[j1 * W1 + i1] - Q[j0 * W1 + i1] - Q[j1 * W1 + i0] + Q[j0 * W1 + i0]
                if s / m > worst[0]:
                    worst = (s / m, (li, c))
        jw = math.sqrt(worst[0])
        weq = I / jw if jw > 0 else float("inf")
        via_a = max([(abs(phi[a] - phi[b]) / R, x, y) for x, y, a, b, R in vias] or [(0.0, 0.0, 0.0)])
        src_v = {s: phi[groups[s][0]] - (0.0 if sink == sinks[0] else phi[groups[sink][0]]) for s in mix}
        loss = sum(a * src_v[s] for s, a in mix.items()) * rs_mohm * 1e-3    # watts
        ok = weq + 1e-9 >= need and via_a[0] <= AMPS_PER_VIA
        wl, wc = worst[1]
        rl, rc = raw[1]
        rows.append(dict(sink=sink, amps=I, label=label, weq=weq, need=need, win=n * h, j=jw, jlim=I / need,
                         at=("F.Cu", "B.Cu")[wl], x=(wc % W) * h, y=(wc // W) * h, raw=math.sqrt(raw[0]),
                         raw_at=("F.Cu", "B.Cu")[rl], raw_x=(rc % W) * h, raw_y=(rc // W) * h, via=via_a,
                         drop_mv=src_v[GND_UV_ENTRY] * rs_mohm, loss=loss, ok=ok))
        if not ok:
            problems.append("GND return to %s, %s: equivalent width %.2f mm < %.3f mm needed for %g A%s" % (
                sink, label, weq, need, I, "" if via_a[0] <= AMPS_PER_VIA else
                "; a GND via at (%.1f, %.1f) carries %.2f A > %.1f A" % (via_a[1], via_a[2], via_a[0], AMPS_PER_VIA)))
    if verbose:
        print("\nGND return, both pours solved as a %.2f mm resistor grid (%d nodes, %d GND vias, ngspice KLU):" % (
            h, sum(seen), len(vias)))
        print("  per layer, RMS current per mm of width over every square as wide as the IPC width, against I / W:")
        for r in rows:
            print("  %-6s %4.1f A  %-27s eq. width %5.2f mm (worst %.2f A/mm over %.1f mm squares, %s at %.1f, %.1f), "
                  "needs %.3f mm; %.1f mV at Q2.3, %.2f W in the pours; peak GND via %.2f A  %s" % (
                      r["sink"], r["amps"], r["label"], r["weq"], r["j"], r["win"], r["at"], r["x"], r["y"], r["need"],
                      r["drop_mv"], r["loss"], r["via"][0], "OK" if r["ok"] else "FAIL"))
        uv = groups[GND_UV_ENTRY][0] if GND_UV_ENTRY in groups else None
        for s in sinks:
            mine = [r for r in rows if r["sink"] == s]
            w = min(mine, key=lambda r: r["weq"])
            p = max(mine, key=lambda r: r["raw"])
            r_uv = None
            if uv is not None:
                V = unit[GND_UV_ENTRY]
                r_uv = V[uv]
                if s != sinks[0]:
                    g = groups[s][0]
                    r_uv += unit[s][g] - V[g] - unit[s][uv]
            print("  %s: worst equivalent width %.2f mm against %.3f mm (%s)%s; one grid cell's peak %.2f A/mm on %s "
                  "at (%.1f, %.1f) (not the criterion: a %.2f mm cell)" % (
                      s, w["weq"], w["need"], w["label"], "" if r_uv is None else
                      "; resistance Q2.3 to %s %.2f mOhm (%.2f squares)" % (s, r_uv * rs_mohm, r_uv),
                      p["raw"], p["raw_at"], p["raw_x"], p["raw_y"], h))
        for p in problems:
            print("  FAIL " + p)
    return rows, problems


def net_stats():
    rows = []
    for n in ROUTED_NETS + ["GND"]:
        segs = [t for t in board.GetTracks() if t.GetNetname() == n and t.Type() == pcbnew.PCB_TRACE_T]
        vias = [t for t in board.GetTracks() if t.GetNetname() == n and t.Type() == pcbnew.PCB_VIA_T]
        zs = [z for z in board.Zones() if z.GetNetname() == n and not z.GetIsRuleArea()]
        length = sum(to_mm(t.GetLength()) for t in segs)
        narrow = min((to_mm(t.GetWidth()) for t in segs), default=0.0)
        f_len = sum(to_mm(t.GetLength()) for t in segs if t.GetLayer() == F)
        rows.append((n, len(segs), narrow, length, length - f_len, len(vias), len(zs)))
    return rows


# DRC violation types that fail the gate (clearance, short, hole, edge, keep-out, width), any severity.
FAIL_TYPES = {"clearance", "shorting_items", "tracks_crossing", "hole_clearance", "hole_to_hole", "holes_co_located",
              "copper_edge_clearance", "items_not_allowed", "track_width", "connection_width", "annular_width",
              "drill_out_of_range", "track_dangling", "via_dangling", "zones_intersect", "starved_thermal",
              "isolated_copper", "copper_sliver", "solder_mask_bridge", "net_conflict"}
WATCH_NETS = set(ROUTED_NETS) | {"GND"}


def run_drc(pcb, out_json):
    cmd = [CLI, "pcb", "drc", "--format", "json", "--severity-all", "--units", "mm", "-o", out_json, pcb]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode not in (0, 5) or not os.path.exists(out_json):
        print(r.stdout, r.stderr)
        sys.exit("kicad-cli pcb drc failed (exit %d)" % r.returncode)
    with open(out_json) as f:
        return json.load(f)


def item_nets(desc):
    import re
    return set(re.findall(r"\[([^\]]+)\]", desc))


def check_drc(d, verbose=True):
    """Returns (ok, failing violations, unconnected items on watched nets)."""
    from collections import Counter
    viol = d.get("violations", [])
    bad = [v for v in viol if v["type"] in FAIL_TYPES]
    unc = d.get("unconnected_items", [])
    bad_unc = [u for u in unc if any(n in WATCH_NETS for it in u["items"] for n in item_nets(it["description"]))]
    if verbose:
        print("\nDRC (kicad-cli %s, every severity, zones as filled and saved):" % d.get("kicad_version", "?"))
        for (t, s), c in sorted(Counter((v["type"], v["severity"]) for v in viol).items()):
            print("  %-26s %-8s %3d %s" % (t, s, c, "FAIL" if t in FAIL_TYPES else "(not gated)"))
        print("  unconnected items: %d in total, %d on routed nets or GND" % (len(unc), len(bad_unc)))
        for v in bad:
            print("  FAIL %s: %s" % (v["type"], v["description"]))
            for it in v["items"]:
                print("        %s @ (%.2f, %.2f)" % (it["description"], it["pos"]["x"], it["pos"]["y"]))
        for u in bad_unc:
            print("  UNCONNECTED: " + " | ".join(it["description"] for it in u["items"]))
    return (not bad and not bad_unc), bad, bad_unc


def pictures():
    """Each copper layer as it will be made (GND pours included), a power-only view of both layers (GND pours
    left out, F.Cu red, B.Cu blue) and the 3D renders. PNG copies of the SVGs only if ImageMagick is there."""
    tmp = os.path.join(HERE, "_power_only.kicad_pcb")
    b = pcbnew.LoadBoard(OUT)
    for z in list(b.Zones()):
        if z.GetNetname() == "GND" and not z.GetIsRuleArea():
            b.Remove(z)
    b.Save(tmp)
    svg = ["pcb", "export", "svg", "--mode-single", "--exclude-drawing-sheet", "--page-size-mode", "2"]
    cmds = [
        svg + ["--layers", "F.Cu,Edge.Cuts", "-o", os.path.join(HERE, "top_copper.svg"), OUT],
        svg + ["--layers", "B.Cu,Edge.Cuts", "-o", os.path.join(HERE, "bottom_copper_seen_from_top.svg"), OUT],
        svg + ["--layers", "B.Cu,F.Cu,Edge.Cuts", "-o", os.path.join(HERE, "power_copper_both_layers.svg"), tmp],
        ["pcb", "render", "--side", "top", "-w", "2400", "-h", "1650", "--quality", "basic", "--background",
         "opaque", "-o", os.path.join(HERE, "render_top.png"), OUT],
        ["pcb", "render", "--side", "bottom", "-w", "2400", "-h", "1650", "--quality", "basic", "--background",
         "opaque", "-o", os.path.join(HERE, "render_bottom.png"), OUT],
    ]
    ok = True
    for c in cmds:
        r = subprocess.run([CLI] + c, capture_output=True, text=True)
        if r.returncode != 0:
            print("picture step failed: %s\n%s" % (" ".join(c[:3]), r.stderr[-500:]))
            ok = False
    for ext in (".kicad_pcb", ".kicad_prl", ".kicad_pro"):
        if os.path.exists(tmp[:-10] + ext):
            os.remove(tmp[:-10] + ext)
    magick = shutil.which("magick")
    if magick:
        for name in ("top_copper", "bottom_copper_seen_from_top", "power_copper_both_layers"):
            subprocess.run([magick, "-density", "300", os.path.join(HERE, name + ".svg"), "-background", "white",
                            "-flatten", os.path.join(HERE, name + ".png")], capture_output=True)
    return ok


def selftest():
    """Prove the gate fails: a 0.30 mm UV_LIGHT_N stub and a +5V track laid across a GND pad must both be
    caught. Runs on a scratch copy in route/; the scratch files are deleted afterwards."""
    global board
    tmp = os.path.join(HERE, "_selftest.kicad_pcb")
    base = os.path.splitext(tmp)[0]
    copy_inputs(tmp)
    # 1) the unrouted board must fail on unconnected power/GND items
    d0 = run_drc(tmp, base + "_drc.json")
    _, _, unc0 = check_drc(d0, verbose=False)
    # 2) the routed board plus two deliberate faults must fail on width and on a short/clearance
    shutil.copyfile(OUT, tmp)
    board = pcbnew.LoadBoard(tmp)
    q2_2 = pad("Q2", "2", "UV_LIGHT_N")
    track("UV_LIGHT_N", F, 0.30, [q2_2, (q2_2[0], q2_2[1] + 3.0)])
    c2_2 = pad("C2", "2", "GND")
    track("+5V", F, 0.65, [(c2_2[0] - 3.0, c2_2[1]), (c2_2[0] + 3.0, c2_2[1])])
    board.Save(tmp)
    d = run_drc(tmp, base + "_drc.json")
    ok, bad, _ = check_drc(d, verbose=False)
    types = {v["type"] for v in bad}
    for ext in (".kicad_pcb", ".kicad_pro", ".kicad_dru", "_drc.json", ".kicad_prl"):
        if os.path.exists(base + ext):
            os.remove(base + ext)
    caught = (not ok) and "track_width" in types and bool(types & {"shorting_items", "clearance"})
    # 3) the neck gate must fail if the J1-J1B leg of the VIN_RAW zone had to carry the full 8 A inlet current
    #    (RESULTS.md 18.24: F1 and F2 hold currents together)
    global NECK_PATHS
    keep = NECK_PATHS
    board = pcbnew.LoadBoard(OUT)
    NECK_PATHS = [(keep[0][0], keep[0][1], 8.0, "test")] + keep[1:]
    _, neck_bad = neck_gate(verbose=False)
    NECK_PATHS = keep
    print("SELF-TEST: VIN_RAW J1-J1B leg at 8 A (needs %.2f mm) -> %s" %
          (ipc_width(8.0), "REJECTED as it should be" if neck_bad else "NOT caught"))
    caught = caught and bool(neck_bad)
    # 4) the ground-return gate must fail on a starved ground return: both GND pours cut away in a ring round
    #    J1B.2 (1.8 to 7.8 mm from its centre), leaving it joined to the rest only by a 2 mm wide B.Cu strip
    #    running north. The same gate code runs, on the copper with the cut taken out.
    board = pcbnew.LoadBoard(OUT)
    pos = gnd_pad("J1B.2").GetPosition()
    cx, cy = to_mm(pos.x), to_mm(pos.y)

    def disc(r):
        d = pcbnew.SHAPE_POLY_SET()
        d.NewOutline()
        for k in range(72):
            d.Append(mm(cx + r * math.cos(k * math.pi / 36)), mm(cy + r * math.sin(k * math.pi / 36)))
        return d
    ring = disc(7.8)
    ring.BooleanSubtract(disc(1.8))
    strip = pcbnew.SHAPE_POLY_SET()
    strip.NewOutline()
    for x, y in ((cx - 1.0, cy - 9.0), (cx + 1.0, cy - 9.0), (cx + 1.0, cy), (cx - 1.0, cy)):
        strip.Append(mm(x), mm(y))
    ring_b = pcbnew.SHAPE_POLY_SET(ring)
    ring_b.BooleanSubtract(strip)
    starved = [s for s in gnd_scenarios() if s[0] == "J1B.2"][:1]
    rows, gnd_bad = gnd_return_gate(verbose=False, cut={F: ring, B: ring_b}, scenarios=starved)
    print("SELF-TEST: J1B.2 joined to the GND pours only by a 2 mm B.Cu strip, 8 A -> %s (%s)" % (
        "REJECTED as it should be" if gnd_bad else "NOT caught",
        "; ".join(gnd_bad) if gnd_bad else "equivalent width %.2f mm" % rows[0]["weq"]))
    print("\nSELF-TEST: unrouted board: %d unconnected items on power nets/GND -> %s" %
          (len(unc0), "REJECTED as it should be" if unc0 else "NOT caught"))
    print("SELF-TEST: routed board + 0.30 mm UV stub + 5V over a GND pad -> %s (gate saw: %s)" %
          ("REJECTED as it should be" if caught else "NOT caught", ", ".join(sorted(types)) or "nothing"))
    return caught and bool(unc0) and bool(gnd_bad) and not any("solve failed" in g for g in gnd_bad)


def check_only(path):
    """--check-necks BOARD: run only the zone-neck gate and the GND-return gate on an already routed board (e.g.
    the final one, whose signal tracks and stitching vias change the GND pours)."""
    global board
    board = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    _, problems = neck_gate()
    _, gnd_problems = gnd_return_gate()
    problems += gnd_problems
    print("\nRESULT (%s): %s" % (os.path.basename(path), "PASS" if not problems else "FAIL"))
    sys.exit(0 if not problems else 1)


def main():
    global board
    if "--check-necks" in sys.argv:
        check_only(os.path.abspath(sys.argv[sys.argv.index("--check-necks") + 1]))
    copy_inputs(OUT)
    board = pcbnew.LoadBoard(OUT)
    if len(board.GetTracks()) != 0:
        sys.exit("the input board already has tracks or vias; this script starts from an unrouted board")
    route_all()
    n_items = len(added)
    n_track = sum(1 for a in added if isinstance(a, (pcbnew.PCB_TRACK,)))
    n_zone = sum(1 for a in added if isinstance(a, pcbnew.ZONE))
    fill_and_save(OUT)

    # reload what was written and check it
    board = pcbnew.LoadBoard(OUT)
    tracks = list(board.GetTracks())
    pzones = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() != "GND"]
    locked = sum(1 for t in tracks if t.IsLocked()) + sum(1 for z in pzones if z.IsLocked())
    print("Added %d items (%d tracks+vias, %d zones); %d locked after reload" % (n_items, n_track, n_zone, locked))
    problems = []
    if locked != n_items or len(tracks) != n_track or len(pzones) != n_zone:
        problems.append("lock/count mismatch after reload")

    print("\nPer routed net (tracks only; zones listed below):")
    print("  %-11s %5s %9s %10s %10s %5s %5s" % ("net", "segs", "narrowest", "length", "on B.Cu", "vias", "zones"))
    for n, segs, narrow, length, blen, nv, nz in net_stats():
        print("  %-11s %5d %10s %8.1fmm %8.1fmm %5d %5d" % (n, segs, ("%.2fmm" % narrow) if segs else "-",
                                                             length, blen, nv, nz))
        if segs and narrow + 1e-6 < CLASS_MIN[n]:
            problems.append("%s narrower than its class" % n)
    _, neck_problems = neck_gate()
    problems += neck_problems
    _, gnd_problems = gnd_return_gate()
    problems += gnd_problems
    cut = pcbnew.SHAPE_POLY_SET()
    for z in board.Zones():
        if z.GetLayer() == B and not z.GetIsRuleArea() and z.GetNetname() != "GND":
            cut.BooleanAdd(z.GetFilledPolysList(B))
    cut.Inflate(mm(0.3), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.005))   # + the GND pour's clearance
    print("  B.Cu GND pour given up to power zones (fill + 0.3 mm clearance): %.1f mm2" % (cut.Area() / 1e12))

    d = run_drc(OUT, os.path.join(HERE, "drc.json"))
    ok, _, _ = check_drc(d)
    if not ok:
        problems.append("DRC gate")
    if not pictures():
        problems.append("pictures")
    if "--selftest" in sys.argv and not selftest():
        problems.append("self-test: the gate did not catch a bad board")
    print("\nRESULT: %s" % ("PASS" if not problems else "FAIL: " + "; ".join(problems)))
    sys.exit(0 if not problems else 1)


if __name__ == "__main__":
    main()
