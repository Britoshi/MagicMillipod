"""Checks for the B.6 printed case.  ONE COMMAND:

    python3 -I b6/tests/case/run_checks.py            (it starts Blender by itself)

Options: --case DIR, --placement FILE, --only 1,2,..  Exit 0 only if every check passes.
Planted faults: python3 -I b6/tests/case/mutants.py

Everything is measured on tray.stl and lid.stl read back from disk.  The case is put together as a person would:
the board rests on the posts, the lid on the tray.  The figures below are typed here a SECOND time on purpose and
nothing is taken from the generator or its manifest.  Frame: X = board x, Y = -board y, z up from the board top."""
import json
import math
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
B6 = os.path.dirname(os.path.dirname(HERE))
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")

try:
    import bpy
except ImportError:
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    os.execv(BLENDER, [BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python",
                       os.path.abspath(__file__), "--"] + sys.argv[1:])

import numpy as np                      # noqa: E402  (Blender's own numpy)
sys.path.insert(0, HERE)
import meshlib as ml                    # noqa: E402

T = 1.6                                  # board
MEGA_GAP, MEGA_T = 11.04, 1.6            # parts_mechanical 22 (derived); Mega PCB
MEGA_TOP = -T - MEGA_GAP
MEGA_BOT = MEGA_TOP - MEGA_T
MEGA_HOLES = [(13.97, 2.54), (15.24, 50.80), (90.17, 50.80)]        # FACTS 5, the ones with no standoff, y up
# jack: axis above the board, plug body diameter allowed
JACK = {"J1": (5.0, 11.0), "J2": (5.1, 11.0), "J7": (5.1, 11.0), "J3": (5.1, 11.0), "J12": (4.7, 8.5)}
SIDE = {"J1": "S", "J2": "S", "J7": "S", "J3": "S", "J12": "S", "J4": "N", "J5": "N", "J6": "N", "J8": "N", "J11": "N",
        "U2-USB": "W", "MEGA-USB": "W"}
NAMES = {"J1": "SETUP 9V", "J2": "UV 12V IN", "J7": "UV OUT 12V", "J3": "FRIDGE 24V IN", "J12": "FRIDGE OUT 24V",
         "J4": "BUTTON + RING 3", "J5": "RING 1", "J6": "RING 2", "J8": "STAFF BTN CABLE", "J11": "SPEAKER",
         "U2-USB": "SOUND USB", "MEGA-USB": "MEGA USB", "SW1": "STAFF", "LED1": "PWR"}
SILK_REFS = ["J1", "J2", "J7", "J3", "J12", "J4", "J5", "J6", "J8", "J11"]
HOT = ["Q3", "Q4", "Q5", "D4", "XF2", "C15", "C16", "C17", "C18", "J1", "J2", "J7", "J3", "J12", "U11"]
CAP, DEPTH, HEADROOM = 3.2, 0.6, 2.0


class Report:
    def __init__(self):
        self.fail = []
        self.n = 0

    def check(self, cid, what, ok, detail=""):
        self.n += 1
        print("%s %-4s %s | %s" % ("PASS" if ok else "FAIL", cid, what, detail))
        if not ok:
            self.fail.append(cid)


def box(x0, x1, by0, by1, z0, z1):
    """Box from BOARD coordinates."""
    return ml.box_tris(x0, x1, -by1, -by0, z0, z1)


class Part:
    def __init__(self, tris):
        self.tris = tris
        self.V, self.F = ml.weld(tris)
        self.tree = ml.make_tree(self.V, self.F)

    def hits(self, x, by, z, d):
        return ml.all_hits(self.tree, (x, -by, z), d)


class Ctx:
    def __init__(self, case_dir, placement):
        with open(placement) as f:
            self.pl = json.load(f)
        self.parts = {p["ref"]: p for p in self.pl["parts"]}
        tray, _ = ml.read_stl(os.path.join(case_dir, "tray.stl"))
        lid, _ = ml.read_stl(os.path.join(case_dir, "lid.stl"))
        self.raw = {"tray": tray, "lid": lid}
        # seat the board on the post under H2, the lid on the tray
        raw = Part(tray)
        h = self.parts["H2"]
        d = raw.hits(h["x"] + 2.4, h["y"], 500.0, (0, 0, -1))
        post_top_raw = 500.0 - d[0]
        tray = tray - np.array([0, 0, post_top_raw + T])
        lid = lid * np.array([1, -1, -1])
        lid = lid[:, [0, 2, 1]] if ml.signed_volume(lid) < 0 else lid
        lid = lid + np.array([0, 0, tray[:, :, 2].max() - lid[:, :, 2].min()])
        self.tray, self.lid = Part(tray), Part(lid)
        self.lid_top = lid[:, :, 2].max()
        self.floor_bot = tray[:, :, 2].min()


