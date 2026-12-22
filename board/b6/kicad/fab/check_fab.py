#!/usr/bin/env python3
"""check_fab.py: read the EXPORTED factory files back and check them. Python standard library only.

    check_fab.py ZIP [--facts board_facts.json] [--placement placement.json] [--svg DIR] [--report TXT] [--json JSON]

ZIP is the file that goes to the factory. Everything is read from inside the zip with this file's own Gerber (RS-274X,
X2) and Excellon parser; loose copies beside the zip, if any, must be byte-identical to the zip's members.

Hole POSITIONS and the outline come from design/placement.json. Only what placement.json cannot know comes from the
board (board_facts.json, dumped by fab_facts.py from the filled copy): each hole's SIZE, whether it is plated, the
pad and via counts and the via positions.

Coordinates: placement frame, mm, x right, y DOWN, origin top-left of the board. Gerber/Excellon Y = -y.

Exit 0 only if every check passes; 1 if any check fails; 2 on bad arguments.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PLACEMENT = os.path.normpath(os.path.join(HERE, "..", "..", "design", "placement.json"))

POS_TOL = 0.01        # hole and flash positions, mm
SIZE_TOL = 0.0015     # drill sizes (Excellon carries 3 decimals), mm
EDGE_MIN = 0.5        # copper to board outline, mm
MIN_RING_COPPER = 0.15  # copper ring around every plated hole, mm
MIN_RING_MASK = 0.10    # mask opening past every component hole, mm
GND_MIN_FRACTION = 0.10  # GND fill area on each copper layer, fraction of the board
VIA_PAD_GAP = 0.10    # via copper to the copper of any pad of a factory-soldered (SMD) part, whatever the nets
# The three tooling holes for JLCPCB Economic assembly: written here, not read from the board or placement.json (brief O,
# moved along the edge so KiCad does not find them inside a mounting hole's courtyard).  1.152 mm non-plated holes, 0.148
# solder-mask expansion: https://jlcpcb.com/help/article/How-to-add-tooling-holes-for-PCB-assembly-order
TOOLING_HOLES = (("TH1", 2.1, 7.75), ("TH2", 142.25, 2.1), ("TH3", 147.9, 92.25))
TOOLING_DRILL = 1.152
TOOLING_MASK = 0.148    # opening past the hole, each side
TOOLING_CLEAR = 2.5     # copper-free disc across, both layers

# extension -> (layer, X2 file function, file polarity)
LAYERS = {
    "gtl": ("F.Cu", "Copper,L1,Top", "Positive"),
    "gbl": ("B.Cu", "Copper,L2,Bot", "Positive"),
    "gts": ("F.Mask", "Soldermask,Top", "Negative"),
    "gbs": ("B.Mask", "Soldermask,Bot", "Negative"),
    "gto": ("F.Silkscreen", "Legend,Top", "Positive"),
    "gbo": ("B.Silkscreen", "Legend,Bot", "Positive"),
    "gm1": ("Edge.Cuts", "Profile,NP", None),
    "gtp": ("F.Paste", "Paste,Top", "Positive"),
}
DRILLS = {"PTH": "Plated,1,2,PTH", "NPTH": "NonPlated,1,2,NPTH"}


class ParseError(Exception):
    pass


# ----------------------------------------------------------------------------------------------------------------
# geometry
# ----------------------------------------------------------------------------------------------------------------

def rot(x, y, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return x * c - y * s, x * s + y * c


def pt_seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / L2
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def _orient(ax, ay, bx, by, cx, cy):
    v = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    return 0 if abs(v) < 1e-15 else (1 if v > 0 else -1)


def seg_seg_dist(a, b):
    ax, ay, bx, by = a
    cx, cy, dx, dy = b
    o1, o2 = _orient(ax, ay, bx, by, cx, cy), _orient(ax, ay, bx, by, dx, dy)
    o3, o4 = _orient(cx, cy, dx, dy, ax, ay), _orient(cx, cy, dx, dy, bx, by)
    if o1 != o2 and o3 != o4 and o1 * o2 <= 0 and o3 * o4 <= 0:
        return 0.0
    return min(pt_seg_dist(ax, ay, cx, cy, dx, dy), pt_seg_dist(bx, by, cx, cy, dx, dy),
               pt_seg_dist(cx, cy, ax, ay, bx, by), pt_seg_dist(dx, dy, ax, ay, bx, by))


def point_in_poly(px, py, pts):
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py):
            xc = xi + (py - yi) * (xj - xi) / (yj - yi)
            if px < xc:
                inside = not inside
        j = i
    return inside


def poly_area(pts):
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return a / 2.0


def arc_points(sx, sy, ex, ey, cx, cy, cw, full=False, tol=0.0005):
    """Points along an arc in the GERBER frame (y up), start and end included."""
    r = math.hypot(sx - cx, sy - cy)
    a0 = math.atan2(sy - cy, sx - cx)
    a1 = math.atan2(ey - cy, ex - cx)
    if cw:
        sweep = a0 - a1
        if sweep <= 1e-12:
            sweep += 2 * math.pi
    else:
        sweep = a1 - a0
        if sweep <= 1e-12:
            sweep += 2 * math.pi
    if full:
        sweep = 2 * math.pi
    if r < 1e-9:
        return [(sx, sy), (ex, ey)], 0.0, 0.0
    step = 2 * math.acos(max(-1.0, 1 - tol / r)) if r > tol else math.pi / 4
    step = min(step, math.radians(5))
    n = max(1, int(math.ceil(sweep / step)))
    pts = []
    for k in range(n + 1):
        a = a0 - sweep * k / n if cw else a0 + sweep * k / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts[-1] = (ex, ey) if not full else (sx, sy)
    return pts, r, math.degrees(sweep)


# Shapes are in the BOARD frame (y down), relative to the flash point until shifted:
#   ("c", cx, cy, r)              circle
#   ("p", [(x, y), ...])          polygon
#   ("s", ax, ay, bx, by, r)      stadium (segment with round ends)

def shape_contains(sh, px, py):
    k = sh[0]
    if k == "c":
        return math.hypot(px - sh[1], py - sh[2]) <= sh[3] + 1e-9
    if k == "s":
        return pt_seg_dist(px, py, sh[1], sh[2], sh[3], sh[4]) <= sh[5] + 1e-9
    return point_in_poly(px, py, sh[1])


def shape_shift(sh, dx, dy):
    k = sh[0]
    if k == "c":
        return ("c", sh[1] + dx, sh[2] + dy, sh[3])
    if k == "s":
        return ("s", sh[1] + dx, sh[2] + dy, sh[3] + dx, sh[4] + dy, sh[5])
    return ("p", [(x + dx, y + dy) for x, y in sh[1]])


def shape_bbox(sh):
    k = sh[0]
    if k == "c":
        return sh[1] - sh[3], sh[2] - sh[3], sh[1] + sh[3], sh[2] + sh[3]
    if k == "s":
        r = sh[5]
        return min(sh[1], sh[3]) - r, min(sh[2], sh[4]) - r, max(sh[1], sh[3]) + r, max(sh[2], sh[4]) + r
    xs = [p[0] for p in sh[1]]
    ys = [p[1] for p in sh[1]]
    return min(xs), min(ys), max(xs), max(ys)


def shape_cores(sh):
    """(segment, radius) pieces whose union with the radius is the shape's outline region (for distances)."""
    k = sh[0]
    if k == "c":
        return [((sh[1], sh[2], sh[1], sh[2]), sh[3])]
    if k == "s":
        return [((sh[1], sh[2], sh[3], sh[4]), sh[5])]
    pts = sh[1]
    return [((pts[i][0], pts[i][1], pts[(i + 1) % len(pts)][0], pts[(i + 1) % len(pts)][1]), 0.0)
            for i in range(len(pts))]


# ----------------------------------------------------------------------------------------------------------------
# Gerber RS-274X / X2 reader (what KiCad writes; anything else is an error, never skipped)
# ----------------------------------------------------------------------------------------------------------------

class Aperture:
    def __init__(self, code, template, params, attrs):
        self.code, self.template, self.params, self.attrs = code, template, params, dict(attrs)
        self.prims = []        # list of (exposure, shape) relative to the flash point, board frame
        self.circle_d = None   # diameter if a plain circle (draws need one)


class GObj:
    __slots__ = ("kind", "pol", "ap", "ta", "to", "x", "y", "pts", "w", "contours", "arc")

    def __init__(self, kind, pol, ap=None, ta=None, to=None):
        self.kind, self.pol, self.ap = kind, pol, ap
        self.ta, self.to = ta or {}, to or {}
        self.x = self.y = None
        self.pts = None       # draw polyline (board frame)
        self.w = 0.0
        self.contours = None  # region contours (board frame)
        self.arc = None       # (radius, sweep_deg) for arc draws


def _eval_expr(expr, var):
    toks = re.findall(r"\$\d+|\d*\.\d+|\d+\.?|[-+xX/()]", expr.replace(" ", ""))
    if "".join(toks) != expr.replace(" ", ""):
        raise ParseError("bad macro expression %r" % expr)
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None

    def take():
        pos[0] += 1
        return toks[pos[0] - 1]

    def factor():
        t = take()
        if t == "-":
            return -factor()
        if t == "+":
            return factor()
        if t == "(":
            v = expr_()
            if take() != ")":
                raise ParseError("unbalanced ( in %r" % expr)
            return v
        if t.startswith("$"):
            return var.get(int(t[1:]), 0.0)
        return float(t)

    def term():
        v = factor()
        while peek() in ("x", "X", "/"):
            op = take()
            w = factor()
            v = v * w if op in ("x", "X") else v / w
        return v

    def expr_():
        v = term()
        while peek() in ("+", "-"):
            op = take()
            w = term()
            v = v + w if op == "+" else v - w
        return v

    v = expr_()
    if pos[0] != len(toks):
        raise ParseError("trailing tokens in %r" % expr)
    return v


def _flip(pts):
    return [(x, -y) for x, y in pts]


def _macro_prims(body, params):
    var = {i + 1: v for i, v in enumerate(params)}
    out = []
    for blk in body:
        blk = blk.strip()
        if not blk:
            continue
        if blk[0] == "0" and (len(blk) == 1 or not blk[1].isdigit()):
            continue  # comment
        if blk.startswith("$"):
            m = re.match(r"\$(\d+)=(.+)$", blk)
            if not m:
                raise ParseError("bad macro variable %r" % blk)
            var[int(m.group(1))] = _eval_expr(m.group(2), var)
            continue
        f = blk.split(",")
        code = int(f[0])
        a = [_eval_expr(x, var) for x in f[1:]]
        if code == 1:          # circle: exp, dia, cx, cy[, rot]
            cx, cy = rot(a[2], a[3], a[4] if len(a) > 4 else 0)
            out.append((int(a[0]), ("c", cx, -cy, a[1] / 2)))
        elif code in (20, 2):  # vector line: exp, width, sx, sy, ex, ey, rot
            sx, sy, ex, ey, w, r = a[2], a[3], a[4], a[5], a[1], a[6]
            L = math.hypot(ex - sx, ey - sy)
            if L == 0:
                continue
            nx, ny = -(ey - sy) / L * w / 2, (ex - sx) / L * w / 2
            pts = [(sx + nx, sy + ny), (ex + nx, ey + ny), (ex - nx, ey - ny), (sx - nx, sy - ny)]
            out.append((int(a[0]), ("p", _flip([rot(x, y, r) for x, y in pts]))))
        elif code == 21:       # center line: exp, w, h, cx, cy, rot
            w, h, cx, cy, r = a[1], a[2], a[3], a[4], a[5]
            pts = [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]
            out.append((int(a[0]), ("p", _flip([rot(x, y, r) for x, y in pts]))))
        elif code == 22:       # lower-left line: exp, w, h, llx, lly, rot
            w, h, lx, ly, r = a[1], a[2], a[3], a[4], a[5]
            pts = [(lx, ly), (lx + w, ly), (lx + w, ly + h), (lx, ly + h)]
            out.append((int(a[0]), ("p", _flip([rot(x, y, r) for x, y in pts]))))
        elif code == 4:        # outline: exp, n, x0, y0, ... xn, yn, rot
            n = int(a[1])
            coords = a[2:2 + 2 * (n + 1)]
            r = a[2 + 2 * (n + 1)] if len(a) > 2 + 2 * (n + 1) else 0.0
            pts = [(coords[2 * i], coords[2 * i + 1]) for i in range(n + 1)]
            if math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-9:
                pts = pts[:-1]
            out.append((int(a[0]), ("p", _flip([rot(x, y, r) for x, y in pts]))))
        elif code == 5:        # polygon: exp, n, cx, cy, dia, rot
            n, cx, cy, d, r = int(a[1]), a[2], a[3], a[4], a[5] if len(a) > 5 else 0
            pts = [(cx + d / 2 * math.cos(2 * math.pi * k / n), cy + d / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)]
            out.append((int(a[0]), ("p", _flip([rot(x, y, r) for x, y in pts]))))
        else:
            raise ParseError("macro primitive %d not supported" % code)
    return out


