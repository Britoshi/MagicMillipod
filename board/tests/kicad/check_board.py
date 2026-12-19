#!/usr/bin/env python3
"""Independent check of a MagicMillipod carrier board file (.kicad_pcb).

Usage:
    python3 tests/kicad/check_board.py BOARD.kicad_pcb [--routed] [--json OUT.json]
                                       [--workdir DIR] [--no-drc] [--lead-measure diagonal|width]

Exit 0 only if every gated check passes.  The board is checked against the
design data files (design/netlist.json, design/placement.json,
tests/numbers/RESULTS.md) and against datasheet facts copied by hand from
design/parts_mechanical.md (each table below names its section).  The board
generator's code (kicad/make_board.py, make_footprints.py, drc_check.py,
pinmap.json) is deliberately NOT read.

The board folder is never written to: the board, its same-name .kicad_pro and
.kicad_dru, and the fp-lib-table are copied into a work folder, and every
pcbnew load and kicad-cli run uses that copy.  The input files are hashed
before and after the run.

Check groups:
  A  read-back of parts, values, pins and nets against netlist.json + placement.json
  B  board outline, mounting holes and their keep-outs
  C  footprint audit against datasheet facts (pin order, polarity marks, drills)
  D  copper width per power net (IPC-2221, external layer, 1 oz, 10 C rise)
  E  silkscreen texts and connector labels
  F  kicad-cli DRC (zones refilled first)

Result statuses: PASS, FAIL (gated), NOTCONF (could not be confirmed from the
data available, not gated), INFO (not gated).
"""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KICAD_PY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"

try:
    import pcbnew  # noqa: E402
except ImportError:  # re-run under KiCad's own Python, which carries pcbnew
    if os.path.exists(KICAD_PY) and os.path.realpath(sys.executable) != os.path.realpath(KICAD_PY):
        os.execv(KICAD_PY, [KICAD_PY, os.path.abspath(__file__)] + sys.argv[1:])
    sys.stderr.write("pcbnew not found; run with KiCad's Python: %s\n" % KICAD_PY)
    sys.exit(2)

ROOT = Path(__file__).resolve().parents[2]
TOL_POS = 0.05      # mm, pad-to-pin match (the brief)
TOL_DRILL = 0.01    # mm, drills are specified to 0.01 mm
EPS_RULE = 0.01     # mm, rounding allowance on the "drill >= lead + 0.2 mm" rule
KEEPOUT_TOL = 0.05  # mm, a polygonised keep-out may sit this far inside the true circle

mm = pcbnew.ToMM
UNC = "unconnected-("   # prefix of the single-pin nets KiCad gives unused pins


def nm(v):
    return pcbnew.FromMM(v)


def P(v):
    return (mm(v.x), mm(v.y))


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def norm(a):
    return math.hypot(a[0], a[1])


def unit(a):
    n = norm(a)
    return (a[0] / n, a[1] / n) if n else (0.0, 0.0)


def dist(a, b):
    return norm(sub(a, b))


def left_of_viewer(v):
    """Board frame is y-down (as on screen).  A viewer looking along v has
    'left' = (v_y, -v_x).  Example: looking north v=(0,-1) -> left=(-1,0), west."""
    return (v[1], -v[0])


def rigid_fit(src, dst):
    """Best rotation+translation (no mirror) taking src points to dst points.
    Both frames are y-down top views, so a mirrored footprint cannot fit.
    Returns (max residual mm, angle deg, transform function)."""
    n = len(src)
    cs = (sum(p[0] for p in src) / n, sum(p[1] for p in src) / n)
    cd = (sum(p[0] for p in dst) / n, sum(p[1] for p in dst) / n)
    sxx = sxy = syx = syy = 0.0
    for s, d in zip(src, dst):
        a = sub(s, cs)
        b = sub(d, cd)
        sxx += a[0] * b[0]
        sxy += a[0] * b[1]
        syx += a[1] * b[0]
        syy += a[1] * b[1]
    th = math.atan2(sxy - syx, sxx + syy)
    c, s_ = math.cos(th), math.sin(th)

    def tf(p):
        a = sub(p, cs)
        return (cd[0] + c * a[0] - s_ * a[1], cd[1] + s_ * a[0] + c * a[1])

    res = max(dist(tf(s), d) for s, d in zip(src, dst))
    return res, math.degrees(th), tf


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


# --------------------------------------------------------------------------- results
class Results:
    def __init__(self):
        self.items = []
        self.drilldiff = []   # (ref, pin, board drill, placement.json drill), for the end table

    def add(self, cid, status, msg):
        self.items.append({"id": cid, "group": cid.split(".")[0], "status": status, "msg": msg})

    def ok(self, cid, msg):
        self.add(cid, "PASS", msg)

    def fail(self, cid, msg):
        self.add(cid, "FAIL", msg)

    def notconf(self, cid, msg):
        self.add(cid, "NOTCONF", msg)

    def info(self, cid, msg):
        self.add(cid, "INFO", msg)

    def check(self, cid, cond, msg_ok, msg_fail):
        if cond:
            self.ok(cid, msg_ok)
        else:
            self.fail(cid, msg_fail)
        return cond

    def failed(self):
        return [i for i in self.items if i["status"] == "FAIL"]