def check_mesh(c, R):
    for key, p in (("tray", c.tray), ("lid", c.lid)):
        t = ml.topology(p.V, p.F)
        vol = ml.signed_volume(c.raw[key])
        ok = t["edges_not_2"] == 0 and t["misoriented_edges"] == 0 and t["components"] == 1 and t["bad_vertex_fans"] == 0 and vol > 0
        R.check("1." + ("1" if key == "tray" else "2"), "%s is one closed solid" % key, ok,
                "edges not 2: %d, pieces %d, bad vertices %d, volume %.0f mm3" % (t["edges_not_2"], t["components"], t["bad_vertex_fans"], vol))


def check_seating(c, R):
    bad, floor = [], []
    for ref in ("H1", "H2", "H3", "H4"):
        h = c.parts[ref]
        for dx in (-2.4, 2.4):
            d = c.tray.hits(h["x"] + dx, h["y"], 0.5, (0, 0, -1))
            if not d or abs((0.5 - d[0]) + T) > 0.05:
                bad.append("%s: no post top under the board" % ref)
        d = c.tray.hits(h["x"], h["y"], 0.5, (0, 0, -1))
        if not d or (0.5 - d[0]) > -T - 6.0:
            bad.append("%s: pilot hole shallower than 6" % ref)
        floor.append(0.5 - c.tray.hits(h["x"] + (6.0 if h["x"] < 75 else -6.0), h["y"], 0.5, (0, 0, -1))[0])
    R.check("2.1", "posts carry the board at H1-H4, pilot holes open", not bad, "; ".join(bad) or "4 posts, tops 1.60 below the board top")
    gap = MEGA_BOT - max(floor)
    R.check("2.2", "4.5 to 5.5 mm under the Mega for its leads and screw heads", 4.5 <= gap <= 5.5, "%.2f mm" % gap)
    bad, got = [], []
    for mx, my in MEGA_HOLES:
        x, by = mx - 12.5, c.pl["Y_OFF"] - my
        d = c.tray.hits(x + 2.2, by, MEGA_TOP, (0, 0, -1))
        e = c.tray.hits(x, by, MEGA_TOP, (0, 0, -1))
        if not d or not e:
            bad.append("nothing under Mega hole (%.1f, %.1f)" % (mx, my))
            continue
        under, peg = MEGA_BOT - (MEGA_TOP - d[0]), (MEGA_TOP - e[0]) - MEGA_BOT
        got.append("pad %.2f under, peg %.2f into" % (under, peg))
        if not (0.2 <= under <= 0.8 and 0.8 <= peg <= MEGA_T):
            bad.append("Mega hole (%.1f, %.1f): pad %.2f below, peg %.2f into" % (mx, my, under, peg))
    R.check("2.3", "pads and pegs under the three free Mega holes", not bad, "; ".join(bad or got))
    bad = []
    out = []
    lt = c.lid_top
    V = c.lid.V
    for sx in (0, 1):
        for sy in (0, 1):
            x = V[:, 0].min() + 5.5 if sx == 0 else V[:, 0].max() - 5.5
            y = V[:, 1].min() + 5.5 if sy == 0 else V[:, 1].max() - 5.5
            through = ml.all_hits(c.lid.tree, (x, y, lt + 5), (0, 0, -1))
            seat = ml.all_hits(c.lid.tree, (x + 2.4, y, lt + 5), (0, 0, -1))
            pilot = ml.all_hits(c.tray.tree, (x, y, 5), (0, 0, -1))
            zs = lt + 5 - seat[0] if seat else None
            if through or zs is None or not pilot or (5 - pilot[0]) > -7.5 or not (6.0 <= 12.0 - zs <= (-(5 - pilot[0]))):
                bad.append("column at (%.1f, %.1f): through=%s seat z=%s" % (x, y, not through, zs))
            else:
                out.append("seat %.2f" % zs)
    R.check("2.4", "4 lid screws: clear hole, M3 x 12 reaches 6 mm or more into an open pilot", not bad, "; ".join(bad or out))