def _std_aperture(ap):
    t, p = ap.template, ap.params
    prims = []
    if t == "C":
        prims.append((1, ("c", 0.0, 0.0, p[0] / 2)))
        ap.circle_d = p[0]
        hole = p[1] if len(p) > 1 else 0
    elif t == "R":
        w, h = p[0], p[1]
        prims.append((1, ("p", [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)])))
        hole = p[2] if len(p) > 2 else 0
    elif t == "O":
        w, h = p[0], p[1]
        if abs(w - h) < 1e-9:
            prims.append((1, ("c", 0.0, 0.0, w / 2)))
        elif w > h:
            prims.append((1, ("s", -(w - h) / 2, 0.0, (w - h) / 2, 0.0, h / 2)))
        else:
            prims.append((1, ("s", 0.0, -(h - w) / 2, 0.0, (h - w) / 2, w / 2)))
        hole = p[2] if len(p) > 2 else 0
    elif t == "P":
        d, n = p[0], int(p[1])
        r = p[2] if len(p) > 2 else 0
        pts = [rot(d / 2 * math.cos(2 * math.pi * k / n), d / 2 * math.sin(2 * math.pi * k / n), r) for k in range(n)]
        prims.append((1, ("p", _flip(pts))))
        hole = p[3] if len(p) > 3 else 0
    else:
        raise ParseError("aperture template %s not supported" % t)
    if hole:
        prims.append((0, ("c", 0.0, 0.0, hole / 2)))
    ap.prims = prims


def parse_gerber(text):
    """Returns dict: objs, tf (file attributes), units, fs, apertures."""
    fs = None
    scale = None
    macros = {}
    aps = {}
    ta, to, tf = {}, {}, {}
    objs = []
    x = y = 0.0
    interp = "L"
    quadrant = None
    region = False
    contour, contours = [], []
    region_attrs = None
    cur = None
    pol = "D"
    ended = False

    def coord(s, axis):
        if s is None:
            return None
        neg = s.startswith("-")
        s2 = s.lstrip("+-")
        ni, nd = fs[axis]
        if fs["zero"] == "T":
            s2 = s2.ljust(ni + nd, "0")
        v = int(s2) / (10 ** nd) * scale
        return -v if neg else v

    def close_contour():
        if len(contour) >= 2:
            contours.append(list(contour))

    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in " \r\n\t":
            i += 1
            continue
        if ended:
            raise ParseError("data after M02")
        if c == "%":
            j = text.find("%", i + 1)
            if j < 0:
                raise ParseError("unterminated %")
            blocks = [b.replace("\r", "").replace("\n", "") for b in text[i + 1:j].split("*")]
            i = j + 1
            if blocks and blocks[-1] == "":
                blocks = blocks[:-1]
            if not blocks:
                continue
            if blocks[0].startswith("AM"):
                macros[blocks[0][2:]] = blocks[1:]
                continue
            for b in blocks:
                if b.startswith("FS"):
                    m = re.match(r"FS([LTD])([AI])X(\d)(\d)Y(\d)(\d)$", b)
                    if not m or m.group(2) != "A":
                        raise ParseError("format %r not supported" % b)
                    fs = {"zero": m.group(1), "X": (int(m.group(3)), int(m.group(4))),
                          "Y": (int(m.group(5)), int(m.group(6))), "text": b}
                elif b == "MOMM":
                    scale = 1.0
                elif b == "MOIN":
                    scale = 25.4
                elif b.startswith("AD"):
                    m = re.match(r"ADD(\d+)([A-Za-z_.$][\w.$\-]*)(?:,(.*))?$", b)
                    if not m:
                        raise ParseError("bad aperture %r" % b)
                    code, tmpl = int(m.group(1)), m.group(2)
                    params = [float(v) for v in m.group(3).split("X")] if m.group(3) else []
                    if scale is None:
                        raise ParseError("aperture before units")
                    ap = Aperture(code, tmpl, params, ta)
                    if tmpl in ("C", "R", "O", "P"):
                        sp = [v * scale for v in params]
                        if tmpl == "P":
                            sp = [params[0] * scale, params[1]] + [params[2] if len(params) > 2 else 0] + \
                                 ([params[3] * scale] if len(params) > 3 else [])
                        ap.params = sp
                        _std_aperture(ap)
                    elif tmpl in macros:
                        if scale != 1.0:
                            raise ParseError("macros in inch files not supported")
                        ap.prims = _macro_prims(macros[tmpl], params)
                    else:
                        raise ParseError("aperture %s uses undefined template %s" % (code, tmpl))
                    aps[code] = ap
                elif b in ("LPD", "LPC"):
                    pol = b[2]
                elif b.startswith("TF"):
                    k, _, v = b[2:].partition(",")
                    tf[k] = v
                elif b.startswith("TA"):
                    k, _, v = b[2:].partition(",")
                    ta[k] = v
                elif b.startswith("TO"):
                    k, _, v = b[2:].partition(",")
                    to[k] = v
                elif b.startswith("TD"):
                    k = b[2:]
                    if not k:
                        ta.clear()
                        to.clear()
                    else:
                        ta.pop(k, None)
                        to.pop(k, None)
                elif b.startswith("IP") and b == "IPPOS":
                    pass
                else:
                    raise ParseError("extended command %r not supported" % b)
            continue
        j = text.find("*", i)
        if j < 0:
            raise ParseError("unterminated word at %d" % i)
        w = text[i:j].replace("\r", "").replace("\n", "")
        i = j + 1
        if w.startswith("G04"):
            continue
        if w in ("M02", "M00"):
            ended = True
            continue
        if w == "G36":
            region = True
            contour, contours = [], []
            region_attrs = (dict(ta), dict(to), pol)
            continue
        if w == "G37":
            if not region:
                raise ParseError("G37 without G36")
            close_contour()
            o = GObj("R", region_attrs[2], None, region_attrs[0], region_attrs[1])
            o.contours = [[(px, -py) for px, py in ct] for ct in contours]
            objs.append(o)
            region = False
            contour, contours = [], []
            continue
        if w == "G75":
            quadrant = "multi"
            continue
        if w == "G74":
            quadrant = "single"
            continue
        if w in ("G90", "G71"):
            continue
        if w in ("G70", "G91"):
            raise ParseError("%s not supported" % w)
        m = re.match(r"^(?:G0?([123])|G54)?(?:D(\d+))?$", w)
        if m and (m.group(1) or m.group(2)) and w != "":
            if m.group(1):
                interp = {"1": "L", "2": "CW", "3": "CCW"}[m.group(1)]
            if m.group(2):
                d = int(m.group(2))
                if d < 10:
                    raise ParseError("bare %s" % w)
                if d not in aps:
                    raise ParseError("aperture D%d used before it is defined" % d)
                cur = aps[d]
            continue
        m = re.match(r"^(?:G0?([123]))?(?:X([+-]?\d+))?(?:Y([+-]?\d+))?(?:I([+-]?\d+))?(?:J([+-]?\d+))?D0?([123])$", w)
        if not m:
            raise ParseError("word %r not supported" % w)
        if fs is None or scale is None:
            raise ParseError("coordinates before %FS/%MO")
        if m.group(1):
            interp = {"1": "L", "2": "CW", "3": "CCW"}[m.group(1)]
        nx = coord(m.group(2), "X")
        ny = coord(m.group(3), "Y")
        nx = x if nx is None else nx
        ny = y if ny is None else ny
        ii = coord(m.group(4), "X") or 0.0
        jj = coord(m.group(5), "Y") or 0.0
        d = m.group(6)
        if d == "2":
            if region:
                close_contour()
                contour = [(nx, ny)]
            x, y = nx, ny
            continue
        if d == "3":
            if region:
                raise ParseError("flash inside a region")
            if cur is None:
                raise ParseError("flash with no aperture")
            o = GObj("F", pol, cur, cur.attrs, dict(to))
            o.x, o.y = nx, -ny
            objs.append(o)
            x, y = nx, ny
            continue
        # D01
        if interp == "L":
            seg = [(x, y), (nx, ny)]
            arcinfo = None
        else:
            if quadrant is None:
                raise ParseError("arc before G74/G75")
            if quadrant == "multi":
                cx, cy = x + ii, y + jj
                full = abs(nx - x) < 1e-9 and abs(ny - y) < 1e-9
                seg, r, sw = arc_points(x, y, nx, ny, cx, cy, interp == "CW", full)
                if abs(math.hypot(nx - cx, ny - cy) - r) > 0.005:
                    raise ParseError("arc radius mismatch at (%.4f,%.4f)" % (nx, -ny))
            else:
                best = None
                for sx in (1, -1):
                    for sy in (1, -1):
                        cx, cy = x + sx * abs(ii), y + sy * abs(jj)
                        pts, r, sw = arc_points(x, y, nx, ny, cx, cy, interp == "CW")
                        err = abs(math.hypot(nx - cx, ny - cy) - r)
                        if sw <= 90.001 and (best is None or err < best[0]):
                            best = (err, pts, r, sw)
                if best is None:
                    raise ParseError("single-quadrant arc not resolvable")
                _, seg, r, sw = best
            arcinfo = (r, sw)
        if region:
            if not contour:
                contour = [(x, y)]
            contour.extend(seg[1:])
        else:
            if cur is None:
                raise ParseError("draw with no aperture")
            if cur.circle_d is None:
                raise ParseError("draw with non-circular aperture D%d" % cur.code)
            o = GObj("D", pol, cur, cur.attrs, dict(to))
            o.pts = [(px, -py) for px, py in seg]
            o.w = cur.circle_d
            o.arc = arcinfo
            objs.append(o)
        x, y = nx, ny
    if region:
        raise ParseError("region not closed (no G37)")
    if not ended:
        raise ParseError("no M02: file truncated?")
    if fs is None or scale is None:
        raise ParseError("no %FS or %MO")
    return {"objs": objs, "tf": tf, "units": "mm" if scale == 1.0 else "inch", "fs": fs["text"], "apertures": aps}


def flash_shapes(o):
    """Absolute shapes of a flash: list of (exposure, shape)."""
    return [(e, shape_shift(s, o.x, o.y)) for e, s in o.ap.prims]


def obj_cores(o):
    """(segment, radius) pieces of an object (dark area only), for distance computations."""
    if o.kind == "F":
        out = []
        for e, s in flash_shapes(o):
            if e == 1:
                out.extend(shape_cores(s))
        return out
    if o.kind == "D":
        r = o.w / 2
        return [((o.pts[k][0], o.pts[k][1], o.pts[k + 1][0], o.pts[k + 1][1]), r) for k in range(len(o.pts) - 1)]
    out = []
    for ct in o.contours:
        for k in range(len(ct)):
            a, b = ct[k], ct[(k + 1) % len(ct)]
            out.append(((a[0], a[1], b[0], b[1]), 0.0))
    return out


