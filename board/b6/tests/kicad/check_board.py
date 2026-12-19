#!/usr/bin/env python3
"""Independent checker for the MagicMillipod carrier board, revision B.6 (a .kicad_pcb file).

    python3 b6/tests/kicad/check_board.py BOARD.kicad_pcb --unrouted     parts and pads only (no copper needed)
    python3 b6/tests/kicad/check_board.py BOARD.kicad_pcb --power        adds the power copper gates G1-G8, G10
    python3 b6/tests/kicad/check_board.py BOARD.kicad_pcb --routed       everything, with KiCad's own rule check (G9)

Re-runs itself under KiCad's Python when needed.  Never writes to the board: it works on a staged copy.
Pad functions come from the datasheets (pads.py), nets from b6/design/netlist.json, limits from b6/design/decisions.md
and b6/design/STEP2_BRIEF.md (each message names the place).  Nothing is read from b6/kicad/.

Groups:  P parts   A pads, nets and polarity   M Mega headers and mechanics   N who sits next to whom
         G1..G10 the brief's gates   R every net connected, no shorts   W copper width by IPC-2221   D KiCad's DRC   Z housekeeping
Status:  PASS, FAIL (exit 1), NOTCONF (could not be judged: read it), INFO (a figure, not gated).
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
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD_PY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
try:
    import pcbnew
except ImportError:
    if os.path.exists(KICAD_PY) and os.path.realpath(sys.executable) != os.path.realpath(KICAD_PY):
        os.execv(KICAD_PY, [KICAD_PY, "-I", os.path.abspath(__file__)] + sys.argv[1:])
    sys.exit("pcbnew not found; run with KiCad's Python: " + KICAD_PY)
sys.path.insert(0, HERE)
import copper as C  # noqa: E402
import pads as T    # noqa: E402

ROOT = Path(HERE).parents[2]
DEC, BRIEF = "decisions.md", "STEP2_BRIEF"
mm = pcbnew.ToMM
F, B = pcbnew.F_Cu, pcbnew.B_Cu
LAY = {"F.SilkS": pcbnew.F_SilkS, "B.SilkS": pcbnew.B_SilkS, "F.Fab": pcbnew.F_Fab, "B.Fab": pcbnew.B_Fab, "F.CrtYd": pcbnew.F_CrtYd, "B.CrtYd": pcbnew.B_CrtYd}

# ---------------------------------------------------------------------------------------------------------- limits
POS_HDR = 0.1         # mm, header pin against the template (task)
W_UV = 4.2            # mm per layer, decisions 4.3 (O5) and gate G1
W_UV_ROOM = 6.0       # mm, decisions 4.3 "where there is room"
I_UV = 13.5           # A continuous, decisions 4.3
A_DRAIN = 645.0       # mm2 per layer, gate G2 (decisions 4.5)
A_TAB = 600.0         # mm2, gate G3 (decisions 2.1)
W_FR = 1.5            # mm, gate G4 (decisions 5.2)
I_FR = 1.5            # A, decisions 4.4 heat table: the 24 V supply at its assumed limit
W_TIE = 1.0           # mm, decisions 4.4 and section 11 row 31: net ties, and the copper that leads to them, at least 1 mm
I_TIE = 2.0           # A, the same place
JACK_FET = 15.0       # mm, decisions 4.5 [pick]
TOL_W = 0.03          # mm, resolution of the width measurement
MAX_W, MAX_H = 150.0, 100.0     # mm, brief "Decided" 1: a bigger board is the owner's call
SOLID = 0.60          # share of the drain pad's outline that must be joined.  Four 1 mm spokes on a 4.5 mm pad give 0.22; the side
#                       facing the source and gate pads may stay open (0.25), so a solid joint measures 0.75 or more.


def P2(v):
    return (mm(v.x), mm(v.y))


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Results:
    def __init__(self):
        self.items = []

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

    def check(self, cid, cond, good, bad):
        self.add(cid, "PASS" if cond else "FAIL", good if cond else bad)
        return cond

    def failed(self):
        return [i for i in self.items if i["status"] == "FAIL"]


# -------------------------------------------------------------------------------------------- fitting hole patterns
def rigid(src, dst):
    """Best rotation + shift (never a mirror) of src onto dst: (largest miss in mm, angle in degrees, transform)."""
    n = len(src)
    cs = (sum(p[0] for p in src) / n, sum(p[1] for p in src) / n)
    cd = (sum(p[0] for p in dst) / n, sum(p[1] for p in dst) / n)
    c = s = 0.0
    for a, b in zip(src, dst):
        ax, ay, bx, by = a[0] - cs[0], a[1] - cs[1], b[0] - cd[0], b[1] - cd[1]
        c += ax * bx + ay * by
        s += ax * by - ay * bx
    th = math.atan2(s, c)
    co, si = math.cos(th), math.sin(th)

    def tf(p):
        x, y = p[0] - cs[0], p[1] - cs[1]
        return (cd[0] + co * x - si * y, cd[1] + si * x + co * y)
    return max(dist(tf(a), b) for a, b in zip(src, dst)), math.degrees(th), tf


def all_fits(src, dst, tol):
    """Every way to lay src on dst without a mirror: [(miss, angle, tf, [dst index per src])], one per distinct assignment."""
    if len(src) < 2 or len(dst) < len(src):
        return []
    i, j = max(((a, b) for a in range(len(src)) for b in range(a)), key=lambda t: dist(src[t[0]], src[t[1]]))
    D = dist(src[i], src[j])
    out = {}
    for a in range(len(dst)):
        for b in range(len(dst)):
            if a == b or abs(dist(dst[a], dst[b]) - D) > 2 * tol:
                continue
            _, _, tf = rigid([src[i], src[j]], [dst[a], dst[b]])
            m = []
            for p in src:
                q = tf(p)
                k = min(range(len(dst)), key=lambda k: dist(q, dst[k]))
                if dist(q, dst[k]) > 2 * tol or k in m:
                    break
                m.append(k)
            if len(m) == len(src) and tuple(m) not in out:
                r, ang, tf2 = rigid(src, [dst[k] for k in m])
                if r <= tol:
                    out[tuple(m)] = (r, ang, tf2, m)
    return sorted(out.values(), key=lambda t: t[0])


def flip(pts):
    return [(-x, y) for x, y in pts]


class Pad:
    """One electrical pad of a footprint."""
    def __init__(self, p, frame):
        self.p, self.num, self.net = p, p.GetNumber(), C.norm_net(p.GetNetname())
        x, y = P2(p.GetPosition())
        self.xy = (x - frame[0], y - frame[1])
        self.pth = p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
        d = p.GetDrillSize()
        self.drill = (mm(d.x), mm(d.y))
        self.ang = p.GetOrientationDegrees()
        self.top, self.bot = p.IsOnLayer(F), p.IsOnLayer(B)
        self.id = p.m_Uuid.AsString()
        self.poly = C.PSET()
        p.TransformShapeToPolygon(self.poly, F if self.top else B, 0, C.ERR, pcbnew.ERROR_INSIDE)


class Ctx:
    """Everything the check groups share."""


def board_frame(R, board):
    ps = C.PSET()
    try:
        ok = board.GetBoardPolygonOutlines(ps, False)
    except TypeError:
        ok = board.GetBoardPolygonOutlines(ps)
    if not ok or ps.OutlineCount() == 0:
        R.fail("M.outline", "Edge.Cuts is not one closed outline: nothing can be placed against it")
        bb = board.GetBoardEdgesBoundingBox()
        x0, y0, x1, y1 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
        return (x0, y0), x1 - x0, y1 - y0, None
    bb = ps.BBox()
    x0, y0, w, h = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetWidth()), mm(bb.GetHeight())
    R.check("M.outline", ps.OutlineCount() == 1 and w <= MAX_W + 0.05 and h <= MAX_H + 0.05,
            "one closed outline, %.2f x %.2f mm (limit 150 x 100, %s Decided 1)" % (w, h, BRIEF),
            "outline has %d parts, %.2f x %.2f mm; limit is one part of 150 x 100 mm (%s Decided 1: bigger is the owner's call)" % (ps.OutlineCount(), w, h, BRIEF))
    return (x0, y0), w, h, ps


# ================================================================================================== group P: parts
def h11_note(board, fps):
    """The board's own words that H11 is left out, or None."""
    words = re.compile(r"(drop|omit|left out|no hole|removed|absent)", re.I)      # "no standoff" is not enough: the hole stays
    texts = []
    for d in board.GetDrawings():
        if hasattr(d, "GetText"):
            texts.append(d.GetText())
    tb = board.GetTitleBlock()
    for i in range(9):
        try:
            texts.append(tb.GetComment(i))
        except Exception:  # noqa: BLE001
            break
    try:
        props = board.GetProperties()
        texts += ["%s %s" % (k, props[k]) for k in props]
    except Exception:  # noqa: BLE001
        pass
    for fl in fps.values():
        for f in fl:
            for fd in f.GetFields():
                if "H11" in fd.GetText() + fd.GetName() and f.GetReference() != "H11":
                    texts.append(fd.GetName() + " " + fd.GetText())
    for t in texts:
        if "H11" in t and words.search(t):
            return t.strip()
    return None