def mock(c, grow_up=0.0):
    """(name, triangles) of everything inside the case.  Parts grown 0.4; Mega sockets 1.0."""
    pl, g = c.pl, 0.4
    W, H = pl["board"]["width"], pl["board"]["height"]
    out = [("board", box(-0.3, W + 0.3, -0.3, H + 0.3, -T + 0.01, -0.01))]
    for p in pl["parts"]:
        ref = p["ref"]
        if ref.startswith("H") or not p.get("body"):
            continue
        x0, y0, x1, y1 = p["body"]
        if p["height"] > 0:
            z0 = MEGA_GAP if ref == "U2" else 0.0          # sound board: on its sockets, its parts up to 'height'
            out.append((ref, box(x0 - g, x1 + g, y0 - g, y1 + g, z0 - 0.01 if ref == "U2" else 0.0, p["height"] + g + grow_up)))
            if ref == "U2":
                out.append(("U2 sockets", box(x0 + 6, x1 - 6, y0, y1, 0.0, MEGA_GAP)))
        if p.get("through_hole") and not re.match(r"J1[3-9]$", ref):
            for q in p["pins"]:
                out.append((ref + " lead", box(q["x"] - 0.8, q["x"] + 0.8, q["y"] - 0.8, q["y"] + 0.8, -T - 3.5, -T)))
    for ref in ("H9", "H10", "H12"):
        h = c.parts[ref]
        out.append((ref + " standoff", ml.cyl_tris(h["x"], -h["y"], 3.2, MEGA_TOP, -T, 24)))
        out.append((ref + " screw head", ml.cyl_tris(h["x"], -h["y"], 3.0, MEGA_BOT - 2.5, MEGA_BOT, 24)))
    for ref in ("H5", "H6", "H7", "H8"):
        h = c.parts[ref]
        out.append((ref + " standoff", ml.cyl_tris(h["x"], -h["y"], 2.9, 0.0, MEGA_GAP, 24)))
    off = pl["Y_OFF"]
    # Mega slab, outline 101.6 x 53.3 grown 0.5, with its three free holes (the pegs go there)
    slab = box(-13.0, 89.6, off - 53.8, off + 0.5, MEGA_BOT, MEGA_TOP)
    ob = ml._obj(slab)
    for mx, my in MEGA_HOLES:
        h = ml._obj(ml.cyl_tris(mx - 12.5, -(off - my), 1.6, MEGA_BOT - 1, MEGA_TOP + 1, 24))
        m = ob.modifiers.new("h", "BOOLEAN")
        m.operation, m.object, m.solver = "DIFFERENCE", h, "EXACT"
        h.hide_viewport = True
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.calc_loop_triangles()
    out.append(("Mega board", np.array([[me.vertices[i].co[:] for i in t.vertices] for t in me.loop_triangles], dtype=float)))
    out.append(("Mega USB-B socket", box(-19.5, -2.5, off - 44.5, off - 31.0, MEGA_TOP, MEGA_TOP + 11.0)))
    out.append(("Mega DC jack", box(-16.5, -1.5, off - 13.0, off - 2.0, MEGA_TOP, MEGA_TOP + 11.0)))
    return out


def vol(a, part):
    lo, hi = a.reshape(-1, 3).min(axis=0), a.reshape(-1, 3).max(axis=0)
    tlo, thi = part.tris.min(axis=1), part.tris.max(axis=1)
    return ml.intersection_volume(a, part.tris)[0] if (np.all(tlo <= hi, axis=1) & np.all(thi >= lo, axis=1)).any() \
        or ml.inside(part.tree, tuple((lo + hi) / 2)) else 0.0


def check_fit(c, R):
    for cid, key, part in (("3.1", "tray", c.tray), ("3.2", "lid", c.lid)):
        bad = [(n, v) for n, v in ((n, vol(t, part)) for n, t in mock(c)) if v > 0.5]
        R.check(cid, "board, parts, stack and Mega clear the %s" % key, not bad,
                "; ".join("%s %.1f mm3" % b for b in bad[:8]) or "no overlap")
    bad = []
    for n, t in mock(c, grow_up=HEADROOM):
        if not n.endswith(("lead", "standoff", "head")) and not n.startswith(("Mega", "board")) and vol(t, c.lid) > 0.5:
            bad.append(n)
    tallest = max(c.pl["parts"], key=lambda p: p["height"])
    R.check("3.3", "every part has %.1f mm or more under the lid" % HEADROOM, not bad,
            ", ".join(bad) or "tallest %s %.1f" % (tallest["ref"], tallest["height"]))
    v = ml.intersection_volume(c.tray.tris, c.lid.tris)[0]
    R.check("3.4", "tray and lid do not overlap", v < 0.5, "%.2f mm3" % v)


def place(c, ref):
    """(edge, centre along the edge) of the connector, from the board data."""
    if ref == "U2-USB":
        return "W", c.parts["U2"]["y"] + 10.16
    if ref == "MEGA-USB":
        return "W", c.pl["Y_OFF"] - 37.75
    b = c.parts[ref]["body"]
    return SIDE[ref], c.parts[ref]["x"] if ref in JACK else (b[0] + b[2]) / 2.0