def obj_rep_point(o):
    if o.kind == "F":
        return o.x, o.y
    if o.kind == "D":
        return o.pts[0]
    return o.contours[0][0]


def obj_contains(o, px, py):
    if o.kind == "F":
        res = False
        qx, qy = px - o.x, py - o.y
        for e, s in o.ap.prims:
            if shape_contains(s, qx, qy):
                res = e == 1
        return res
    if o.kind == "D":
        r = o.w / 2
        for k in range(len(o.pts) - 1):
            if pt_seg_dist(px, py, o.pts[k][0], o.pts[k][1], o.pts[k + 1][0], o.pts[k + 1][1]) <= r:
                return True
        return False
    for ct in o.contours:  # Gerber: every contour of a region is filled (union)
        if point_in_poly(px, py, ct):
            return True
    return False


# ----------------------------------------------------------------------------------------------------------------
# Excellon reader
# ----------------------------------------------------------------------------------------------------------------

def parse_excellon(text):
    tools = {}
    pending = None
    units = None
    tf = {}
    hits, slots = [], []
    kinds = {"routed": 0, "G85": 0}
    cur = None
    header = None
    x = y = None
    route = None
    plunged = False
    ended = False

    def num(s):
        if s is None:
            return None
        if "." not in s:
            raise ParseError("coordinate %r has no decimal point (only decimal format is read)" % s)
        return float(s) * (25.4 if units == "inch" else 1.0)

    for raw in text.splitlines():
        ln = raw.strip()
        if not ln:
            continue
        if ended:
            raise ParseError("data after M30")
        if ln.startswith(";"):
            m = re.match(r";\s*#@!\s*(T[FA])\.(\w+),(.*)$", ln)
            if m:
                if m.group(1) == "TF":
                    tf[m.group(2)] = m.group(3).strip()
                elif m.group(2) == "AperFunction":
                    pending = m.group(3).strip()
            continue
        if ln == "M48":
            header = True
            continue
        if header:
            if ln in ("%", "M95"):
                header = False
                continue
            if ln.startswith("METRIC"):
                units = "mm"
                continue
            if ln.startswith("INCH"):
                units = "inch"
                continue
            if ln.startswith("FMAT") or ln in ("G90", "G05", "ICI,OFF"):
                continue
            m = re.match(r"T(\d+)(?:F[\d.]+)?(?:S[\d.]+)?C([\d.]+)", ln)
            if m:
                if units is None:
                    raise ParseError("tool before METRIC/INCH")
                tools[int(m.group(1))] = {"dia": float(m.group(2)) * (25.4 if units == "inch" else 1.0),
                                          "attr": pending}
                pending = None
                continue
            raise ParseError("header line %r not supported" % ln)
        if header is None:
            raise ParseError("no M48 header")
        if ln in ("G90", "G05"):
            if ln == "G05":
                route = None
            continue
        if ln == "M30":
            ended = True
            continue
        m = re.match(r"^T(\d+)$", ln)
        if m:
            t = int(m.group(1))
            if t != 0 and t not in tools:
                raise ParseError("tool T%d not defined" % t)
            cur = t if t else None
            continue
        if ln == "M15":
            if route is None:
                raise ParseError("M15 without G00")
            plunged = True
            continue
        if ln == "M16":
            if not plunged:
                raise ParseError("M16 without M15")
            slots.append((cur, route))
            kinds["routed"] += 1
            plunged = False
            route = None
            continue
        m = re.match(r"^(G0[01])?(?:X([+-]?[\d.]+))?(?:Y([+-]?[\d.]+))?(?:G85(?:X([+-]?[\d.]+))?(?:Y([+-]?[\d.]+))?)?$", ln)
        if not m or not (m.group(2) or m.group(3)):
            raise ParseError("line %r not supported" % ln)
        if cur is None:
            raise ParseError("coordinates with no tool")
        nx, ny = num(m.group(2)), num(m.group(3))
        x = nx if nx is not None else x
        y = ny if ny is not None else y
        p = (x, -y)
        g = m.group(1)
        if "G85" in ln:
            ex, ey = num(m.group(4)), num(m.group(5))
            ex = x if ex is None else ex
            ey = y if ey is None else ey
            slots.append((cur, [p, (ex, -ey)]))
            kinds["G85"] += 1
            x, y = ex, ey
        elif g == "G00":
            route = [p]
        elif g == "G01":
            if not plunged:
                raise ParseError("G01 route without M15")
            route.append(p)
        else:
            if route is not None:
                raise ParseError("drill hit inside a route")
            hits.append((cur, p[0], p[1]))
    if not ended:
        raise ParseError("no M30: file truncated?")
    if units is None:
        raise ParseError("no units")
    return {"tools": tools, "hits": hits, "slots": slots, "units": units, "tf": tf, "slot_kinds": kinds}


# ----------------------------------------------------------------------------------------------------------------
# helpers for the checks
# ----------------------------------------------------------------------------------------------------------------

class PointIndex:
    """Find items near a point."""

    def __init__(self, cell=0.5):
        self.cell = cell
        self.d = {}

    def add(self, x, y, item):
        self.d.setdefault((int(math.floor(x / self.cell)), int(math.floor(y / self.cell))), []).append((x, y, item))

    def near(self, x, y, tol):
        i, j = int(math.floor(x / self.cell)), int(math.floor(y / self.cell))
        out = []
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for (px, py, it) in self.d.get((i + di, j + dj), ()):
                    if math.hypot(px - x, py - y) <= tol:
                        out.append(it)
        return out


class SegIndex:
    """Grid of segments, each inserted into the cells its bbox (grown by margin) touches."""

    def __init__(self, segs, cell=1.0, margin=3.0):
        self.cell, self.margin, self.segs = cell, margin, segs
        self.d = {}
        for k, (ax, ay, bx, by) in enumerate(segs):
            for ci in range(int(math.floor((min(ax, bx) - margin) / cell)), int(math.floor((max(ax, bx) + margin) / cell)) + 1):
                for cj in range(int(math.floor((min(ay, by) - margin) / cell)), int(math.floor((max(ay, by) + margin) / cell)) + 1):
                    self.d.setdefault((ci, cj), []).append(k)

    def candidates(self, x0, y0, x1, y1):
        out = set()
        c = self.cell
        i0, i1 = int(math.floor(x0 / c)), int(math.floor(x1 / c))
        j0, j1 = int(math.floor(y0 / c)), int(math.floor(y1 / c))
        if (i1 - i0 + 1) * (j1 - j0 + 1) > 40000:
            return set(range(len(self.segs)))
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                out.update(self.d.get((i, j), ()))
        return out


def hole_samples(hole, extra):
    """Points on the boundary of a hole grown by `extra`, plus inner points. hole: ('round', x, y, d) or
    ('slot', ax, ay, bx, by, w)."""
    pts = []
    if hole[0] == "round":
        _, x, y, d = hole
        for frac in (1.0, 0.5):
            r = (d / 2 + extra) * frac
            for k in range(72):
                a = 2 * math.pi * k / 72
                pts.append((x + r * math.cos(a), y + r * math.sin(a)))
        pts.append((x, y))
        return pts
    _, ax, ay, bx, by, w = hole
    L = math.hypot(bx - ax, by - ay)
    ux, uy = ((bx - ax) / L, (by - ay) / L) if L else (1.0, 0.0)
    for frac in (1.0, 0.5):
        r = (w / 2 + extra) * frac
        base = math.atan2(uy, ux)
        for k in range(37):
            a = base - math.pi / 2 + math.pi * k / 36
            pts.append((bx + r * math.cos(a), by + r * math.sin(a)))
            pts.append((ax - r * math.cos(a - base) * ux + r * math.sin(a - base) * uy,
                        ay - r * math.cos(a - base) * uy - r * math.sin(a - base) * ux))
        for k in range(11):
            t = k / 10
            px, py = ax + (bx - ax) * t, ay + (by - ay) * t
            pts.append((px - uy * r, py + ux * r))
            pts.append((px + uy * r, py - ux * r))
    for k in range(11):
        t = k / 10
        pts.append((ax + (bx - ax) * t, ay + (by - ay) * t))
    return pts


def covered(objs, pts):
    for (px, py) in pts:
        if not any(obj_contains(o, px, py) for o in objs):
            return False
    return True


def ring_width(objs, hole):
    """Largest ring (mm, to 0.0005, up to 3) by which the union of objs covers the hole; -1 if the hole is not covered."""
    if not covered(objs, hole_samples(hole, 0.0)):
        return -1.0
    lo, hi = 0.0, 3.0
    if covered(objs, hole_samples(hole, hi)):
        return hi
    while hi - lo > 0.0005:
        mid = (lo + hi) / 2
        if covered(objs, hole_samples(hole, mid)):
            lo = mid
        else:
            hi = mid
    return lo


def ideal_roundrect_dist(px, py, W, H, R):
    """Distance from a point to the boundary of the rounded rectangle (0,0)-(W,H), corner radius R."""
    qx = abs(px - W / 2) - (W / 2 - R)
    qy = abs(py - H / 2) - (H / 2 - R)
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    inside = min(max(qx, qy), 0.0)
    return abs(outside + inside - R)