# --------------------------------------------------------------------------- board access
def fp_segments(f, layer):
    """Straight segments of a footprint's graphics on one layer, in board mm."""
    out = []
    for g in f.GraphicalItems():
        if g.GetClass() != "PCB_SHAPE" or g.GetLayer() != layer:
            continue
        sh = g.GetShape()
        if sh == pcbnew.SHAPE_T_SEGMENT:
            out.append((P(g.GetStart()), P(g.GetEnd())))
        elif sh in (pcbnew.SHAPE_T_RECTANGLE,):
            a, b = P(g.GetStart()), P(g.GetEnd())
            c = [(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])]
            out += [(c[i], c[(i + 1) % 4]) for i in range(4)]
        elif sh == pcbnew.SHAPE_T_POLY:
            ps = g.GetPolyShape()
            for k in range(ps.OutlineCount()):
                o = ps.Outline(k)
                pts = [P(o.CPoint(i)) for i in range(o.PointCount())]
                out += [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
    return out


def fp_shapes(f, layer, kinds):
    return [g for g in f.GraphicalItems()
            if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == layer and g.GetShape() in kinds]


def fp_texts(f, layer=None):
    out = []
    for g in f.GraphicalItems():
        if g.GetClass() in ("PCB_TEXT", "PCB_TEXTBOX") and (layer is None or g.GetLayer() == layer):
            out.append(g)
    return out


def fab_rects(f, layer=None):
    """Axis-aligned rectangles drawn on a layer (default F.Fab): rectangle shapes, 4-corner
    polygons, or four separate lines.  Returns (x0, y0, x1, y1) tuples."""
    layer = pcbnew.F_Fab if layer is None else layer
    out = []
    hs, vs = [], []
    for g in f.GraphicalItems():
        if g.GetClass() != "PCB_SHAPE" or g.GetLayer() != layer:
            continue
        sh = g.GetShape()
        if sh == pcbnew.SHAPE_T_RECTANGLE:
            a, b = P(g.GetStart()), P(g.GetEnd())
            out.append((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
        elif sh == pcbnew.SHAPE_T_SEGMENT:
            a, b = P(g.GetStart()), P(g.GetEnd())
            if abs(a[1] - b[1]) < 0.01:
                hs.append((min(a[0], b[0]), max(a[0], b[0]), a[1]))
            elif abs(a[0] - b[0]) < 0.01:
                vs.append((min(a[1], b[1]), max(a[1], b[1]), a[0]))
        elif sh == pcbnew.SHAPE_T_POLY:
            ps = g.GetPolyShape()
            if ps.OutlineCount() == 1 and ps.Outline(0).PointCount() == 4:
                pts = [P(ps.Outline(0).CPoint(i)) for i in range(4)]
                xs, ys = sorted(set(round(p[0], 3) for p in pts)), sorted(set(round(p[1], 3) for p in pts))
                if len(xs) == 2 and len(ys) == 2:
                    out.append((xs[0], ys[0], xs[1], ys[1]))
    for i in range(len(hs)):
        for j in range(len(hs)):
            if i == j or hs[j][2] <= hs[i][2]:
                continue
            x0, x1, ya = hs[i]
            if abs(hs[j][0] - x0) > 0.02 or abs(hs[j][1] - x1) > 0.02:
                continue
            yb = hs[j][2]
            left = any(abs(v[2] - x0) < 0.02 and v[0] <= ya + 0.02 and v[1] >= yb - 0.02 for v in vs)
            right = any(abs(v[2] - x1) < 0.02 and v[0] <= ya + 0.02 and v[1] >= yb - 0.02 for v in vs)
            if left and right:
                out.append((x0, ya, x1, yb))
    return out


def extents_across_row(segs, p0, along):
    """Signed perpendicular extents (min, max) of segment end points from the
    line through p0 in direction 'along'.  Positive side = left_of_viewer(along)."""
    nrm = left_of_viewer(along)
    vals = [dot(sub(q, p0), nrm) for s in segs for q in s]
    return (min(vals), max(vals), nrm) if vals else (None, None, nrm)


# --------------------------------------------------------------------------- datasheet tables
# parts_mechanical.md section 1, "40-pin layout" (top view, USB at the top).
PICO_PINS = {1: "GP0", 2: "GP1", 3: "GND", 4: "GP2", 5: "GP3", 6: "GP4", 7: "GP5", 8: "GND",
             9: "GP6", 10: "GP7", 11: "GP8", 12: "GP9", 13: "GND", 14: "GP10", 15: "GP11",
             16: "GP12", 17: "GP13", 18: "GND", 19: "GP14", 20: "GP15", 21: "GP16", 22: "GP17",
             23: "GND", 24: "GP18", 25: "GP19", 26: "GP20", 27: "GP21", 28: "GND", 29: "GP22",
             30: "RUN", 31: "GP26", 32: "GP27", 33: "AGND", 34: "GP28", 35: "ADC_VREF", 36: "3V3",
             37: "3V3_EN", 38: "GND", 39: "VSYS", 40: "VBUS"}


def pico_xy(n):
    # section 1 "Hole coordinates": frame = top view, USB at the top edge, origin top-left, y down
    if n <= 20:
        return (1.61, 1.37 + (n - 1) * 2.54)
    return (19.39, 1.37 + (40 - n) * 2.54)


PICO_USB_CENTRE = (10.5, 0.0)   # section 1: USB centred on the top short edge (x = 10.5)
PICO_OUTLINE = (21.0, 51.0)

# parts_mechanical.md section 2: EagleCAD frame (origin bottom-left, y UP), converted here to y-down
AFX_TOP = ["VIN", "GND_1", "BUS", "TX", "RX", "UG", "CS", "GND_2", "R", "L", "GND_3"]   # y = 21.59 (up)
AFX_BOT = ["RST", "T0", "T1", "T2", "T3", "T4", "T5", "T6", "T7", "ACT", "GND_4"]      # y = 1.27 (up)
AFX_H = 22.86


def afx_xy(name):
    if name in AFX_TOP:
        k, y_up = AFX_TOP.index(name), 21.59
    else:
        k, y_up = AFX_BOT.index(name), 1.27
    return (7.239 + 2.54 * k, AFX_H - y_up)


AFX_USB_CENTRE = (0.0, 11.43)
AFX_OUTLINE = (38.1, 22.86)

# parts_mechanical.md section 6j (TI SN74AHCT125 N package): top view, notch at the top,
# pins 1..7 down the left side, 8..14 up the right side.  Rows 7.62 apart, pitch 2.54.


def dip14_xy(n):
    return (0.0, (n - 1) * 2.54) if n <= 7 else (7.62, (14 - n) * 2.54)


DIP14_NOTCH = (3.81, -1.27)     # centre of the pin-1 end of a 17.78 mm socket (6f) over a 15.24 mm row
AHCT125_BUFFERS = {1: (1, 2, 3), 2: (4, 5, 6), 3: (10, 9, 8), 4: (13, 12, 11)}  # (OE, A, Y), 6j

# parts_mechanical.md section 6a (Wurth 694106301002), "Recommended Hole Pattern", top view, entry face
# at the bottom of the page, origin on the front face, y BACK into the board.  Converted to y-down
# (back into the board = up = -y).  (slot along, slot across) is (long, short) mm.
JACK_TERMINALS = {"1": ((0.0, -13.5), 3.2, 0.7, "across", (4.2, 1.7)),
                  "2": ((0.0, -7.7), 2.8, 0.7, "across", (3.8, 1.7)),
                  "3": ((4.8, -10.55), 2.8, 0.7, "along", (1.7, 3.8))}
JACK_TAB_WIDTH_MAX = {"1": 2.8 + 0.3, "2": 2.4 + 0.3}   # 6a "Terminal tab widths ... +/-0.3"
# parts_mechanical.md section 6a-2 (Wurth 694108301002, the 2.5 mm-pin member of the same family): the hole
# pattern, slot sizes, pads and terminal tab widths are those of 6a; only the centre pin (2.5) and plug differ.
# (ref, part, datasheet section, net on terminal 1 (centre pin), net on terminal 2 (sleeve), what they are)
JACKS = [("J1", "694106301002", "6a", "VIN_RAW", "GND", "centre pin = VIN_RAW (centre positive), sleeve = GND"),
         ("J7", "694108301002", "6a-2", "UV_LIGHT_P", "UV_LIGHT_N",
          "centre pin = UV_LIGHT_P (centre positive), sleeve = UV_LIGHT_N (Q2's switched minus, NOT ground)")]

# Leads, from parts_mechanical.md.  kind 'round' (diameter) or 'rect' (w, t).  Maximum figures.
LEADS = {}
for r in ("Q1", "Q2", "Q3"):
    LEADS[r] = ("rect", (1.01, 0.61), "6e TO-220: lead b max 1.01 x c max 0.61")
for r in ("D1", "D2"):
    LEADS[r] = ("round", 0.6, "6i BZX55C12 DO-35: lead 0.4-0.6")
LEADS["D3"] = ("round", 0.86, "6i 1N5819 DO-41: lead 0.71-0.86")
LEADS["D4"] = ("round", 1.32, "6i SB560 DO-201AD: lead 1.22-1.32")
for r in ("D5", "D6"):
    LEADS[r] = ("round", 0.6, "6m BAT85S DO-35: lead 0.4-0.6")
LEADS["C1"] = ("round", 0.6, "6g 470 uF 35 V (EEUFR1V471 / UVR1V471MPD): lead 0.6")
LEADS["F1"] = ("round", 0.81, "6h Bourns MF-R300: lead 0.81")
LEADS["U4"] = ("rect", (0.61, 0.43), "6f DIP socket A 14-LC-TT: tail 0.58+/-0.03 x 0.35+/-0.08")
LEADS["SW1"] = ("rect", (0.7, 0.3), "6f Omron B3F: terminal 0.7 x 0.3")
LEADS["SW2"] = ("rect", (0.6, 0.2), "6f Wurth 418117270904: pin 0.6 x 0.2 (no tolerance given)")
for r in ("J1B", "J2", "J10"):
    LEADS[r] = ("rect", (0.9, 0.9), "6b Phoenix MKDS 1,5: pin 0.9 x 0.9")
for r in ("J4", "J5", "J6"):
    LEADS[r] = ("rect", (0.8, 0.8), "6c Wurth 691322310003/4: pin 0.8 square")
LEADS["J11"] = ("rect", (0.8, 0.8), "6c Wurth series 322, 0.8 square (the 2-pin 691322310002 itself was not read)")
for r in ("J3", "J8"):
    LEADS[r] = ("rect", (0.64, 0.64), "6d JST XH: post 0.64 square")
LEADS["J9"] = ("rect", (0.64, 0.64), "6-L pin strip 61302011121: pin 0.64 square")
U3_LEADS = [("Murata OKI-78SR", "round", 0.81, "4: pin 0.76 +/-0.05 round"),
            ("Pololu D24V22F5", "rect", (0.64, 0.64), "3: header pins 0.64 mm square")]
NO_LEAD_DATA = {
    "R": "axial resistor: no lead diameter in parts_mechanical.md",
    "C2": "470 uF 16 V: this value is not in the 6g table",
    "C5": "22 uF 50 V: not in parts_mechanical.md",
    "C3": "100 nF ceramic: not in parts_mechanical.md",
    "C4": "100 nF ceramic: not in parts_mechanical.md",
    "LED1": "5 mm LED: not in parts_mechanical.md",
    "F2": "MF-R500/MF-R700 placeholder: not in parts_mechanical.md",
    "U1": "socket strip tail size not given (6-L recommends a 1.02 +/-0.15 hole)",
    "U2": "socket strip tail size not given (6-L recommends a 1.02 +/-0.15 hole)",
}


# --------------------------------------------------------------------------- staging
def stage(board_path, workdir):
    """Copy board + project files into workdir; rewrite ${KIPRJMOD} in fp-lib-table to the
    original folder so library look-ups behave as they do in place."""
    src = Path(board_path).resolve()
    os.makedirs(workdir, exist_ok=True)
    dst = Path(workdir) / src.name
    shutil.copy2(src, dst)
    copied = [src]
    for ext in (".kicad_pro", ".kicad_dru"):
        q = src.with_suffix(ext)
        if q.exists():
            shutil.copy2(q, dst.with_suffix(ext))
            copied.append(q)
    t = src.parent / "fp-lib-table"
    if t.exists():
        txt = t.read_text().replace("${KIPRJMOD}", str(src.parent))
        (Path(workdir) / "fp-lib-table").write_text(txt)
        copied.append(t)
    return dst, copied


# --------------------------------------------------------------------------- group A
def group_a(R, board, fps, netlist, place):
    parts = netlist["parts"]
    nets_known = set()
    for p in parts.values():
        nets_known.update(n for n in p["pins"].values() if n)
    pl = {p["ref"]: p for p in place["parts"]}

    board_refs = set(fps)
    want = set(parts)
    counts = {}
    for f in board.GetFootprints():
        counts[f.GetReference()] = counts.get(f.GetReference(), 0) + 1
    for r, n in sorted(counts.items()):
        if n > 1:
            R.fail("A.duplicate:" + r, "%d footprints carry the reference %s (only the first is read below)" % (n, r))
    for r in sorted(want - board_refs):
        R.fail("A.present:" + r, "%s is in netlist.json but not on the board" % r)
    for r in sorted(board_refs - want):
        R.fail("A.extra:" + r, "%s is on the board but not in netlist.json" % r)
    R.info("A.counts", "board footprints %d, netlist parts %d (%d fitted)"
           % (len(board_refs), len(want), sum(1 for p in parts.values() if p["fitted"])))

    for r in sorted(want & board_refs):
        f = fps[r]
        v = f.GetValue()
        R.check("A.value:" + r, v == parts[r]["value"], "%s value ok" % r,
                "%s value %r, netlist %r" % (r, v, parts[r]["value"]))
        fitted = parts[r]["fitted"]
        R.check("A.dnp:" + r, f.IsDNP() == (not fitted), "%s DNP flag matches fitted=%s" % (r, fitted),
                "%s DNP=%s but netlist fitted=%s" % (r, f.IsDNP(), fitted))
        R.check("A.side:" + r, not f.IsFlipped(), "%s on the top side" % r,
                "%s is flipped to the bottom (mirrored footprint)" % r)

    # pins at placement coordinates carry the netlist net
    used = set()
    for r in sorted(want & board_refs):
        if parts[r]["kind"] == "hole":
            continue
        if r not in pl:
            R.fail("A.placement:" + r, "%s has no entry in placement.json" % r)
            continue
        f = fps[r]
        pads = list(f.Pads())
        pnames = set(pp["name"] for pp in pl[r]["pins"])
        nnames = set(parts[r]["pins"])
        R.check("A.pinset:" + r, pnames == nnames, "%s placement pins == netlist pins" % r,
                "%s pin names differ: placement-only %s, netlist-only %s"
                % (r, sorted(pnames - nnames), sorted(nnames - pnames)))
        for k, pp in enumerate(pl[r]["pins"]):
            name = pp["name"]
            want_net = parts[r]["pins"].get(name)
            want_net = want_net or ""
            at = (pp["x"], pp["y"])
            hit = [q for q in pads if dist(P(q.GetPosition()), at) <= TOL_POS]
            cid = "A.pin:%s.%s#%d" % (r, name, k)
            if len(hit) != 1:
                R.fail(cid, "%s pin %s: %d pads within %.2f mm of (%.3f, %.3f)"
                       % (r, name, len(hit), TOL_POS, at[0], at[1]))
                continue
            q = hit[0]
            used.add((r, id(q)))
            got = q.GetNetname()
            if want_net:
                ok = got == want_net
            else:
                # a pin with no net may stay net-less, or carry KiCad's own single-pin net, named
                # exactly for this pad: unconnected-(REF-PIN-PadN) or unconnected-(REF-PadN)
                ok = got == "" or got in ("%s%s-%s-Pad%s)" % (UNC, r, name, q.GetNumber()),
                                          "%s%s-Pad%s)" % (UNC, r, q.GetNumber()))
            R.check(cid, ok, "%s.%s -> %r" % (r, name, got),
                    "%s pin %s at (%.3f, %.3f): pad %s carries %r, netlist says %r"
                    % (r, name, at[0], at[1], q.GetNumber(), got, want_net or "no net"))
        for q in pads:
            key = (r, id(q))
            if key not in used:
                R.fail("A.unmapped:%s.%s@%.2f,%.2f" % ((r, q.GetNumber()) + P(q.GetPosition())),
                       "%s pad %s at (%.3f, %.3f) matches no placement pin (net %r)"
                       % ((r, q.GetNumber()) + P(q.GetPosition()) + (q.GetNetname(),)))

    # holes H1-H8 carry no copper net
    for h in place["holes"]:
        f = fps.get(h["ref"])
        if f:
            for q in f.Pads():
                if q.GetNetname():
                    R.fail("A.holenet:" + h["ref"], "%s pad carries net %r" % (h["ref"], q.GetNetname()))

    # no pad on any net that is not in netlist.json
    allpads = []
    for r, f in fps.items():
        for q in f.Pads():
            allpads.append((r, q))
            n = q.GetNetname()
            if n and n not in nets_known and not n.startswith(UNC):
                R.fail("A.netunknown:%s.%s" % (r, q.GetNumber()),
                       "%s pad %s carries net %r, which is not in netlist.json" % (r, q.GetNumber(), n))
    # KiCad's single-pin nets: each on exactly one pad of the whole board, and no track, via or
    # copper zone may carry it (it would connect an unused pin to copper)
    unc_pads = {}
    for f in board.GetFootprints():
        for q in f.Pads():
            if q.GetNetname().startswith(UNC):
                unc_pads.setdefault(q.GetNetname(), []).append("%s.%s" % (f.GetReference(), q.GetNumber()))
    for n, who in sorted(unc_pads.items()):
        if len(who) != 1:
            R.fail("A.uncshared:" + n, "net %s is on %d pads (%s); a KiCad unconnected net must be on exactly one" % (n, len(who), ", ".join(who)))
    for t in board.GetTracks():
        n = t.GetNetname()
        if n.startswith(UNC):
            s0 = P(t.GetStart())
            R.fail("A.unctouch:%s:%s@%.2f,%.2f" % (n, t.GetClass(), s0[0], s0[1]),
                   "%s at (%.2f, %.2f) carries %s: copper touches a pin the netlist leaves unconnected" % (t.GetClass(), s0[0], s0[1], n))
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname().startswith(UNC):
            R.fail("A.unctouch:%s:zone" % z.GetNetname(), "a copper zone carries %s" % z.GetNetname())
    R.info("A.unconnected_nets", "%d KiCad unconnected-(...) nets on pads" % len(unc_pads))
    netsonboard = set(q.GetNetname() for _, q in allpads if q.GetNetname() and not q.GetNetname().startswith(UNC))
    for n in sorted(nets_known - netsonboard):
        R.fail("A.netmissing:" + n, "net %s has no pad on the board" % n)
    R.info("A.nets", "%d nets in netlist.json, %d nets on pads" % (len(nets_known), len(netsonboard)))

    # pads of different nets must not overlap (copper short), and no two holes coincide
    shapes = []
    for r, q in allpads:
        bb = q.GetBoundingBox()
        shapes.append((r, q, (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))))
    n_pairs = 0
    for i in range(len(shapes)):
        ri, qi, bi = shapes[i]
        for j in range(i + 1, len(shapes)):
            rj, qj, bj = shapes[j]
            if bi[2] < bj[0] or bj[2] < bi[0] or bi[3] < bj[1] or bj[3] < bi[1]:
                continue
            ni, nj = qi.GetNetname(), qj.GetNetname()
            same = ni and ni == nj
            pi, pj = P(qi.GetPosition()), P(qj.GetPosition())
            if dist(pi, pj) < 0.01 and qi.GetDrillSize().x > 0 and qj.GetDrillSize().x > 0:
                R.fail("A.colocated:%s.%s/%s.%s" % (ri, qi.GetNumber(), rj, qj.GetNumber()),
                       "holes of %s.%s and %s.%s coincide" % (ri, qi.GetNumber(), rj, qj.GetNumber()))
            if same:
                continue
            for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                if not (qi.IsOnLayer(layer) and qj.IsOnLayer(layer)):
                    continue
                a = pcbnew.SHAPE_POLY_SET(qi.GetEffectivePolygon(layer, pcbnew.ERROR_INSIDE))
                a.BooleanIntersection(qj.GetEffectivePolygon(layer, pcbnew.ERROR_INSIDE))
                n_pairs += 1
                if a.Area() > 0:
                    R.fail("A.overlap:%s.%s/%s.%s" % (ri, qi.GetNumber(), rj, qj.GetNumber()),
                           "%s.%s (%r) and %s.%s (%r) copper overlaps on %s"
                           % (ri, qi.GetNumber(), ni, rj, qj.GetNumber(), nj, board.GetLayerName(layer)))
                    break
    R.info("A.overlap_pairs", "%d nearby pad pairs of different nets tested for copper overlap" % n_pairs)


# --------------------------------------------------------------------------- group B
def group_b(R, board, fps, place):
    W, H, RAD = place["board"]["width"], place["board"]["height"], place["board"]["corner_radius"]
    edge = []
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            edge.append(d)
    for f in fps.values():
        for g in f.GraphicalItems():
            if g.GetLayer() == pcbnew.Edge_Cuts:
                edge.append(g)
    lines = [d for d in edge if d.GetClass() == "PCB_SHAPE" and d.GetShape() == pcbnew.SHAPE_T_SEGMENT]
    arcs = [d for d in edge if d.GetClass() == "PCB_SHAPE" and d.GetShape() == pcbnew.SHAPE_T_ARC]
    other = [d for d in edge if d not in lines and d not in arcs]
    want_lines = [((RAD, 0), (W - RAD, 0)), ((W, RAD), (W, H - RAD)), ((W - RAD, H), (RAD, H)), ((0, H - RAD), (0, RAD))]
    want_arcs = [(RAD, RAD), (W - RAD, RAD), (W - RAD, H - RAD), (RAD, H - RAD)]
    ok = not other and len(lines) == 4 and len(arcs) == 4
    got_l = [(P(d.GetStart()), P(d.GetEnd())) for d in lines]
    for a, b in want_lines:
        if not any((dist(a, s) < 0.01 and dist(b, e) < 0.01) or (dist(a, e) < 0.01 and dist(b, s) < 0.01) for s, e in got_l):
            ok = False
    for c in want_arcs:
        if not any(dist(P(d.GetCenter()), c) < 0.01 and abs(mm(d.GetRadius()) - RAD) < 0.01 for d in arcs):
            ok = False
    outl = pcbnew.SHAPE_POLY_SET()
    try:
        closed = board.GetBoardPolygonOutlines(outl, False)   # do not let KiCad invent an outline
    except TypeError:
        closed = board.GetBoardPolygonOutlines(outl)
    R.check("B.outline", ok and closed and outl.OutlineCount() == 1,
            "Edge.Cuts is one closed %.0f x %.0f outline with four R%.1f corner arcs" % (W, H, RAD),
            "Edge.Cuts is not the %.0f x %.0f R%.1f outline: %d lines, %d arcs, %d other items, closed=%s, outlines=%d"
            % (W, H, RAD, len(lines), len(arcs), len(other), closed, outl.OutlineCount()))

    zones = list(board.Zones())
    for f in fps.values():
        zones += [z for z in f.Zones()]
    for h in place["holes"]:
        r = h["ref"]
        f = fps.get(r)
        if not f:
            R.fail("B.hole:" + r, "%s missing" % r)
            continue
        pads = list(f.Pads())
        at = (h["x"], h["y"])
        good = len(pads) == 1
        msg = []
        if good:
            q = pads[0]
            dpos = dist(P(q.GetPosition()), at)
            drill = mm(q.GetDrillSize().x)
            npth = q.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            want_npth = not h.get("plated", False)
            msg.append("at %.3f mm from placement, drill %.2f (want %.2f), %s" % (dpos, drill, h["diameter"], "NPTH" if npth else "PTH"))
            good = dpos <= TOL_POS and abs(drill - h["diameter"]) <= TOL_DRILL and npth == want_npth
        R.check("B.hole:" + r, good, "%s %s" % (r, "; ".join(msg)), "%s wrong: %s (%d pads)" % (r, "; ".join(msg), len(pads)))

        # keep-out: a rule area covering the clear circle, both copper layers, no tracks/vias/fill
        rad = h["clear_diameter"] / 2.0 - KEEPOUT_TOL
        pts = [at] + [(at[0] + rad * math.cos(math.radians(k * 5)), at[1] + rad * math.sin(math.radians(k * 5))) for k in range(72)]
        for layer, lname in ((pcbnew.F_Cu, "F.Cu"), (pcbnew.B_Cu, "B.Cu")):
            for flag, getter in (("tracks", "GetDoNotAllowTracks"), ("vias", "GetDoNotAllowVias"), ("fill", "GetDoNotAllowZoneFills")):
                covered = all(any(z.GetIsRuleArea() and z.GetLayerSet().Contains(layer) and getattr(z, getter)()
                                  and z.Outline().Contains(pcbnew.VECTOR2I(nm(p[0]), nm(p[1]))) for z in zones)
                              for p in pts)
                R.check("B.keepout:%s.%s.%s" % (r, lname, flag), covered,
                        "%s clear %.1f mm: no %s on %s" % (r, h["clear_diameter"], flag, lname),
                        "%s clear circle %.1f mm is not covered by a rule area forbidding %s on %s"
                        % (r, h["clear_diameter"], flag, lname))


# --------------------------------------------------------------------------- group C
def pad_at(f, xy):
    hit = [q for q in f.Pads() if dist(P(q.GetPosition()), xy) <= TOL_POS]
    return hit[0] if len(hit) == 1 else None


def pins_xy(pl, ref, f=None):
    """Pin name -> list of positions.  With a footprint, the positions are those of the pads
    found at the placement.json coordinates (None if any pin has no pad there)."""
    out = {}
    for pp in pl[ref]["pins"]:
        at = (pp["x"], pp["y"])
        if f is not None:
            q = pad_at(f, at)
            if q is None:
                return None
            at = P(q.GetPosition())
        out.setdefault(pp["name"], []).append(at)
    return out


def plus_marks(f):
    """Centres of '+' glyphs on F.Silkscreen: two short perpendicular segments crossing at their
    midpoints, or a text item '+'."""
    segs = [s for s in fp_segments(f, pcbnew.F_SilkS) if 0.3 <= dist(*s) <= 2.5]
    out = []
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            a, b = segs[i], segs[j]
            ma = ((a[0][0] + a[1][0]) / 2, (a[0][1] + a[1][1]) / 2)
            mb = ((b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2)
            if dist(ma, mb) < 0.05 and abs(dot(unit(sub(*a)), unit(sub(*b)))) < 0.05:
                out.append(ma)
    for t in fp_texts(f, pcbnew.F_SilkS):
        if t.GetText().strip() == "+":
            out.append(P(t.GetPosition()))
    return out


def band_side(f, a_xy, k_xy, layer):
    """Asymmetry of the marks drawn across a diode body.  Returns mean(t) - mid(t) of the
    segments perpendicular to the A->K axis that lie between the leads (t = 0 at A, 1 at K).
    Positive = the extra marks (the band) sit toward K.  The body outline's two end edges are
    symmetric, so only the band can make this non-zero."""
    ax = sub(k_xy, a_xy)
    L = norm(ax)
    u = unit(ax)
    ts = []
    for s in fp_segments(f, layer):
        d = unit(sub(*s))
        if abs(dot(d, u)) > 0.05 or dist(*s) < 0.3:
            continue
        m = ((s[0][0] + s[1][0]) / 2, (s[0][1] + s[1][1]) / 2)
        t = dot(sub(m, a_xy), u) / L
        if 0.02 < t < 0.98:
            ts.append(t)
    if len(ts) < 3:
        return None
    return sum(ts) / len(ts) - (min(ts) + max(ts)) / 2


def front_from_fab(f, row_pts, rule):
    """Find the 'front' direction of an in-line part from its F.Fab outline extents across the
    pin row.  rule: 'short' -> front is the side with the smaller extent, 'long' -> larger."""
    segs = fp_segments(f, pcbnew.F_Fab)
    if not segs:
        return None, None
    along = unit(sub(row_pts[-1], row_pts[0]))
    lo, hi, nrm = extents_across_row(segs, row_pts[0], along)
    if lo is None:
        return None, None
    near_pos, near_neg = hi, -lo
    if rule == "short":
        side = 1 if near_pos < near_neg else -1
    else:
        side = 1 if near_pos > near_neg else -1
    F = (nrm[0] * side, nrm[1] * side)
    return F, (near_neg, near_pos)


def drill_rule(R, ref, f, lead, measure, recommended=None):
    kind, dims, src = lead
    if kind == "round":
        size_d = size_w = dims
    else:
        size_d = math.hypot(*dims)
        size_w = max(dims)
    size = size_d if measure == "diagonal" else size_w
    worst = None
    for q in f.Pads():
        ds = q.GetDrillSize()
        if ds.x <= 0:
            continue
        d = mm(min(ds.x, ds.y))
        if worst is None or d < worst:
            worst = d
    if worst is None:
        R.notconf("C.drill:" + ref, "%s has no drilled pads" % ref)
        return
    m_d, m_w = worst - size_d, worst - size_w
    margin = worst - size
    txt = "%s smallest drill %.2f; lead (%s) %s; margin %.3f over the diagonal/diameter, %.3f over the width" % (
        ref, worst, src, ("%.2f" % dims) if kind == "round" else ("%.2f x %.2f" % dims), m_d, m_w)
    R.check("C.drill:" + ref, margin >= 0.2 - EPS_RULE, "CONFIRMED " + txt, "drill < lead + 0.2 (%s): " % measure + txt)


def group_c(R, board, fps, netlist, place, measure):
    pl = {p["ref"]: p for p in place["parts"]}
    parts = netlist["parts"]

    PXY = {r: pins_xy(pl, r, fps[r]) for r in pl if r in fps}
    told = set()

    def have(*refs):
        ok = True
        for r in refs:
            if r not in fps or r not in pl:
                ok = False
                if r not in told:
                    R.notconf("C.audit:" + r, "%s not audited: not on the board or not in placement.json (group A)" % r)
            elif PXY.get(r) is None:
                ok = False
                if r not in told:
                    R.notconf("C.audit:" + r, "%s not audited: some pins have no pad at their placement.json coordinate (group A fails)" % r)
            told.add(r)
        return ok

    # ---- TO-220: Q1, Q3 IRF4905 and Q2 IRLZ44N (6e): front view G, D, S left to right, tab = back
    for r in ("Q1", "Q2", "Q3"):
        if not have(r):
            continue
        f = fps[r]
        xy = {k: v[0] for k, v in PXY[r].items()}
        pads = {k: pad_at(f, v) for k, v in xy.items()}
        if None in pads.values():
            R.fail("C.to220:" + r, "%s pads not found at G/D/S coordinates" % r)
            continue
        nums = {k: p.GetNumber() for k, p in pads.items()}
        R.check("C.to220num:" + r, nums == {"G": "1", "D": "2", "S": "3"},
                "%s pad numbers G=1 D=2 S=3 as the datasheet pin numbers" % r,
                "%s pad numbers %s, datasheet says G=1, D=2, S=3" % (r, nums))
        row = [xy["G"], xy["D"], xy["S"]]
        segs = fp_segments(f, pcbnew.F_Fab)
        along = unit(sub(xy["S"], xy["G"]))
        lo, hi, nrm = extents_across_row(segs, xy["G"], along)
        if lo is None:
            R.notconf("C.to220:" + r, "%s has no F.Fab outline to find the tab" % r)
            continue
        back = 1 if hi > -lo else -1          # cue 1: pins sit nearer the front (A2 vs A in 6e)
        # cue 2: a strip line parallel to the row inside the body on one side (the tab)
        strips = []
        for s in segs:
            d = unit(sub(*s))
            if abs(dot(d, along)) < 0.99 or dist(*s) < 5.0:
                continue
            off = dot(sub(s[0], xy["G"]), nrm)
            if lo + 0.2 < off < hi - 0.2:
                strips.append(off)
        cue2 = None
        if strips:
            cue2 = 1 if all(o > 0 for o in strips) else (-1 if all(o < 0 for o in strips) else None)
        if cue2 is not None and cue2 != back:
            R.fail("C.to220:" + r, "%s outline cues disagree about the tab side" % r)
            continue
        tab_dir = (nrm[0] * back, nrm[1] * back)
        F = (-tab_dir[0], -tab_dir[1])        # printed front = opposite the tab
        L = left_of_viewer((-F[0], -F[1]))   # viewer stands in front, looks toward the tab
        order = sorted(["G", "D", "S"], key=lambda k: -dot(xy[k], L))
        side = {(0, -1): "N", (0, 1): "S", (1, 0): "E", (-1, 0): "W"}.get((round(tab_dir[0]), round(tab_dir[1])), "?")
        want_side = pl[r].get("tab", {}).get("side")
        R.check("C.to220:" + r, order == ["G", "D", "S"] and (want_side in (None, side)),
                "CONFIRMED %s: tab (drain) %s, seen from the printed front the legs read %s (6e: 1=G, 2=D, 3=S left to right, tab at the back)"
                % (r, side, ", ".join(order)),
                "%s: tab drawn %s (placement says %s); seen from the front the legs read %s, datasheet 6e says G, D, S"
                % (r, side, want_side, ", ".join(order)))
        R.info("C.to220dim:" + r, "%s F.Fab body %.2f behind / %.2f in front of the leg row (6e: lead plane 2.03-2.92 from the tab back face, body 3.56-4.83 thick)"
               % (r, max(hi, -lo), min(hi, -lo)))
        # tab net = drain (6e "metal tab is connected to Drain")
        R.check("C.to220tab:" + r, parts[r]["pins"]["D"] == pads["D"].GetNetname(),
                "%s: middle leg (tab) carries the drain net %s" % (r, pads["D"].GetNetname()),
                "%s: middle leg net %r is not the drain net" % (r, pads["D"].GetNetname()))

    # ---- diodes: cathode band at K (6i, 6m: band = cathode)
    for r in ("D1", "D2", "D3", "D4", "D5", "D6"):
        if not have(r):
            continue
        f = fps[r]
        xy = {k: v[0] for k, v in PXY[r].items()}
        res = []
        for layer, lname in ((pcbnew.F_SilkS, "silk"), (pcbnew.F_Fab, "fab")):
            s = band_side(f, xy["A"], xy["K"], layer)
            res.append((lname, s))
        silk = dict(res)["silk"]
        fab = dict(res)["fab"]
        if silk is None and fab is None:
            R.notconf("C.band:" + r, "%s: no band marks found on silk or fab" % r)
            continue
        good = all(v is None or v > 0.02 for _, v in res) and (silk is not None)
        kp = pad_at(f, xy["K"])
        R.check("C.band:" + r, good,
                "CONFIRMED %s: band drawn at the K pad (pad %s, net %s) on %s (6i/6m: band = cathode)"
                % (r, kp.GetNumber() if kp else "?", kp.GetNetname() if kp else "?", ", ".join(n for n, v in res if v is not None)),
                "%s: band mark is not at the cathode (asymmetry toward K: silk %s, fab %s)" % (r, silk, fab))

    # ---- electrolytic capacitors: '+' mark nearest the + pad (pin '+' in netlist = + lead)
    for r in ("C1", "C2", "C5"):
        if not have(r):
            continue
        f = fps[r]
        xy = {k: v[0] for k, v in PXY[r].items()}
        marks = plus_marks(f)
        if not marks:
            R.fail("C.plus:" + r, "%s: no '+' mark on F.Silkscreen" % r)
            continue
        good = all(dist(m, xy["+"]) < dist(m, xy["-"]) for m in marks)
        R.check("C.plus:" + r, good,
                "CONFIRMED %s: '+' mark beside the + pad (net %s)" % (r, parts[r]["pins"]["+"]),
                "%s: '+' mark is nearer the - pad" % r)
        pp = pad_at(f, xy["+"])
        R.info("C.pluspad:" + r, "%s + pad is pad %s, shape %d (1 = rectangle)" % (r, pp.GetNumber(), pp.GetShape(pcbnew.F_Cu)) if pp else r)
    for r, sp in (("C1", 5.0), ("C2", None), ("C5", None)):
        if have(r):
            xy = {k: v[0] for k, v in PXY[r].items()}
            s = dist(xy["+"], xy["-"])
            if sp is None:
                R.notconf("C.capspacing:" + r, "%s lead spacing %.2f: no datasheet for this value in parts_mechanical.md" % (r, s))
            else:
                R.check("C.capspacing:" + r, abs(s - sp) <= 0.5, "CONFIRMED %s lead spacing %.2f vs 6g %.1f +/-0.5" % (r, s, sp),
                        "%s lead spacing %.2f vs 6g %.1f +/-0.5" % (r, s, sp))

    # ---- LED1: flat (cathode) side at K
    r = "LED1"
    if have(r):
        f = fps[r]
        xy = {k: v[0] for k, v in PXY[r].items()}
        u = unit(sub(xy["K"], xy["A"]))
        mid = ((xy["A"][0] + xy["K"][0]) / 2, (xy["A"][1] + xy["K"][1]) / 2)
        flats = []
        for s in fp_segments(f, pcbnew.F_SilkS) + fp_segments(f, pcbnew.F_Fab):
            d = unit(sub(*s))
            if abs(dot(d, u)) < 0.05 and dist(*s) > 1.0:
                m = ((s[0][0] + s[1][0]) / 2, (s[0][1] + s[1][1]) / 2)
                flats.append(dot(sub(m, mid), u))
        R.notconf("C.note.led:" + r, "LED1: no LED datasheet in parts_mechanical.md; flat side = cathode is the usual 5 mm LED convention, not a confirmed fact for the bought part")
        if not flats:
            R.notconf("C.ledflat:" + r, "LED1: no flat drawn")
        else:
            R.check("C.ledflat:" + r, all(t > 1.0 for t in flats),
                    "CONFIRMED LED1: flat (cathode side) drawn on the K side, K pad net %s; the datasheet for the LED was not read, the flat = cathode convention is used"
                    % parts[r]["pins"]["K"],
                    "LED1: flat drawn on the anode side (offsets %s)" % flats)

    # ---- U3: one row for Murata OKI-78SR (4) and Pololu D24V22F5 (3)
    r = "U3"
    if have(r):
        f = fps[r]
        xy = {k: v[0] for k, v in PXY[r].items()}
        names = ["PG", "EN", "VIN", "GND", "VOUT"]
        pitch_ok = all(abs(dist(xy[names[i]], xy[names[i + 1]]) - 2.54) < 0.02 for i in range(4))
        along = unit(sub(xy["VOUT"], xy["PG"]))
        straight = all(abs(dot(sub(xy[n], xy["PG"]), left_of_viewer(along))) < 0.02 for n in names)
        R.check("C.u3row", pitch_ok and straight, "U3: five holes in a straight row at 2.54 mm, PG..VOUT in order",
                "U3: holes are not a straight 2.54 mm row in the order PG, EN, VIN, GND, VOUT")
        rects = fab_rects(f)

        def rect_offsets(rc):
            cs = ((rc[0], rc[1]), (rc[2], rc[1]), (rc[0], rc[3]), (rc[2], rc[3]))
            nrm = left_of_viewer(along)
            across = [dot(sub(c, xy["PG"]), nrm) for c in cs]
            alongv = [dot(sub(c, xy["PG"]), along) for c in cs]
            return min(across), max(across), min(alongv), max(alongv), nrm

        # Murata OKI-78SR (4): body 10.9 wide centred on pin 2 (GND), 9.3 deep, pin row 3.7 from the front
        mur = [rc for rc in rects if sorted([rc[2] - rc[0], rc[3] - rc[1]]) and
               abs(sorted([rc[2] - rc[0], rc[3] - rc[1]])[0] - 9.3) < 0.15 and abs(sorted([rc[2] - rc[0], rc[3] - rc[1]])[1] - 10.9) < 0.15]
        if not mur:
            R.fail("C.murata", "U3: no 10.9 x 9.3 Murata outline on F.Fab, so nothing shows which way the Murata faces")
        else:
            lo, hi, a0, a1, nrm = rect_offsets(mur[0])
            front_side = 1 if hi < -lo else -1
            F = (nrm[0] * front_side, nrm[1] * front_side)
            Lv = left_of_viewer((-F[0], -F[1]))
            order = sorted(["VIN", "GND", "VOUT"], key=lambda k: -dot(xy[k], Lv))
            near, far = min(hi, -lo), max(hi, -lo)
            g = dot(sub(xy["GND"], xy["PG"]), along)
            centred = abs((a0 + a1) / 2 - g) < 0.2
            side = {(0, -1): "N", (0, 1): "S", (1, 0): "E", (-1, 0): "W"}.get((round(F[0]), round(F[1])), "?")
            ok = order == ["VIN", "GND", "VOUT"] and abs(near - 3.7) < 0.2 and abs(far - 5.6) < 0.2 and centred
            R.check("C.murata", ok,
                    "CONFIRMED U3 Murata: outline 10.9 x 9.3 centred on GND, front (%s) %.1f mm from the row; seen from the front the pins read %s = datasheet 4 (pin 1 +Vin left, 2 GND, 3 +Vout right)" % (side, near, ", ".join(order)),
                    "U3 Murata: outline centred on GND=%s, front (%s) %.2f mm / back %.2f mm from the row; seen from the front the holes read %s, datasheet 4 says VIN, GND, VOUT"
                    % (centred, side, near, far, ", ".join(order)))
        # Pololu D24V22F5 (3): 17.78 square, row 1.27 inside one edge, PG 1.27 from a corner;
        # top view with the row at the bottom reads PG, EN, VIN, GND, VOUT left to right
        pol = [rc for rc in rects if abs(rc[2] - rc[0] - 17.78) < 0.15 and abs(rc[3] - rc[1] - 17.78) < 0.15]
        if not pol:
            R.fail("C.pololu", "U3: no 17.78 mm square Pololu outline on F.Fab")
        else:
            lo, hi, a0, a1, nrm = rect_offsets(pol[0])
            far_side = 1 if hi > -lo else -1
            U = (nrm[0] * far_side, nrm[1] * far_side)
            Lv = left_of_viewer(U)        # viewer on the row side looking across the module
            order = sorted(names, key=lambda k: -dot(xy[k], Lv))
            ok = order == names and abs(min(hi, -lo) - 1.27) < 0.1 and abs(max(hi, -lo) - 16.51) < 0.1 and abs(a0 + 1.27) < 0.1 and abs(a1 - 16.51) < 0.1
            R.check("C.pololu", ok,
                    "CONFIRMED U3 Pololu (lying flat, parts up): top view with the row at the bottom and the board above reads %s = datasheet 3 (PG, EN, VIN, GND, VOUT left to right); outline 17.78 square from 1.27 beside PG" % ", ".join(order),
                    "U3 Pololu: top view reads %s, datasheet 3 says PG, EN, VIN, GND, VOUT; outline across %.2f..%.2f, along %.2f..%.2f from PG (want 1.27/16.51 and -1.27..16.51)"
                    % (", ".join(order), lo, hi, a0, a1))
        # netlist: PG and EN unconnected (4: "leave both holes unconnected")
        R.check("C.u3nc", not parts[r]["pins"]["PG"] and not parts[r]["pins"]["EN"],
                "U3 PG and EN have no net (datasheet 4: leave unconnected)", "U3 PG or EN carries a net")

    # ---- Pico (section 1): rigid fit of all 40 pins, USB end
    r = "U1"
    if have(r):
        f = fps[r]
        src, dst, names = [], [], []
        bad = []
        for pp in pl[r]["pins"]:
            nmz = pp["name"]
            n = None
            if nmz.startswith("GND_"):
                n = int(nmz[4:])
                if PICO_PINS.get(n) != "GND":
                    bad.append(nmz)
            else:
                cand = [k for k, v in PICO_PINS.items() if v == nmz]
                n = cand[0] if len(cand) == 1 else None
            if n is None:
                bad.append(nmz)
                continue
            src.append(pico_xy(n))
            dst.append(P(pad_at(f, (pp["x"], pp["y"])).GetPosition()))
            names.append((nmz, n))
        if bad or len(src) != 40:
            R.fail("C.pico", "U1 placement pin names not in the datasheet table: %s" % bad)
        else:
            res, ang, tf = rigid_fit(src, dst)
            nums_ok = all((pad_at(f, d) is not None and pad_at(f, d).GetNumber() == str(n)) for (nmz, n), d in zip(names, dst))
            usb = tf(PICO_USB_CENTRE)
            # footprint must draw something at the USB end: an F.Fab/F.Silk shape whose box holds the USB point
            drawn = False
            for g in f.GraphicalItems():
                if g.GetClass() == "PCB_SHAPE" and g.GetLayer() in (pcbnew.F_Fab, pcbnew.F_SilkS) and g.GetShape() == pcbnew.SHAPE_T_POLY:
                    bb = g.GetBoundingBox()
                    if mm(bb.GetLeft()) - 0.3 <= usb[0] <= mm(bb.GetRight()) + 0.3 and mm(bb.GetTop()) - 0.3 <= usb[1] <= mm(bb.GetBottom()) + 0.3:
                        drawn = True
            edge = pl[r].get("usb", {}).get("edge")
            edge_ok = {"W": usb[0] < 5, "E": usb[0] > 145, "N": usb[1] < 5, "S": usb[1] > 95}.get(edge, False)
            R.check("C.pico", res <= TOL_POS and nums_ok and drawn and edge_ok,
                    "CONFIRMED U1 Pico: all 40 pins fit the datasheet top view (pin 1 top-left, 1-20 down the left, 21-40 up the right) with a rotation of %.0f deg, worst %.3f mm, no mirror; pad numbers = pin numbers; USB end at (%.2f, %.2f) = %s edge, drawn on the footprint"
                    % (ang, res, usb[0], usb[1], edge),
                    "U1 Pico: fit to the datasheet %.3f mm (mirror or wrong order if large), pad numbers ok=%s, USB at (%.2f, %.2f) drawn=%s, placement USB edge %s ok=%s"
                    % (res, nums_ok, usb[0], usb[1], drawn, edge, edge_ok))

    # ---- Audio FX Mini (section 2)
    r = "U2"
    if have(r):
        f = fps[r]
        src, dst = [], []
        for pp in pl[r]["pins"]:
            src.append(afx_xy(pp["name"]))
            dst.append(P(pad_at(f, (pp["x"], pp["y"])).GetPosition()))
        if len(src) != 22:
            R.fail("C.afx", "U2 has %d pins in placement, datasheet 22" % len(src))
        else:
            res, ang, tf = rigid_fit(src, dst)
            usb = tf(AFX_USB_CENTRE)
            corners = [tf((0, 0)), tf(AFX_OUTLINE)]
            fab = fp_segments(f, pcbnew.F_Fab)
            xs = [q[0] for s in fab for q in s]
            ys = [q[1] for s in fab for q in s]
            # module outline (38.1 x 22.86) should match the F.Fab outline box (ignoring the USB tab)
            ox0, ox1 = sorted([corners[0][0], corners[1][0]])
            oy0, oy1 = sorted([corners[0][1], corners[1][1]])
            outline_ok = any(abs(min(s[0][0], s[1][0]) - ox0) < 0.15 for s in fab) and any(abs(max(s[0][0], s[1][0]) - ox1) < 0.15 for s in fab) \
                and any(abs(s[0][1] - oy0) < 0.15 for s in fab) and any(abs(s[0][1] - oy1) < 0.15 for s in fab)
            drawn = any(t.GetText().strip().upper() == "USB" and dist(P(t.GetPosition()), usb) < 4.0 for t in fp_texts(f)) or \
                any(min(s[0][0], s[1][0]) - 0.3 <= usb[0] <= max(s[0][0], s[1][0]) + 0.3 and min(s[0][1], s[1][1]) - 4.5 <= usb[1] <= max(s[0][1], s[1][1]) + 4.5 and dist(*s) > 4 for s in fab if abs(s[0][0] - s[1][0]) < 0.01)
            edge = pl[r].get("usb", {}).get("edge")
            edge_ok = {"W": usb[0] < 5, "E": usb[0] > 145, "N": usb[1] < 5, "S": usb[1] > 95}.get(edge, False)
            R.check("C.afx", res <= TOL_POS and outline_ok and drawn and edge_ok,
                    "CONFIRMED U2 Audio FX Mini: 22 pins fit the Adafruit .brd top view (USB left; top row Vin..Gnd, bottom row Rst, 0-7, Act, G; first pin 7.239 from the USB edge) at %.0f deg, worst %.3f mm, no mirror; USB end (%.2f, %.2f) on the %s edge; outline and USB mark drawn"
                    % (ang, res, usb[0], usb[1], edge),
                    "U2 Audio FX: fit %.3f mm, outline ok=%s, USB at (%.2f, %.2f) drawn=%s edge %s ok=%s" % (res, outline_ok, usb[0], usb[1], drawn, edge, edge_ok))

    # ---- U4 74AHCT125 DIP-14 (6j, 6f)
    r = "U4"
    if have(r):
        f = fps[r]
        xy = {k: v[0] for k, v in PXY[r].items()}
        src = [dip14_xy(n) for n in range(1, 15)]
        dst = [xy[str(n)] for n in range(1, 15)]
        res, ang, tf = rigid_fit(src, dst)
        nums_ok = all(pad_at(f, xy[str(n)]) is not None and pad_at(f, xy[str(n)]).GetNumber() == str(n) for n in range(1, 15))
        notch = tf(DIP14_NOTCH)
        arcs = fp_shapes(f, pcbnew.F_SilkS, (pcbnew.SHAPE_T_ARC, pcbnew.SHAPE_T_CIRCLE))
        notch_ok = any(dist(P(a.GetCenter()), notch) < 1.0 for a in arcs)
        p1 = pad_at(f, xy["1"])
        sq = p1 is not None and p1.GetShape(pcbnew.F_Cu) != pcbnew.PAD_SHAPE_CIRCLE
        nets = {n: (pad_at(f, xy[str(n)]).GetNetname() if pad_at(f, xy[str(n)]) else None) for n in range(1, 15)}
        fn_ok = nets[7] == "GND" and nets[14] == "+5V" and all(nets[oe] == "GND" for oe, a, y in AHCT125_BUFFERS.values())
        pairs = []
        for oe, a, y in AHCT125_BUFFERS.values():
            na, ny = nets[a] or "", nets[y] or ""
            pairs.append(na.endswith("_3V3") and ny.endswith("_5V") and na[:-4] == ny[:-3])
        fn_ok = fn_ok and all(pairs)
        R.check("C.dip14", res <= TOL_POS and nums_ok and notch_ok and sq and fn_ok,
                "CONFIRMED U4: pins 1-14 fit the TI top view (notch top, 1-7 down the left, 8-14 up the right) at %.0f deg, worst %.3f mm; notch drawn at the pin-1 end (%.2f, %.2f); pad 1 not round; /OE pins 1, 4, 10, 13 = GND, 7 = GND, 14 = +5V; each buffer A = *_3V3, Y = *_5V of the same signal"
                % (ang, res, notch[0], notch[1]),
                "U4: fit %.3f mm, numbers ok=%s, notch at pin-1 end=%s, pad 1 marked=%s, pin functions ok=%s (nets %s)" % (res, nums_ok, notch_ok, sq, fn_ok, nets))

    # ---- barrel jacks: J1 (6a, 12 V in) and J7 (6a-2, UV OUT), the same hole pattern
    for r, part, sec, net1, net2, nets_txt in JACKS:
        if not have(r):
            continue
        f = fps[r]
        xy = {k: v[0] for k, v in PXY[r].items()}
        names = ["1", "2", "3"]
        res, ang, tf = rigid_fit([JACK_TERMINALS[n][0] for n in names], [xy[n] for n in names])
        face = tf((0.0, 0.0))
        axis_back = unit(sub(tf((0.0, -1.0)), face))
        slot_ok = True
        detail = []
        for n in names:
            q = pad_at(f, xy[n])
            if q is None:
                slot_ok = False
                continue
            hs = q.GetEffectiveHoleShape()
            seg = hs.GetSeg()
            a, b = P(seg.A), P(seg.B)
            long_len = dist(a, b) + mm(hs.GetWidth())
            width = mm(hs.GetWidth())
            dirn = unit(sub(b, a)) if dist(a, b) > 1e-6 else (0, 0)
            _, slong, swide, orient, pad_sz = JACK_TERMINALS[n]
            along_axis = abs(dot(dirn, axis_back)) > 0.99
            want_along = orient == "along"
            # position and direction must match the drawing; the slot may be enlarged on purpose
            # (the clearance to the tab is judged by C.drill:<ref>.n), but not shrunk or made absurd
            ok_n = slong - 0.05 <= long_len <= slong + 0.3 and swide - 0.05 <= width <= swide + 0.3 \
                and along_axis == want_along and q.GetNumber() == n
            sz = q.GetSize(pcbnew.F_Cu)
            psz = sorted([mm(sz.x), mm(sz.y)], reverse=True)
            ok_n = ok_n and psz[0] >= max(pad_sz) - 0.05 and psz[1] >= min(pad_sz) - 0.05 \
                and psz[0] >= long_len + 0.3 and psz[1] >= width + 0.3
            detail.append("%s: slot %.2f x %.2f %s the plug axis, pad %.1f x %.1f" % (n, long_len, width, "along" if along_axis else "across", psz[0], psz[1]))
            slot_ok = slot_ok and ok_n
        nets_ok = parts[r]["pins"]["1"] == net1 and parts[r]["pins"]["2"] == net2 and not parts[r]["pins"]["3"]
        on_edge = abs(face[0]) < 0.1 or abs(face[0] - place["board"]["width"]) < 0.1 or abs(face[1]) < 0.1 or abs(face[1] - place["board"]["height"]) < 0.1
        # the board's footprint must be this part's own (a 2.1 mm-pin jack in UV OUT would take the 12 V plug)
        fpname = str(f.GetFPID().GetLibItemName())
        fp_ok = part in fpname
        R.check("C.jack:" + r, res <= TOL_POS and slot_ok and nets_ok and fp_ok,
                "CONFIRMED %s (%s): the three slot centres fit Wurth %s's top-view hole pattern (%s: 1 = centre pin 13.5 back, 2 = sleeve 7.7 back, 3 = shunt 4.8 to the right) at %.0f deg, worst %.3f mm, no mirror; %s; %s, shunt unconnected"
                % (r, fpname, part, sec, ang, res, "; ".join(detail), nets_txt),
                "%s: fit %.3f mm, slots %s, nets ok=%s (want 1 = %s, 2 = %s, 3 open; board %s), footprint %s is Wurth %s's=%s"
                % (r, res, "; ".join(detail), nets_ok, net1, net2, parts[r]["pins"], fpname, part, fp_ok))
        if on_edge:
            R.notconf("C.jackedge:" + r, "%s: plug face at (%.2f, %.2f) is flush with the board edge; the overhang the jack allows is NOT on the Wurth drawing (%s)" % ((r,) + tuple(face) + (sec,)))
        else:
            R.fail("C.jackedge:" + r, "%s: plug face at (%.2f, %.2f) is not on the board edge" % ((r,) + tuple(face)))
        for n, wmax in JACK_TAB_WIDTH_MAX.items():
            q = pad_at(f, xy[n])
            if q is None:
                continue
            hs = q.GetEffectiveHoleShape()
            slong = dist(P(hs.GetSeg().A), P(hs.GetSeg().B)) + mm(hs.GetWidth())
            m = slong - wmax
            R.check("C.drill:%s.%s" % (r, n), m >= 0.2 - EPS_RULE,
                    "CONFIRMED %s terminal %s slot length %.2f vs tab width max %.2f (%s 'Terminal tab widths ... +/-0.3'): margin %.2f" % (r, n, slong, wmax, sec, m),
                    "%s terminal %s slot length %.2f vs tab width max %.2f (%s, nominal +0.3): margin %.2f < 0.2 (this IS Wurth's recommended slot)" % (r, n, slong, wmax, sec, m))
        R.notconf("C.drill:%s.thickness" % r, "%s: terminal thickness (slot width 0.7) and terminal 3's tab width are not on the Wurth drawing (%s)" % (r, sec))
    if have("J7"):
        # UV OUT's sleeve is the light's switched minus: no GND copper may touch it (a GND pour on pin 2 would
        # leave the light on whatever Q2 does)
        q = pad_at(fps["J7"], {k: v[0] for k, v in PXY["J7"].items()}["2"])
        R.check("C.jack:J7.sleeve", q is not None and q.GetNetname() == "UV_LIGHT_N",
                "CONFIRMED J7 sleeve pad is on UV_LIGHT_N (switched by Q2), not GND",
                "J7 sleeve pad is on %r, must be UV_LIGHT_N (Q2's switched minus), not GND" % (q.GetNetname() if q else None))

    # ---- JST XH (6d): No. 1 circuit = right-hand pin looking at the slotted face; slotted face is
    # the 2.35 mm side of the row (marked derived in 6d / NOT CONFIRMED #26)
    for r in ("J3", "J8"):
        if not have(r):
            continue
        f = fps[r]
        xy = {k: v[0] for k, v in PXY[r].items()}
        ks = sorted(xy, key=int)
        pitch_ok = all(abs(dist(xy[ks[i]], xy[ks[i + 1]]) - 2.5) < 0.02 for i in range(len(ks) - 1))
        F, ext = front_from_fab(f, [xy[ks[0]], xy[ks[-1]]], "short")
        if F is None:
            R.notconf("C.jst:" + r, "%s: no F.Fab outline" % r)
            continue
        Lv = left_of_viewer((-F[0], -F[1]))
        right_most = min(ks, key=lambda k: dot(xy[k], Lv))
        side = {(0, -1): "N", (0, 1): "S", (1, 0): "E", (-1, 0): "W"}.get((round(F[0]), round(F[1])), "?")
        ok = right_most == "1" and pitch_ok and abs(min(ext) - 2.35) < 0.1 and abs(max(ext) - 3.4) < 0.1 and side == pl[r].get("slotted_face", side)
        R.notconf("C.note.jst:" + r, "%s: which long face is the slotted one (2.35 mm from the row) is derived from the JST drawing, not labelled (parts_mechanical.md 6d, NOT CONFIRMED item 26); pin order below rests on it" % r)
        R.check("C.jst:" + r, ok,
                "CONFIRMED %s: 2.50 mm pitch; outline %.2f/%.2f mm either side of the row; looking at the slotted face (%s) pin 1 is the right-hand pin (6d). The slotted-face side is derived in 6d (NOT CONFIRMED #26 there)"
                % (r, min(ext), max(ext), side),
                "%s: pitch ok=%s, outline %s, slotted face %s (placement %s), right-hand pin %s (should be 1)" % (r, pitch_ok, ext, side, pl[r].get("slotted_face"), right_most))

    # ---- pluggable terminal headers (6c): open face = the 8.0 mm side; open face toward the viewer, hole 1 at the LEFT
    for r in ("J4", "J5", "J6", "J11"):
        if not have(r):
            continue
        f = fps[r]
        xy = {k: v[0] for k, v in PXY[r].items()}
        ks = sorted(xy, key=int)
        pitch_ok = all(abs(dist(xy[ks[i]], xy[ks[i + 1]]) - 3.81) < 0.02 for i in range(len(ks) - 1))
        F, ext = front_from_fab(f, [xy[ks[0]], xy[ks[-1]]], "long")
        if F is None:
            R.notconf("C.plug:" + r, "%s: no F.Fab outline" % r)
            continue
        Lv = left_of_viewer((-F[0], -F[1]))
        left_most = max(ks, key=lambda k: dot(xy[k], Lv))
        side = {(0, -1): "N", (0, 1): "S", (1, 0): "E", (-1, 0): "W"}.get((round(F[0]), round(F[1])), "?")
        want = pl[r].get("mating", {}).get("side")
        ok = left_most == "1" and pitch_ok and abs(min(ext) - 1.2) < 0.15 and abs(max(ext) - 8.0) < 0.15 and side == want
        if r == "J11":
            R.notconf("C.note.plug:J11", "J11: the 2-pin Wurth 691322310002 drawing was not read; its pitch, pin and face figures are assumed equal to the 3- and 4-pin parts (6c)")
        R.check("C.plug:" + r, ok,
                "CONFIRMED %s: 3.81 mm pitch; open face %s (%.2f mm in front of the row, %.2f behind: 6c 8.0 / 1.2); facing the open face, hole 1 is at the left (6c)"
                % (r, side, max(ext), min(ext)),
                "%s: pitch ok=%s, open face %s (placement %s), extents %s, left-hand hole %s (should be 1)" % (r, pitch_ok, side, want, ext, left_most))

    # ---- screw terminals (6b): wire-entry face is 4.6 mm from the row, back 5.2 mm
    for r in ("J1B", "J2", "J10"):
        if not have(r):
            continue
        f = fps[r]
        xy = {k: v[0] for k, v in PXY[r].items()}
        ks = sorted(xy, key=int)
        pts = sorted(xy.values())
        pitch_ok = all(abs(dist(xy[ks[i]], xy[ks[i + 1]]) - 5.08) < 0.02 for i in range(len(ks) - 1))
        F, ext = front_from_fab(f, [pts[0], pts[-1]], "short")
        if F is None:
            R.notconf("C.screw:" + r, "%s: no F.Fab outline" % r)
            continue
        side = {(0, -1): "N", (0, 1): "S", (1, 0): "E", (-1, 0): "W"}.get((round(F[0]), round(F[1])), "?")
        want = pl[r].get("wire_entry", {}).get("side")
        ok = pitch_ok and abs(min(ext) - 4.6) < 0.15 and abs(max(ext) - 5.2) < 0.15 and side == want
        R.notconf("C.note.screw:" + r, "%s: the face the 4.6 mm row offset is measured from is read from the drawing's shapes, not a label (parts_mechanical.md 6b and NOT CONFIRMED item 24)" % r)
        R.check("C.screw:" + r, ok,
                "CONFIRMED %s: 5.08 mm pitch; wire-entry face %s (row %.2f from it, %.2f from the back: 6b 4.6 / 5.2). The terminal has no datasheet pin numbering; pin 1 follows the netlist"
                % (r, side, min(ext), max(ext)),
                "%s: pitch ok=%s, wire entry %s (placement %s), extents %s" % (r, pitch_ok, side, want, ext))

    # ---- tactile switch SW1 (6f): holes in the same row (6.5 apart) are joined inside; contact across 4.5
    r = "SW1"
    if have(r):
        pxy = PXY[r]
        ok = len(pxy.get("1", [])) == 2 and len(pxy.get("2", [])) == 2
        if ok:
            a1, b1 = pxy["1"]
            a2, b2 = pxy["2"]
            ok = abs(dist(a1, b1) - 6.5) < 0.05 and abs(dist(a2, b2) - 6.5) < 0.05 and \
                abs(min(dist(a1, a2), dist(a1, b2)) - 4.5) < 0.05
        R.check("C.tact", ok, "CONFIRMED SW1: each net's two holes are 6.5 mm apart in one row (joined inside the B3F), the two nets 4.5 mm apart (switched) (6f)",
                "SW1: the same-net hole pairs are not the 6.5 mm (always-joined) pairs of the B3F (6f): pressing would not be the only way to connect them")

    # ---- DIP switch SW2 (6f): each pole joins the two pins directly opposite (7.62 apart)
    r = "SW2"
    if have(r):
        xy = {k: v[0] for k, v in PXY[r].items()}
        ok = True
        for n in "1234":
            a, b = xy.get(n + "A"), xy.get(n + "B")
            if a is None or b is None or abs(dist(a, b) - 7.62) > 0.02:
                ok = False
        rowA = [xy[n + "A"] for n in "1234"]
        ok = ok and all(abs(dist(rowA[i], rowA[i + 1]) - 2.54) < 0.02 for i in range(3))
        nets_ok = all(parts[r]["pins"][n + "B"] == "GND" and parts[r]["pins"][n + "A"] == "DIP" + n for n in "1234")
        R.check("C.dipsw", ok and nets_ok, "CONFIRMED SW2: positions 1-4 at 2.54, each A hole 7.62 opposite its B hole (one pole, 6f); A = DIPn, B = GND",
                "SW2: pole pairs are not opposite 7.62 mm apart, or nets differ")

    # ---- solder jumpers: the common pad C sits between A and B
    for r in ("JP1", "JP3"):
        if have(r):
            xy = {k: v[0] for k, v in PXY[r].items()}
            between = abs(dist(xy["A"], xy["C"]) + dist(xy["C"], xy["B"]) - dist(xy["A"], xy["B"])) < 0.01 and dist(xy["A"], xy["B"]) > dist(xy["A"], xy["C"])
            R.check("C.jumper:" + r, between, "CONFIRMED %s: common pad C between A and B (decisions 2.3)" % r, "%s: pad C is not between A and B" % r)

    # ---- drills against lead sizes (the 0.2 mm rule)
    for r in sorted(fps):
        if r not in parts or parts[r]["kind"] == "hole":
            continue
        f = fps[r]
        if r in LEADS:
            drill_rule(R, r, f, LEADS[r], measure)
        elif r == "U3":
            for label, kind, dims, src in U3_LEADS:
                drill_rule(R, "U3." + label.split()[0], f, (kind, dims, label + " " + src), measure)
        elif r in [j[0] for j in JACKS]:
            pass  # handled with the slots above
        elif r.startswith("TP"):
            R.info("C.drill:" + r, "%s is a test point: no lead" % r)
        elif r.startswith("JP"):
            R.info("C.drill:" + r, "%s is a solder jumper: no hole" % r)
        else:
            why = NO_LEAD_DATA.get(r) or NO_LEAD_DATA.get(re.sub(r"\d+$", "", r)) or "no lead size in parts_mechanical.md"
            ds = sorted(set(round(mm(q.GetDrillSize().x), 2) for q in f.Pads()))
            R.notconf("C.drill:" + r, "%s drill %s: %s" % (r, ds, why))

    # ---- drills that differ from placement.json (information)
    for p in place["parts"]:
        r = p["ref"]
        if r not in fps:
            continue
        for k, pp in enumerate(p["pins"]):
            q = pad_at(fps[r], (pp["x"], pp["y"]))
            if q is None or not pp.get("drill"):
                continue
            d = mm(min(q.GetDrillSize().x, q.GetDrillSize().y))
            if abs(d - pp["drill"]) > TOL_DRILL:
                R.info("C.drilldiff:%s.%s#%d" % (r, pp["name"], k), "%s.%s drill %.2f on the board, %.2f in placement.json" % (r, pp["name"], d, pp["drill"]))
                R.drilldiff.append((r, pp["name"], d, pp["drill"]))


# --------------------------------------------------------------------------- group D
def ipc2221_width_mm(I, dT=10.0, oz=1.0, k=0.048):
    """IPC-2221 external layer: I = k * dT^0.44 * A^0.725, A in square mils; 1 oz = 1.378 mil."""
    A = (I / (k * dT ** 0.44)) ** (1 / 0.725)
    return A / (1.378 * oz) * 0.0254


def results_rows(path):
    rows = {}
    for line in Path(path).read_text().splitlines():
        m = re.match(r"\|\s*(\d+\.\d+)\s*\|([^|]*)\|([^|]*)\|", line)
        if m:
            rows[m.group(1)] = (m.group(2).strip(), m.group(3).strip())
    return rows


def amps(cell):
    m = re.match(r"([\d.]+)\s*A\b", cell)
    return float(m.group(1)) if m else None


def power_currents(results_path):
    rows = results_rows(results_path)
    cur = {}
    src = {}

    def take(row, how):
        desc, val = rows[row]
        if how == "value":
            a = amps(val)
        else:
            m = re.findall(r"([\d.]+) A\b", desc)   # the row's current, e.g. "..., 5 A" or "..., 3 A; B.5: ..."
            a = float(m[-1]) if len(m) == 1 else None
        if a is None:
            raise ValueError("RESULTS.md row %s has no current" % row)
        return a, "RESULTS.md %s (%s)" % (row, desc[:70])

    # rev B.5: one 12 V input; RESULTS.md section 18, "VIN_RAW currents for copper sizing" (fuse hold, 23 C)
    a1, s1 = take("18.24", "value")   # row 1: the input, J1/J1B pin 1 to the F1/F2 split, and its ground return
    cur["VIN_RAW"], src["VIN_RAW"] = a1, s1
    a, s = take("18.25", "value")     # row 2: the F1 branch, F1, Q1, +12V
    a3, s3 = take("13.25", "desc")    # the same branch, F1 hold current, in the 12 V budget
    for n in ("VIN_FUSED", "+12V"):
        cur[n], src[n] = max(a, a3), s
    a, s = take("18.26", "value")     # row 3: the UV branch out, F2, Q3 to J7's centre
    a4, s4 = take("18.27", "value")   # row 4: the UV branch back, J7's sleeve to Q2
    a5, s5 = take("13.24", "desc")    # UV path, 5 A (the brief also says assume 5 A)
    for n in ("UV_PSU_P", "UV_LIGHT_P"):
        cur[n], src[n] = max(a, a5, 5.0), s + "; brief: assume 5 A"
    cur["UV_LIGHT_N"], src["UV_LIGHT_N"] = max(a4, a5, 5.0), s4 + "; brief: assume 5 A"
    a, s = take("13.17", "value")     # speaker
    for n in ("SPK_P", "SPK_N"):
        cur[n], src[n] = a, s
    cur["+5V"], src["+5V"] = take("8.10", "value")
    cur["GND"], src["GND"] = a1, s1 + " (row 1 includes the ground return)"
    return cur, src


def group_d(R, board, results_path, routed, drc):
    try:
        cur, src = power_currents(results_path)
    except Exception as e:  # noqa: BLE001
        R.fail("D.currents", "could not read currents from %s: %s" % (results_path, e))
        return
    ns = board.GetDesignSettings().m_NetSettings
    for net, I in sorted(cur.items()):
        need = ipc2221_width_mm(I)
        try:
            nc = ns.GetEffectiveNetClass(net)
            cname, w = nc.GetName(), mm(nc.GetTrackWidth())
        except Exception as e:  # noqa: BLE001
            R.fail("D.class:" + net, "%s: cannot read its net class: %s" % (net, e))
            continue
        if net == "GND":
            R.info("D.class:GND", "GND: %.3f A needs %.3f mm; class %s track width %.2f mm; GND must be carried by zones (checked below)" % (I, need, cname, w))
            continue
        R.check("D.class:" + net, w >= need - 1e-6,
                "%s: class %s %.2f mm >= IPC-2221 %.3f mm for %.3f A (%s)" % (net, cname, w, need, I, src[net]),
                "%s: class %s track width %.2f mm < IPC-2221 %.3f mm needed for %.3f A (%s)" % (net, cname, w, need, I, src[net]))

    # GND carried by zones: filled GND zones on both copper layers, and no GND pad left unconnected
    gz = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "GND"]
    layers = set()
    for z in gz:
        for l in (pcbnew.F_Cu, pcbnew.B_Cu):
            if z.GetLayerSet().Contains(l):
                layers.add(l)
    R.check("D.gndzones", layers == {pcbnew.F_Cu, pcbnew.B_Cu},
            "GND has copper zones on F.Cu and B.Cu", "GND copper zones found on %d of the 2 copper layers" % len(layers))
    if drc is not None:
        gnd_unc = [u for u in drc.get("unconnected_items", []) if any("[GND]" in it.get("description", "") for it in u.get("items", []))]
        R.check("D.gndconnected", not gnd_unc and layers,
                "after zone refill no GND item is unconnected (the pours join every GND pad)",
                "%d GND connections missing after zone refill: GND is not fully carried by its zones" % len(gnd_unc))
    else:
        R.notconf("D.gndconnected", "DRC not run, so GND connectivity through the pours was not checked")

    # tracks: each segment of a power net is at least the minimum, or lies inside a filled zone of its net
    need_by_net = {n: ipc2221_width_mm(I) for n, I in cur.items()}
    zones_by_net = {}
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname():
            zones_by_net.setdefault(z.GetNetname(), []).append(z)
    ntr = 0
    for t in board.GetTracks():
        cls = t.GetClass()
        if cls == "PCB_VIA":
            continue
        n = t.GetNetname()
        if n not in need_by_net:
            continue
        ntr += 1
        w = mm(t.GetWidth())
        if w >= need_by_net[n] - 1e-6:
            continue
        lay = t.GetLayer()
        pts = [t.GetStart(), t.GetEnd()]
        if cls == "PCB_ARC":
            pts.append(t.GetMid())
        else:
            pts.append(pcbnew.VECTOR2I((t.GetStart().x + t.GetEnd().x) // 2, (t.GetStart().y + t.GetEnd().y) // 2))
        inside = all(any(z.GetLayerSet().Contains(lay) and z.HitTestFilledArea(lay, p, 0) for z in zones_by_net.get(n, [])) for p in pts)
        s, e = P(t.GetStart()), P(t.GetEnd())
        cid = "D.track:%s:%s:%.2f,%.2f-%.2f,%.2f" % (n, board.GetLayerName(lay), s[0], s[1], e[0], e[1])
        R.check(cid, inside, "%s %.2f mm segment lies inside a filled %s zone" % (n, w, n),
                "%s segment (%.2f, %.2f)-(%.2f, %.2f) on %s is %.2f mm wide, needs %.3f mm, and is not inside a %s zone"
                % (n, s[0], s[1], e[0], e[1], board.GetLayerName(lay), w, need_by_net[n], n))
    vias = {}
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA" and t.GetNetname() in cur:
            vias.setdefault(t.GetNetname(), []).append(mm(t.GetDrillValue()) if hasattr(t, "GetDrillValue") else 0)
    for n, ds in sorted(vias.items()):
        R.info("D.vias:" + n, "%s has %d vias (drills %s); a 0.4 mm via barrel carries roughly 1 A, so a %.1f A net needs several at each layer change"
               % (n, len(ds), sorted(set(ds)), cur[n]))
    ntot = sum(1 for t in board.GetTracks() if t.GetClass() != "PCB_VIA")
    R.info("D.tracks", "%d of the board's %d track segments are on power nets and were checked" % (ntr, ntot))


# --------------------------------------------------------------------------- group E
def norm_text(s):
    return " ".join(s.split())


def group_e(R, board, fps, place):
    silk = (pcbnew.F_SilkS, pcbnew.B_SilkS)
    texts = []
    for d in board.GetDrawings():
        if d.GetClass() in ("PCB_TEXT", "PCB_TEXTBOX") and d.GetLayer() in silk and d.IsVisible():
            texts.append((norm_text(d.GetText()), P(d.GetPosition()), d))
    allt = [t for t, _, _ in texts]
    for want, how in (("UV OUT", "exact"), ("5.5x2.5", "exact"), ("rev B.5", "substring")):
        ok = any((t == want) if how == "exact" else (want in t) for t in allt)
        R.check("E.text:" + want, ok, "silkscreen has %r" % want, "silkscreen text %r not found (%s match, board-level visible silkscreen text)" % (want, how))
    # rev B.5 deleted the link W1 and its "UV supply here, or fit W1" warning: none of it may come back
    stale = [t for t in allt if "W1" in t.split() or "UV SUPPLY" in t.upper() or t.upper() == "ONE SUPPLY"]
    R.check("E.text:noW1", not stale and "W1" not in fps, "no W1 part and no W1 / UV-supply text (rev B.5: one 12 V input)",
            "rev B.4 leftovers on the board: W1 part=%s, texts %s" % ("W1" in fps, stale))

    # labels: each placement label needs its own board text, nearest to its owner
    def owner_box(ref):
        f = fps.get(ref)
        if f is None:
            return None
        xs, ys = [], []
        for q in f.Pads():
            x, y = P(q.GetPosition())
            xs.append(x)
            ys.append(y)
        for s in fp_segments(f, pcbnew.F_Fab):
            for q in s:
                xs.append(q[0])
                ys.append(q[1])
        return (min(xs), min(ys), max(xs), max(ys)) if xs else None

    def box_dist(pt, box):
        dx = max(box[0] - pt[0], 0, pt[0] - box[2])
        dy = max(box[1] - pt[1], 0, pt[1] - box[3])
        return math.hypot(dx, dy)

    edge_at = {}
    for side, lst in place.get("edges", {}).items():
        for e in lst:
            edge_at[e["label"]] = (side, e["at"])
    used = set()
    for lab in place["labels"]:
        if lab.get("extra"):
            box = owner_box(lab["ref"])
            hits = [p for t, p, _ in texts if t == norm_text(lab["text"])]
            if box and hits:
                R.info("E.extra:%s" % lab["ref"], "%r is %.1f mm from %s" % (lab["text"], min(box_dist(p, box) for p in hits), lab["ref"]))
            continue
        want = lab["text"]
        cands = [(i, p) for i, (t, p, _) in enumerate(texts) if t == want and i not in used]
        box = owner_box(lab["ref"])
        if box is None and want in edge_at:
            side, at = edge_at[want]
            W, H = place["board"]["width"], place["board"]["height"]
            pt = {"W": (0, at), "E": (W, at), "N": (at, 0), "S": (at, H)}[side]
            box = (pt[0], pt[1], pt[0], pt[1])
        if not cands:
            R.fail("E.label:%s:%s" % (lab["ref"], want), "label %r for %s not on the silkscreen" % (want, lab["ref"]))
            continue
        if box is None:
            i, p = cands[0]
            used.add(i)
            R.ok("E.label:%s:%s" % (lab["ref"], want), "label %r present (owner %s has no position)" % (want, lab["ref"]))
            continue
        i, p = min(cands, key=lambda c: box_dist(c[1], box))
        used.add(i)
        dd = box_dist(p, box)
        R.check("E.label:%s:%s" % (lab["ref"], want), dd <= 10.0,
                "label %r for %s at (%.1f, %.1f), %.1f mm from the part" % (want, lab["ref"], p[0], p[1], dd),
                "label %r for %s is %.1f mm from the part (limit 10 mm)" % (want, lab["ref"], dd))


# --------------------------------------------------------------------------- group F
CORE_RULES = ["clearance", "shorting_items", "unconnected_items", "hole_clearance", "copper_edge_clearance",
              "track_width", "annular_width", "drill_out_of_range", "items_not_allowed", "invalid_outline",
              "courtyards_overlap", "zones_intersect", "via_diameter", "starved_thermal", "malformed_courtyard",
              "npth_inside_courtyard", "pth_inside_courtyard", "edge_clearance", "text_on_edge_cuts"]


def courtyard_overlap_depth(board, ra, rb):
    """Depth (mm) of the overlap of two footprints' F.CrtYd polygons: the smaller side of the
    intersection's bounding box.  None if it cannot be computed."""
    fs = {f.GetReference(): f for f in board.GetFootprints()}
    try:
        polys = []
        for r in (ra, rb):
            f = fs[r]
            f.BuildCourtyardCaches()
            polys.append(pcbnew.SHAPE_POLY_SET(f.GetCourtyard(pcbnew.F_CrtYd)))
        polys[0].BooleanIntersection(polys[1])
        if polys[0].OutlineCount() == 0:
            return 0.0
        bb = polys[0].BBox()
        return min(mm(bb.GetWidth()), mm(bb.GetHeight()))
    except Exception:  # noqa: BLE001
        return None


def group_f(R, staged, routed, workdir, place=None, board=None):
    pro = staged.with_suffix(".kicad_pro")
    if pro.exists():
        sev = json.loads(pro.read_text()).get("board", {}).get("design_settings", {}).get("rule_severities", {})
        for k in CORE_RULES:
            if k in sev and sev[k] != "error":
                R.fail("F.severity:" + k, "project downgrades DRC rule %s to %r" % (k, sev[k]))
        excl = json.loads(pro.read_text()).get("board", {}).get("design_settings", {}).get("drc_exclusions", [])
        R.info("F.exclusions", "%d DRC exclusions stored in the project" % len(excl))
    out = Path(workdir) / "drc.json"
    cmd = [KICAD_CLI, "pcb", "drc", "--format", "json", "--severity-all", "--refill-zones", "-o", str(out), str(staged)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if not out.exists():
        R.fail("F.run", "kicad-cli DRC failed: %s %s" % (p.stdout[-300:], p.stderr[-300:]))
        return None
    drc = json.loads(out.read_text())
    counts = {}
    for v in drc.get("violations", []) + drc.get("unconnected_items", []):
        key = (v["type"], v["severity"])
        counts[key] = counts.get(key, 0) + 1
    R.info("F.counts", "DRC counts by type and severity: " + ", ".join("%s/%s=%d" % (t, s, n) for (t, s), n in sorted(counts.items())))
    # Courtyard overlaps are accepted only for a pair that placement.json declares under "ganged"
    # with a reason, and only as deep as the declared overlap (+0.05 mm).  Any other is a failure.
    ganged = {}
    for gdecl in (place or {}).get("ganged", []) or []:
        refs = frozenset(gdecl.get("refs", []))
        if len(refs) == 2 and str(gdecl.get("reason", "")).strip():
            ganged[refs] = gdecl
    for v in drc.get("violations", []):
        if v["severity"] != "error":
            continue
        who = sorted(set(re.sub(r"\s+", " ", it.get("description", "")) for it in v.get("items", [])))
        cid = "F.drc.%s:%s" % (v["type"], " | ".join(who))
        if v["type"] == "courtyards_overlap":
            refs = frozenset(re.findall(r"Footprint (\S+)", " ".join(who)))
            gdecl = ganged.get(refs)
            if gdecl is not None:
                depth = courtyard_overlap_depth(board, *sorted(refs)) if board is not None else None
                allowed = gdecl.get("courtyards_overlap_by")
                if allowed is not None and (depth is None or depth > float(allowed) + 0.05):
                    R.fail(cid, "DRC courtyards overlap %s by %s mm, more than the %.2f mm declared under 'ganged' in placement.json"
                           % (" and ".join(sorted(refs)), "?" if depth is None else "%.2f" % depth, float(allowed)))
                else:
                    R.info(cid, "courtyard overlap %s (%s mm) accepted: declared under 'ganged' in placement.json: %s"
                           % (" and ".join(sorted(refs)), "?" if depth is None else "%.2f" % depth, gdecl["reason"][:120]))
                continue
        R.fail(cid, "DRC %s: %s" % (v["description"], "; ".join(who)))
    unc = drc.get("unconnected_items", [])
    if routed:
        for v in unc:
            who = sorted(it.get("description", "") for it in v.get("items", []))
            R.fail("F.unconnected:%s" % " | ".join(who), "unconnected: %s" % "; ".join(who))
    else:
        R.info("F.unconnected", "%d unconnected items (not gated: board not routed; use --routed)" % len(unc))
    return drc


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board")
    ap.add_argument("--netlist", default=str(ROOT / "design" / "netlist.json"))
    ap.add_argument("--placement", default=str(ROOT / "design" / "placement.json"))
    ap.add_argument("--results", default=str(ROOT / "tests" / "numbers" / "RESULTS.md"))
    ap.add_argument("--routed", action="store_true", help="gate on DRC unconnected items (a routed board)")
    ap.add_argument("--no-drc", action="store_true", help="skip kicad-cli DRC (group F)")
    ap.add_argument("--workdir", default=None, help="folder for the staged copy (default: a new temp folder)")
    ap.add_argument("--json", default=None, help="write every result as JSON here")
    ap.add_argument("--lead-measure", choices=["diagonal", "width"], default="diagonal",
                    help="size of a rectangular lead for the drill rule (default: its diagonal)")
    ap.add_argument("--verbose", action="store_true", help="print PASS lines too")
    a = ap.parse_args()

    board_path = Path(a.board).resolve()
    if not board_path.exists():
        print("no such board: %s" % board_path)
        return 2
    workdir = a.workdir or tempfile.mkdtemp(prefix="check_board_")
    inputs = [board_path] + [board_path.with_suffix(e) for e in (".kicad_pro", ".kicad_dru")] + [board_path.parent / "fp-lib-table"]
    before = {str(p): sha(p) for p in inputs if p.exists()}

    netlist = json.loads(Path(a.netlist).read_text())
    place = json.loads(Path(a.placement).read_text())
    staged, _ = stage(board_path, workdir)
    board = pcbnew.LoadBoard(str(staged))
    fps = {f.GetReference(): f for f in board.GetFootprints()}

    R = Results()
    group_a(R, board, fps, netlist, place)
    group_b(R, board, fps, place)
    group_c(R, board, fps, netlist, place, a.lead_measure)
    drc = None
    if not a.no_drc:
        drc = group_f(R, staged, a.routed, workdir, place, board)
    else:
        R.notconf("F.skipped", "DRC skipped (--no-drc)")
    try:   # group D judges tracks against zone fill: refill the in-memory copy so a stale fill cannot hide a narrow track
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        R.info("D.refill", "zones refilled in memory before the track check")
    except Exception as e:  # noqa: BLE001
        R.notconf("D.refill", "zones could not be refilled (%s); the fill stored in the file is used" % e)
    group_d(R, board, a.results, a.routed, drc)
    group_e(R, board, fps, place)

    after = {str(p): sha(p) for p in inputs if p.exists()}
    R.check("Z.inputs_unchanged", before == after, "input board files unchanged by the check", "INPUT FILES CHANGED during the check")

    groups = {}
    for it in R.items:
        g = groups.setdefault(it["group"], {"PASS": 0, "FAIL": 0, "NOTCONF": 0, "INFO": 0})
        g[it["status"]] += 1
    print("check_board: %s" % board_path)
    print("staged copy: %s" % staged)
    for it in R.items:
        if it["id"].startswith("C.drilldiff:"):
            continue   # shown as one table below
        if it["status"] != "PASS" or a.verbose or it["id"].startswith("C.") and it["msg"].startswith("CONFIRMED"):
            print("%-7s %s  %s" % (it["status"], it["id"], it["msg"]))
    if R.drilldiff:
        rows = {}
        for r, pin, d, plan in R.drilldiff:
            rows.setdefault((r, d, plan), []).append(pin)
        print()
        print("Drills that differ from placement.json (its drill fields are planning values: INFO, not failures)")
        print("  %-6s %-22s %8s %16s" % ("part", "pins", "board", "placement.json"))
        for (r, d, plan), pins in sorted(rows.items()):
            print("  %-6s %-22s %8.2f %16.2f" % (r, ", ".join(sorted(set(pins), key=lambda x: (len(x), x))), d, plan))
    print()
    for g in sorted(groups):
        c = groups[g]
        print("group %s: %d pass, %d FAIL, %d not confirmed, %d info" % (g, c["PASS"], c["FAIL"], c["NOTCONF"], c["INFO"]))
    nf = len(R.failed())
    print("RESULT: %s (%d failing checks)" % ("PASS" if nf == 0 else "FAIL", nf))
    if a.json:
        Path(a.json).write_text(json.dumps({"board": str(board_path), "groups": groups, "items": R.items}, indent=1))
    return 0 if nf == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