def plugs(c):
    """ref -> (plug envelope from the connector to well outside, axis height, centre along the edge, allowed opening width)."""
    out = {}
    H = c.pl["board"]["height"]
    for ref in SIDE:
        e, a = place(c, ref)
        if ref in JACK:
            z, d = JACK[ref]
            out[ref] = (box(a - d / 2, a + d / 2, H + 0.1, H + 15, z - d / 2, z + d / 2), z, a, d + 2.0)
        elif ref == "J8":
            out[ref] = (box(a - 2, a + 2, -15, 0.0, 5.8, 9.8), 8.0, a, 9.0)
        elif e == "N":
            b = c.parts[ref]["body"]
            out[ref] = (box(b[0], b[2], -15, 0.0, 0.5, 12.5), 6.0, a, b[2] - b[0] + 3.0)
        elif ref == "U2-USB":
            z = MEGA_GAP + T + 1.1
            out[ref] = (box(-40, 0.6, a - 5.5, a + 5.5, z - 4.25, z + 4.25), z, a, 15.0)
        else:
            z = MEGA_TOP + 5.5
            out[ref] = (box(-40, -19.6, a - 6, a + 6, z - 5.5, z + 5.5), z, a, 18.0)
    return out


def check_openings(c, R):
    bad = []
    for ref in SILK_REFS[:5]:
        h = c.parts[ref]
        txt = c.pcb
        if not re.search(r'\(at %s %s[ )]' % (re.escape("%g" % h["x"]), re.escape("%g" % h["y"])), txt):
            bad.append(ref)
    R.check("4.0", "jack positions agree with the board file", not bad, ", ".join(bad) or "J1 J2 J7 J3 J12")
    P = plugs(c)
    bad = []
    for ref, (tris, _z, _a, _w) in P.items():
        v = vol(tris, c.tray) + vol(tris, c.lid)
        if v > 0.5:
            bad.append("%s plug hits the case (%.0f mm3)" % (ref, v))
    R.check("4.1", "every plug and cable has a way through the wall", not bad, "; ".join(bad) or "%d openings" % len(P))
    bad, got = [], []
    o = c.tray.V
    for ref, (_t, z, a, wmax) in P.items():
        e = SIDE[ref]
        if ref in ("J4", "J5", "J6", "J11"):
            continue        # one long notch for the terminal row; 4.1 covers them
        x_mid = o[:, 0].min()
        # walk along the wall's mid-plane and find the free run that holds the connector
        walls = {"S": -(c.pl["board"]["height"] + 0.5 + 1.2), "N": 0.5 + 1.2, "W": -20.0 - 1.2}

        def free(s):
            p = (s, walls[e], z) if e != "W" else (walls[e], -s, z)
            return not (ml.inside(c.tray.tree, p) or ml.inside(c.lid.tree, p))
        if not free(a):
            bad.append("%s: wall right in front of it" % ref)
            continue
        lo = hi = a
        while free(lo - 0.1) and a - lo < 20:
            lo -= 0.1
        while free(hi + 0.1) and hi - a < 20:
            hi += 0.1
        off, w = (lo + hi) / 2 - a, hi - lo
        if ref in ("J3", "J12"):        # one notch for the pair: its outer edge is judged against its own jack
            edge = a - lo if ref == "J3" else hi - a
            half = JACK[ref][1] / 2
            got.append("%s outer edge %.2f past its plug" % (ref, edge - half))
            if not 0.2 <= edge - half <= 1.0:
                bad.append("%s: notch edge %.2f past its plug" % (ref, edge - half))
            continue
        got.append("%s %.1f wide, %.2f off" % (ref, w, off))
        if abs(off) > 0.6 or w > wmax:
            bad.append("%s: opening %.1f wide, centre %.2f off its connector" % (ref, w, off))
    R.check("4.2", "openings sit on their own connectors", not bad, "; ".join(bad or got))
    off = c.pl["Y_OFF"]
    holes = []
    for by in np.arange(off - 12.0, off - 3.0 + 0.01, 1.0):
        for z in np.arange(MEGA_TOP + 0.5, MEGA_TOP + 11.0, 1.0):
            if not (c.tray.hits(-17.0, by, z, (-1, 0, 0)) or c.lid.hits(-17.0, by, z, (-1, 0, 0))):
                holes.append((round(float(by), 1), round(float(z), 1)))
    R.check("4.3", "the Mega's own DC jack is covered by solid wall", not holes, "%d open rays %s" % (len(holes), holes[:3]))


# ----------------------------------------------------------------- labels
STEP = 0.1


def raster(tris2d):
    """Set of (i, j) grid cells whose centre lies in one of the flat triangles."""
    cells = set()
    for t in tris2d:
        (ax, ay), (bx, by), (cx, cy) = t
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-12:
            continue
        xs = np.arange(math.ceil(min(ax, bx, cx) / STEP - 0.5), math.floor(max(ax, bx, cx) / STEP - 0.5) + 1)
        ys = np.arange(math.ceil(min(ay, by, cy) / STEP - 0.5), math.floor(max(ay, by, cy) / STEP - 0.5) + 1)
        if not len(xs) or not len(ys):
            continue
        I, J = np.meshgrid(xs, ys)
        X, Y = (I + 0.5) * STEP, (J + 0.5) * STEP
        l1 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / d
        l2 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / d
        ok = (l1 >= -1e-9) & (l2 >= -1e-9) & (l1 + l2 <= 1 + 1e-9)
        cells.update(zip(I[ok].tolist(), J[ok].tolist()))
    return cells