def roundrect_samples(W, H, R, step=0.25):
    pts = []
    for (x0, y0, x1, y1) in ((R, 0, W - R, 0), (W, R, W, H - R), (W - R, H, R, H), (0, H - R, 0, R)):
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(L / step))
        pts.extend((x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(n + 1))
    for (cx, cy) in ((R, R), (W - R, R), (W - R, H - R), (R, H - R)):
        for k in range(91):
            a = math.radians(k * 4)
            pts.append((cx + R * math.cos(a), cy + R * math.sin(a)))
    return [p for p in pts if ideal_roundrect_dist(p[0], p[1], W, H, R) < 1e-6]


# ----------------------------------------------------------------------------------------------------------------
# the checks
# ----------------------------------------------------------------------------------------------------------------

class Report:
    def __init__(self):
        self.checks = []

    def add(self, name, ok, summary, details=()):
        self.checks.append({"name": name, "ok": bool(ok), "summary": summary, "details": list(details)})

    def text(self, max_details=25):
        lines = []
        for c in self.checks:
            lines.append("%s %-16s %s" % ("PASS" if c["ok"] else "FAIL", c["name"], c["summary"]))
            d = c["details"]
            for ln in d[:max_details]:
                lines.append("       " + ln)
            if len(d) > max_details:
                lines.append("       ... and %d more" % (len(d) - max_details))
        nf = sum(1 for c in self.checks if not c["ok"])
        lines.append("")
        lines.append("ALL %d CHECKS PASSED" % len(self.checks) if nf == 0 else
                     "%d OF %d CHECKS FAILED: DO NOT UPLOAD" % (nf, len(self.checks)))
        return "\n".join(lines)

    @property
    def ok(self):
        return all(c["ok"] for c in self.checks)


def fmt(x, y):
    return "(%.3f, %.3f)" % (x + 0.0, y + 0.0)


def run_checks(zip_path, facts, placement, svg_dir=None):
    rep = Report()
    board = placement["board"]
    W, H, R = board["width"], board["height"], board["corner_radius"]

    # ---- zip --------------------------------------------------------------------------------------------------
    gerbers, drills, raw = {}, {}, {}
    det = []
    ok = True
    try:
        zf = zipfile.ZipFile(zip_path)
        names = zf.namelist()
    except Exception as e:  # noqa
        rep.add("zip", False, "cannot open %s: %s" % (zip_path, e))
        return rep, {}
    seen_ext = {}
    for nm in names:
        base = os.path.basename(nm)
        if nm != base:
            det.append("member %s is inside a folder (factories want a flat zip)" % nm)
            ok = False
        ext = base.rsplit(".", 1)[-1].lower() if "." in base else ""
        data = zf.read(nm)
        raw[base] = data
        if ext in LAYERS:
            seen_ext.setdefault(ext, []).append(base)
        elif ext == "drl" and base.endswith("-NPTH.drl"):
            seen_ext.setdefault("NPTH", []).append(base)
        elif ext == "drl" and base.endswith("-PTH.drl"):
            seen_ext.setdefault("PTH", []).append(base)
        else:
            det.append("unexpected file in the zip: %s" % base)
            ok = False
        if not data.strip():
            det.append("%s is empty" % base)
            ok = False
    for key in list(LAYERS) + ["PTH", "NPTH"]:
        got = seen_ext.get(key, [])
        what = LAYERS[key][0] if key in LAYERS else key + " drill"
        if len(got) != 1:
            det.append("%s: expected 1 file, found %d %s" % (what, len(got), got))
            ok = False
    loose_dir = os.path.dirname(os.path.abspath(zip_path))
    n_loose = 0
    for base, data in raw.items():
        lp = os.path.join(loose_dir, base)
        if os.path.exists(lp):
            n_loose += 1
            with open(lp, "rb") as f:
                if f.read() != data:
                    det.append("loose %s differs from the zip's copy (stale zip?)" % base)
                    ok = False
    rep.add("zip", ok, "%d files: %s" % (len(names), "8 Gerbers + PTH + NPTH, nothing else; %d loose copies identical"
                                         % n_loose if ok else "WRONG CONTENT"), det)
    for key, files in seen_ext.items():
        if len(files) >= 1:
            if key in LAYERS:
                gerbers[LAYERS[key][0]] = (files[0], raw[files[0]])
            else:
                drills[key] = (files[0], raw[files[0]])

    # ---- parse + formats --------------------------------------------------------------------------------------
    parsed, det, ok = {}, [], True
    for layer, (fname, data) in sorted(gerbers.items()):
        ext = fname.rsplit(".", 1)[-1].lower()
        try:
            g = parse_gerber(data.decode("ascii"))
        except Exception as e:  # any reader error is a failure, never a skip
            det.append("%s: cannot read: %s: %s" % (fname, type(e).__name__, e))
            ok = False
            continue
        parsed[layer] = g
        want_layer, want_ff, want_pol = LAYERS[ext]
        ff = g["tf"].get(".FileFunction")
        if g["units"] != "mm":
            det.append("%s: units %s, not mm" % (fname, g["units"]))
            ok = False
        if ff != want_ff:
            det.append("%s: X2 FileFunction %r, but the extension .%s means %s (%s)" % (fname, ff, ext, want_layer, want_ff))
            ok = False
        if want_pol and g["tf"].get(".FilePolarity") != want_pol:
            det.append("%s: FilePolarity %r, expected %s" % (fname, g["tf"].get(".FilePolarity"), want_pol))
            ok = False
        if not g["objs"]:
            det.append("%s: no graphics at all" % fname)
            ok = False
    dparsed = {}
    for key, (fname, data) in sorted(drills.items()):
        try:
            d = parse_excellon(data.decode("ascii"))
        except Exception as e:  # any reader error is a failure, never a skip
            det.append("%s: cannot read: %s: %s" % (fname, type(e).__name__, e))
            ok = False
            continue
        dparsed[key] = d
        if d["units"] != "mm":
            det.append("%s: units %s, not mm" % (fname, d["units"]))
            ok = False
        if d["tf"].get("FileFunction") != DRILLS[key]:
            det.append("%s: FileFunction %r, expected %r" % (fname, d["tf"].get("FileFunction"), DRILLS[key]))
            ok = False
        for t, tool in d["tools"].items():
            if not tool["attr"]:
                det.append("%s: tool T%d has no X2 AperFunction tag" % (fname, t))
                ok = False
    rep.add("formats", ok and len(parsed) == 8 and len(dparsed) == 2,
            "%d Gerbers read (RS-274X, mm, %s), %d Excellon files read (mm, decimal)%s" % (
                len(parsed), parsed["F.Cu"]["fs"] if "F.Cu" in parsed else "?", len(dparsed),
                "; X2 file functions match the extensions" if ok else ""), det)

    # ---- outline ----------------------------------------------------------------------------------------------
    loops = []
    det, ok = [], True
    edge = parsed.get("Edge.Cuts")
    arcs_found = []
    if edge is None:
        rep.add("outline", False, "no Edge.Cuts to read")
    else:
        pieces = []
        for o in edge["objs"]:
            if o.kind != "D":
                det.append("Edge.Cuts has a %s object at %s (only lines and arcs expected)"
                           % ({"F": "flash", "R": "region"}[o.kind], fmt(*obj_rep_point(o))))
                ok = False
                continue
            pieces.append(list(o.pts))
            if o.arc:
                arcs_found.append(o.arc)
        # chain into closed loops, ends matched within POS_TOL
        unused = pieces[:]
        while unused:
            loop = unused.pop(0)
            closed = False
            while True:
                end = loop[-1]
                if math.hypot(end[0] - loop[0][0], end[1] - loop[0][1]) <= POS_TOL and len(loop) > 2:
                    closed = True
                    break
                hit = None
                for k, pc in enumerate(unused):
                    if math.hypot(pc[0][0] - end[0], pc[0][1] - end[1]) <= POS_TOL:
                        hit = (k, pc)
                        break
                    if math.hypot(pc[-1][0] - end[0], pc[-1][1] - end[1]) <= POS_TOL:
                        hit = (k, pc[::-1])
                        break
                if hit is None:
                    break
                unused.pop(hit[0])
                loop.extend(hit[1][1:])
            if not closed:
                det.append("outline is open: a chain ends at %s" % fmt(*loop[-1]))
                ok = False
            loops.append(loop[:-1] if closed else loop)
        if not loops:
            det.append("no outline")
            rep.add("outline", False, "Edge.Cuts holds no outline", det)
        else:
            loops.sort(key=lambda lp: -abs(poly_area(lp)))
            if len(loops) != 1:
                det.append("%d outline loops (expected 1, the board has no cut-outs)" % len(loops))
                ok = False
            outer = loops[0]
            xs = [p[0] for p in outer]
            ys = [p[1] for p in outer]
            bb = (min(xs), min(ys), max(xs), max(ys))
            if max(abs(bb[0]), abs(bb[1]), abs(bb[2] - W), abs(bb[3] - H)) > POS_TOL:
                det.append("outline spans %s to %s = %.3f x %.3f mm; expected (0,0) to (%g,%g)"
                           % (fmt(bb[0], bb[1]), fmt(bb[2], bb[3]), bb[2] - bb[0], bb[3] - bb[1], W, H))
                ok = False
            worst = 0.0
            worst_at = None
            for k in range(len(outer)):
                a, b = outer[k], outer[(k + 1) % len(outer)]
                for p in (a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)):
                    dd = ideal_roundrect_dist(p[0], p[1], W, H, R)
                    if dd > worst:
                        worst, worst_at = dd, p
            segs = [(outer[k][0], outer[k][1], outer[(k + 1) % len(outer)][0], outer[(k + 1) % len(outer)][1])
                    for k in range(len(outer))]
            sidx = SegIndex(segs, 1.0, 0.5)
            worst2, worst2_at = 0.0, None
            for (px, py) in roundrect_samples(W, H, R):
                cand = sidx.candidates(px, py, px, py)
                dd = min((pt_seg_dist(px, py, *segs[c]) for c in cand), default=99.0)
                if dd > worst2:
                    worst2, worst2_at = dd, (px, py)
            if worst > POS_TOL:
                det.append("outline leaves the %g x %g mm r%g shape by %.3f mm at %s" % (W, H, R, worst, fmt(*worst_at)))
                ok = False
            if worst2 > POS_TOL:
                det.append("the %g x %g mm r%g shape is missing from the outline by %.3f mm at %s"
                           % (W, H, R, worst2, fmt(*worst2_at)))
                ok = False
            corner_arcs = [a for a in arcs_found if abs(a[0] - R) <= POS_TOL and abs(a[1] - 90) < 0.5]
            if len(corner_arcs) != 4:
                det.append("%d corner arcs of radius %g and 90 deg found (expected 4): %s"
                           % (len(corner_arcs), R, ["r%.3f/%.1fdeg" % a for a in arcs_found]))
                ok = False
            area = abs(poly_area(outer))
            rep.add("outline", ok, "Edge.Cuts: one closed loop, %.3f x %.3f mm from %s, %d corner arcs r%.3f, "
                    "within %.4f mm of the %g x %g r%g shape, area %.1f mm2"
                    % (bb[2] - bb[0], bb[3] - bb[1], fmt(bb[0], bb[1]), len(corner_arcs),
                       (sum(a[0] for a in corner_arcs) / len(corner_arcs)) if corner_arcs else 0,
                       max(worst, worst2), W, H, R, area), det)

    # ---- expected holes (placement) and the board's sizes ------------------------------------------------------
    exp = []
    for h in placement["parts"]:
        if h.get("kind") == "hole":
            m_ = re.search(r"Clear([\d.]+)mm", h.get("footprint", ""))
            exp.append({"ref": h["ref"], "pin": "", "x": h["x"], "y": h["y"], "slot": None,
                        "placement_plated": None, "clear_d": float(m_.group(1)) if m_ else None})
    for ref, x, y in TOOLING_HOLES:
        exp.append({"ref": ref, "pin": "tooling", "x": x, "y": y, "slot": None, "placement_plated": False,
                    "clear_d": TOOLING_CLEAR})
    # non-plated locating pegs of the jacks are not in placement.json: taken from the board (NOT an independent check)
    have = [(p["x"], p["y"]) for part in placement["parts"] for p in part["pins"]] + [(e["x"], e["y"]) for e in exp]
    n_pegs = 0
    for p in facts["pads"]:
        if p["attr"] == "NPTH" and p["ref"].startswith("J") and not any(math.hypot(p["x"] - x, p["y"] - y) <= 0.05 for x, y in have):
            exp.append({"ref": p["ref"], "pin": "peg", "x": p["x"], "y": p["y"], "slot": None,
                        "placement_plated": None, "clear_d": None})
            n_pegs += 1
    smd_pins = []
    for part in placement["parts"]:
        for pin in part["pins"]:
            if (pin.get("drill") or 0) > 0 or pin.get("slot"):
                exp.append({"ref": part["ref"], "pin": pin.get("name", ""), "x": pin["x"], "y": pin["y"],
                            "slot": pin.get("slot"), "placement_plated": None, "clear_d": None})
            else:
                smd_pins.append({"ref": part["ref"], "pin": pin.get("name", ""), "x": pin["x"], "y": pin["y"]})
    eidx = PointIndex(0.5)
    for k, e in enumerate(exp):
        eidx.add(e["x"], e["y"], k)
    det, ok = [], True
    drilled = [p for p in facts["pads"] if p["attr"] in ("PTH", "NPTH")]
    for p in drilled:
        near = eidx.near(p["x"], p["y"], POS_TOL)
        if len(near) != 1:
            det.append("board pad %s.%s at %s: %d placement pins/holes there" % (p["ref"], p["number"], fmt(p["x"], p["y"]), len(near)))
            ok = False
            continue
        e = exp[near[0]]
        if "board" in e:
            det.append("two board pads on placement %s %s" % (e["ref"], e["pin"]))
            ok = False
        e["board"] = p
    for e in exp:
        if "board" not in e:
            det.append("placement %s %s at %s has no drilled pad on the board" % (e["ref"], e["pin"], fmt(e["x"], e["y"])))
            ok = False
    via_list = facts["vias"]
    c = facts["counts"]
    rep.add("board_facts", ok, "board %s: %d drilled pads (%d PTH + %d NPTH) = the %d drilled pins/holes of placement.json "
            "by position (%d jack pegs from the board); %d SMD pads; %d vias" % (os.path.basename(facts["source_board"]), len(drilled), c["pads_PTH"],
                                                   c["pads_NPTH"], len(exp), n_pegs, c["pads_SMD"], len(via_list)), det)

    # ---- holes: NPTH and PTH files ----------------------------------------------------------------------------
    holes = []   # every hole found: dict(kind 'pad'|'via', plated, x, y, shape, exp/via)
    for key in ("NPTH", "PTH"):
        det, ok = [], True
        d = dparsed.get(key)
        if d is None:
            rep.add("holes_" + key.lower(), False, "no %s drill file to read" % key)
            continue
        items = [(t, x, y, None) for (t, x, y) in d["hits"]]
        for (t, path) in d["slots"]:
            if len(path) != 2:
                det.append("routed slot with %d points (expected a single straight slot) near %s" % (len(path), fmt(*path[0])))
                ok = False
                continue
            (ax, ay), (bx, by) = path
            items.append((t, (ax + bx) / 2, (ay + by) / 2, path))
        n_comp = n_via = 0
        for (t, x, y, path) in items:
            tool = d["tools"][t]
            dia = tool["dia"]
            attr = tool["attr"] or ""
            near = eidx.near(x, y, POS_TOL)
            what = "slot" if path else "hit"
            if near:
                e = exp[near[0]]
                bp = e.get("board")
                if e.get("found_" + key) or e.get("found_any"):
                    det.append("%s %s: drilled twice" % (e["ref"], e["pin"]))
                    ok = False
                e["found_" + key] = True
                e["found_any"] = True
                if bp is None:
                    continue
                want = "PTH" if key == "PTH" else "NPTH"
                if bp["attr"] != want:
                    det.append("%s %s at %s is in the %s file but the board says %s" % (e["ref"], e["pin"], fmt(x, y), key, bp["attr"]))
                    ok = False
                if "ComponentDrill" not in attr:
                    det.append("%s %s: tool T%d is tagged %r, not ComponentDrill" % (e["ref"], e["pin"], t, attr))
                    ok = False
                bw = min(bp["drill"]) if bp["drill_shape"] == "oval" else bp["drill"][0]
                if abs(dia - bw) > SIZE_TOL:
                    det.append("%s %s at %s: %s %.3f mm, the board says %.3f" % (e["ref"], e["pin"], fmt(x, y), what, dia, bw))
                    ok = False
                n_comp += 1
                hole = ("slot",) + tuple(path[0]) + tuple(path[1]) + (dia,) if path else ("round", x, y, dia)
                holes.append({"kind": "pad", "plated": key == "PTH", "x": x, "y": y, "hole": hole, "exp": e,
                              "label": "%s %s" % (e["ref"], e["pin"]), "path": path, "tool": t, "dia": dia})
                continue
            vmatch = [v for v in via_list if math.hypot(v["x"] - x, v["y"] - y) <= POS_TOL]
            if key == "PTH" and vmatch and not path:
                v = vmatch[0]
                if "ViaDrill" not in attr:
                    det.append("via at %s: tool T%d tagged %r, not ViaDrill" % (fmt(x, y), t, attr))
                    ok = False
                if abs(dia - v["drill"]) > SIZE_TOL:
                    det.append("via at %s: hole %.3f, the board says %.3f" % (fmt(x, y), dia, v["drill"]))
                    ok = False
                if v.get("found"):
                    det.append("via at %s drilled twice" % fmt(x, y))
                    ok = False
                v["found"] = True
                n_via += 1
                holes.append({"kind": "via", "plated": True, "x": x, "y": y, "hole": ("round", x, y, dia), "via": v,
                              "label": "via", "path": None, "tool": t, "dia": dia})
                continue
            det.append("%s %.3f mm at %s (T%d %s) is at no placement pin/hole%s" % (
                what, dia, fmt(x, y), t, attr, " and no board via" if key == "PTH" else ""))
            ok = False
        want_attr = "PTH" if key == "PTH" else "NPTH"
        missing = [e for e in exp if e.get("board") and e["board"]["attr"] == want_attr and not e.get("found_" + key)]
        for e in missing:
            det.append("%s %s at %s (board: %s %s) is not in the %s file" % (
                e["ref"], e["pin"], fmt(e["x"], e["y"]), e["board"]["attr"], e["board"]["drill"], key))
            ok = False
        if key == "PTH":
            for v in via_list:
                if not v.get("found"):
                    det.append("board via at %s (%.3f) is not in the PTH file" % (fmt(v["x"], v["y"]), v["drill"]))
                    ok = False
            if n_comp != c["pads_PTH"] or n_via != c["vias"]:
                det.append("plated holes: %d pad holes + %d vias; board: %d PTH pads + %d vias" % (n_comp, n_via, c["pads_PTH"], c["vias"]))
                ok = False
            summary = ("%d plated holes = %d pad holes (board: %d PTH pads) + %d vias (board: %d); every one at its "
                       "placement.json position within %.2f mm (vias: at the board's vias) and the board's size"
                       % (n_comp + n_via, n_comp, c["pads_PTH"], n_via, c["vias"], POS_TOL))
        else:
            refs = sorted(set(h["exp"]["ref"] for h in holes if h["kind"] == "pad" and not h["plated"]))
            pl = [e for e in exp if e["ref"] in refs and e["placement_plated"] is not None]
            disagree = [e["ref"] for e in pl if e["placement_plated"] != (e["board"]["attr"] == "PTH")]
            if disagree:
                det.append("NOTE: placement.json and the board disagree on plating for %s; the board is followed" % disagree)
            sizes = sorted(set("%.1f" % h["dia"] for h in holes if h["kind"] == "pad" and not h["plated"]))
            summary = ("%d non-plated holes (%s; board: %d NPTH pads; %s mm), NON-PLATED as the board says%s; at "
                       "placement.json positions (tooling holes: this check's own list) within %.2f mm" % (n_comp, ", ".join(refs), c["pads_NPTH"], "/".join(sizes),
                                                                   "", POS_TOL))
        rep.add("holes_" + key.lower(), ok, summary, det)

    # ---- slots ------------------------------------------------------------------------------------------------
    det, ok = [], True
    n_slots = 0
    slot_lines = []
    for e in exp:
        bp = e.get("board")
        if not bp:
            continue
        is_oval = bp.get("drill_shape") == "oval"
        hs = [h for h in holes if h["kind"] == "pad" and h["exp"] is e]
        if not hs:
            continue
        h = hs[0]
        if is_oval and not h["path"]:
            det.append("%s %s at %s: a ROUND %.3f hole, the board has a %.3f x %.3f slot" % (
                e["ref"], e["pin"], fmt(e["x"], e["y"]), h["dia"], bp["slot_width"], bp["slot_length"]))
            ok = False
            continue
        if not is_oval and h["path"]:
            det.append("%s %s: a slot where the board has a round hole" % (e["ref"], e["pin"]))
            ok = False
            continue
        if not is_oval:
            continue
        n_slots += 1
        (ax, ay), (bx, by) = h["path"]
        length = math.hypot(bx - ax, by - ay) + h["dia"]
        ang = math.degrees(math.atan2(by - ay, bx - ax)) % 180.0
        dang = min(abs(ang - bp["slot_axis_deg"]), 180 - abs(ang - bp["slot_axis_deg"]))
        if abs(length - bp["slot_length"]) > 0.005:
            det.append("%s %s: slot %.3f long, the board says %.3f" % (e["ref"], e["pin"], length, bp["slot_length"]))
            ok = False
        if dang > 1.0:
            det.append("%s %s: slot runs at %.1f deg, the board's at %.1f deg" % (e["ref"], e["pin"], ang, bp["slot_axis_deg"]))
            ok = False
        if e["slot"]:
            pa = 90.0 if e["slot"][1] > e["slot"][0] else 0.0
            if min(abs(ang - pa), 180 - abs(ang - pa)) > 1.0:
                det.append("%s %s: slot runs at %.1f deg, placement.json's slot %s runs at %.0f deg" % (e["ref"], e["pin"], ang, e["slot"], pa))
                ok = False
        slot_lines.append("%s pin %s at %s: routed slot %.3f wide x %.3f long along %s (board %.3f x %.3f; placement %s)" % (
            e["ref"], e["pin"], fmt(e["x"], e["y"]), h["dia"], length, "y" if abs(ang - 90) < 1 else "x" if ang < 1 or ang > 179 else "%.0f deg" % ang,
            bp["slot_width"], bp["slot_length"], e["slot"]))
    want_slots = sum(1 for e in exp if e.get("board") and e["board"].get("drill_shape") == "oval")
    if n_slots != want_slots:
        ok = False
    sk = {"routed": 0, "G85": 0}
    for d in dparsed.values():
        for k_, v_ in d["slot_kinds"].items():
            sk[k_] += v_
    rep.add("slots", ok and n_slots > 0 or (ok and want_slots == 0),
            "%d of %d board slots come out as slots (%d routed G00/M15/G01/M16, %d G85) of the board's width, length "
            "and direction" % (n_slots, want_slots, sk["routed"], sk["G85"]), slot_lines + det)

    # ---- per-layer flash indexes -------------------------------------------------------------------------------
    fidx = {}
    for layer, g in parsed.items():
        ix = PointIndex(0.5)
        for o in g["objs"]:
            if o.kind == "F":
                ix.add(o.x, o.y, o)
        fidx[layer] = ix

    # ---- copper pads on both layers -----------------------------------------------------------------------------
    det, ok = [], True
    rings = {"F.Cu": [], "B.Cu": []}
    plated = [h for h in holes if h["plated"]]
    for layer in ("F.Cu", "B.Cu"):
        if layer not in parsed:
            det.append("%s missing" % layer)
            ok = False
            continue
        for h in plated:
            fl = [o for o in fidx[layer].near(h["x"], h["y"], POS_TOL) if o.pol == "D"]
            if not fl:
                det.append("%s: no pad flash at %s %s" % (layer, h["label"], fmt(h["x"], h["y"])))
                ok = False
                continue
            rw = ring_width(fl, h["hole"])
            rings[layer].append((rw, h))
            if rw < MIN_RING_COPPER - 0.001:
                det.append("%s: %s %s: pad covers the hole with a ring of only %.3f mm (min %.2f)" % (
                    layer, h["label"], fmt(h["x"], h["y"]), max(rw, 0), MIN_RING_COPPER))
                ok = False
    # every copper flash explained: on a plated hole or on an SMD pad of placement.json
    sidx = PointIndex(0.5)
    for s in smd_pins:
        sidx.add(s["x"], s["y"], s)
    hidx = PointIndex(0.5)
    for h in plated:
        hidx.add(h["x"], h["y"], h)
    stray = 0
    for layer in ("F.Cu", "B.Cu"):
        if layer not in parsed:
            continue
        for o in parsed[layer]["objs"]:
            if o.kind != "F":
                continue
            if hidx.near(o.x, o.y, POS_TOL) or sidx.near(o.x, o.y, POS_TOL):
                continue
            stray += 1
            det.append("%s: flash %s %s at %s sits on no plated hole and no placement.json pad" % (
                layer, o.ap.template, o.ta.get(".AperFunction", ""), fmt(o.x, o.y)))
            ok = False
    mins = []
    for layer in ("F.Cu", "B.Cu"):
        pads_r = [r for r, h in rings[layer] if h["kind"] == "pad"]
        via_r = [r for r, h in rings[layer] if h["kind"] == "via"]
        if pads_r:
            worst = min(rings[layer], key=lambda t: t[0] if t[1]["kind"] == "pad" else 99)
            mins.append("%s pads %.3f (%s)" % (layer, min(pads_r), worst[1]["label"]))
        if via_r:
            mins.append("%s vias %.3f" % (layer, min(via_r)))
    n_smd = sum(1 for s in smd_pins if fidx.get("F.Cu") and [o for o in fidx["F.Cu"].near(s["x"], s["y"], POS_TOL)])
    # B.6: every SMD / surface pad on copper, as the board has it, has its own flash (a pour round it is not enough)
    for p in facts["pads"]:
        if p["attr"] in ("SMD", "CONN"):
            for layer in ("F.Cu", "B.Cu"):
                if layer in p["layers"] and layer in fidx and not [o for o in fidx[layer].near(p["x"], p["y"], POS_TOL) if o.pol == "D"]:
                    det.append("%s: no flash for %s pad %s at %s" % (layer, p["ref"], p["number"], fmt(p["x"], p["y"])))
                    ok = False
    rep.add("copper_pads", ok, "every plated hole (%d) has a pad flash centred on it on F.Cu and B.Cu covering it; smallest "
            "copper ring: %s (min %.2f); %d SMD pads on F.Cu; %d stray flashes"
            % (len(plated), ", ".join(mins), MIN_RING_COPPER, n_smd, stray), det)

    # ---- mask openings ----------------------------------------------------------------------------------------
    det, ok = [], True
    mm_min = {}
    comp = [h for h in holes if h["kind"] == "pad" and h["plated"]]
    for layer in ("F.Mask", "B.Mask"):
        if layer not in parsed:
            det.append("%s missing" % layer)
            ok = False
            continue
        for h in comp:
            fl = [o for o in fidx[layer].near(h["x"], h["y"], POS_TOL) if o.pol == "D"]
            if not fl:
                det.append("%s: no mask opening at %s %s" % (layer, h["label"], fmt(h["x"], h["y"])))
                ok = False
                continue
            rw = ring_width(fl, h["hole"])
            mm_min[layer] = min(mm_min.get(layer, 99), rw)
            if rw < MIN_RING_MASK - 0.001:
                det.append("%s: opening at %s %s clears the hole by only %.3f mm" % (layer, h["label"], fmt(h["x"], h["y"]), max(rw, 0)))
                ok = False
    # every mask opening on a hole or an SMD pad (a stray opening exposes copper)
    allh = PointIndex(0.5)
    for h in holes:
        allh.add(h["x"], h["y"], h)
    for layer in ("F.Mask", "B.Mask"):
        if layer not in parsed:
            continue
        bad = [o for o in parsed[layer]["objs"] if o.kind == "F" and not allh.near(o.x, o.y, POS_TOL) and not sidx.near(o.x, o.y, POS_TOL)]
        if bad:
            det.append("%s: %d openings on no hole and no placement pad (e.g. at %s)" % (layer, len(bad), fmt(bad[0].x, bad[0].y)))
            ok = False
    tented = sum(1 for h in holes if h["kind"] == "via" and not any(
        fidx.get(l) and fidx[l].near(h["x"], h["y"], POS_TOL) for l in ("F.Mask", "B.Mask")))
    nvia = sum(1 for h in holes if h["kind"] == "via")
    # B.6: every pad the board opens in the mask (holes, mounting holes, SMD, test points) has its opening
    for p in facts["pads"]:
        for layer in ("F.Mask", "B.Mask"):
            if layer in p["layers"] and layer in parsed and not any(obj_contains(o, p["x"], p["y"]) for o in parsed[layer]["objs"]):
                det.append("%s: no opening for %s pad %s at %s" % (layer, p["ref"], p["number"], fmt(p["x"], p["y"])))
                ok = False
    rep.add("mask_openings", ok, "every plated pad hole (%d) has an opening centred on it on F.Mask and B.Mask; smallest "
            "clearance past the hole: %s; no opening off a hole or pad; vias tented (no opening): %d of %d" % (
                len(comp), ", ".join("%s %.3f" % kv for kv in sorted(mm_min.items())), tented, nvia), det)

    # ---- copper to the outline ---------------------------------------------------------------------------------
    det, ok = [], True
    summ = []
    if loops:
        segs = []
        for lp in loops:
            segs.extend((lp[k][0], lp[k][1], lp[(k + 1) % len(lp)][0], lp[(k + 1) % len(lp)][1]) for k in range(len(lp)))
        sgi = SegIndex(segs, 1.0, 3.0)
        outer = loops[0]
        for layer in ("F.Cu", "B.Cu"):
            if layer not in parsed:
                continue
            best = (99.0, None, None)
            outside = 0
            for o in parsed[layer]["objs"]:
                if o.pol != "D":
                    continue
                rx, ry = obj_rep_point(o)
                if not point_in_poly(rx, ry, outer):
                    outside += 1
                    if outside <= 5:
                        det.append("%s: copper outside the outline at %s" % (layer, fmt(rx, ry)))
                    ok = False
                for (sg, r) in obj_cores(o):
                    x0, y0, x1, y1 = min(sg[0], sg[2]), min(sg[1], sg[3]), max(sg[0], sg[2]), max(sg[1], sg[3])
                    if r > 3.0 - EDGE_MIN - 0.05:
                        cand = range(len(segs))
                    else:
                        cand = sgi.candidates(x0, y0, x1, y1)
                    for ci in cand:
                        dd = seg_seg_dist(sg, segs[ci]) - r
                        if dd < best[0]:
                            best = (dd, o, ((sg[0] + sg[2]) / 2, (sg[1] + sg[3]) / 2))
            dmin, o, at = best
            kind = {"F": "pad flash", "D": "track", "R": "pour"}[o.kind] if o else "-"
            net = o.to.get(".N", "") if o else ""
            summ.append("%s %.4f mm (%s %s at %s)" % (layer, dmin, kind, net, fmt(*at) if at else "-"))
            if dmin < EDGE_MIN - 0.001:
                det.append("%s: %s %s comes %.4f mm from the outline at %s (min %.2f)" % (layer, kind, net, dmin, fmt(*at), EDGE_MIN))
                ok = False
        rep.add("edge_clearance", ok, "all copper inside the outline; nearest copper to the outline: " + "; ".join(summ), det)
    else:
        rep.add("edge_clearance", False, "no outline to measure against")

    # ---- copper content and GND fill --------------------------------------------------------------------------
    det, ok = [], True
    summ = []
    for layer in ("F.Cu", "B.Cu"):
        g = parsed.get(layer)
        if g is None:
            det.append("%s missing" % layer)
            ok = False
            continue
        nf = sum(1 for o in g["objs"] if o.kind == "F")
        nd = sum(1 for o in g["objs"] if o.kind == "D")
        nr = sum(1 for o in g["objs"] if o.kind == "R")
        gnd = [o for o in g["objs"] if o.kind == "R" and o.pol == "D" and o.to.get(".N") == "GND"]
        area = sum(abs(poly_area(ct)) for o in gnd for ct in o.contours)
        frac = area / (W * H)
        summ.append("%s %d flashes, %d tracks/arcs, %d regions, GND fill %d regions %.0f mm2 (%.0f%% of the board)"
                    % (layer, nf, nd, nr, len(gnd), area, 100 * frac))
        if nf + nd + nr == 0:
            det.append("%s is empty" % layer)
            ok = False
        if frac < GND_MIN_FRACTION:
            det.append("%s: GND fill %.0f mm2 is under %.0f%% of the board (no GND pour?)" % (layer, area, 100 * GND_MIN_FRACTION))
            ok = False
    rep.add("copper_content", ok, "; ".join(summ), det)

    # ---- non-plated holes stay clear of copper ----------------------------------------------------------------
    det, ok = [], True
    summ = []
    for h in holes:
        if h["plated"]:
            continue
        e = h["exp"]
        need = (e.get("clear_d") or 0) / 2
        rad = h["dia"] / 2
        for layer in ("F.Cu", "B.Cu"):
            g = parsed.get(layer)
            if g is None:
                continue
            dmin = 99.0
            for o in g["objs"]:
                if o.pol != "D":
                    continue
                if o.kind == "R":
                    bx = [p[0] for ct in o.contours for p in ct]
                    by = [p[1] for ct in o.contours for p in ct]
                    if min(bx) > h["x"] + 10 or max(bx) < h["x"] - 10 or min(by) > h["y"] + 10 or max(by) < h["y"] - 10:
                        continue
                if obj_contains(o, h["x"], h["y"]):
                    dmin = 0.0
                    break
                for (sg, r) in obj_cores(o):
                    if abs(sg[0] - h["x"]) > 12 and abs(sg[2] - h["x"]) > 12 and (sg[0] - h["x"]) * (sg[2] - h["x"]) > 0:
                        continue
                    dmin = min(dmin, pt_seg_dist(h["x"], h["y"], *sg) - r)
            if dmin < rad:
                det.append("%s: copper over the non-plated hole %s at %s" % (layer, e["ref"], fmt(h["x"], h["y"])))
                ok = False
            elif need and dmin < need - 0.01:
                det.append("%s: copper %.2f mm from the centre of %s, inside its %.1f mm clear diameter (placement.json)"
                           % (layer, dmin, e["ref"], 2 * need))
                ok = False
            summ.append(dmin)
    rep.add("npth_clear", ok, "no copper on either layer within each non-plated hole's clear diameter from placement.json; "
            "nearest copper to a hole centre %.2f mm" % (min(summ) if summ else -1), det)

    # ---- tooling holes -----------------------------------------------------------------------------------------
    det, mine = [], []
    npth = dparsed.get("NPTH")
    if npth is None:
        det.append("no NPTH drill file")
    else:
        for ref, x, y in TOOLING_HOLES:
            at = [npth["tools"][n]["dia"] for (n, hx, hy) in npth["hits"] if math.hypot(hx - x, hy - y) <= POS_TOL]
            if len(at) != 1:
                det.append("%s: %d non-plated holes at %s (expected 1)" % (ref, len(at), fmt(x, y)))
            elif abs(at[0] - TOOLING_DRILL) > SIZE_TOL:
                det.append("%s: drilled %.3f mm, expected %.3f" % (ref, at[0], TOOLING_DRILL))
            else:
                mine.append(ref)
        n_size = sum(1 for (n, hx, hy) in npth["hits"] if abs(npth["tools"][n]["dia"] - TOOLING_DRILL) <= SIZE_TOL)
        if n_size != len(TOOLING_HOLES):
            det.append("%d non-plated holes of %.3f mm (expected %d)" % (n_size, TOOLING_DRILL, len(TOOLING_HOLES)))
    pth = dparsed.get("PTH")
    near_cu = []
    for ref, x, y in TOOLING_HOLES:
        if pth and any(math.hypot(hx - x, hy - y) <= TOOLING_CLEAR / 2 for (n, hx, hy) in pth["hits"]):
            det.append("%s: a plated hole inside its %.1f mm disc" % (ref, TOOLING_CLEAR))
        for layer in ("F.Cu", "B.Cu"):
            if layer not in parsed:
                det.append("%s missing" % layer)
                continue
            d = 99.0
            for o in parsed[layer]["objs"]:
                if o.pol != "D":
                    continue
                if obj_contains(o, x, y):
                    d = 0.0
                    break
                d = min(d, min((pt_seg_dist(x, y, *sg) - r for sg, r in obj_cores(o)), default=99.0))
            near_cu.append(d)
            if d < TOOLING_CLEAR / 2 - 0.001:
                det.append("%s: %s copper %.3f mm from its centre (the disc is %.2f mm in radius)" % (layer, ref, d, TOOLING_CLEAR / 2))
        for layer in ("F.Mask", "B.Mask"):
            fl = [o for o in fidx[layer].near(x, y, POS_TOL) if o.pol == "D"] if layer in fidx else []
            ring = ring_width(fl, ("round", x, y, TOOLING_DRILL)) if fl else -1.0
            if abs(ring - TOOLING_MASK) > 0.002:
                det.append("%s: %s opening is %s, expected %.3f mm past the hole" % (
                    layer, ref, "%.3f mm past the hole" % ring if ring >= 0 else "missing or smaller than the hole", TOOLING_MASK))
    rep.add("tooling_holes", not det and len(mine) == 3, "%d of 3 tooling holes: non-plated, %.3f mm, mask opening %.3f mm; "
            "nearest copper to a centre %.3f mm (needs %.2f)" % (len(mine), TOOLING_DRILL, TOOLING_DRILL + 2 * TOOLING_MASK,
                                                             min(near_cu) if near_cu else -1, TOOLING_CLEAR / 2), det)

    # ---- no via near a factory-soldered pad --------------------------------------------------------------------
    # measured in the exported files: via copper = the ViaPad flashes, pads = the flashes that name a pad of an SMD part
    det = []
    smd_refs = {f["ref"] for f in facts["footprints"] if f["smd"]}
    drl = dparsed.get("PTH")
    via_hits = [(x, y) for (n, x, y) in drl["hits"] if "ViaDrill" in (drl["tools"][n]["attr"] or "")] if drl else []
    if not via_hits:
        det.append("no via holes in the PTH file")
    n_pads, least, n_flash = 0, 99.0, []
    want_pads = sum(1 for p in facts["pads"] if p["ref"] in smd_refs and "F.Cu" in p["layers"])
    for layer in ("F.Cu", "B.Cu"):
        if layer not in parsed:
            det.append("%s missing" % layer)
            continue
        flashes = [o for o in parsed[layer]["objs"] if o.kind == "F" and o.pol == "D"]
        vias = [o for o in flashes if o.ta.get(".AperFunction") == "ViaPad"]
        n_flash.append(len(vias))
        vix = PointIndex(0.5)
        for o in vias:
            vix.add(o.x, o.y, o)
        for x, y in via_hits:
            if not vix.near(x, y, POS_TOL):
                det.append("%s: via hole at %s has no via pad flash, so it cannot be measured" % (layer, fmt(x, y)))
        pads = [o for o in flashes if o.to.get(".P", "").split(",")[0] in smd_refs]
        if layer == "F.Cu":
            n_pads = len(pads)
            if len(pads) < want_pads or {o.to[".P"].split(",")[0] for o in pads} != smd_refs:
                det.append("F.Cu: %d pad flashes of %d parts found; the board has %d pads of %d SMD parts" % (
                    len(pads), len({o.to[".P"].split(",")[0] for o in pads}), want_pads, len(smd_refs)))
        for pad in pads:
            cores = obj_cores(pad)
            reach = max(math.hypot(sg[k] - pad.x, sg[k + 1] - pad.y) + r for sg, r in cores for k in (0, 2))
            for v in vias:
                rv = v.ap.circle_d / 2
                if math.hypot(v.x - pad.x, v.y - pad.y) > reach + rv + 0.5:
                    continue
                d = 0.0 if obj_contains(pad, v.x, v.y) else min(pt_seg_dist(v.x, v.y, *sg) - r for sg, r in cores)
                gap = d - rv
                least = min(least, gap)
                if gap < VIA_PAD_GAP - 0.0005:
                    det.append("%s: via at %s (%s) is %.3f mm from pad %s (%s)" % (
                        layer, fmt(v.x, v.y), v.to.get(".N", ""), gap, pad.to[".P"], "centre on the pad" if d <= 0 else
                        "overlaps" if gap < 0 else "too close"))
    rep.add("via_pad_gap", not det, "%d vias checked (%s via pads on F.Cu/B.Cu) against %d pad copper flashes of %d "
            "factory-soldered parts: nearest %.3f mm (needs %.2f)" % (len(via_hits), "/".join(map(str, n_flash)), n_pads,
                                                                len(smd_refs), least, VIA_PAD_GAP), det)

    # ---- one coordinate origin --------------------------------------------------------------------------------
    # Measured per file, not borrowed from the other checks: each file's features are paired with the nearest
    # feature they must sit on (within 2 mm), and the median offset of those pairs must be 0 within POS_TOL.
    # A missing or extra feature does not move the median; a shifted or scaled file does.
    det, ok = [], True
    summ = []
    sc = set(g["tf"].get(".SameCoordinates") for g in parsed.values())
    if len(sc) != 1 or None in sc:
        det.append("X2 SameCoordinates differs or is missing across the Gerbers: %s" % sc)
        ok = False

    def ref_index(pts):
        ix = PointIndex(2.0)
        for (x, y) in pts:
            ix.add(x, y, (x, y))
        return ix

    def median(v):
        v = sorted(v)
        n = len(v)
        return (v[n // 2] + v[(n - 1) // 2]) / 2 if n else 0.0

    def offset(label, pts, ix):
        nonlocal ok
        dxs, dys = [], []
        for (x, y) in pts:
            near = ix.near(x, y, 2.0)
            if near:
                rx, ry = min(near, key=lambda q: math.hypot(q[0] - x, q[1] - y))
                dxs.append(x - rx)
                dys.append(y - ry)
        if not pts:
            det.append("%s: nothing to line up" % label)
            ok = False
            return
        mx, my = median(dxs), median(dys)
        frac = len(dxs) / len(pts)
        summ.append("%s %+.3f/%+.3f" % (label, mx + 0.0, my + 0.0))
        if frac < 0.5:
            det.append("%s: only %d of %d features lie within 2 mm of where they belong (moved or scaled?)" % (label, len(dxs), len(pts)))
            ok = False
        elif math.hypot(mx, my) > POS_TOL:
            det.append("%s is offset by %+.3f, %+.3f mm" % (label, mx, my))
            ok = False

    if loops:
        xs = [p[0] for lp in loops for p in lp]
        ys = [p[1] for lp in loops for p in lp]
        summ.append("Edge.Cuts corner %s" % fmt(min(xs), min(ys)))
        if math.hypot(min(xs), min(ys)) > POS_TOL:
            det.append("Edge.Cuts top-left corner at %s, not (0, 0)" % fmt(min(xs), min(ys)))
            ok = False
    else:
        det.append("no outline")
        ok = False
    place_ix = ref_index([(e["x"], e["y"]) for e in exp])
    for key in ("PTH", "NPTH"):
        d = dparsed.get(key)
        if d is None:
            det.append("%s drill missing" % key)
            ok = False
            continue
        pts = [(x, y) for (t, x, y) in d["hits"] if "ViaDrill" not in (d["tools"][t]["attr"] or "")]
        pts += [((p[0][0] + p[-1][0]) / 2, (p[0][1] + p[-1][1]) / 2) for (t, p) in d["slots"]]
        offset(key, pts, place_ix)
    hole_ix = ref_index([(h["x"], h["y"]) for h in holes] + [(s_["x"], s_["y"]) for s_ in smd_pins])
    for layer in ("F.Cu", "B.Cu", "F.Mask", "B.Mask"):
        if layer not in parsed:
            det.append("%s missing" % layer)
            ok = False
            continue
        offset(layer, [(o.x, o.y) for o in parsed[layer]["objs"] if o.kind == "F" and o.pol == "D"], hole_ix)
    # silk: KiCad subtracts the mask openings from the silk as clear flashes; they must sit on the mask's openings
    for silk, mask in (("F.Silkscreen", "F.Mask"), ("B.Silkscreen", "B.Mask")):
        if silk not in parsed or mask not in parsed:
            det.append("%s or %s missing" % (silk, mask))
            ok = False
            continue
        clear = [(o.x, o.y) for o in parsed[silk]["objs"] if o.kind == "F" and o.pol == "C"]
        if not clear:
            det.append("%s has no subtracted mask openings to line up with (exported without --subtract-soldermask?)" % silk)
            ok = False
            continue
        offset(silk, clear, ref_index([(o.x, o.y) for o in parsed[mask]["objs"] if o.kind == "F"]))
    rep.add("origin", ok, "every file in placement.json's frame (x right, y = -file Y, board corner at 0,0); median "
            "offset x/y in mm: " + ", ".join(summ), det)

    if svg_dir:
        render_all(svg_dir, parsed, dparsed, loops, W, H)
    return rep, parsed


# ----------------------------------------------------------------------------------------------------------------
# pictures, drawn from what was parsed (not from the board)
# ----------------------------------------------------------------------------------------------------------------

def _f(v):
    return ("%.4f" % v).rstrip("0").rstrip(".")


def svg_shape(sh, color):
    k = sh[0]
    if k == "c":
        return '<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (_f(sh[1]), _f(sh[2]), _f(sh[3]), color)
    if k == "s":
        return '<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (
            _f(sh[1]), _f(sh[2]), _f(sh[3]), _f(sh[4]), color, _f(2 * sh[5]))
    return '<polygon points="%s" fill="%s"/>' % (" ".join("%s,%s" % (_f(x), _f(y)) for x, y in sh[1]), color)


def svg_objs(objs, color, bg, flash_color=None):
    out = []
    for o in objs:
        col = color if o.pol == "D" else bg
        if o.kind == "F":
            if flash_color and o.pol == "D":
                col = flash_color
            for e, s in flash_shapes(o):
                out.append(svg_shape(s, col if e == 1 else bg))
        elif o.kind == "D":
            out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" '
                       'stroke-linejoin="round"/>' % (" ".join("%s,%s" % (_f(x), _f(y)) for x, y in o.pts), col, _f(o.w)))
        else:
            d = " ".join("M" + " L".join("%s,%s" % (_f(x), _f(y)) for x, y in ct) + " Z" for ct in o.contours)
            out.append('<path d="%s" fill="%s" fill-rule="nonzero"/>' % (d, col))
    return out