def group_p(R, X):
    parts, fps = X.parts, X.fps
    for ref, p in parts.items():
        n = len(fps.get(ref, []))
        if n == 1:
            R.ok("P.part:" + ref, "on the board once")
        elif n > 1:
            R.fail("P.part:" + ref, "%d footprints carry this reference" % n)
        elif ref == "F2":
            R.info("P.part:F2", "no footprint of its own: the fuse sits in XF2 (netlist.json: 'holds F2')")
        elif ref == "H11":
            t = h11_note(X.board, fps)
            if t is not None:
                R.notconf("P.part:H11", "no H11 on the board, and the board says so: %r; but %s 'Settled' and decisions 17.4 keep it as a bare hole" % (t, BRIEF))
            else:
                R.fail("P.part:H11", "H11 is missing; it loses its standoff only, the bare hole stays (%s 'Settled', decisions 17.4)" % BRIEF)
        else:
            R.fail("P.part:" + ref, "in netlist.json but not on the board")
    for ref, fl in fps.items():
        if ref in parts:
            continue
        nets = sorted({C.norm_net(p.GetNetname()) for f in fl for p in f.Pads()} - {""})
        if nets:
            R.fail("P.extra:" + ref, "not in netlist.json but has pads on %s" % ", ".join(nets))
        else:
            R.info("P.extra:" + ref, "not in netlist.json; carries no net")
    for ref, p in parts.items():
        for f in fps.get(ref, [])[:1]:
            dnp = f.IsDNP()
            if not p.get("fitted", True):
                R.check("P.dnp:" + ref, dnp, "marked 'do not populate'", "netlist.json says not fitted, but the footprint is not marked DNP")
            elif dnp and ref != "H11":
                R.fail("P.dnp:" + ref, "marked 'do not populate', but netlist.json says it is fitted")
    # sides and assembly class
    wrong = []
    for ref, fl in fps.items():
        f = fl[0]
        if ref in T.HEADERS:
            words = " ".join([fd.GetName() + " " + fd.GetText() for fd in f.GetFields()] + [f.GetLibDescription(), f.GetKeywords(), f.GetFPIDAsString()]
                             + [g.GetText() for g in f.GraphicalItems() if hasattr(g, "GetText")])
            says = re.search(r"underside|bottom|below|from under", words, re.I)
            R.check("P.side:" + ref, f.IsFlipped() or bool(says),
                    "on the underside (%s)" % ("footprint on B.Cu" if f.IsFlipped() else "the footprint says %r" % says.group(0) if says else ""),
                    "the header must plug DOWN into the Mega: its footprint is on F.Cu and nothing in it says underside (%s frame: 'male headers on the underside')" % BRIEF)
            continue
        if f.IsFlipped():
            wrong.append(ref)
            R.fail("P.side:" + ref, "on the bottom; everything but the Mega headers sits on top (%s Decided 2)" % BRIEF)
        for p in f.Pads():
            if p.GetAttribute() in (pcbnew.PAD_ATTRIB_SMD, pcbnew.PAD_ATTRIB_CONN) and p.IsOnLayer(B) and not p.IsOnLayer(F) and not f.IsFlipped():
                R.fail("P.side:" + ref, "pad %s is an SMD pad on the bottom (%s Decided 2)" % (p.GetNumber(), BRIEF))
                break
    if not wrong:
        R.ok("P.side", "every part except J13-J19 is on the top side (%s Decided 2)" % BRIEF)
    for ref, p in parts.items():
        if p["kind"] in ("hole",) or ref in T.EITHER or not fps.get(ref):
            continue
        ep = [q for q in fps[ref][0].Pads() if q.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH and (q.IsOnLayer(F) or q.IsOnLayer(B))]
        pth = [q for q in ep if q.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
        if ref in T.SMD:
            R.check("P.class:" + ref, len(ep) > len(pth), "SMD, as decisions 15b (rev 3.5) says",
                    "decisions 15b (rev 3.5) lists it as SMD (reflowed), but the footprint is through-hole")
        else:
            R.check("P.class:" + ref, pth and not [q for q in ep if q.GetAttribute() != pcbnew.PAD_ATTRIB_PTH and q.GetNetname()],
                    "through-hole, as decisions 15b (rev 3.5) says", "decisions 15b (rev 3.5) lists it as through-hole (hand-soldered), but it has SMD pads")


# ============================================================================================ group A: pads and nets
def want_net(X, ref, key):
    return X.parts[ref]["pins"].get(key, "?")


def net_check(R, X, ref, key, pads, how, src, cid=None, also=None):
    """Compare the net on the pads found for one pin with netlist.json."""
    cid = cid or "A.net:%s.%s" % (ref, key)
    want = want_net(X, ref, key) if key in X.parts[ref]["pins"] else None
    if not pads:
        R.fail(cid, "no pad found for this pin (%s; %s)" % (how, src))
        return
    X.pin[(ref, key)] = pads
    for p in pads:
        X.known.add(p.id)
    got = sorted({p.net for p in pads})
    where = ", ".join("pad %s at (%.2f, %.2f)" % (p.num or "''", p.xy[0], p.xy[1]) for p in pads[:3])
    if want is None:
        bad = [n for n in got if not C.is_unc(n) and n != also]
        many = [p for p in pads if p.net.startswith("unconnected-(") and X.netpads.get(p.net, 0) != 1]
        if also and also in got and not bad:
            R.info(cid, "unused in netlist.json; here it is on %s, which the part allows (%s)" % (also, src))
        else:
            R.check(cid, not bad and not many, "left unconnected, as netlist.json says (%s)" % how,
                    "netlist.json leaves this pin unconnected, but %s is on %s (%s)" % (where, ", ".join(bad or got), src))
    else:
        R.check(cid, got == [want], "%s: %s (%s)" % (where, want, how),
                "%s is on %s, netlist.json says %s (function from %s)" % (where, ", ".join(n or "no net" for n in got), want, src))


def number_fit(pat, ep):
    """Lay the datasheet pattern on the board pads that carry the datasheet's pin numbers."""
    byn = {}
    for p in ep:
        byn.setdefault(p.num, []).append(p)
    if any(q[0] not in byn for q in pat["pads"]):
        return None
    src, dst, used = [], [], []
    for num, _, x, y, _, _ in pat["pads"]:
        cand = [p for p in byn[num] if p not in used]
        if not cand:
            return None
        if len(cand) > 1:
            return None
        used.append(cand[0])
        src.append((x, y))
        dst.append(cand[0].xy)
    return src, dst, used


def area_pads(pat, tf, ep, used):
    """Big pads found by overlap: {function: ([pads], share of the datasheet pad they cover)}."""
    out = {}
    for num, fn, x0, y0, x1, y1 in pat.get("areas", []):
        want = C.poly_of([tf(q) for q in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
        hit, cov = [], C.PSET()
        for p in ep:
            if p in used:
                continue
            q = C.PSET(p.poly)
            q.Move(pcbnew.VECTOR2I(-C.iu(FR[0]), -C.iu(FR[1])))
            i = C.inter(q, want)
            if C.area(i) > 0.1:
                hit.append(p)
                cov.Append(i)
        cov.Simplify()
        out[fn] = (hit, C.area(cov) / C.area(want), num)
    return out


FR = [0.0, 0.0]        # board outline's top-left corner, set by main()


def identify(R, X, ref, pat):
    """Find which board pad is which datasheet terminal.  Returns {function: [Pad]} and the transform."""
    ep = X.ep[ref]
    src_pts = [(q[2], q[3]) for q in pat["pads"]]
    cid = "A.geom:" + ref
    fn_of = [q[1] for q in pat["pads"]]
    if pat.get("sym"):                       # only the numbering can tell pin 1
        nf = number_fit(pat, ep)
        if nf is None:
            R.fail(cid, "pads numbered %s; the datasheet numbers them %s (%s)" % (sorted({p.num for p in ep}), [q[0] for q in pat["pads"]], pat["src"]))
            return {}, None
        r, ang, tf = rigid(nf[0], nf[1])
        if r <= pat["tol"]:
            R.ok(cid, "pads sit where the datasheet puts them, numbers run the right way (worst %.2f mm, turned %.0f deg; %s)" % (r, ang, pat["src"]))
        else:
            rm = rigid(flip(nf[0]), nf[1])[0]
            R.fail(cid, "pads do not fit the datasheet by %.2f mm%s (%s)" % (r, "; they fit its MIRROR image: the numbering runs the wrong way round" if rm <= pat["tol"] else "", pat["src"]))
        out = {}
        for f_, p in zip(fn_of, nf[2]):
            out.setdefault(f_, []).append(p)
        return out, tf
    dst = [p.xy for p in ep]
    best = []
    for r, ang, tf, m in all_fits(src_pts, dst, pat["tol"]):
        used = [ep[k] for k in m]
        ar = area_pads(pat, tf, ep, used)
        if any(cov < 0.6 for _, cov, _ in ar.values()):
            continue
        same = sum(1 for q, p in zip(pat["pads"], used) if q[0] == p.num)
        best.append((-same, r, ang, tf, used, ar))
    if not best:
        mir = all_fits(flip(src_pts), dst, pat["tol"])
        R.fail(cid, "the pads do not fit the datasheet's hole pattern%s (%s)" % ("; they fit its MIRROR image" if mir else "", pat["src"]))
        out = {}
        for num, fn, *_ in pat["pads"]:      # fall back on the numbers so the nets are still compared
            out.setdefault(fn, [])
            out[fn] += [p for p in ep if p.num == num and p not in out[fn]]
        for num, fn, *_ in pat.get("areas", []):
            out[fn] = [p for p in ep if p.num == num]
        return out, None
    best.sort(key=lambda t: t[:2])
    same, r, ang, tf, used, ar = best[0]
    R.ok(cid, "pads found by position (worst %.2f mm, turned %.0f deg; %s)" % (r, ang, pat["src"]))
    diff = ["%s is pad %s" % (q[1], p.num) for q, p in zip(pat["pads"], used) if q[0] != p.num and q[0] not in ("MS", "case")]
    if diff:
        R.info("A.num:" + ref, "pad names differ from the datasheet's terminal numbers: " + ", ".join(diff))
    out = {}
    for f_, p in zip(fn_of, used):
        out.setdefault(f_, []).append(p)
    for fn, (hit, _, _) in ar.items():
        out[fn] = hit
    # holes not smaller than the drawing's
    small = []
    for q, p in zip(pat["pads"], used):
        if q[4] is None or not p.pth:
            continue
        a = (p.ang - (-ang)) % 180           # KiCad angles run counter-clockwise on screen, ours clockwise (y down)
        w, h = p.drill if min(a, 180 - a) < 45 else p.drill[::-1]
        if w < q[4][0] - 0.051 or h < q[4][1] - 0.051:
            small.append("%s %.2f x %.2f mm, drawing %.2f x %.2f" % (q[1], w, h, q[4][0], q[4][1]))
    if any(q[4] for q in pat["pads"]):
        R.check("A.hole:" + ref, not small, "every hole is at least as large as the drawing's", "holes too small: " + "; ".join(sorted(set(small))) + " (" + pat["src"] + ")")
    return out, tf


# ---- printed marks (polarity, pin 1)
def marks(f, layer):
    """Printed shapes of a footprint on one layer: [(kind, (x, y), size)] plus texts [(text, (x, y))]."""
    shapes, texts, segs = [], [], []
    for g in f.GraphicalItems():
        if not g.IsOnLayer(layer):
            continue
        if hasattr(g, "GetText") and g.GetClass() in ("PCB_TEXT", "FP_TEXT"):
            c = P2(g.GetBoundingBox().Centre())
            texts.append((g.GetText().strip(), c))
            continue
        if g.GetClass() not in ("PCB_SHAPE", "FP_SHAPE"):
            continue
        s = g.GetShape()
        if s == pcbnew.SHAPE_T_SEGMENT:
            a, b = P2(g.GetStart()), P2(g.GetEnd())
            segs.append((a, b))
            shapes.append(("seg", ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), dist(a, b)))
        elif s == pcbnew.SHAPE_T_POLY:
            v = [P2(q) for q in g.GetPolyPoints()]
            if v:
                bb = g.GetBoundingBox()
                shapes.append(("poly", (sum(q[0] for q in v) / len(v), sum(q[1] for q in v) / len(v)), mm(bb.GetWidth()) + mm(bb.GetHeight())))
        else:
            bb = g.GetBoundingBox()
            shapes.append(("s%d" % s, P2(bb.Centre()), mm(bb.GetWidth()) + mm(bb.GetHeight())))
    return shapes, texts, segs


def lopsided(shapes, mid):
    """Where the print differs from itself after half a turn about `mid`: the mean place of the shapes with no partner."""
    left = []
    for k, c, s in shapes:
        q = (2 * mid[0] - c[0], 2 * mid[1] - c[1])
        if not any(k2 == k and abs(s2 - s) < 0.15 and dist(c2, q) < 0.15 for k2, c2, s2 in shapes):
            left.append(c)
    return (sum(c[0] for c in left) / len(left), sum(c[1] for c in left) / len(left)) if left else None


def plus_signs(segs):
    """Centres of '+' drawn as two crossing strokes of equal length."""
    out = []
    for i, (a, b) in enumerate(segs):
        for c, d in segs[:i]:
            L1, L2 = dist(a, b), dist(c, d)
            m1, m2 = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), ((c[0] + d[0]) / 2, (c[1] + d[1]) / 2)
            if 0.4 < L1 < 3 and abs(L1 - L2) < 0.15 and dist(m1, m2) < 0.15:
                if abs((b[0] - a[0]) * (d[0] - c[0]) + (b[1] - a[1]) * (d[1] - c[1])) < 0.1 * L1 * L2:
                    out.append(m1)
    return out


def mark_check(R, X, ref, right, wrong, names, what, plus=False):
    """right / wrong = pads at the marked and the opposite end; names = texts that stand for the right end."""
    f = X.fps[ref][0]
    a, b = P2(right.p.GetPosition()), P2(wrong.p.GetPosition())
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    said = {}
    for lname in ("F.SilkS", "F.Fab", "B.SilkS", "B.Fab"):
        shapes, texts, segs = marks(f, LAY[lname])
        pts = [c for t, c in texts if t in names]
        if plus:
            pts += plus_signs(segs)
        elif not pts:
            q = lopsided(shapes, mid)
            pts = [q] if q else []
        if pts:
            v = [dist(q, b) - dist(q, a) for q in pts]
            if min(v) > 0.2:
                said[lname] = True
            elif max(v) < -0.2:
                said[lname] = False
    bad = [k for k, v in said.items() if not v]
    cid = "A.mark:" + ref
    if bad:
        R.fail(cid, "the printed mark on %s is at the WRONG end: it must show %s at pad %s" % (", ".join(bad), what, right.num))
    elif any(k.endswith("SilkS") for k in said):
        R.ok(cid, "the print shows %s at pad %s (%s)" % (what, right.num, ", ".join(said)))
    else:
        R.notconf(cid, "no mark for %s found on the silkscreen%s: whoever solders it cannot see which way round it goes" % (what, " (F.Fab has one)" if said else ""))


def outline_extent(f, board, origin, axis):
    """How far the part's drawn body reaches along `axis` from `origin`, both ways (fab, else courtyard, else silk)."""
    for lname in ("F.Fab", "B.Fab", "F.CrtYd", "B.CrtYd", "F.SilkS", "B.SilkS"):
        lay = LAY[lname]
        v = []
        for g in f.GraphicalItems():
            if g.IsOnLayer(lay) and g.GetClass() in ("PCB_SHAPE", "FP_SHAPE"):
                bb = g.GetBoundingBox()
                for x in (bb.GetLeft(), bb.GetRight()):
                    for y in (bb.GetTop(), bb.GetBottom()):
                        v.append((mm(x) - origin[0]) * axis[0] + (mm(y) - origin[1]) * axis[1])
        if v:
            return max(v), -min(v)
    return None


def two_pad(R, X, ref):
    """Pads of a two-terminal part grouped by number."""
    g = {}
    for p in X.ep[ref]:
        g.setdefault(p.num, []).append(p)
    return g


def group_a(R, X):
    for ref, part in X.parts.items():
        if ref not in X.fps or part["kind"] == "hole" or ref in T.HEADERS:
            continue
        kind, pins = part["kind"], part["pins"]
        if ref in T.JACKS:
            pat = T.JACKS[ref]
            fn, tf = identify(R, X, ref, pat)
            X.tf[ref] = tf
            for key in ("centre", "sleeve"):
                net_check(R, X, ref, key, fn.get(key), "found by position", pat["src"])
            sleeve = want_net(X, ref, "sleeve")
            if "switch" in fn:
                net_check(R, X, ref, "switch", fn["switch"], "found by position", pat["src"] + ": terminal 3 closes onto the sleeve", also=sleeve)
            else:
                R.info("A.net:%s.switch" % ref, "this jack has no switch terminal (%s)" % pat["src"])
            for i, p in enumerate(fn.get("shield", [])):
                X.known.add(p.id)
                cid = "A.lug:%s.%d" % (ref, i + 1)
                if C.is_unc(p.net):
                    R.info(cid, "case lug at (%.2f, %.2f) has no net; %s" % (p.xy + (pat["shield_note"],)))
                else:
                    R.check(cid, p.net == sleeve, "case lug on %s, the sleeve's net (%s Decided 5)" % (sleeve, BRIEF),
                            "case lug at (%.2f, %.2f) is on %s; it belongs on the sleeve's net %s or on nothing (%s Decided 5)" % (p.xy + (p.net, sleeve, BRIEF)))
        elif ref in T.FETS or ref == "U11":
            pat = T.DFN5 if ref in T.FETS else T.KTT
            fn, tf = identify(R, X, ref, pat)
            for key in pins:
                net_check(R, X, ref, key, fn.get(key), "found by position", pat["src"])
            g = fn.get("G" if ref in T.FETS else "IN")
            s = fn.get("S" if ref in T.FETS else "OUT")
            if g and s and ref in T.FETS:
                one = min(s, key=lambda p: -dist(p.xy, g[0].xy))
                mark_check(R, X, ref, one, g[0], {"1"}, "pin 1 (source)")
        elif ref in T.ICS or ref == "SW2":
            pat = T.ICS.get(ref, T.DIPSW)
            fn, tf = identify(R, X, ref, pat)
            if ref == "SW2":
                for n in "1234":
                    a, b = fn.get(n + "A", []), fn.get(n + "B", [])
                    for p in a + b:
                        X.known.add(p.id)
                    got, want = sorted(p.net for p in a + b), sorted([pins[n + "A"], pins[n + "B"]])
                    X.pin[(ref, n + "A")], X.pin[(ref, n + "B")] = a, b
                    R.check("A.net:SW2.%s" % n, got == want, "pole %s joins %s" % (n, " and ".join(want)),
                            "pole %s (pins %s and %d) is on %s, netlist.json says %s (%s)" % (n, n, 9 - int(n), got, want, pat["src"]))
            else:
                for key in pins:
                    net_check(R, X, ref, key, fn.get(key), "by pad number, positions checked", pat["src"])
            half = str(len(pat["pads"]) // 2 + 1)
            one = [p for p in X.ep[ref] if p.num == "1"]
            opp = [p for p in X.ep[ref] if p.num == half]
            if one and opp:
                mark_check(R, X, ref, one[0], opp[0], {"1"}, "pin 1")
        elif kind == "regulator":
            pat = T.OKI
            fn, tf = identify(R, X, ref, pat)
            for key in pins:
                net_check(R, X, ref, key, fn.get(key), "by pad number, positions checked", pat["src"])
            if all(fn.get(k) for k in ("VIN", "GND", "VOUT")):
                a, m, b = (P2(fn[k][0].p.GetPosition()) for k in ("VIN", "GND", "VOUT"))
                u = ((b[0] - a[0]) / dist(a, b), (b[1] - a[1]) / dist(a, b))
                front = (-u[1], u[0])         # pins 1-2-3 left to right with the front toward the reader (y down)
                ext = outline_extent(X.fps[ref][0], X.board, m, front)
                if ext is None or abs(ext[0] - ext[1]) < 1.0:
                    R.notconf("A.mark:" + ref, "the printed body is centred on the pins or missing, so it does not show which way the module faces "
                              "(front %.1f mm from the pins, back %.1f; %s)" % (pat["front"], pat["back"], pat["src"]))
                else:
                    R.check("A.mark:" + ref, ext[0] < ext[1], "the printed body shows the module the right way round (front %.1f, back %.1f mm from the pins)" % ext,
                            "the printed body is turned round: %.1f mm on the front side and %.1f on the back, the drawing says %.1f and %.1f; fitted to it, "
                            "Vin and Vout change places (%s)" % (ext[0], ext[1], pat["front"], pat["back"], pat["src"]))
        elif ref == "U2":
            sound_board(R, X)
        elif ref == "XF2":
            fn, tf = identify(R, X, ref, T.XF2)
            c1, c2 = fn.get("clip1", []), fn.get("clip2", [])
            n1, n2 = {p.net for p in c1}, {p.net for p in c2}
            want = {pins["1"], pins["2"]}
            for p in c1 + c2:
                X.known.add(p.id)
            good = len(n1) == len(n2) == 1 and n1 | n2 == want
            R.check("A.net:XF2", good, "each clip's two tails share a net: %s and %s" % (sorted(n1), sorted(n2)),
                    "clips are on %s and %s; the two tails 3.4 mm apart are one clip, and the two clips must be on %s (%s)" % (sorted(n1), sorted(n2), sorted(want), T.XF2["src"]))
            for key in ("1", "2"):
                X.pin[(ref, key)] = [p for p in c1 + c2 if p.net == pins[key]]
        elif ref in T.SWITCHES:
            fn, tf = identify(R, X, ref, T.B3F)
            n1, n2 = ({p.net for p in fn.get(k, []) if not C.is_unc(p.net)} for k in ("side1", "side2"))
            for p in X.ep[ref]:
                X.known.add(p.id)
            R.check("A.net:" + ref, len(n1) == len(n2) == 1 and n1 | n2 == set(pins.values()), "the button joins %s and %s" % (sorted(n1), sorted(n2)),
                    "the two contacts are on %s and %s; netlist.json says %s (%s)" % (sorted(n1), sorted(n2), sorted(pins.values()), T.B3F["src"]))
        elif ref in T.ROWS:
            n, pitch, src = T.ROWS[ref]
            pat = {"src": src, "tol": 0.1, "sym": True, "pads": [(str(i + 1), str(i + 1), i * pitch, 0.0, None, True) for i in range(n)]}
            fn, tf = identify(R, X, ref, pat)
            for key in pins:
                net_check(R, X, ref, key, fn.get(key), "by pad number", src)
            if ref in T.WUERTH_1 and tf is not None:       # opening toward the top edge = Wuerth's drawing turned by half a turn
                first, last = fn["1"][0].xy[0], fn[str(n)][0].xy[0]
                R.info("A.pin1:" + ref, "with the opening at the top edge, our pin 1 (%s) is Wuerth's position %d of %d (%s): for the plug's wiring list"
                       % (pins["1"], 1 if first > last else n, n, src))
        elif kind in ("diode", "led"):
            g = two_pad(R, X, ref)
            k = [p for n in g for p in g[n] if n.upper() in T.CATHODE_NAMES]
            a = [p for n in g for p in g[n] if n.upper() in T.ANODE_NAMES]
            src = "pad 1 or K is the cathode by KiCad's convention; " + next((v for kk, v in T.DIODE_SRC.items() if kk in part["value"] or kind == "led" and kk == "LED"), "?")
            net_check(R, X, ref, "K", k, "pad 1/K", src)
            net_check(R, X, ref, "A", a, "pad 2/A", src)
            if k and a:
                mark_check(R, X, ref, k[0], a[0], {"K"}, "the cathode")
            if kind == "led":
                R.info("A.src:" + ref, "which lead of the real LED is the cathode is NOT confirmed: no LED datasheet in b6/design/sources (usual: short lead, flat side)")
        elif kind == "capacitor_polarised":
            g = two_pad(R, X, ref)
            pl = [p for n in g for p in g[n] if n.upper() in T.PLUS_NAMES]
            mi = [p for n in g for p in g[n] if n.upper() in T.MINUS_NAMES]
            net_check(R, X, ref, "1", pl, "pad 1/+", "pad 1 or + is the plus by KiCad's convention; PINKEYS.md: pin 1 = plus")
            net_check(R, X, ref, "2", mi, "pad 2/-", "pad 1 or + is the plus by KiCad's convention; PINKEYS.md: pin 1 = plus")
            if pl and mi:
                mark_check(R, X, ref, pl[0], mi[0], {"+"}, "plus", plus=True)
        elif len(pins) == 2 and kind in ("resistor", "capacitor", "fuse", "tvs_bidirectional", "jumper2", "net_tie"):
            g = two_pad(R, X, ref)
            if ref == "F2" and not X.ep[ref]:
                R.info("A.net:F2", "no pads of its own: it sits in XF2")
                continue
            for p in X.ep[ref]:
                X.known.add(p.id)
            nets = {n: sorted({p.net for p in ps}) for n, ps in g.items()}
            want = [pins["1"], pins["2"]]
            good = len(g) == 2 and all(len(v) == 1 for v in nets.values()) and sorted(v[0] for v in nets.values()) == sorted(want)
            R.check("A.net:" + ref, good, "between %s and %s" % tuple(want),
                    "pads are on %s; netlist.json says %s and %s" % (nets, want[0], want[1]))
            for key in ("1", "2"):
                X.pin[(ref, key)] = [p for p in X.ep[ref] if p.net == pins[key]]
            if good and kind != "net_tie" and nets.get("1") != [want[0]]:
                R.info("A.num:" + ref, "pads 1 and 2 are swapped against netlist.json (no electrical effect; KiCad's wiring parity will report it)")
            if ref in T.RADIAL_FUSES and len(g) == 2:
                a, b = (v[0].xy for v in g.values())
                lo, hi, src = T.MFR_SPACING
                R.check("A.geom:" + ref, lo <= dist(a, b) <= hi, "leads %.2f mm apart (%s)" % (dist(a, b), src), "leads %.2f mm apart, the part needs %.1f to %.1f (%s)" % (dist(a, b), lo, hi, src))
        elif kind == "testpoint":
            for p in X.ep[ref]:
                X.known.add(p.id)
            got = sorted({p.net for p in X.ep[ref]})
            X.pin[(ref, "1")] = X.ep[ref]
            R.check("A.net:" + ref, got == [pins["1"]], "on " + pins["1"], "on %s, netlist.json says %s" % (got, pins["1"]))
        else:
            R.notconf("A.net:" + ref, "no pad table for kind %r" % kind)
    # pads nothing above accounted for
    for ref in X.parts:
        for p in X.ep.get(ref, []):
            if p.id not in X.known and not C.is_unc(p.net) and ref not in T.HEADERS:
                R.fail("A.extra:%s.%s" % (ref, p.num), "pad %s at (%.2f, %.2f) is on %s but matches no terminal of the part" % (p.num, p.xy[0], p.xy[1], p.net))


def sound_board(R, X):
    """U2: 28 pins found by position; the standoff holes H5-H8 tell which way round the module lies."""
    ep, pat = X.ep["U2"], T.U2
    src = [(q[2], q[3]) for q in pat["pads"]]
    fits = all_fits(src, [p.xy for p in ep], pat["tol"])
    holes = [(h, X.hole[h][0]) for h in T.U2_HOLES if h in X.hole]
    if not fits:
        mir = all_fits(flip(src), [p.xy for p in ep], pat["tol"])
        R.fail("A.geom:U2", "the 28 pins do not fit the module's two rows of 14, 20.32 mm apart%s (%s)" % ("; they fit its MIRROR image" if mir else "", pat["src"]))
        return
    best = None
    for r, ang, tf, m in fits:
        miss = [min(dist(tf(h), xy) for _, xy in holes) if holes else 99 for h in pat["holes"]]
        if best is None or max(miss) < best[0]:
            best = (max(miss), r, ang, tf, m, miss)
    worst, r, ang, tf, m, miss = best
    R.ok("A.geom:U2", "28 pins fit the module (worst %.2f mm, turned %.0f deg; %s)" % (r, ang, pat["src"]))
    R.check("A.mark:U2", worst <= pat["hole_tol"], "H5-H8 sit at the module's own holes (worst %.2f mm), which fixes which way round it lies" % worst,
            "H5-H8 do not sit at the module's holes, off by %s mm: rectangle 46.48 x 18.54 whose centre is 1.27 mm toward the amplifier end from the pins' centre (%s)"
            % (", ".join("%.2f" % v for v in miss), pat["src"]))
    X.tf["U2"] = tf
    num = []
    for (name, key, *_), k in zip(pat["pads"], m):
        net_check(R, X, "U2", key, [ep[k]], "by position against H5-H8", pat["src"])
        num.append(ep[k].num)


# ============================================================================================= group M: mechanics
def template_pins(R):
    """KiCad's own Arduino_Mega template, names translated to our keys by position AND name."""
    t = pcbnew.LoadBoard(T.TEMPLATE)
    ours = {(round(x, 2), round(y, 2)): (h, k) for h, k, x, y in T.mega_pins()}
    out, bad = {}, []
    for f in t.GetFootprints():
        for p in f.Pads():
            if not p.GetNumber():
                continue
            x, y = P2(p.GetPosition())
            x, y = x - 100.0, 100.0 - y
            hk = min(ours, key=lambda q: dist(q, (x, y)))
            h, k = ours[hk]
            name = C.norm_net(p.GetNetname()).lstrip("*")
            if name.startswith("unconnected"):
                name = "NC"
            tail = name.split("{slash}")[-1]
            exp = {"NC": "NC", "~{RESET}": "RESET", "+3V3": "3V3", "VCC": "VIN"}.get(name)
            if exp is None:
                if name in ("GND", "+5V"):
                    exp = name.lstrip("+")
                elif h == "J13" and k in ("SCL", "SDA"):
                    exp = name.split("{slash}")[0]
                else:
                    exp = "D" + tail if tail.isdigit() else name
            base = re.sub(r"_\d+$", "", k)
            if dist(hk, (x, y)) > POS_HDR or exp != base:
                bad.append("%s at (%.2f, %.2f) against our %s.%s at (%.2f, %.2f)" % (name, x, y, h, k, hk[0], hk[1]))
            out[(h, k)] = (x, y)
    R.check("M.template", not bad and len(out) == 86, "our table of the Mega's 86 pins agrees with KiCad's Arduino_Mega template, names and places",
            "our pin table and KiCad's template disagree: " + "; ".join(bad[:5]))
    return out


def group_m(R, X):
    board, W, H = X.board, X.W, X.H
    tp = template_pins(R)
    have = [(ref, p) for ref in T.HEADERS for p in X.ep.get(ref, [])]
    # One shift for the whole Mega: x_board = x_mega - 12.5, y_board = Y_OFF - y_mega.  Find the commonest shift.
    def vote(sign):
        v = {}
        for _, p in have:
            for (x, y) in tp.values():
                k = (round((p.xy[0] - sign * x) / 0.05), round((p.xy[1] + y) / 0.05))
                v[k] = v.get(k, 0) + 1
        if not v:
            return (0, (0, 0))
        k = max(v, key=v.get)
        near = [(p.xy[0] - sign * x, p.xy[1] + y) for _, p in have for (x, y) in tp.values()
                if abs(p.xy[0] - sign * x - k[0] * 0.05) < 0.06 and abs(p.xy[1] + y - k[1] * 0.05) < 0.06]
        return v[k], (sum(a for a, _ in near) / len(near), sum(b for _, b in near) / len(near))
    n, (ox, yoff) = vote(1)
    nm_, _ = vote(-1)
    X.off = (ox, yoff)
    if n < 40:                # half of the 86: fewer cannot fix where the Mega lies
        R.fail("M.mirror", "only %d of the 86 header pins fall on the Mega's pins with one common shift, so the Mega cannot be placed" % max(n, nm_))
    elif nm_ > n:
        R.fail("M.mirror", "the header pins fit the Mega's MIRROR image (%d pins) better than the Mega (%d): the gap between D8 and D7 is on the wrong side" % (nm_, n))
    else:
        R.ok("M.mirror", "the header pins fit the Mega seen from above, not its mirror image (%d against %d pins)" % (n, nm_))
    R.check("M.left_edge", abs(ox + T.LEFT_EDGE) <= POS_HDR, "left edge at Mega x = %.2f mm (decisions 10: 12.5); Y_OFF = %.2f" % (-ox, yoff),
            "left edge at Mega x = %.2f mm; decisions 10 and the brief say 12.5 (clears the USB-B, x to +10, and the DC jack, x to +11)" % -ox)
    src = "KiCad Arduino_Mega template, FACTS.md 5"
    for (h, k), (x, y) in tp.items():
        if h not in X.fps:
            continue
        want = (x + ox, yoff - y)
        hit = [p for p in X.ep[h] if dist(p.xy, want) <= POS_HDR]
        cid = "M.pos:%s.%s" % (h, k)
        if not hit:
            near = min(X.ep[h], key=lambda p: dist(p.xy, want)) if X.ep[h] else None
            R.fail(cid, "no %s pin within %.1f mm of (%.2f, %.2f), where the Mega has %s%s (%s)" % (h, POS_HDR, want[0], want[1], k, ", nearest is %.2f mm off" % dist(near.xy, want) if near else "", src))
            continue
        R.check(cid, hit[0].pth, "%.3f mm from the Mega's pin" % dist(hit[0].xy, want), "the pad is not a plated hole")
        net_check(R, X, h, k, hit[:1], "found by position on the Mega", src)
        if hit[0].num not in ("", k) and re.match(r"^[A-Z].*\d|^(SCL|SDA|AREF|GND|VIN|RESET|IOREF|NC|3V3|5V)", hit[0].num) and re.sub(r"_\d+$", "", k) != re.sub(r"_\d+$", "", hit[0].num):
            R.fail("M.name:%s.%s" % (h, k), "the pad here is named %s, the Mega's pin is %s" % (hit[0].num, k))
    for h in T.HEADERS:
        for p in X.ep.get(h, []):
            if p.id not in X.known:
                R.fail("M.stray:%s.%s" % (h, p.num), "pin at (%.2f, %.2f) has no Mega pin under it" % p.xy)
    # holes
    for h, (x, y) in T.MEGA_HOLES.items():
        if h not in X.hole:
            if h != "H11":
                R.fail("M.hole:" + h, "no hole")
            continue
        xy, d = X.hole[h]
        want = (x + ox, yoff - y)
        R.check("M.hole:" + h, dist(xy, want) <= 0.1 and 3.2 <= d <= 3.6, "over the Mega's hole (%.2f, %.2f), %.2f mm" % (x, y, d),
                "%.2f mm from the Mega's hole (%.2f, %.2f), diameter %.2f; needs 0.1 mm and an M3 clearance hole of 3.2 to 3.6 (decisions 9.3; the Mega's own holes are 3.2)" % (dist(xy, want), x, y, d))
    corners = {"top left": (0, 0), "top right": (W, 0), "bottom left": (0, H), "bottom right": (W, H)}
    got = {}
    for h in ("H1", "H2", "H3", "H4"):
        if h not in X.hole:
            R.fail("M.hole:" + h, "no hole")
            continue
        xy, d = X.hole[h]
        c = min(corners, key=lambda k: dist(corners[k], xy))
        got.setdefault(c, []).append(h)
        R.check("M.hole:" + h, 3.2 <= d <= 3.6 and len(got[c]) == 1 and abs(xy[0] - corners[c][0]) < W / 4 and abs(xy[1] - corners[c][1]) < H / 4,
                "M3, %.2f mm, %.1f mm from the %s corner" % (d, dist(corners[c], xy), c),
                "diameter %.2f at (%.1f, %.1f), nearest corner %s: H1-H4 are M3 holes, one near each corner (decisions 9.3; read here as the outer quarter of each side)" % (d, xy[0], xy[1], c))
    for h in T.U2_HOLES:
        if h not in X.hole:
            R.fail("M.hole:" + h, "no hole")
            continue
        R.check("M.hole:" + h, 2.5 <= X.hole[h][1] <= 3.0, "M2.5, %.2f mm" % X.hole[h][1], "diameter %.2f, M2.5 needs 2.5 to 3.0 (decisions 9.3)" % X.hole[h][1])
    q = [X.hole[h][0] for h in T.U2_HOLES if h in X.hole]
    if len(q) == 4:
        w, h_ = sorted((max(p[0] for p in q) - min(p[0] for p in q), max(p[1] for p in q) - min(p[1] for p in q)), reverse=True)
        R.check("M.soundholes", abs(w - 46.48) <= 0.1 and abs(h_ - 18.54) <= 0.1, "rectangle %.2f x %.2f mm" % (w, h_), "H5-H8 make %.2f x %.2f mm, decisions 9.3 says 46.48 x 18.54" % (w, h_))
    # inside the board
    if X.outline is not None:
        inner = C.grown(X.outline, -0.3)
        out = sorted({ref for ref in X.ep for p in X.ep[ref] if C.area(C.minus(p.poly, inner)) > 0.001})
        R.check("M.inside", not out, "every pad lies at least 0.3 mm inside the outline", "pads outside the outline or within 0.3 mm of it: " + ", ".join(out))
    n_cu = board.GetCopperLayerCount()
    R.check("M.layers", n_cu == 2, "two copper layers", "%d copper layers; %s Decided 1 says two" % (n_cu, BRIEF))
    t = mm(board.GetDesignSettings().GetBoardThickness())
    R.check("M.thickness", abs(t - 1.6) < 0.01, "1.6 mm", "%.2f mm; %s Decided 1 says 1.6" % (t, BRIEF))
    # ICSP keep-out
    x0, y0, x1, y1 = T.ICSP_RECT
    icsp = C.box(x0 + ox + X.org[0], yoff - y1 + X.org[1], x1 + ox + X.org[0], yoff - y0 + X.org[1])
    zones = [z for z in list(board.Zones()) + [z for fl in X.fps.values() for f in fl for z in f.Zones()]
             if z.GetIsRuleArea() and z.IsOnLayer(B) and (z.GetDoNotAllowFootprints() or z.GetDoNotAllowPads())]
    cov, extra = 0.0, 0
    for z in zones:
        a = C.area(C.inter(C.PSET(z.Outline()), icsp)) / C.area(icsp)
        cov = max(cov, a)
        extra += a < 0.01
    R.check("M.icsp", cov > 0.999, "a bottom-side keep-out covers the ATmega2560's ICSP header (template: Mega x %.2f-%.2f, y %.2f-%.2f)" % (x0, x1, y0, y1),
            "no bottom-side rule area that forbids footprints or pads covers the ICSP header at Mega x %.2f-%.2f, y %.2f-%.2f (best covers %.0f %%; %s Decided 6)" % (x0, x1, y0, y1, 100 * cov, BRIEF))
    R.info("M.icsp2", "the second ICSP header (by the 16U2) is not in KiCad's template or Arduino's outline drawing, so its place cannot be checked; "
           "%d other bottom keep-out(s) found (decisions 10: to check on the bench)" % extra)
    over = sorted({ref for ref in X.ep for p in X.ep[ref] if p.pth and ref not in T.HEADERS and C.touches(p.poly, icsp)})
    R.info("M.icsp_leads", "through-hole leads over that header, to be clipped to 1.5 mm or less (decisions 10): " + (", ".join(over) or "none"))
    # connectors on their edges
    for ref, pat in T.JACKS.items():
        tf = X.tf.get(ref)
        if ref not in X.fps:
            continue
        if tf is None:
            R.fail("M.jack:" + ref, "cannot tell which way it faces: its pads do not fit the drawing")
            continue
        o, u = tf((0, 0)), tf((0, 1))
        d = (u[0] - o[0], u[1] - o[1])
        setback = H - o[1]
        lane = C.poly_of([tf(q) for q in ((-pat["half"], 0), (pat["half"], 0), (pat["half"], max(setback, 0.01)), (-pat["half"], max(setback, 0.01)))])
        lane.Move(pcbnew.VECTOR2I(C.iu(X.org[0]), C.iu(X.org[1])))
        block = sorted({r for r in X.ep if r != ref for p in X.ep[r] if setback > 0.05 and C.touches(p.poly, lane)} |
                       {h for h, (xy, _) in X.hole.items() if setback > 0.05 and o[0] - pat["half"] < xy[0] < o[0] + pat["half"] and o[1] < xy[1] < H})
        # GlobTek's layout marks the front face as "P.C.B. EDGE"; its tolerance table (grade 3, 4-16 mm) allows 0.3 mm
        lim = 0.3 if pat is T.GLOBTEK else None
        good = d[1] > 0.99 and not block and (lim is None or setback <= lim + 0.01) and setback < pat["depth"]
        R.check("M.jack:" + ref, good, "opens toward the bottom edge, front face %.2f mm inside it" % setback,
                "must open toward the bottom long edge with a clear way for the plug (%s Decided 3): opening points (%.2f, %.2f), front %.2f mm inside the edge%s%s"
                % (BRIEF, d[0], d[1], setback, " (GlobTek drawing: front = board edge, +/- 0.3)" if lim else "", ", in the way: " + ", ".join(block) if block else ""))
    for ref in ("J4", "J5", "J6", "J8"):
        ep = X.ep.get(ref)
        if not ep:
            continue
        xs, ys = [p.xy[0] for p in ep], [p.xy[1] for p in ep]
        lane = C.box(min(xs) - 1 + X.org[0], X.org[1], max(xs) + 1 + X.org[0], min(ys) - 1.5 + X.org[1]) if min(ys) > 1.6 else None
        block = sorted({r for r in X.ep if r != ref for p in X.ep[r] if lane is not None and C.touches(p.poly, lane)})
        row = max(ys) - min(ys) < 0.1
        R.check("M.top_edge:" + ref, row and max(ys) < H / 4 and not block, "along the top edge, pins %.1f mm from it" % min(ys),
                "belongs on the top long edge, opposite the power jacks (%s Decided 3, decisions 10): pins at y %.1f%s%s" % (BRIEF, min(ys), "" if row else ", row not parallel to the edge", ", in the way: " + ", ".join(block) if block else ""))
    uv = {r: min(p.xy[0] for p in X.ep[r]) for r in ("J2", "XF2", "Q3", "Q4", "Q5", "D4", "C15", "C16", "C17", "C18", "J7") if X.ep.get(r)}
    edge = 101.60 - T.LEFT_EDGE
    R.info("M.uv_place", "decisions 10 puts the UV section at the right-hand overhang (right of the Mega, x > %.1f): %s" %
           (edge, "none of its parts are on the board" if not uv else "all of it is" if min(uv.values()) > edge else "not there: " + ", ".join("%s x %.0f" % (r, x) for r, x in sorted(uv.items()) if x <= edge)))
    # FETs away from the jacks
    for jk, fets in (("J2", ("Q3", "Q4", "Q5")), ("J7", ("Q3", "Q4", "Q5"))):
        for q_ in fets:
            if not X.ep.get(jk) or not X.ep.get(q_):
                continue
            g = min(poly_gap(a, b) for a in X.ep[jk] for b in X.ep[q_])
            R.check("M.jack_fet:%s-%s" % (jk, q_), g >= JACK_FET, "%.1f mm apart" % g, "%s's pads are %.1f mm from %s's; decisions 4.5 asks at least 15 mm [pick]" % (jk, g, q_))


def poly_gap(a, b):
    """Distance between two pads' outlines, mm."""
    best = 1e9
    A = [a.poly.COutline(0).CPoint(i) for i in range(a.poly.COutline(0).PointCount())]
    L = b.poly.COutline(0)
    for p in A:
        best = min(best, mm(L.Distance(p)) if not b.poly.Contains(p) else 0)
    M = a.poly.COutline(0)
    for i in range(L.PointCount()):
        p = L.CPoint(i)
        best = min(best, mm(M.Distance(p)) if not a.poly.Contains(p) else 0)
    return best


# ============================================================================================ group N: who is next to whom
NEAR = [  # (part, pin key, its owner in decisions.md, the owner's pin, [other parts it could be serving on the same net], section)
    ("C2", "1", "U8", "VCAP", [], "2.1"), ("C12", "1", "U9", "VCAP", [], "4.1"), ("C20", "1", "U10", "VCAP", [], "5.1"),
    ("C5", "1", "U3", "VIN", [("U5", "VIN"), ("U11", "IN")], "3.1"), ("C7", "1", "U5", "VIN", [("U3", "VIN"), ("U11", "IN")], "3.1"),
    ("C35", "1", "U11", "IN", [("U3", "VIN"), ("U5", "VIN")], "2.1"), ("C34", "1", "U11", "OUT", [("U7", "VDD")], "2.1"),
    ("C8", "1", "U2", "VIN", [("U5", "VOUT")], "3.1"), ("C9", "1", "U2", "VIN", [("U5", "VOUT")], "3.1"),
    ("C24", "1", "U7", "VDD", [("U11", "OUT")], "4.4"), ("C25", "1", "U7", "VDD", [("U11", "OUT")], "4.4"),
    ("C26", "1", "U4", "VCC", [("U3", "VOUT")], "8.1"), ("C27", "1", "U6", "VCC", [], "7.4"),
    ("C18", "1", "D4", "K", [("Q4", "D")], "4.7"), ("C18", "2", "Q5", "S", [("J2", "sleeve"), ("U9", "GND")], "4.7"),
    ("C23", "1", "D8", "K", [("Q7", "D")], "5.1"), ("C23", "2", "Q8", "S", [("J3", "sleeve"), ("U10", "GND")], "5.1"),
    ("NT1", "2", "U7", "GND", [("U3", "GND"), ("U5", "GND"), ("U8", "GND"), ("U11", "GND_TAB"), ("U4", "GND"), ("U6", "GND"), ("J1", "sleeve")], "4.4"),
    ("NT2", "2", "U7", "GND", [("U3", "GND"), ("U5", "GND"), ("U8", "GND"), ("U11", "GND_TAB"), ("U4", "GND"), ("U6", "GND"), ("J1", "sleeve")], "4.4"),
    ("J10", "1", "U2", None, [], "10"), ("J11", "1", "U2", None, [], "10"),
]


def group_n(R, X):
    """decisions.md says 'at', 'next to' without a distance.  So: the part must be closer to its owner than to any other part that
    shares the net.  The distance itself is printed for a human to judge."""
    for ref, key, own, okey, rivals, sec in NEAR:
        a = X.pin.get((ref, key))
        b = X.ep.get(own) if okey is None else X.pin.get((own, okey))
        if not a or not b:
            continue
        g = min(poly_gap(p, q) for p in a for q in b)
        cid = "N.near:%s-%s" % (ref, own)
        riv = [(min(poly_gap(p, q) for p in a for q in X.pin[r]), r[0]) for r in rivals if X.pin.get(r)]
        if not riv:
            R.info(cid, "%.1f mm from %s (decisions %s gives no distance)" % (g, own, sec))
            continue
        d, who = min(riv)
        R.check(cid, g < d, "%.1f mm from %s, next candidate %s at %.1f" % (g, own, who, d),
                "decisions %s puts %s at %s, but it is %.1f mm from it and only %.1f mm from %s" % (sec, ref, own, g, d, who))


# ==================================================================================================== power copper
UV_PATH = [("UV_IN", ("J2", "centre"), ("XF2", "1")), ("UV_IN_F", ("XF2", "2"), ("Q3", "D")), ("SRC_UV", ("Q3", "S"), ("Q4", "S")),
           ("UV_12V", ("Q4", "D"), ("J7", "centre")), ("UV_SW", ("J7", "sleeve"), ("Q5", "D")), ("PGND_UV", ("Q5", "S"), ("J2", "sleeve"))]
FR_PATH = [("FR_IN", ("J3", "centre"), ("F3", "1")), ("FR_IN_F", ("F3", "2"), ("Q6", "D")), ("SRC_FR", ("Q6", "S"), ("Q7", "S")),
           ("FR_24V", ("Q7", "D"), ("F4", "1")), ("FR_OUT_P", ("F4", "2"), ("J12", "centre")), ("FR_SW", ("J12", "sleeve"), ("Q8", "D")),
           ("PGND_FR", ("Q8", "S"), ("J3", "sleeve"))]
TIE_LINK = [("PGND_UV", ("Q5", "S"), ("NT1", "1")), ("PGND_FR", ("Q8", "S"), ("NT2", "1"))]      # from the loop to the tie: not in G1 or G4
WIDTHS = [  # (net, from, to, amps, where the current comes from)
    ("VIN_SETUP", ("J1", "centre"), ("F1", "1"), 3.0, "4.4: 9 V adapter at its overload limit"),
    ("VIN_SETUP_F", ("F1", "2"), ("Q1", "D"), 3.0, "4.4: 9 V adapter at its overload limit"),
    ("SRC_S", ("Q1", "S"), ("Q2", "S"), 3.0, "4.4: 9 V adapter at its overload limit"),
    ("VIN_PROT", ("Q2", "D"), ("U3", "VIN"), 1.78, "13: worst SETUP load (bound for each branch)"),
    ("VIN_PROT", ("Q2", "D"), ("U5", "VIN"), 1.78, "13: worst SETUP load (bound for each branch)"),
    ("VIN_PROT", ("Q2", "D"), ("U11", "IN"), 0.243, "2.3: U11's worst load"),
    ("V8_REG", ("U11", "OUT"), ("D7", "A"), 0.243, "2.3: U11's worst load"),
    ("VIN_MEGA", ("D7", "K"), ("J16", "VIN"), 0.2, "2.3: the Mega's ceiling"),
    ("+5V", ("U3", "VOUT"), ("J4", "1"), 1.263, "13: worst +5V load (bound for each branch)"),
    ("+5V", ("U3", "VOUT"), ("J5", "1"), 1.263, "13: worst +5V load (bound for each branch)"),
    ("+5V", ("U3", "VOUT"), ("J6", "1"), 1.263, "13: worst +5V load (bound for each branch)"),
    ("GND", ("J4", "3"), ("U3", "GND"), 1.263, "3.3: ring return to U3's ground pad"),
    ("GND", ("J5", "3"), ("U3", "GND"), 1.263, "3.3: ring return to U3's ground pad"),
    ("GND", ("J6", "3"), ("U3", "GND"), 1.263, "3.3: ring return to U3's ground pad"),
    ("+5V_SFX", ("U5", "VOUT"), ("U2", "VIN"), 1.0, "13: worst +5V_SFX load"),
    ("GND", ("U2", "GND_1"), ("U5", "GND"), 1.0, "3.3: the sound board's return"),
    ("GND", ("U3", "GND"), ("J1", "sleeve"), 1.78, "3.3: star return"),
    ("GND", ("U5", "GND"), ("J1", "sleeve"), 1.78, "3.3: star return"),
    ("GND", ("U7", "GND"), ("J1", "sleeve"), 2.0, "4.4: net ties sized for 2 A"),
    ("FR_24V", ("D8", "K"), ("F4", "1"), 1.5, "4.4: D8 freewheels the fridge current"),
    ("FR_SW", ("D8", "A"), ("J12", "sleeve"), 1.5, "4.4: D8 freewheels the fridge current"),
    ("UV_12V", ("D4", "K"), ("J7", "centre"), 5.0, "13: D4 at most 5 A average"),
    ("UV_SW", ("D4", "A"), ("J7", "sleeve"), 5.0, "13: D4 at most 5 A average"),
    ("UV_12V", ("C15", "1"), ("D4", "K"), 2.25, "13: 6.75 A rms ripple over three capacitors"),
    ("UV_12V", ("C16", "1"), ("D4", "K"), 2.25, "13: 6.75 A rms ripple over three capacitors"),
    ("UV_12V", ("C17", "1"), ("D4", "K"), 2.25, "13: 6.75 A rms ripple over three capacitors"),
    ("PGND_UV", ("C15", "2"), ("Q5", "S"), 2.25, "13: 6.75 A rms ripple over three capacitors"),
    ("PGND_UV", ("C16", "2"), ("Q5", "S"), 2.25, "13: 6.75 A rms ripple over three capacitors"),
    ("PGND_UV", ("C17", "2"), ("Q5", "S"), 2.25, "13: 6.75 A rms ripple over three capacitors"),
    ("SPK_P", ("J10", "1"), ("J11", "1"), 0.58, "7.5: 1.35 W into 8 ohm, peak"),
    ("SPK_N", ("J10", "2"), ("J11", "2"), 0.58, "7.5: 1.35 W into 8 ohm, peak"),
]


def items_of(X, pin):
    """Copper items of a pin's pads."""
    return [X.byid[p.id] for p in X.pin.get(pin, []) if p.id in X.byid]


def centre(its):
    return (sum(i.pos[0] for i in its) / len(its), sum(i.pos[1] for i in its) / len(its))


def feeders(X, net, pin, other):
    """Vias that bring an SMD pad's current down to the bottom: same net, joined on top to the pad by copper at least 4.2 mm wide,
    and near it: inside the 645 mm2 circle round the pad (radius 14.3 mm), never further than half-way to the other terminal."""
    cu, its, oth = X.cu, items_of(X, pin), items_of(X, other)
    if not its:
        return [], 0.0
    c = centre(its)
    r = min(math.sqrt(A_DRAIN / math.pi), dist(c, centre(oth)) / 2 if oth else 1e9)
    near = [v for v in cu.by_net.get(net, []) if v.kind == "via" and dist(v.pos, c) <= r]
    nodes, _ = cu.graph(net, W_UV, (F,))
    hit = cu._hits(nodes, {F: [C.grown(i.polys[F], C.REACH) for i in its if F in i.polys]})
    return [v for v in near if any(C.touches(nodes[i][1], v.polys[F]) for i in hit)], r


def group_g(R, X, routed):
    cu = X.cu
    # ---- G1: UV nets, each layer on its own
    need_via = W_UV * C.OZ1
    uv_ok = True
    for net, a, b in UV_PATH:
        A, B_ = items_of(X, a), items_of(X, b)
        name = "%s %s.%s to %s.%s" % (net, a[0], a[1], b[0], b[1])
        if not A or not B_:
            uv_ok = False
            R.fail("G1.F:" + net, "cannot measure %s: a terminal was not found" % name)
            continue
        w = cu.width(net, cu.terminal(A), cu.terminal(B_), (F,))
        uv_ok &= cu.width(net, cu.terminal(A), cu.terminal(B_), top=1.0) > 0 if w == 0 else True
        R.check("G1.F:" + net, w >= W_UV - TOL_W, "%s: %.2f mm on F.Cu%s" % (name, w, "" if w >= W_UV_ROOM else " (under the 6 mm wished for)"),
                "%s: narrowest way on F.Cu is %.2f mm, needs 4.2 (13.5 A at 10 C rise split over both layers; gate G1, decisions 4.3)" % (name, w))
        tb, fed = [], True
        for pin, its, other in ((a, A, b), (b, B_, a)):
            if all(i.pth for i in its):
                tb.append({B: [C.grown(i.polys[B], C.REACH) for i in its if B in i.polys]})
            else:
                vs, r = feeders(X, net, pin, other)
                cross = sum(C.barrel_area(v.drill) for v in vs)
                fed &= R.check("G1.vias:%s.%s" % pin, cross >= need_via,
                               "%d vias within %.1f mm bring %s down to B.Cu (%.3f mm2 of plating, needs %.3f)" % (len(vs), r, net, cross, need_via),
                               "only %d vias within %.1f mm of %s.%s join %s to B.Cu: %.3f mm2 of plating, but the 4.2 mm bottom path needs %.3f, "
                               "or %d vias of 0.3 mm (18 um plating, IPC-6012 class 2; G1 'both layers')"
                               % (len(vs), r, pin[0], pin[1], net, cross, need_via, math.ceil(need_via / C.barrel_area(0.3))))
                tb.append({B: [v.polys[B] for v in vs]})
        w = cu.width(net, tb[0], tb[1], (B,)) if tb[0][B] and tb[1][B] else 0.0
        R.check("G1.B:" + net, w >= W_UV - TOL_W, "%s: %.2f mm on B.Cu%s" % (name, w, "" if w >= W_UV_ROOM else " (under the 6 mm wished for)"),
                "%s: narrowest way on B.Cu is %.2f mm, needs 4.2 (gate G1, decisions 4.3)" % (name, w))
        for pin, its in ((a, A), (b, B_)):
            for l in (F, B):
                on = [i for i in its if l in i.polys]
                if not on:
                    continue
                L = sum(cu.ring(i, l)[0] for i in on)
                R.check("G1.land:%s.%s/%s" % (pin[0], pin[1], C.NAME[l]), L >= W_UV, "%.1f mm of copper crosses the pads' outline" % L,
                        "only %.1f mm of copper crosses the outline of %s.%s's pads on %s (thermal spokes?); the path needs 4.2 (gate G1)" % (L, pin[0], pin[1], C.NAME[l]))
    # ---- G2: drains
    bodies = C.PSET()
    for j in ("J2", "J7"):
        if X.tf.get(j):
            h, d = T.GLOBTEK["half"], T.GLOBTEK["depth"]
            q = C.poly_of([X.tf[j](p) for p in ((-h, 0), (h, 0), (h, -d), (-h, -d))])
            q.Move(pcbnew.VECTOR2I(C.iu(X.org[0]), C.iu(X.org[1])))
            bodies.Append(q)
    bodies.Simplify()
    for q, net in (("Q3", "UV_IN_F"), ("Q4", "UV_12V"), ("Q5", "UV_SW")):
        drain_area(R, X, q, "D", net, A_DRAIN, bodies, "G2", "gate G2, decisions 4.5", need_via)
    # ---- G3: U11's tab
    drain_area(R, X, "U11", "GND_TAB", "GND", A_TAB, C.PSET(), "G3", "gate G3, decisions 2.1", None)
    for q in ("Q1", "Q2"):
        its = items_of(X, (q, "D"))
        if its:
            net = its[0].net
            nodes, _ = cu.graph(net, 1.0, (F,))
            hit = cu._hits(nodes, {F: [i.polys[F] for i in its if F in i.polys]})
            R.info("G2.small:" + q, "drain copper on F.Cu %.0f mm2 (decisions 4.4: 'well beyond the minimum pad', no figure given; the pad alone is 21)" % sum(C.area(nodes[i][1]) for i in hit))
    # ---- G4: fridge nets
    for net, a, b in FR_PATH:
        path_width(R, X, "G4.width:%s:%s-%s" % (net, a[0], b[0]), net, a, b, W_FR, I_FR, "gate G4, decisions 5.2", routed, gate=True)
    for net, a, b in TIE_LINK:
        path_width(R, X, "G5.link.width:%s:%s-%s" % (net, a[0], b[0]), net, a, b, W_TIE, I_TIE, "gate G4's second line, decisions 4.4 and 11 row 31", routed, gate=True)
    # ---- G5, G10: net ties
    ties(R, X)
    # ---- G6: the UV loop without GND
    loop_nets = {n for n, _, _ in UV_PATH}
    terms = [p.net for n, a, b in UV_PATH for pin in (a, b) for p in X.pin.get(pin, [])]
    R.check("G6.loop", uv_ok and all(t in loop_nets for t in terms) and not X.leak["PGND_UV"],
            "J2, Q3, Q4, J7, Q5 and back to J2 is complete on its own six nets; no GND copper is part of it",
            "the UV loop needs GND copper or is open: %s (gate G6, decisions 3.3)" % "; ".join(
                (["a path is open on its own net"] if not uv_ok else []) + ["a terminal is on %s" % t for t in sorted(set(terms) - loop_nets)] + X.leak["PGND_UV"]))
    # ---- G7: the sound board's own return
    sound_ground(R, X, routed)
    # ---- G8: switching copper against audio
    if X.tf.get("U2"):
        w, h = T.U2["size"]
        mod = C.poly_of([X.tf["U2"](p) for p in ((0, 0), (w, 0), (w, h), (0, h))])
        mod.Move(pcbnew.VECTOR2I(C.iu(X.org[0]), C.iu(X.org[1])))
        sfx = sorted(n for n in cu.by_net if n.startswith("SFX_"))
        for net in ("UV_SW", "FR_SW"):
            g = cu.gap(net, {F: mod, B: mod}, top=150.0)
            R.check("G8.module:" + net, g is None or g > 0, "%s mm from the sound board" % ("%.1f" % g if g is not None else "over 150"),
                    "%s copper runs under the sound board (gate G8, decisions 10: 'kept away')" % net)
            for what, nets in (("speaker pair", ["SPK_P", "SPK_N"]), ("SFX nets", sfx), ("+5V_SFX", ["+5V_SFX"])):
                polys = {}
                for l in (F, B):      # seen through the board as well: both layers' audio copper against each layer of the switch node
                    polys[l] = C.union([cu.net_poly(n, k) for n in nets for k in (F, B)])
                g = cu.gap(net, polys, top=150.0)
                R.info("G8.gap:%s-%s" % (net, what.replace(" ", "_")), "smallest gap %s mm, seen through the board (gate G8: report)" % ("%.1f" % g if g is not None else "over 150"))


def drain_area(R, X, ref, key, net, limit, bodies, gate, where, need_via):
    cu, its = X.cu, items_of(X, (ref, key))
    if not its:
        R.fail("%s.F:%s" % (gate, ref), "its pad was not found")
        return
    hit = tot = 0.0
    for i in its:
        a, b = cu.ring(i, F)
        hit, tot = hit + a, tot + b
    share = hit / tot if tot else 0
    R.check("%s.solid:%s" % (gate, ref), share >= SOLID, "%.0f %% of the pad's outline is joined to its copper" % (100 * share),
            "only %.0f %% of the pad's outline is joined to %s copper (spokes or none): it must be solid (%s)" % (100 * share, net, where))

    def region(layer, seeds):
        """Copper reachable from the seeds without a neck under 4.2 mm, jack bodies left out."""
        base = cu.net_poly(net, layer)
        nodes, _ = cu.graph(net, W_UV, (layer,))
        h = cu._hits(nodes, {layer: seeds})
        core = C.union([nodes[i][1] for i in h])
        reg = C.inter(base, C.grown(core, W_UV / 2)) if h else C.PSET()
        return reg, C.area(C.minus(reg, bodies)) if reg.OutlineCount() else 0.0
    top, a_top = region(F, [i.polys[F] for i in its if F in i.polys])
    a_top = a_top if share >= SOLID else 0.0
    R.check("%s.F:%s" % (gate, ref), a_top >= limit, "%.0f mm2 of %s on F.Cu round the pad" % (a_top, net),
            "%.0f mm2 of %s is solidly joined to the pad on F.Cu, needs %.0f (%s; copper behind a neck under 4.2 mm, behind spokes or under J2/J7 is not counted)" % (a_top, net, limit, where))
    vias = [v for v in cu.by_net.get(net, []) if v.kind == "via" and top.OutlineCount() and C.touches(v.polys[F], top)]
    small = [v for v in vias if v.drill <= 0.45]
    bot, a_bot = region(B, [v.polys[B] for v in vias]) if vias else (C.PSET(), 0.0)
    c = centre(its)
    r = math.sqrt(limit / math.pi)
    close = [v for v in small if dist(v.pos, c) <= r]
    if need_via is not None:
        R.check("%s.stitch:%s" % (gate, ref), sum(C.barrel_area(v.drill) for v in close) >= need_via,
                "%d vias of 0.3 mm class within %.1f mm of the pad, %d in the whole area" % (len(close), r, len(small)),
                "only %d stitching vias within %.1f mm of the pad (%d in the area); at least %d of 0.3 mm are needed just for the bottom layer's 6.75 A (%s)"
                % (len(close), r, len(small), math.ceil(need_via / C.barrel_area(0.3)), where))
        inpad = [v for v in vias if any(i.polys[F].Contains(v.obj.GetPosition()) for i in its)]
        R.check("%s.via_in_pad:%s" % (gate, ref), not inpad, "no via inside the drain pad", "%d vias inside the drain pad: solder wicks away (decisions 4.5: 'around the drain pad, not in it')" % len(inpad))
        R.check("%s.B:%s" % (gate, ref), a_bot >= limit, "%.0f mm2 of %s on B.Cu, joined by %d vias" % (a_bot, net, len(vias)),
                "%.0f mm2 of %s on B.Cu is joined to the pad's copper by vias, needs %.0f (%s: 'on each layer')" % (a_bot, net, limit, where))
    else:
        R.info("%s.B:%s" % (gate, ref), "%.0f mm2 on B.Cu joined by %d vias" % (a_bot, len(vias)))


def path_width(R, X, cid, net, a, b, limit, amps, where, routed, gate=False):
    cu = X.cu
    A, B_ = items_of(X, a), items_of(X, b)
    name = "%s %s.%s to %s.%s" % (net, a[0], a[1], b[0], b[1])
    if not A or not B_:
        R.fail(cid, "cannot measure %s: a terminal was not found" % name)
        return
    ta, tb = cu.terminal(A), cu.terminal(B_)
    if not gate and cu.joined(net, ta, tb, limit):
        w = limit                                # wide enough: no need to find out by how much
    else:
        w = cu.width(net, ta, tb, top=8.0 if gate else limit)
    if w == 0:
        if routed or gate:
            R.fail(cid, "%s: no copper joins them (%s)" % (name, where))
        else:
            R.notconf(cid, "%s: not routed yet" % name)
        return
    good = w >= limit - TOL_W
    need = C.ipc_width(amps) * C.OZ1
    flow = cu.via_flow(net, ta, tb, min(limit, w) - TOL_W) if good else 0
    R.check(cid, good, "%s: %s%.2f mm, needs %.2f for %.2f A (%s)" % (name, "at least " if w >= 8 or not gate else "", w, limit, amps, where),
            "%s: narrowest way is %.2f mm, needs %.2f for %.2f A (%s)" % (name, w, limit, amps, where))
    # The width above is measured from 0.6 mm outside the pads, so a thin joint on the pad itself has to be looked at separately.
    land = {pin: sum(cu.ring(i, l)[0] for i in its for l in i.polys) for pin, its in ((a, A), (b, B_))}
    thin = min(land, key=land.get)
    R.check(cid.replace(".width:", ".land:") if ".width:" in cid else cid.replace("W.", "W.land.", 1), land[thin] >= limit - TOL_W,
            "at least %.2f mm of copper crosses each end's pad outline" % land[thin],
            "only %.2f mm of copper crosses the outline of %s.%s's pads (both layers together); %.2f A needs %.2f (%s)" % (land[thin], thin[0], thin[1], amps, limit, where))
    if good and flow < 1e8:
        vid = cid.replace(".width:", ".vias:") if ".width:" in cid else cid.replace("W.", "W.vias.")
        R.check(vid, flow >= need * 0.999, "layer change carries %.4f mm2 of plating, needs %.4f" % (flow, need),
                "%s changes layer through %.4f mm2 of via plating, %.2f A needs %.4f (IPC-2221, 10 C; 18 um plating): add vias" % (name, flow, amps, need))


def ties(R, X):
    cu = X.cu
    X.leak = {"PGND_UV": [], "PGND_FR": []}
    G = {n: {l: cu.net_poly(n, l) for l in (F, B)} for n in ("GND", "PGND_UV", "PGND_FR")}
    bridges = {}
    for it in cu.gfx:                                    # copper drawn without a net: a net tie's bridge, or a mistake
        for l, p in it.polys.items():
            t = [n for n in G if G[n][l].OutlineCount() and C.touches(p, G[n][l])]
            others = [n for n in cu.by_net if n not in G and not C.is_unc(n) and C.touches(p, cu.net_poly(n, l))]
            if len(t) + len(others) > 1:
                c = p.BBox().Centre()
                bridges.setdefault(tuple(sorted(t + others)), {}).setdefault(it.ref or "board drawing", (mm(c.x) - X.org[0], mm(c.y) - X.org[1], C.NAME[l]))
    for a, b in (("PGND_UV", "GND"), ("PGND_FR", "GND"), ("PGND_UV", "PGND_FR")):
        for l in (F, B):
            q = C.inter(G[a][l], G[b][l])
            if q.Area() > 1e6:
                for p in C.pieces(q):
                    c = p.BBox().Centre()
                    bridges.setdefault(tuple(sorted((a, b))), {})["overlap at (%.1f, %.1f) %s" % (mm(c.x) - X.org[0], mm(c.y) - X.org[1], C.NAME[l])] = None
    for net, nt in (("PGND_UV", "NT1"), ("PGND_FR", "NT2")):
        j = {}
        for k, v in bridges.items():
            if net in k:
                j.update({w: (k, at) for w, at in v.items()})
        other = [w for w in j if w != nt]
        X.leak[net] = ["%s touches %s at %s" % (net, "/".join(n for n in j[w][0] if n != net), w) for w in other]
        R.check("G5.one:" + net, list(j) == [nt], "%s touches GND at %s and nowhere else" % (net, nt),
                "%s must touch GND at exactly one point, %s; found: %s (gate G5, decisions 3.3 and 4.4)" % (net, nt, ", ".join(j) or "none (the tie's copper does not join its two pads' nets)"))
        f = X.fps.get(nt, [None])[0]
        if f is None:
            continue
        R.check("G10.tie:" + nt, f.IsNetTie(), "a real net-tie footprint", "the footprint is not declared a net tie (net_tie_pad_groups), so KiCad's rule check reports a short (gate G10)")
        pa, pb = items_of(X, (nt, "1")), items_of(X, (nt, "2"))
        body = {l: C.union([i.polys[l] for i in pa + pb if l in i.polys] + [g.polys[l] for g in cu.gfx if g.ref == nt and l in g.polys]) for l in (F, B)}
        w = 0.0
        for l in (F, B):
            lo, hi = 0.0, 6.0
            while hi - lo > 0.01:
                m = (lo + hi) / 2
                ps = [C.grown(p, m / 2) for p in C.pieces(C.grown(body[l], -m / 2))]
                if any(any(l in i.polys and C.touches(p, i.polys[l]) for i in pa) and any(l in i.polys and C.touches(p, i.polys[l]) for i in pb) for p in ps):
                    lo = m
                else:
                    hi = m
            w = max(w, lo)
        R.check("G5.width:" + nt, w >= W_TIE - 0.02, "the tie is %.2f mm wide" % w, "the tie is %.2f mm wide, decisions 4.4 asks at least 1 mm (2 A)" % w)


def sound_ground(R, X, routed):
    """Reading of decisions 3.3: the sound board's ground reaches the star ONLY through U5's ground pad.  Test: take that pad away
    (with 0.5 mm round it) and see whether any of U2's ground pins still reaches J1's sleeve."""
    cu = X.cu
    u5, j1 = items_of(X, ("U5", "GND")), items_of(X, ("J1", "sleeve"))
    g = [(k, items_of(X, ("U2", k))) for k in ("GND_1", "GND_2", "GND_3", "GND_4")]
    if not u5 or not j1 or not all(i for _, i in g):
        R.fail("G7.own", "cannot judge: a ground terminal was not found")
        return
    groups, pads = cu.islands("GND")
    of = {id(pads[k]): n for n, gr in enumerate(groups) for k in gr}
    loose = [k for k, i in g if of[id(i[0])] != of[id(u5[0])]]
    cut = C.union([C.grown(p, 0.5) for p in u5[0].polys.values()])
    gone = {id(i) for i in u5}
    groups2, pads2 = cu.islands("GND", skip=lambda it: id(it) in gone, cut=cut)
    of2 = {id(pads2[k]): n for n, gr in enumerate(groups2) for k in gr}
    still = [k for k, i in g if of2[id(i[0])] == of2[id(j1[0])]]
    if still:
        R.fail("G7.own", "the sound board's %s still reach J1's sleeve with U5's ground pad taken away, so the sound board shares the ground copper "
               "(gate G7, decisions 3.3: its own trace to U5's ground pad, then the star)" % ", ".join(still))
    elif loose:
        (R.fail if routed else R.notconf)("G7.own", "the sound board's %s is not joined to U5's ground pad%s (gate G7)" % (", ".join(loose), "" if routed else " yet"))
    else:
        R.ok("G7.own", "the sound board's four ground pins reach J1's sleeve only through U5's ground pad (gate G7, decisions 3.3)")
    ring = [(j, items_of(X, (j, "3"))) for j in ("J4", "J5", "J6")]
    u3 = items_of(X, ("U3", "GND"))
    if u3 and all(i for _, i in ring):
        cut = C.union([C.grown(p, 0.5) for p in u3[0].polys.values()])
        gone3 = {id(i) for i in u3}
        gr3, p3 = cu.islands("GND", skip=lambda it: id(it) in gone3, cut=cut)
        o3 = {id(p3[k]): n for n, gr in enumerate(gr3) for k in gr}
        st = [j for j, i in ring if o3[id(i[0])] == o3[id(j1[0])]]
        R.info("G7.ring", "ring returns that reach the star without passing U3's ground pad: %s (decisions 3.3 item 2 wants none; the brief's G7 names only the sound board, so this is not gated)" % (", ".join(st) or "none"))


# ==================================================================================================== routed level
def group_r(R, X):
    cu = X.cu
    for net in sorted(cu.by_net):
        if C.is_unc(net):
            stray = [i for i in cu.by_net[net] if i.kind != "pad"]
            if net and stray:
                R.fail("R.stray:" + net, "%d pieces of copper on an unused pin's net" % len(stray))
            elif net == "" and stray:
                R.fail("R.stray:no_net", "%d tracks, vias or fills carry no net" % len(stray))
            continue
        groups, pads = cu.islands(net)
        if len(pads) < 2:
            continue
        groups.sort(key=len, reverse=True)
        R.check("R.net:" + net, len(groups) == 1, "%d pads joined" % len(pads),
                "%d separate pieces; cut off from the rest: %s" % (len(groups), "; ".join(", ".join("%s.%s" % (pads[k].ref, pads[k].num) for k in g[:6]) for g in groups[1:6])))
    sh = cu.shorts()
    R.check("R.short", not sh, "no two nets' copper overlaps", "nets overlap: " + "; ".join("%s and %s at (%.1f, %.1f) %s" % (a, b, x - X.org[0], y - X.org[1], C.NAME[l]) for a, b, l, x, y in sh[:8]))


def group_w(R, X, routed):
    for net, a, b, amps, why in WIDTHS:
        path_width(R, X, "W.%s:%s.%s-%s.%s" % (net, a[0], a[1], b[0], b[1]), net, a, b, C.ipc_width(amps), amps, "IPC-2221 outer 1 oz, 10 C; decisions " + why, routed)


MUST_BE_ERRORS = ["clearance", "shorting_items", "tracks_crossing", "unconnected_items", "hole_clearance", "copper_edge_clearance", "track_width",
                  "drill_out_of_range", "annular_width", "invalid_outline", "items_not_allowed", "net_conflict", "missing_footprint", "extra_footprint"]
# (the ones that are errors or wiring differences in KiCad's own list; the parity ones are warnings there, so only 'ignore' matters)
PARITY = {"net_conflict", "missing_footprint", "extra_footprint"}


def group_d(R, X, staged, workdir):
    out = Path(workdir) / "drc.json"
    sch = staged.with_suffix(".kicad_sch")
    cmd = [KICAD_CLI, "pcb", "drc", "--format", "json", "--severity-all", "--refill-zones"] + (["--schematic-parity"] if sch.exists() else []) + ["-o", str(out), str(staged)]
    p = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if not out.exists():
        R.fail("D.run", "kicad-cli drc did not run: " + (p.stdout + p.stderr)[-300:])
        return
    j = json.loads(out.read_text())
    n = {}
    for v in j.get("violations", []):
        if v.get("excluded"):
            why = (v.get("comment") or "").strip()
            what = "%s: %s" % (v["type"], "; ".join(i.get("description", "")[:70] for i in v.get("items", [])[:2]))
            if why:
                R.info("D.excluded", "excluded by hand, with a reason: %s (%s)" % (what, why))
            else:
                R.fail("D.excluded", "excluded by hand without a written reason (gate G9: '0 unexplained'): " + what)
            continue
        if v["severity"] == "error":
            n.setdefault(v["type"], []).append("; ".join(i.get("description", "")[:70] for i in v.get("items", [])[:2]))
        elif v["severity"] == "warning":
            n.setdefault("warning/" + v["type"], []).append("")
        else:
            R.notconf("D.severity", "KiCad reports %s with severity %r, which this checker does not know" % (v["type"], v["severity"]))
    for t, w in sorted(n.items()):
        if t.startswith("warning/"):
            R.info("D." + t, "%d" % len(w))
        else:
            R.fail("D.drc:" + t, "%d: %s" % (len(w), " | ".join(w[:3])))
    if not any(not t.startswith("warning/") for t in n):
        R.ok("D.drc", "KiCad's rule check reports no error (gate G9)")
    pro = staged.with_suffix(".kicad_pro")
    if pro.exists():
        try:
            sev = json.loads(pro.read_text())["board"]["design_settings"]["rule_severities"]
        except (ValueError, KeyError, TypeError):
            sev = {}
        soft = sorted(k for k in MUST_BE_ERRORS if sev.get(k, "error") == "ignore" or sev.get(k) == "warning" and k not in PARITY)
        R.check("D.severities", not soft, "no electrical rule is silenced in the project file",
                "the project file turns these rules down, so KiCad's check says less than it seems: " + ", ".join("%s = %s" % (k, sev[k]) for k in soft))
    u = j.get("unconnected_items", [])
    R.check("D.unconnected", not u, "KiCad finds nothing unconnected", "KiCad finds %d unconnected items: %s" % (len(u), " | ".join("; ".join(i.get("description", "")[:60] for i in v.get("items", [])[:2]) for v in u[:3])))
    if sch.exists():
        if "schematic_parity" not in j:
            R.fail("D.parity", "KiCad's report has no wiring parity section, so gate G9 was not checked")
            return
        s = j["schematic_parity"]
        R.check("D.parity", not s, "board and schematic agree", "%d differences between board and schematic: %s" % (len(s), " | ".join(v["description"][:80] for v in s[:4])))
    else:
        R.notconf("D.parity", "no %s beside the board, so KiCad's wiring parity (gate G9) was not run" % sch.name)


# ============================================================================================================ main
def stage(src, workdir):
    os.makedirs(workdir, exist_ok=True)
    dst = Path(workdir) / src.name
    shutil.copy2(src, dst)
    for ext in (".kicad_pro", ".kicad_dru", ".kicad_sch"):
        if src.with_suffix(ext).exists():
            shutil.copy2(src.with_suffix(ext), dst.with_suffix(ext))
    t = src.parent / "fp-lib-table"
    if t.exists():
        (Path(workdir) / "fp-lib-table").write_text(t.read_text().replace("${KIPRJMOD}", str(src.parent)))
    return dst


def guarded(R, group, *args):
    """A half-built board must not cost the other groups' results: a group that stops is a FAIL of its own."""
    try:
        group(*args)
    except Exception as e:  # noqa: BLE001
        tb = e.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        R.fail("Z.stopped:" + group.__name__, "this group of checks stopped early, the rest of it was NOT run: %s: %s (line %d)" % (type(e).__name__, e, tb.tb_lineno))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--unrouted", action="store_true", help="parts and pads only (default)")
    g.add_argument("--power", action="store_true", help="adds the power copper gates")
    g.add_argument("--routed", action="store_true", help="everything")
    ap.add_argument("--netlist", default=str(ROOT / "b6" / "design" / "netlist.json"))
    ap.add_argument("--no-drc", action="store_true", help="skip KiCad's own rule check at --routed")
    ap.add_argument("--workdir", help="folder for the staged copy (default: a new temp folder)")
    ap.add_argument("--json", help="write every result here")
    ap.add_argument("--verbose", action="store_true", help="print PASS lines too")
    a = ap.parse_args()
    t0 = time.time()
    path = Path(a.board).resolve()
    if not path.exists():
        print("no such board: %s" % path)
        return 2
    level = "routed" if a.routed else "power" if a.power else "unrouted"
    workdir = a.workdir or tempfile.mkdtemp(prefix="check_b6_")
    inputs = [q for q in (path, path.with_suffix(".kicad_pro"), path.with_suffix(".kicad_dru"), path.with_suffix(".kicad_sch"), Path(a.netlist)) if q.exists()]
    before = [sha(q) for q in inputs]
    staged = stage(path, workdir)
    board = pcbnew.LoadBoard(str(staged))
    R, X = Results(), Ctx()
    X.board, X.parts = board, json.loads(Path(a.netlist).read_text())["parts"]
    X.org, X.W, X.H, X.outline = board_frame(R, board)
    FR[0], FR[1] = X.org
    X.fps = {}
    for f in board.GetFootprints():
        X.fps.setdefault(f.GetReference(), []).append(f)
    X.ep, X.hole, X.netpads = {}, {}, {}
    for ref, fl in X.fps.items():
        X.ep[ref] = []
        for p in fl[0].Pads():
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH and (p.IsOnLayer(F) or p.IsOnLayer(B)):
                q = Pad(p, X.org)
                X.ep[ref].append(q)
                X.netpads[q.net] = X.netpads.get(q.net, 0) + 1
            if re.match(r"^H\d+$", ref) and mm(p.GetDrillSize().x) > 1:
                xy = P2(p.GetPosition())
                X.hole[ref] = ((xy[0] - X.org[0], xy[1] - X.org[1]), mm(p.GetDrillSize().x))
    X.pin, X.known, X.tf = {}, set(), {}
    for g in (group_p, group_a, group_m, group_n):
        guarded(R, g, R, X)
    if level != "unrouted":
        old = {(z.m_Uuid.AsString(), l): C.area(C.PSET(z.GetFilledPolysList(l))) for z in board.Zones() if not z.GetIsRuleArea() for l in (F, B) if z.IsOnLayer(l) and z.HasFilledPolysForLayer(l)}
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        stale = []
        for z in board.Zones():
            if z.GetIsRuleArea():
                continue
            for l in (F, B):
                if z.IsOnLayer(l) and z.HasFilledPolysForLayer(l):
                    n, o = C.area(C.PSET(z.GetFilledPolysList(l))), old.get((z.m_Uuid.AsString(), l), 0.0)
                    if abs(n - o) > max(1.0, 0.01 * n):
                        stale.append("%s %s %.0f mm2 saved, %.0f refilled" % (z.GetNetname(), C.NAME[l], o, n))
        R.check("Z.fill", not stale, "the zone fills stored in the file are up to date", "the stored zone fills are stale, and a plot would use them: " + "; ".join(stale[:5]) + " (all copper below is measured after a refill)")
        X.cu = C.Copper(board, C.file_nets(staged))
        rn = X.cu.renamed
        R.check("R.file_nets", not rn and not X.cu.unread, "KiCad kept the net written in the file for every track and via",
                ("%d tracks or vias lie across copper of another net, so KiCad silently gave them that net when it opened the file (its own rule check cannot see this): %s"
                 % (len(rn), "; ".join("%s became %s at (%.1f, %.1f)" % (w or "no net", n or "no net", x - X.org[0], y - X.org[1]) for w, n, x, y in rn[:5])))
                if rn else "%d tracks or vias could not be found in the file text" % X.cu.unread)
        X.byid = {i.obj.m_Uuid.AsString(): i for i in X.cu.items if i.kind == "pad"}
        guarded(R, group_g, R, X, level == "routed")
        guarded(R, group_w, R, X, level == "routed")
    if level == "routed":
        guarded(R, group_r, R, X)
        if a.no_drc:
            R.notconf("D.skipped", "KiCad's rule check skipped (--no-drc)")
        else:
            guarded(R, group_d, R, X, staged, workdir)
    R.check("Z.inputs_unchanged", before == [sha(q) for q in inputs], "input files unchanged", "INPUT FILES CHANGED during the check")
    for it in R.items:
        if it["status"] != "PASS" or a.verbose:
            print("%-7s %s  %s" % (it["status"], it["id"], it["msg"]))
    print()
    names = []
    for it in R.items:
        if it["group"] not in names:
            names.append(it["group"])
    for n in names:
        c = {s: sum(1 for i in R.items if i["group"] == n and i["status"] == s) for s in ("PASS", "FAIL", "NOTCONF", "INFO")}
        print("%-4s %4d pass %3d FAIL %3d not confirmed %3d info" % (n, c["PASS"], c["FAIL"], c["NOTCONF"], c["INFO"]))
    nf, nn = len(R.failed()), sum(1 for i in R.items if i["status"] == "NOTCONF")
    if a.workdir is None:                       # take away the staged copy this run made, file by file
        for q in Path(workdir).iterdir():
            if q.is_file():
                q.unlink()
        try:
            os.rmdir(workdir)
        except OSError:
            pass
    print("RESULT (%s): %s, %d checks, %d failing, %d not confirmed, %.1f s" % (level, "FAIL" if nf else "PASS, but read the NOTCONF lines" if nn else "PASS", len(R.items), nf, nn, time.time() - t0))
    if a.json:
        Path(a.json).write_text(json.dumps({"board": str(path), "level": level, "items": R.items}, indent=1))
    return 1 if nf else 0


if __name__ == "__main__":
    sys.exit(main())