def letters(tris2d):
    """Connected pieces (letter floors): list of (bbox, triangles)."""
    par = {}

    def f(k):
        while par.setdefault(k, k) != k:
            par[k] = par[par[k]]
            k = par[k]
        return k
    keys = [[(round(float(p[0]), 3), round(float(p[1]), 3)) for p in t] for t in tris2d]
    for k in keys:
        par[f(k[0])] = f(k[1])
        par[f(k[1])] = f(k[2])
    groups = {}
    for k, t in zip(keys, tris2d):
        groups.setdefault(f(k[0]), []).append(t)
    out = []
    for g in groups.values():
        a = np.array(g).reshape(-1, 2)
        out.append(((a[:, 0].min(), a[:, 0].max(), a[:, 1].min(), a[:, 1].max()), g))
    return out


def text_tris(text):
    """The checker's own lettering, reading +x, cap height CAP, as flat triangles."""
    def mesh(body, size):
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.size, cu.offset, cu.resolution_u = body, size, 0.012 * size, 6
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(ob, do_unlink=True)
        return me
    me = mesh("H", 1.0)
    ys = [v.co.y for v in me.vertices]
    me = mesh(text, CAP / (max(ys) - min(ys)))
    me.calc_loop_triangles()
    return [[(me.vertices[i].co.x, me.vertices[i].co.y) for i in t.vertices] for t in me.loop_triangles]


def at_origin(tris):
    a = np.array(tris, dtype=float)
    return (a - a.reshape(-1, 2).min(axis=0)).tolist() if len(a) else []


def likeness(found, template):
    """Intersection over union of two letter rasters after aligning their bounding boxes (+/- one cell)."""
    def norm(c):
        i0, j0 = min(i for i, _ in c), min(j for _, j in c)
        return {(i - i0, j - j0) for i, j in c}
    a, b = norm(found), norm(template)
    best = 0.0
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            s = {(i + di, j + dj) for i, j in b}
            best = max(best, len(a & s) / len(a | s))
    return best


def silk_names(c):
    """ref -> silkscreen name: name texts are dealt to connectors one each, closest pairs first (pin captions are not names)."""
    names = [words(NAMES[r]) for r in SILK_REFS]
    pairs = []
    for k, m in enumerate(re.finditer(r'\(gr_text "((?:[^"\\]|\\.)*)"\s*\(at ([\d.]+) ([\d.]+)[^)]*\)\s*\(layer "F\.SilkS"\)', c.pcb)):
        t = m.group(1).replace("\\n", " ")
        if words(t) in names:
            for ref in SILK_REFS:
                x0, y0, x1, y1 = c.parts[ref]["body"]
                pairs.append((math.hypot(float(m.group(2)) - (x0 + x1) / 2, float(m.group(3)) - (y0 + y1) / 2), k, ref, t))
    got, taken = {}, set()
    for _d, k, ref, t in sorted(pairs):
        if ref not in got and k not in taken:
            got[ref] = t
            taken.add(k)
    return got


def words(s):
    return [w for w in re.split(r"\s+", s or "") if w and not re.fullmatch(r"\d+V", w)]