def svg_doc(body, W, H, title, bg):
    m = 4
    px = 8
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="%s %s %s %s">\n'
            '<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>\n'
            '<text x="%s" y="%s" font-family="Helvetica,Arial" font-size="2.2" fill="#bbbbbb">%s</text>\n%s\n</svg>\n'
            % ((W + 2 * m) * px, (H + 2 * m + 4) * px, -m, -m - 4, W + 2 * m, H + 2 * m + 4,
               -m, -m - 4, W + 2 * m, H + 2 * m + 4, bg, -m + 1, -m - 1.2, title, "\n".join(body)))


def render_all(svg_dir, parsed, dparsed, loops, W, H):
    os.makedirs(svg_dir, exist_ok=True)
    bg = "#161616"
    outline = []
    for lp in loops:
        outline.append('<polygon points="%s" fill="none" stroke="#e8d44d" stroke-width="0.15"/>'
                       % " ".join("%s,%s" % (_f(x), _f(y)) for x, y in lp))
    colors = {"F.Cu": "#d0503c", "B.Cu": "#4a7fd6", "F.Mask": "#3cbf6e", "B.Mask": "#3cbf6e",
              "F.Silkscreen": "#f2f2f2", "B.Silkscreen": "#f2f2f2", "Edge.Cuts": "#e8d44d", "F.Paste": "#b0b0b0"}
    notes = {"F.Mask": "openings in the solder mask (negative layer)", "B.Mask": "openings in the solder mask (negative layer), seen from the top",
             "B.Cu": "seen from the top (not mirrored)", "B.Silkscreen": "seen from the top (not mirrored)"}
    flash_colors = {"F.Cu": "#f08a6e", "B.Cu": "#8fb8f5"}
    for layer, g in parsed.items():
        body = svg_objs(g["objs"], colors[layer], bg, flash_colors.get(layer)) + ([] if layer == "Edge.Cuts" else outline)
        title = "%s as exported%s: drawn by check_fab.py from the Gerber" % (layer, (", " + notes[layer]) if layer in notes else "")
        with open(os.path.join(svg_dir, layer.replace(".", "_") + ".svg"), "w") as f:
            f.write(svg_doc(body, W, H, title, bg))
    # drills
    body = list(outline)
    for key, col in (("PTH", "#d0a03c"), ("NPTH", "#55c8e6")):
        d = dparsed.get(key)
        if not d:
            continue
        for (t, x, y) in d["hits"]:
            body.append('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (_f(x), _f(y), _f(d["tools"][t]["dia"] / 2), col))
        for (t, path) in d["slots"]:
            body.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (
                " ".join("%s,%s" % (_f(x), _f(y)) for x, y in path), "#ff5577", _f(d["tools"][t]["dia"])))
    with open(os.path.join(svg_dir, "Drills.svg"), "w") as f:
        f.write(svg_doc(body, W, H, "Drill files as exported: plated (orange), non-plated (blue), routed slots (pink)", bg))
    # composites
    for side, cu, mask, silk in (("top", "F.Cu", "F.Mask", "F.Silkscreen"), ("bottom", "B.Cu", "B.Mask", "B.Silkscreen")):
        if not all(k in parsed for k in (cu, mask, silk)):
            continue
        body = ['<g opacity="0.9">'] + svg_objs(parsed[cu]["objs"], colors[cu], bg) + ["</g>"]
        body += ['<g opacity="0.55">'] + svg_objs(parsed[mask]["objs"], "#f0e68c", bg) + ["</g>"]
        body += svg_objs([o for o in parsed[silk]["objs"] if o.pol == "D"], "#ffffff", bg)
        for key in ("PTH", "NPTH"):
            d = dparsed.get(key)
            if not d:
                continue
            for (t, x, y) in d["hits"]:
                body.append('<circle cx="%s" cy="%s" r="%s" fill="#000"/>' % (_f(x), _f(y), _f(d["tools"][t]["dia"] / 2)))
            for (t, path) in d["slots"]:
                body.append('<polyline points="%s" fill="none" stroke="#000" stroke-width="%s" stroke-linecap="round"/>' % (
                    " ".join("%s,%s" % (_f(x), _f(y)) for x, y in path), _f(d["tools"][t]["dia"])))
        body += outline
        title = ("%s side%s: %s, mask openings (pale), silkscreen, holes (black)"
                 % (side.capitalize(), " seen from the top" if side == "bottom" else "", cu))
        with open(os.path.join(svg_dir, "composite_%s.svg" % side), "w") as f:
            f.write(svg_doc(body, W, H, title, bg))