def check_labels(c, R):
    bad, silk = [], silk_names(c)
    for ref in SILK_REFS:
        s = silk.get(ref)
        if words(s) != words(NAMES[ref]):
            bad.append("%s: silk %r, case %r" % (ref, s, NAMES[ref]))
    R.check("5.1", "case names are the board's silkscreen names (voltages aside)", not bad, "; ".join(bad) or "%d names" % len(SILK_REFS))
    # lid: floors of the pressed letters, seen from above, in BOARD (x, y) flipped back to reading coords (X, Y)
    V, F = c.lid.V, c.lid.F
    t = V[F]
    n, _ = ml.tri_normals_areas(t)
    flat = (np.abs(t[:, :, 2] - (c.lid_top - DEPTH)).max(axis=1) < 0.01) & (n[:, 2] > 0.9)
    found = letters([tri[:, :2].tolist() for tri in t[flat]])
    # tray: the outside of the west wall, read from outside (u = board y, v = z)
    t = c.tray.V[c.tray.F]
    n, _ = ml.tri_normals_areas(t)
    face = t[:, :, 0].reshape(-1)
    xw = -20.0 - 2.4
    wall = (np.abs(t[:, :, 0] - (xw + DEPTH)).max(axis=1) < 0.01) & (n[:, 0] < -0.9)
    found_w = letters([[(-p[1], p[2]) for p in tri] for tri in t[wall]])
    templates = {name: raster(at_origin(text_tris(name))) for name in set(NAMES.values())}
    holes = {r: ((c.parts[r]["body"][0] + c.parts[r]["body"][2]) / 2, (c.parts[r]["body"][1] + c.parts[r]["body"][3]) / 2)
             for r in ("SW1", "LED1")}
    bad, got, used, boxes = [], [], [], {}
    for ref, name in NAMES.items():
        turned = ref in SIDE and SIDE[ref] in "SN"
        if ref == "MEGA-USB":
            tris = [tri for _b, g in found_w for tri in g]
        else:
            if turned:
                e, a = place(c, ref)
                near = [(b, g) for b, g in found if abs((b[0] + b[1]) / 2 - a) <= 4.0 and
                        (-(b[2] + b[3]) / 2 > 45 if e == "S" else -(b[2] + b[3]) / 2 < 45)]
                key = 0
            else:
                if ref == "U2-USB":
                    by = place(c, ref)[1]
                    near = [(b, g) for b, g in found if abs(-(b[2] + b[3]) / 2 - by) <= 2.5 and b[0] < 8]
                else:
                    hx, hy = holes[ref]
                    near = [(b, g) for b, g in found if id(g[0]) not in used and 2.5 < -(b[2] + b[3]) / 2 - hy < 10
                            and abs((b[0] + b[1]) / 2 - hx) < 8]
                key = 2
            # the label is the line of letters (same column, or same row) with the most area
            lines = {}
            for b, g in near:
                m = (b[key] + b[key + 1]) / 2
                k = next((k for k in lines if abs(k - m) <= 0.9), m)
                lines.setdefault(k, []).extend(g)
            tris = max(lines.values(), key=len) if lines else []
            used += [id(t) for t in tris]
        if tris and ref != "MEGA-USB":
            a = np.array(tris).reshape(-1, 2)
            boxes[ref] = (a[:, 0].min(), a[:, 0].max(), -a[:, 1].max(), -a[:, 1].min())       # BOARD x0 x1 y0 y1
        if turned:
            tris = [[(p[1], -p[0]) for p in tri] for tri in tris]     # reading north -> reading east
        cells = raster(at_origin(tris))
        if not cells:
            bad.append("%s: no lettering" % ref)
            continue
        score = {k: likeness(cells, v) for k, v in templates.items()}
        best = max(score, key=score.get)
        got.append("%s %s %.2f" % (ref, name, score[name]))
        if best != name or score[name] < 0.85:
            bad.append("%s should read %r, reads like %r (%.2f, expected text %.2f)" % (ref, name, best, score[best], score[name]))
    R.check("5.2", "the pressed-in name at each opening and hole is its own", not bad, "; ".join(bad or got))
    # spacing, B.5 check 8.6's figures: 1 mm between labels, 2 mm from a label to any slot or hole in the lid's top
    bad, least = [], 1e9
    refs = sorted(boxes)
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            p, q = boxes[a], boxes[b]
            gap = math.hypot(max(q[0] - p[1], p[0] - q[1], 0), max(q[2] - p[3], p[2] - q[3], 0))
            least = min(least, gap)
            if gap < 1.0:
                bad.append("%s and %s labels %.2f mm apart" % (a, b, gap))
    W, H = c.pl["board"]["width"], c.pl["board"]["height"]
    for ref in refs:
        x0, x1, y0, y1 = boxes[ref]
        for x in np.arange(x0 - 1.9, x1 + 1.91, 0.3):
            for y in np.arange(y0 - 1.9, y1 + 1.91, 0.3):
                if math.hypot(max(x0 - x, x - x1, 0), max(y0 - y, y - y1, 0)) >= 1.95:
                    continue
                if -19.9 < x < W + 0.4 and -0.4 < y < H + 0.4 and not c.lid.hits(x, y, 24.0, (0, 0, 1)):
                    bad.append("%s label within 2 mm of a slot or hole at (%.1f, %.1f)" % (ref, x, y))
                    break
            else:
                continue
            break
    R.check("5.3", "labels 1 mm apart and 2 mm clear of slots and holes", not bad and len(refs) == len(NAMES) - 1,
            "; ".join(bad) or "%d lid labels, closest pair %.2f mm" % (len(refs), least))


def check_vents(c, R):
    holes = [((c.parts[r]["body"][0] + c.parts[r]["body"][2]) / 2, (c.parts[r]["body"][1] + c.parts[r]["body"][3]) / 2)
             for r in ("SW1", "LED1")]
    cell = 0.5

    def is_open(x, by):
        return not c.lid.hits(x, by, 24.0, (0, 0, 1)) and all(math.hypot(x - hx, by - hy) > 5 for hx, hy in holes)
    W, H = c.pl["board"]["width"], c.pl["board"]["height"]
    cache = {(i, j) for i in range(int(W / cell)) for j in range(int(H / cell)) if is_open((i + .5) * cell, (j + .5) * cell)}
    bad, got = [], []
    for ref in HOT:
        x0, y0, x1, y1 = c.parts[ref]["body"]
        area = sum(cell * cell for i, j in cache if x0 - 4 <= (i + .5) * cell <= x1 + 4 and y0 - 4 <= (j + .5) * cell <= y1 + 4)
        got.append("%s %.0f" % (ref, area))
        if area < 8.0:
            bad.append("%s has %.1f mm2 of slot over it" % (ref, area))
    total = len(cache) * cell * cell
    R.check("6.1", "air slots over the UV section and the power jacks", not bad, "; ".join(bad) or "mm2: " + ", ".join(got))
    R.check("6.2", "400 mm2 or more of slots in all", total >= 400, "%.0f mm2" % total)


# ----------------------------------------------------------------- VOL+ / VOL- poke holes
VOL = {"SW3": "VOL+", "SW4": "VOL-"}
VOL_BORE, TUBE_OUT = 4.8, 2.5 + 1.2          # least clear diameter; tube's outer radius


def button(c, ref):
    """(x, board y, top) of the button's body."""
    p = c.parts[ref]
    x0, y0, x1, y1 = p["body"]
    return (x0 + x1) / 2, (y0 + y1) / 2, p["height"]


def tube_ring(c, x, by):
    """Lowest lid material straight above each of 72 points on the middle of the tube wall."""
    out = []
    for k in range(72):
        a = 2 * math.pi * k / 72
        d = c.lid.hits(x + 3.1 * math.cos(a), by + 3.1 * math.sin(a), -5.0, (0, 0, 1))
        out.append(d[0] - 5.0 if d else float("inf"))
    return out