# ----------------------------------------------------------------------------------------------------------------

# ----------------------------------------------------------------------------------------------------------------
# B.6 assembly checks: CPL, BOM, paste, board hash
# ----------------------------------------------------------------------------------------------------------------

def lcsc_15b(path):
    """{ref: (C number, package text)} from decisions.md section 15b, read independently of make_assembly.py."""
    text = open(path, encoding="utf-8").read()
    text = text[text.index("**SMD parts, rev 3"):]
    out = {}
    for row in re.findall(r"^\|([^|]+)\|[^|]+\|([^|]+)\|\s*(C\d+)\s*\|", text[:text.index("No SMD part is flagged")], re.M):
        refs = re.sub(r"\(.*?\)", " ", row[0])
        for m in re.finditer(r"([A-Z]+)(\d+)(?:\s*[\u2013-]\s*[A-Z]+(\d+))?", refs):
            for n in range(int(m.group(2)), int(m.group(3) or m.group(2)) + 1):
                out["%s%d" % (m.group(1), n)] = (row[2], row[1].strip())
    return out


def check_assembly(rep, zip_path, facts, parsed, board_path, decisions):
    folder = os.path.dirname(os.path.abspath(zip_path))
    stem = os.path.basename(zip_path)[:-len("-fab.zip")]
    fps = {f["ref"]: f for f in facts["footprints"]}
    want = {r for r, f in fps.items() if f["smd"] and not f["exclude_from_pos"] and not f["dnp"]}
    pads = {}
    for p in facts["pads"]:
        if p["ref"] in want:
            pads.setdefault(p["ref"], []).append(p)

    def read(name):
        with open(os.path.join(folder, name), newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    # CPL
    det = []
    try:
        cpl = read(stem + "-cpl.csv")
        refs = [r["Designator"] for r in cpl]
        for r in sorted(set(x for x in refs if refs.count(x) > 1)):
            det.append("%s is in the CPL twice" % r)
        for r in sorted(set(refs) - want):
            f = fps.get(r)
            det.append("%s is in the CPL but is %s" % (r, "not on the board" if not f else "a through-hole part" if f["through_hole"]
                                                      else "not an SMD part for assembly"))
        for r in sorted(want - set(refs)):
            det.append("SMD part %s is missing from the CPL" % r)
        for row in cpl:
            r = row["Designator"]
            if r not in want:
                continue
            f = fps[r]
            bb = [p["bbox"] for p in pads[r] if "F.Cu" in p["layers"]]
            cx = (min(b[0] for b in bb) + max(b[2] for b in bb)) / 2
            cy = (min(b[1] for b in bb) + max(b[3] for b in bb)) / 2
            x, y = float(row["Mid X"]), float(row["Mid Y"])
            if abs(x - cx) > 0.06 or abs(y + cy) > 0.06:
                det.append("%s: CPL position (%.3f, %.3f), middle of its pads (%.3f, %.3f)" % (r, x, y, cx, -cy))
            if row["Layer"] != "Top" or f["bottom"]:
                det.append("%s: layer %s" % (r, row["Layer"]))
            d = (float(row["Rotation"]) - f["rotation"]) % 360
            if min(d, 360 - d) > 0.01:
                det.append("%s: rotation %s, board %g" % (r, row["Rotation"], f["rotation"]))
        rep.add("cpl", not det and len(refs) == len(want), "%d CPL rows; the board has %d top-side SMD parts to assemble; "
                "positions = middle of pads, rotations = KiCad's (NOT CONFIRMED in JLCPCB's preview)" % (len(cpl), len(want)), det)
    except (OSError, KeyError, ValueError) as e:
        rep.add("cpl", False, "cannot read the CPL: %s" % e)

    # BOM
    det = []
    try:
        table = lcsc_15b(decisions)
        bom = read(stem + "-bom.csv")
        seen, codes, joints = [], [], 0
        for row in bom:
            refs = [x for x in row["Designator"].split(",") if x]
            code = row["JLCPCB Part #"]
            codes.append(code)
            seen += refs
            if int(row["Quantity"]) != len(refs):
                det.append("line %s: Quantity %s but %d designators" % (code, row["Quantity"], len(refs)))
            for r in refs:
                if r not in want:
                    det.append("%s is in the BOM but is not an SMD part for assembly" % r)
                    continue
                if r not in table:
                    det.append("%s has no LCSC number in 15b" % r)
                    continue
                if table[r][0] != code:
                    det.append("%s: LCSC %s, decisions.md 15b says %s" % (r, code, table[r][0]))
                name = fps[r]["footprint"].split(":")[-1]
                if row["Footprint"] != name:
                    det.append("%s: BOM footprint %s, board %s" % (r, row["Footprint"], name))
                pk = re.sub(r"[^0-9A-Z]", "", table[r][1].upper())
                alias = {"SMB": "DSMB", "TO2633": "TO2633", "SO8FL": "SO8FL"}.get(pk, pk)
                if alias not in re.sub(r"[^0-9A-Z]", "", name.upper()):
                    det.append("%s: 15b package %s does not match footprint %s" % (r, table[r][1], name))
                joints += sum(1 for p in pads[r] if "F.Cu" in p["layers"])
        for r in sorted(set(x for x in seen if seen.count(x) > 1)):
            det.append("%s is in the BOM twice" % r)
        for r in sorted(want - set(seen)):
            det.append("SMD part %s is missing from the BOM" % r)
        for c in sorted(set(x for x in codes if codes.count(x) > 1)):
            det.append("LCSC %s is on two BOM lines" % c)
        rep.add("bom", not det, "%d lines, %d parts, %d solder joints (copper pads); LCSC numbers as decisions.md 15b"
                % (len(bom), len(seen), joints), det)
    except (OSError, KeyError, ValueError) as e:
        rep.add("bom", False, "cannot read the BOM: %s" % e)

    # paste
    det = []
    g = parsed.get("F.Paste")
    if g is None:
        rep.add("paste", False, "no F.Paste layer")
    else:
        boxes = [(p, p["bbox"]) for r in want for p in pads[r]]
        hit = set()
        for o in g["objs"]:
            cores = obj_cores(o)
            xs = [v for (s, rad) in cores for v in (s[0] - rad, s[2] - rad, s[0] + rad, s[2] + rad)]
            ys = [v for (s, rad) in cores for v in (s[1] - rad, s[3] - rad, s[1] + rad, s[3] + rad)]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            inside = [p for p, b in boxes if x0 >= b[0] - 0.02 and y0 >= b[1] - 0.02 and x1 <= b[2] + 0.02 and y1 <= b[3] + 0.02]
            if not inside:
                det.append("paste at %s is on no pad of an assembled part" % fmt((x0 + x1) / 2, (y0 + y1) / 2))
            for p in inside:
                hit.add(id(p))
        for r in sorted(want):
            bare = [p["number"] for p in pads[r] if "F.Cu" in p["layers"] and id(p) not in hit]
            if bare:
                det.append("%s: no paste on pad %s" % (r, ",".join(bare)))
        mask = parsed.get("F.Mask")
        for r in sorted(want):
            for p in pads[r]:
                if "F.Cu" in p["layers"] and not (mask and any(obj_contains(o, p["x"], p["y"]) for o in mask["objs"])):
                    det.append("%s pad %s: no F.Mask opening at its centre" % (r, p["number"]))
        rep.add("paste", not det, "%d paste openings, all on pads of assembled parts; every pad of every assembled part has paste and a mask opening"
                % len(g["objs"]), det)

    # board hash
    det = []
    try:
        man = json.load(open(os.path.join(folder, "manifest.json")))
        sha = lambda p: hashlib.sha1(open(p, "rb").read()).hexdigest()
        if sha(board_path) != man["board_sha1"]:
            det.append("the board is sha1 %s, the files were made from %s" % (sha(board_path)[:16], man["board_sha1"][:16]))
        if sha(zip_path) != man["zip_sha1"]:
            det.append("the zip is not the one in manifest.json")
        with zipfile.ZipFile(zip_path) as z:
            got = {n: hashlib.sha1(z.read(n)).hexdigest() for n in z.namelist()}
        for n in sorted(set(got) | set(man["members"])):
            if got.get(n) != man["members"].get(n):
                det.append("zip member %s differs from the manifest" % n)
        for n, h in man["assembly"].items():
            if sha(os.path.join(folder, n)) != h:
                det.append("%s differs from the manifest" % n)
        rep.add("board_hash", not det, "zip, its %d members, BOM and CPL are the ones made from board sha1 %s..."
                % (len(got), man["board_sha1"][:16]), det)
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as e:
        rep.add("board_hash", False, "cannot check: %s" % e)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("zip")
    ap.add_argument("--facts", help="board_facts.json (default: beside the zip)")
    ap.add_argument("--placement", default=DEFAULT_PLACEMENT)
    ap.add_argument("--board", required=True, help="the board the files must come from")
    ap.add_argument("--decisions", default=os.path.normpath(os.path.join(HERE, "..", "..", "design", "decisions.md")))
    ap.add_argument("--svg", help="write SVG pictures of every layer here")
    ap.add_argument("--report", help="also write the report to this text file")
    ap.add_argument("--json", help="write the results as JSON here")
    a = ap.parse_args(argv)
    facts_path = a.facts or os.path.join(os.path.dirname(os.path.abspath(a.zip)), "board_facts.json")
    try:
        facts = json.load(open(facts_path))
        placement = json.load(open(a.placement))
    except (OSError, ValueError) as e:
        print("check_fab: cannot read inputs: %s" % e)
        return 2
    rep, parsed = run_checks(a.zip, facts, placement, a.svg)
    check_assembly(rep, a.zip, facts, parsed, a.board, a.decisions)
    head = ("check_fab.py on %s\n  board: %s (sha256 %s...)\n  placement: %s\n" % (
        os.path.abspath(a.zip), facts.get("source_board"), facts.get("source_sha256", "")[:12], os.path.abspath(a.placement)))
    txt = head + "\n" + rep.text()
    print(txt)
    if a.report:
        with open(a.report, "w") as f:
            f.write(txt + "\n")
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"ok": rep.ok, "zip": os.path.abspath(a.zip), "board": facts.get("source_board"),
                       "checks": rep.checks}, f, indent=1)
    return 0 if rep.ok else 1


if __name__ == "__main__":
    sys.exit(main())