def bore(c, x, by, z):
    """(centre x, centre board y, least diameter) of the round wall about (x, by) at height z, or None if open."""
    n, ds = 72, []
    if ml.inside(c.lid.tree, (x, -by, z)):
        return None
    ang = [2 * math.pi * k / n + 0.0137 for k in range(n)]     # off the facet corners: a ray there can slip through
    for a in ang:
        d = c.lid.hits(x, by, z, (math.cos(a), -math.sin(a), 0))     # angle measured in BOARD x, y
        if not d or d[0] > 5.0:
            return None
        ds.append(d[0])
    ex = 2.0 / n * sum(d * math.cos(a) for a, d in zip(ang, ds))
    ey = 2.0 / n * sum(d * math.sin(a) for a, d in zip(ang, ds))
    return x + ex, by + ey, min(ds[k] + ds[k + n // 2] for k in range(n // 2))


def check_poke_holes(c, R):
    bad, got = [], []
    for ref in VOL:
        x, by, top = button(c, ref)
        end = min(tube_ring(c, x, by))
        worst, narrow, centres = 0.0, 1e9, []
        for z in (c.lid_top - 0.9, c.lid_top - 2.0, (end + c.lid_top) / 2, end + 0.3):
            b = bore(c, x, by, z)
            if b is None:
                bad.append("%s: no round hole over the button at z %.1f" % (ref, z))
                break
            centres.append(b)
            worst = max(worst, math.hypot(b[0] - x, b[1] - by))
            narrow = min(narrow, b[2])
        else:
            if worst > 0.3:
                bad.append("%s: hole %.2f mm off its button" % (ref, worst))
            cx, cy = centres[0][0], centres[0][1]
            rod = ml.cyl_tris(cx, -cy, VOL_BORE / 2, top + 0.01, c.lid_top + 1.0, 64)
            v = vol(rod, c.lid) + vol(rod, c.tray)
            inway = [n for n, t in mock(c) if n != ref and ml.intersection_volume(rod, t)[0] > 0.01]
            if narrow < VOL_BORE or v > 0.01 or inway:
                bad.append("%s: %.2f clear, %.2f mm3 of case and %s in the way" % (ref, narrow, v, inway or "no part"))
            got.append("%s %.2f off, %.2f clear" % (ref, worst, narrow))
    R.check("7.1", "poke holes over SW3 and SW4, a straight drop reaches the button", not bad, "; ".join(bad or got))
    bad, got = [], []
    for ref in VOL:
        x, by, top = button(c, ref)
        ring = tube_ring(c, x, by)
        low, high = min(ring), max(ring)
        under = []
        for p in c.pl["parts"]:
            q = p.get("body")
            if p["ref"] != ref and q and p["height"] > 0 and \
                    math.hypot(max(q[0] - x, x - q[2], 0), max(q[1] - by, by - q[3], 0)) <= TUBE_OUT + 1.0:
                under.append((p["height"], p["ref"]))
        for n, t in mock(c):
            if n.endswith(("standoff", "head")):
                a = t.reshape(-1, 3)
                if math.hypot(max(a[:, 0].min() - x, x - a[:, 0].max(), 0),
                              max(-a[:, 1].max() - by, by + a[:, 1].min(), 0)) <= TUBE_OUT + 1.0:
                    under.append((float(a[:, 2].max()), n))
        near = max(under, default=(0.0, "nothing"))
        want = max(top + 3.0, near[0] + 1.0)
        got.append("%s ends %.2f, %.2f above the button" % (ref, low, low - top))
        if low < near[0] + 1.0 - 0.02:
            bad.append("%s: tube end %.2f, under 1.0 above %s (%.2f)" % (ref, low, near[1], near[0]))
        if low < top + 3.0 - 0.02:
            bad.append("%s: tube end %.2f, lower than 3.0 above the button top %.2f" % (ref, low, top))
        if high > want + 0.1:
            bad.append("%s: no tube all round down to %.2f (found %.2f)" % (ref, want, high))
    R.check("7.2", "guide tubes end clear of the button and its neighbours", not bad, "; ".join(bad or got))
    t = c.lid.V[c.lid.F]
    n, _ = ml.tri_normals_areas(t)
    flat = (np.abs(t[:, :, 2] - (c.lid_top - DEPTH)).max(axis=1) < 0.01) & (n[:, 2] > 0.9)
    found = letters([tri[:, :2].tolist() for tri in t[flat]])
    templates = {name: raster(at_origin(text_tris(name))) for name in set(NAMES.values()) | set(VOL.values())}
    W, H = c.pl["board"]["width"], c.pl["board"]["height"]
    bad, got = [], []
    for ref, name in VOL.items():
        near = []
        for b, g in found:                        # b is in MODEL x, y
            u, v = (b[0] + b[1]) / 2, -(b[2] + b[3]) / 2
            d = {r: abs(u - button(c, r)[0]) for r in VOL if abs(v - button(c, r)[1]) <= 2.5}
            if d and min(d, key=d.get) == ref and 2.5 < d[ref] < 18:
                near.append((b, g))
        tris = [tri for _b, g in near for tri in g]
        cells = raster(at_origin(tris)) if tris else set()
        if not cells:
            bad.append("%s: no lettering beside its hole" % ref)
            continue
        score = {k: likeness(cells, v) for k, v in templates.items()}
        best = max(score, key=score.get)
        if best != name or score[name] < 0.9:
            bad.append("%s should read %r, reads like %r (%.2f, expected text %.2f)" % (ref, name, best, score[best], score[name]))
        a = np.array(tris).reshape(-1, 2)
        x0, x1, y0, y1 = a[:, 0].min(), a[:, 0].max(), -a[:, 1].max(), -a[:, 1].min()
        gap = min(math.hypot(max(b[0] - x1, x0 - b[1], 0), max(-b[3] - y1, y0 + b[2], 0))
                  for b, g in found if id(g[0]) not in {id(gg[0]) for _bb, gg in near})
        if gap < 1.0:
            bad.append("%s: %.2f mm from another label" % (ref, gap))
        hit = [(x, y) for x in np.arange(x0 - 1.9, x1 + 1.91, 0.3) for y in np.arange(y0 - 1.9, y1 + 1.91, 0.3)
               if math.hypot(max(x0 - x, x - x1, 0), max(y0 - y, y - y1, 0)) < 1.95
               and -19.9 < x < W + 0.4 and -0.4 < y < H + 0.4 and not c.lid.hits(x, y, 24.0, (0, 0, 1))]
        if hit:
            bad.append("%s: within 2 mm of a slot or hole at (%.1f, %.1f)" % (ref, *hit[0]))
        got.append("%s %s %.2f, other labels %.2f" % (ref, name, score[name], gap))
    R.check("7.3", "VOL+ and VOL- beside their holes, reading right and clear", not bad, "; ".join(bad or got))


CHECKS = {"1": check_mesh, "2": check_seating, "3": check_fit, "4": check_openings, "5": check_labels, "6": check_vents, "7": check_poke_holes}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = {"--case": os.path.join(B6, "case"), "--placement": os.path.join(B6, "design", "placement.json"),
           "--only": ",".join(CHECKS)}
    for k, v in zip(argv[::2], argv[1::2]):
        opt[k] = v
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    c = Ctx(opt["--case"], opt["--placement"])
    with open(os.path.join(B6, "kicad", "magicmillipod_b6.kicad_pcb")) as f:
        c.pcb = f.read()
    R = Report()
    for k in opt["--only"].split(","):
        CHECKS[k](c, R)
    print("RESULT: %s  (%d checks, failed: %s)" % ("ALL PASS" if not R.fail else "FAIL", R.n, ", ".join(R.fail) or "none"))
    sys.stdout.flush()
    if R.fail:
        sys.exit(1)


main()
