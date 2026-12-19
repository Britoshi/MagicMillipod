"""Checks for the printed case.  ONE COMMAND:

    sh tests/case/run.sh

which runs

    Blender --background --factory-startup --python tests/case/run_checks.py

Exit code 0 only if every check passes and every seeded fault (mutant) is
caught.  Everything is measured on the STL files read back from disk
(case/tray.stl, case/lid.stl, case/board_mock.stl).

Options after "--":
    --case DIR        folder with the STL files (default ../../case)
    --only 1,2,5      run only these check groups
    --no-mutants      skip group 9

Frames: BOARD = placement.json (x right, y down, z up from the board top).
MODEL = (x, -y, z), right-handed.  The pieces are put together the way a
person would: the board rests on the highest tray surface under it, the lid
rests on the tray.  No number from the generator is used for that.
"""
import os
import re
import sys
import json
import math
import time
import shutil

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CASE = os.path.join(ROOT, "case")
for p in (HERE, CASE):
    if p not in sys.path:
        sys.path.insert(0, p)

import meshlib as ml          # noqa: E402
import case as gen            # noqa: E402

# The owner's numbers, written down a second time on purpose: the checks must
# not take them from the generator.
SPEC = {
    "wall": 2.4, "floor": 2.4, "lid_top": 2.4, "clearance": 0.5,
    "post_d": 7.0, "post_h": 6.0, "pilot_d": 2.8, "post_pilot_min": 6.0,
    "headroom": 2.5,
    "col_pilot_min": 8.0, "col_clear": 3.4, "cbore_d": 6.5, "screw_len": 12.0, "reach_min": 6.0,
    "col_wall_min": 2.0, "col_notch_gap": 4.0, "strip_min": 4.0, "plug_margin": 1.0,
    "aux_w": 8.0, "aux_h": 6.0,
    "tab_hole_d": 4.5, "tab_notch_gap": 8.0, "tab_count": 4,
    "vent_w": (2.0, 2.5), "vent_area_min": 400.0, "vent_count_min": 8, "vent_keep": 3.0, "vent_label_keep": 3.0,
    "hot_slots_min": 3, "relief_margin": 0.5, "relief_min_wall": 4.0,
    "sw_hole_d": 7.0, "led_hole_d": 5.0,
    "label_depth": 0.6, "label_h": 4.0, "label_clear": 2.0,
    "labels": ["SOUND USB", "PICO USB", "12V IN", "UV OUT", "SPEAKER", "BUTTON", "RING 1", "RING 2",
               "VOLUME", "AUX", "STAFF", "PWR"],
    "bed": (220.0, 220.0, 250.0), "bed_margin": 5.0,
    "min_wall": 1.2, "overhang_max_area": 2.0, "bridge_max": 10.0, "overhang_deg": 45.0,
    "grow_parts": 0.4, "grow_board": 0.2,
    "air_under_min": 5.0, "pad_post_gap": 1.0, "coax_tol": 0.05, "bbox_tol": 0.05,
    "driver_d": 6.0, "wall_screw_head_d": 9.0, "screw_head_h": 3.0,
    "vol_eps": 1e-3,      # mm3: an intersection volume below this counts as zero
}
EDGE_AXIS = {"W": "y", "E": "y", "S": "x", "N": "x"}      # the coordinate that runs along each wall


# ============================================================ bookkeeping
class Results:
    def __init__(self, quiet=False):
        self.rows = []
        self.quiet = quiet
        self.notes = []

    def say(self, *a):
        if not self.quiet:
            print(*a)
            sys.stdout.flush()

    def check(self, cid, name, ok, detail=""):
        self.rows.append((cid, name, bool(ok), detail))
        self.say("[%s] %-5s %s%s" % ("PASS" if ok else "FAIL", cid, name, (": " + detail) if detail else ""))
        return bool(ok)

    def info(self, text):
        self.say("        " + text)

    def note(self, text):
        self.notes.append(text)
        self.say("  NOTE  " + text)

    def failed(self):
        return [r[0] for r in self.rows if not r[2]]


def bm(x, y, z):
    """BOARD -> MODEL."""
    return (x, -y, z)


def box_b(x0, x1, y0, y1, z0, z1):
    """Box given in BOARD coordinates, as MODEL triangles."""
    return ml.box_tris(x0, x1, -y1, -y0, z0, z1)


def cyl_b(cx, cy, r, z0, z1, n=48):
    return ml.cyl_tris(cx, -cy, r, z0, z1, n)


def plug_width(text):
    """Stated plug size along the edge, parsed here independently of the generator."""
    t = text.lower()
    for pat in (r"body up to ([\d.]+) x [\d.]+ mm", r"body up to ([\d.]+) mm across", r"([\d.]+) wide x [\d.]+ tall",
                r"bushing up to ([\d.]+) mm"):
        m = re.search(pat, t)
        if m:
            return float(m.group(1))
    return None


# ============================================================ context
class Ctx:
    """Everything the checks need, loaded from disk once."""

    def __init__(self, case_dir, placement_path=None, work=None):
        self.case_dir = case_dir
        self.placement_path = placement_path or os.path.join(ROOT, "design", "placement.json")
        self.pl = gen.load_placement(self.placement_path)
        with open(os.path.join(case_dir, "case_manifest.json")) as f:
            self.man = json.load(f)
        self.work = work or os.path.join(HERE, "_work")
        os.makedirs(self.work, exist_ok=True)
        self.raw, self.rawn, self.V, self.F, self.rawtree = {}, {}, {}, {}, {}
        for key, fn in (("tray", "tray.stl"), ("lid", "lid.stl"), ("mock", "board_mock.stl")):
            t, n = ml.read_stl(os.path.join(case_dir, fn))
            self.raw[key], self.rawn[key] = t, n
            self.V[key], self.F[key] = ml.weld(t)
            self.rawtree[key] = ml.make_tree(self.V[key], self.F[key])
        b = self.pl["board"]
        self.bw, self.bh, self.bt = b["width"], b["height"], b["thickness"]
        s = SPEC
        self.in_x0, self.in_x1 = -s["clearance"], self.bw + s["clearance"]
        self.in_y0, self.in_y1 = -s["clearance"], self.bh + s["clearance"]
        self.out_x0, self.out_x1 = self.in_x0 - s["wall"], self.in_x1 + s["wall"]
        self.out_y0, self.out_y1 = self.in_y0 - s["wall"], self.in_y1 + s["wall"]
        self.tray_h_spec = s["floor"] + s["post_h"] + self.bt
        tall = [("amplifier", self.pl["amplifier"]["top_height"])]
        for p in self.pl["parts"]:
            tall.append((p["ref"], max(p.get("height", 0.0), p.get("mated_height", 0.0))))
        self.tallest = max(tall, key=lambda t: t[1])
        self.lid_in_h_spec = self.tallest[1] + s["headroom"]
        self.lid_h_spec = self.lid_in_h_spec + s["lid_top"]
        self._place()
        # generator parameters as recorded with the STL files (free choices only)
        self.design = self.man["design"]
        self.P = gen.derive(self.pl, self.design)
        self._variants = {}
        self._profiles = {}

    # ---- put the pieces together physically
    def _place(self):
        tt = self.rawtree["tray"]
        ztop = float(self.V["tray"][:, 2].max())
        levels = np.unique(self.V["tray"][:, 2])
        # the board rests on the highest tray surface under it
        zmax = -1e9
        for x in np.arange(1.0, self.bw, 2.5):
            for y in np.arange(1.0, self.bh, 2.5):
                loc, _d, _i = ml.ray(tt, (x, -y, ztop + 1.0), (0, 0, -1))
                if loc is not None:
                    zmax = max(zmax, loc.z)
        for h in self.pl["holes"][:4]:
            for k in range(8):
                a = k * math.pi / 4
                loc, _d, _i = ml.ray(tt, (h["x"] + 2.45 * math.cos(a), -(h["y"] + 2.45 * math.sin(a)), ztop + 1.0), (0, 0, -1))
                if loc is not None:
                    zmax = max(zmax, loc.z)
        # a ray hit is single precision; take the exact height of the face it hit
        near = levels[np.argmin(np.abs(levels - zmax))]
        if abs(near - zmax) < 1e-3:
            zmax = float(near)
        self.rest_raw = zmax                           # raw z the board's underside rests on
        shift = self.rest_raw + self.bt                # raw z of the board's top
        self.tray_shift = shift
        self.Mtray = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, -shift], [0, 0, 0, 1]], dtype=float)
        self.tray_top = float(self.V["tray"][:, 2].max()) - shift       # MODEL z of the tray's highest point
        lid_zmax = float(self.V["lid"][:, 2].max())
        # lid is turned over (180 degrees about X) and stands on the tray
        self.Mlid = np.array([[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, lid_zmax + self.tray_top], [0, 0, 0, 1]], dtype=float)
        self.lid_top = lid_zmax + self.tray_top - float(self.V["lid"][:, 2].min())   # MODEL z of the lid's top
        self.Mmock = np.eye(4)
        self.mV, self.mt, self.tree = {}, {}, {}
        for key, M in (("tray", self.Mtray), ("lid", self.Mlid), ("mock", self.Mmock)):
            self.mV[key] = ml.apply(M, self.V[key])
            self.mt[key] = ml.apply(M, self.raw[key])
            self.tree[key] = ml.make_tree(self.mV[key], self.F[key])

    def inside(self, key, x, y, z):
        """Is the BOARD point inside the solid?"""
        return ml.inside(self.tree[key], bm(x, y, z))

    # ---- mock variants written to disk by the generator and read back
    def variant(self, name, **kw):
        if name in self._variants:
            return self._variants[name]
        vdir = os.path.join(self.work, "variants")
        os.makedirs(vdir, exist_ok=True)
        stl = os.path.join(vdir, name + ".stl")
        jsn = os.path.join(vdir, name + ".json")
        gen.write_mock_variant(self.pl, self.P, stl, jsn, **kw)
        t, _n = ml.read_stl(stl)
        with open(jsn) as f:
            idx = json.load(f)["index"]
        out = [(e["name"], e["group"], t[e["start"]:e["start"] + e["count"]]) for e in idx]
        self._variants[name] = out
        return out

    # ---- material profile along a wall
    def profile(self, key, edge, z, out=None, step=0.05):
        """Solid / empty along a line that runs along a wall.  `out` = distance
        outside the wall's OUTER face (None = the wall's centreline).
        Returns the list of EMPTY intervals and SOLID intervals (along-edge
        coordinates, refined to 0.002 mm)."""
        k = (key, edge, round(z, 4), out)
        if k in self._profiles:
            return self._profiles[k]
        w = SPEC["wall"]
        if edge in "WE":
            lo, hi = self.out_y0 - 14.0, self.out_y1 + 14.0
        else:
            lo, hi = self.out_x0 - 14.0, self.out_x1 + 14.0
        if out is None:
            off = {"W": self.in_x0 - w / 2, "E": self.in_x1 + w / 2, "N": self.in_y0 - w / 2, "S": self.in_y1 + w / 2}[edge]
        else:
            off = {"W": self.out_x0 - out, "E": self.out_x1 + out, "N": self.out_y0 - out, "S": self.out_y1 + out}[edge]

        def solid(a):
            return self.inside(key, off, a, z) if edge in "WE" else self.inside(key, a, off, z)

        xs = np.arange(lo, hi + step / 2, step)
        st = [solid(float(a)) for a in xs]
        edges_ = []
        for i in range(len(xs) - 1):
            if st[i] != st[i + 1]:
                a, b = float(xs[i]), float(xs[i + 1])
                sa = st[i]
                for _ in range(6):
                    m = (a + b) / 2
                    if solid(m) == sa:
                        a = m
                    else:
                        b = m
                edges_.append(((a + b) / 2, st[i + 1]))     # position, state after
        solids, empties = [], []
        prev, state = lo, st[0]
        for pos, after in edges_:
            (solids if state else empties).append((prev, pos))
            prev, state = pos, after
        (solids if state else empties).append((prev, hi))
        self._profiles[k] = (empties, solids)
        return empties, solids

    def wall_span(self, edge):
        """Along-edge extent of a wall between the outer corners."""
        return (self.out_y0, self.out_y1) if edge in "WE" else (self.out_x0, self.out_x1)

    def notches_measured(self, edge, z=0.3):
        """Gaps in the lid wall at height z, inside the wall's own span."""
        emp, _s = self.profile("lid", edge, z)
        lo, hi = self.wall_span(edge)
        return [(a, b) for a, b in emp if a > lo - 1.0 and b < hi + 1.0]


# ============================================================ 1 mesh
def expected_bbox(ctx):
    """Raw STL bounding boxes worked out here from the owner's numbers, the
    placement file and the generator's free choices (column and tab sizes)."""
    d = ctx.design
    colr, co = d["col_d"] / 2.0, d["col_out"]
    x0, x1 = ctx.out_x0 - co - colr, ctx.out_x1 + co + colr
    y0, y1 = ctx.out_y0 - co - colr, ctx.out_y1 + co + colr
    lid = ((x0, y0, 0.0), (x1, y1, ctx.lid_h_spec))                      # raw lid: X = x, Y = +y
    tx0, tx1, ty0, ty1 = x0, x1, y0, y1
    reach = d["tab_hole_out"] + d["tab_w"] / 2.0
    for t in ctx.man["tabs"]:
        if t["side"] == "W":
            tx0 = min(tx0, ctx.out_x0 - reach)
        elif t["side"] == "E":
            tx1 = max(tx1, ctx.out_x1 + reach)
        elif t["side"] == "N":
            ty0 = min(ty0, ctx.out_y0 - reach)
        else:
            ty1 = max(ty1, ctx.out_y1 + reach)
    tray = ((tx0, -ty1, 0.0), (tx1, -ty0, ctx.tray_h_spec))             # raw tray: X = x, Y = -y
    a = ctx.pl["amplifier"]
    ztop = a["top_height"]
    for p in ctx.pl["parts"]:
        h = max(p.get("height", 0.0), p.get("mated_height", 0.0))
        if not p.get("fitted", True):
            h = max(h, p.get("height_if_fitted", 0.0))
        ztop = max(ztop, h)
    mock = ((ctx.out_x0 - d["mock_out"], -(ctx.out_y1 + d["mock_out"]), -ctx.bt),
            (a["input_edge_x"] + a["shaft"]["protrusion"], 0.0, ztop))
    return {"tray": tray, "lid": lid, "mock": mock}


def check_mesh(ctx, R):
    exp = expected_bbox(ctx)
    for key, fn in (("tray", "tray.stl"), ("lid", "lid.stl"), ("mock", "board_mock.stl")):
        V, F, tris = ctx.V[key], ctx.F[key], ctx.raw[key]
        topo = ml.topology(V, F)
        R.check("1.1", "%s closed and manifold" % fn,
                topo["edges_not_2"] == 0 and topo["bad_vertex_fans"] == 0 and topo["duplicate_faces"] == 0,
                "%d triangles, %d vertices, %d edges; edges not used by exactly 2 faces: %d (open %d, over-used %d); "
                "pinched vertices %d; duplicate faces %d" % (topo["faces"], topo["vertices"], topo["edges"], topo["edges_not_2"],
                                                           topo["boundary_edges"], topo["edges_over_2"], topo["bad_vertex_fans"],
                                                           topo["duplicate_faces"]))
        nrm, area = ml.tri_normals_areas(tris)
        stored = ctx.rawn[key]
        agree = np.einsum("ij,ij->i", nrm, stored)
        bad_stored = int((agree < 0.99).sum())
        # outward: a ray leaving a face along its normal must not hit an odd number of faces
        rng = np.random.default_rng(1)
        pick = rng.choice(len(tris), size=min(400, len(tris)), replace=False)
        inward = 0
        for i in pick:
            # three rays per face, each from a random point of the face and tilted a little off the normal,
            # so that no ray runs exactly along an edge of the mesh; the majority decides
            votes = 0
            ref = np.array([1.0, 0.0, 0.0]) if abs(nrm[i, 0]) < 0.9 else np.array([0.0, 1.0, 0.0])
            t1 = np.cross(nrm[i], ref)
            t1 /= np.linalg.norm(t1)
            t2 = np.cross(nrm[i], t1)
            for _k in range(3):
                w = rng.dirichlet((2.0, 2.0, 2.0))
                p0 = w[0] * tris[i, 0] + w[1] * tris[i, 1] + w[2] * tris[i, 2]
                d = nrm[i] + 0.07 * (rng.uniform(-1, 1) * t1 + rng.uniform(-1, 1) * t2)
                d /= np.linalg.norm(d)
                votes += len(ml.all_hits(ctx.rawtree[key], p0 + nrm[i] * 1e-3, d)) & 1
            inward += int(votes >= 2)
        vol = ml.signed_volume(tris)
        R.check("1.2", "%s consistent outward normals" % fn,
                topo["misoriented_edges"] == 0 and bad_stored == 0 and inward == 0 and vol > 0,
                "edges whose two faces run the same way: %d; stored normals disagreeing with the winding: %d; "
                "of %d sampled faces, normals pointing into the solid: %d" % (topo["misoriented_edges"], bad_stored, len(pick), inward))
        R.check("1.3", "%s positive volume" % fn, vol > 1.0, "signed volume %.1f mm3 (%.1f cm3)" % (vol, vol / 1000.0))
        elen = np.stack([np.linalg.norm(tris[:, 1] - tris[:, 0], axis=1), np.linalg.norm(tris[:, 2] - tris[:, 1], axis=1),
                         np.linalg.norm(tris[:, 0] - tris[:, 2], axis=1)], axis=1)
        alt = 2.0 * area / np.maximum(elen.max(axis=1), 1e-12)
        R.check("1.4", "%s no zero-area faces" % fn, int((area < 1e-7).sum()) == 0 and float(alt.min()) > 1e-4,
                "faces under 1e-7 mm2: %d; smallest face %.2e mm2; thinnest face %.2e mm across (splinters under 1e-4 mm count "
                "as zero-area: an STL number near 150 mm cannot hold less); shortest edge %.2e mm" % (
                    int((area < 1e-7).sum()), float(area.min()), float(alt.min()), float(elen.min())))
        si = ml.self_intersections(V, F)
        R.check("1.5", "%s no self-intersection" % fn, len(si) == 0, "triangle pairs cutting through each other: %d" % len(si))
        R.check("1.6", "%s is one connected solid" % fn, topo["components"] == 1, "connected shells: %d" % topo["components"])
        lo, hi = V.min(axis=0), V.max(axis=0)
        elo, ehi = np.array(exp[key][0]), np.array(exp[key][1])
        err = max(float(np.abs(lo - elo).max()), float(np.abs(hi - ehi).max()))
        blo, bhi, binfo = ml.blender_import_bbox(os.path.join(ctx.case_dir, fn))
        berr = max(float(np.abs(lo - blo).max()), float(np.abs(hi - bhi).max()))
        R.check("1.7", "%s bounding box as expected, in millimetres" % fn, err <= SPEC["bbox_tol"] and berr <= 1e-3,
                "size %.3f x %.3f x %.3f, from (%.3f, %.3f, %.3f) to (%.3f, %.3f, %.3f); expected %.3f x %.3f x %.3f; "
                "largest corner error %.4f mm; Blender's own importer at scale 1.0 agrees within %.5f mm (%s)" % (
                    hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], lo[0], lo[1], lo[2], hi[0], hi[1], hi[2],
                    ehi[0] - elo[0], ehi[1] - elo[1], ehi[2] - elo[2], err, berr, binfo))
    # ---- 1.8 handedness, probed in RAW STL coordinates with a mapping written out by hand here:
    #      lid.stl  (top on the bed):  X = x, Y = +y, Z = Zmax - z
    #      tray.stl (floor on the bed): X = x, Y = -y, Z = z + (tray height)
    lt, tt = ctx.rawtree["lid"], ctx.rawtree["tray"]
    zmax = float(ctx.V["lid"][:, 2].max())
    wrong, lines = 0, []
    for o in ctx.pl["case_openings"]:
        if o["edge"] not in "WE":
            continue
        xw = (ctx.in_x0 + ctx.out_x0) / 2 if o["edge"] == "W" else (ctx.in_x1 + ctx.out_x1) / 2
        zmid = (max(o["z_bottom"], 0.0) + o["z_top"]) / 2
        here = ml.inside(lt, (xw, o["centre_along_edge"], zmax - zmid))
        mirror = ml.inside(lt, (xw, ctx.bh - o["centre_along_edge"], zmax - zmid))
        other = ml.inside(lt, ((ctx.in_x1 + ctx.out_x1) / 2 if o["edge"] == "W" else (ctx.in_x0 + ctx.out_x0) / 2,
                               o["centre_along_edge"], zmax - zmid))
        wrong += int(here)
        lines.append("%s: empty=%s, north-south mirror solid=%s, east-west mirror solid=%s" % (o["ref"], not here, mirror, other))
    for t in ctx.man["tabs"]:
        # 3.5 mm from the hole centre toward the wall, mid tab thickness
        hx, hy = t["hole_x"], t["hole_y"]
        dx, dy = {"N": (0, 3.5), "S": (0, -3.5), "W": (3.5, 0), "E": (-3.5, 0)}[t["side"]]
        here = ml.inside(tt, (hx + dx, -(hy + dy), 1.0))
        wrong += int(not here)
        lines.append("tab %s solid=%s" % (t["name"], here))
    dets = [float(np.linalg.det(np.array(M)[:3, :3])) for M in ctx.man["stl_frames"].values()]
    agree = max(float(np.abs(np.array(ctx.man["stl_frames"]["tray.stl"]) - ctx.Mtray).max()),
                float(np.abs(np.array(ctx.man["stl_frames"]["lid.stl"]) - ctx.Mlid).max()))
    R.check("1.8", "not mirrored: openings and tabs are on the correct sides in the raw STL files",
            wrong == 0 and all(abs(d - 1.0) < 1e-9 for d in dets) and agree < 0.01,
            "; ".join(lines) + "; rotation determinants %s; generator's frames differ from the measured assembly by %.4f mm" % (
                ["%+.1f" % d for d in dets], agree))


# ============================================================ 2 fit
def _fit_one(ctx, tris, solids=("tray", "lid")):
    """Intersection volume of one mock block with each case piece.
    Returns {piece: (volume, touching_pairs)}."""
    V, F = ml.weld(tris)
    tp = ml.make_tree(V, F)
    out = {}
    for key in solids:
        pairs = tp.overlap(ctx.tree[key])
        contained = ml.inside(ctx.tree[key], V[0]) or ml.inside(tp, ctx.mV[key][0])
        if not pairs and not contained:
            out[key] = (0.0, 0)
        else:
            vol, _box = ml.intersection_volume(tris, ctx.mt[key])
            out[key] = (vol, len(pairs))
    return out


def _fit_variant(ctx, name, groups=None, **kw):
    """Returns (worst list [(volume, block, piece)], number of blocks, number of exact booleans)."""
    hits, nb, nbool = [], 0, 0
    for pname, group, tris in ctx.variant(name, **kw):
        if groups is not None and group not in groups:
            continue
        nb += 1
        res = _fit_one(ctx, tris)
        for key, (vol, pairs) in res.items():
            if pairs:
                nbool += 1
            if vol > SPEC["vol_eps"]:
                hits.append((vol, pname, key))
    hits.sort(reverse=True)
    return hits, nb, nbool


def _clearance(ctx, tris, keys=("tray", "lid"), spacing=1.0):
    pts = ml.sample_surface(tris, spacing)
    best = (1e9, None)
    for key in keys:
        t = ctx.tree[key]
        d = min(ml.nearest(t, p) for p in pts)
        if d < best[0]:
            best = (d, key)
    return best


def check_fit(ctx, R):
    pl, s = ctx.pl, SPEC
    mock = ctx.tree["mock"]
    # ---- 2.1 the mock on disk really contains the populated board
    missing = []
    n_probe = 0

    def need(label, x, y, z):
        nonlocal n_probe
        n_probe += 1
        if not ml.inside(mock, bm(x, y, z)):
            missing.append("%s at (%.2f, %.2f, %.2f)" % (label, x, y, z))

    need("board slab", ctx.bw / 2, ctx.bh / 2, -ctx.bt / 2)
    need("board slab corner", 1.0, 1.0, -ctx.bt / 2)
    need("board slab corner", ctx.bw - 1.0, ctx.bh - 1.0, -ctx.bt / 2)
    skipped = []
    for p in pl["parts"]:
        h = max(p.get("height", 0.0), p.get("mated_height", 0.0))
        if not p.get("fitted", True):
            h = max(h, p.get("height_if_fitted", 0.0))
        if h <= 0:
            skipped.append(p["ref"])
            continue
        sh = p["shape"]
        if sh["type"] == "circle":
            pts = [(sh["cx"], sh["cy"]), (sh["cx"] + sh["r"] - 0.15, sh["cy"]), (sh["cx"], sh["cy"] - sh["r"] + 0.15)]
        else:
            pts = [((sh["x0"] + sh["x1"]) / 2, (sh["y0"] + sh["y1"]) / 2), (sh["x0"] + 0.1, sh["y0"] + 0.1),
                   (sh["x1"] - 0.1, sh["y1"] - 0.1), (sh["x0"] + 0.1, sh["y1"] - 0.1), (sh["x1"] - 0.1, sh["y0"] + 0.1)]
        for x, y in pts:
            need(p["ref"] + " top", x, y, h - 0.05)
    a = pl["amplifier"]
    ash = a["shape"]
    for x, y in ((ash["x0"] + 0.1, ash["y0"] + 0.1), (ash["x1"] - 0.1, ash["y1"] - 0.1), (ash["x0"] + 0.1, ash["y1"] - 0.1),
                 (ash["x1"] - 0.1, ash["y0"] + 0.1)):
        need("amplifier underside", x, y, a["standoff_height"] + 0.05)
        need("amplifier top", x, y, a["top_height"] - 0.05)
    holes = {h["ref"]: h for h in pl["holes"]}
    for ref in a["holes"]:
        need("standoff " + ref, holes[ref]["x"], holes[ref]["y"], a["standoff_height"] / 2)
    sf = a["shaft"]
    need("volume shaft in the wall", (ctx.in_x1 + ctx.out_x1) / 2, sf["y"], sf["z_above_board_top"])
    need("volume shaft tip", a["input_edge_x"] + sf["protrusion"] - 0.1, sf["y"], sf["z_above_board_top"])
    parts = {p["ref"]: p for p in pl["parts"]}
    for o in pl["case_openings"]:
        if o["ref"] == "VOL":
            continue
        ref = o.get("part", o["ref"])
        p = parts[ref]
        if "usb" in p:
            zc = p["usb"]["connector_centre_z"]
        elif "mating" in p and "axis_z" in p["mating"]:
            zc = p["mating"]["axis_z"]
        elif "wire_entry" in p:
            zc = sum(p["wire_entry"]["wire_z"]) / 2
        else:
            zc = (o["z_bottom"] + o["z_top"]) / 2
        cc = o["centre_along_edge"]
        if o["edge"] == "W":
            need("plug in the %s opening, in the wall" % o["ref"], (ctx.in_x0 + ctx.out_x0) / 2, cc, zc)
            need("plug in the %s opening, 14.5 mm outside" % o["ref"], ctx.out_x0 - 14.5, cc, zc)
        elif o["edge"] == "S":
            need("plug in the %s opening, in the wall" % o["ref"], cc, (ctx.in_y1 + ctx.out_y1) / 2, zc)
            need("plug in the %s opening, 14.5 mm outside" % o["ref"], cc, ctx.out_y1 + 14.5, zc)
    R.check("2.1", "board_mock.stl holds the board, every part, the amplifier, the shaft and the plugs",
            not missing, "%d probe points inside the mock, %d missing%s; parts without height left out: %s" % (
                n_probe - len(missing), len(missing), (" (" + "; ".join(missing[:6]) + ")") if missing else "", ", ".join(skipped)))

    # ---- 2.2 nominal
    worst = []
    for key in ("tray", "lid"):
        vol, box = ml.intersection_volume(ctx.mt["mock"], ctx.mt[key])
        worst.append("board_mock.stl with %s.stl: %.6f mm3%s" % (key, vol, (" in box %s" % (box,)) if vol > s["vol_eps"] else ""))
    whole_ok = all(float(w.split(": ")[1].split(" mm3")[0]) <= s["vol_eps"] for w in worst)
    hits, nb, nbool = _fit_variant(ctx, "nominal")
    R.check("2.2", "fit, as drawn: the populated board does not cut into the tray or the lid", whole_ok and not hits,
            "; ".join(worst) + "; block by block (%d blocks, %d needed the exact boolean because they touch a piece): %s" % (
                nb, nbool, "all 0" if not hits else ", ".join("%s into %s %.3f mm3" % (n, k, v) for v, n, k in hits[:8])))

    # ---- 2.3 grown
    hits, nb, nbool = _fit_variant(ctx, "grown", grow=s["grow_parts"], grow_board=s["grow_board"])
    R.check("2.3", "fit with every part and plug grown %.1f mm (board slab %.1f mm sideways)" % (s["grow_parts"], s["grow_board"]),
            not hits, "%d blocks, %d exact booleans: %s" % (
                nb, nbool, "all 0 mm3" if not hits else ", ".join("%s into %s %.3f mm3" % (n, k, v) for v, n, k in hits[:10])))

    # ---- 2.4 amplifier moved
    tol = a["outline_tolerance"]
    bad, lines = [], []
    amp_min = (1e9, "")
    for dx in (-tol, 0.0, tol):
        for dy in (-tol, 0.0, tol):
            if dx == 0 and dy == 0:
                continue
            name = "amp_%+.1f_%+.1f" % (dx, dy)
            hits, nb, nbool = _fit_variant(ctx, name, groups={"amp", "standoff", "shaft"}, amp_shift=(dx, dy))
            bad += [(name,) + h for h in hits]
            amp_tris = [t for n, g, t in ctx.variant(name) if g == "amp"][0]
            d, key = _clearance(ctx, amp_tris)
            lines.append("(%+.0f, %+.0f): %.3f to the %s" % (dx, dy, d, key))
            if d < amp_min[0]:
                amp_min = (d, "amplifier moved (%+.1f, %+.1f) to the %s" % (dx, dy, key))
    R.check("2.4", "fit with the amplifier outline moved +/-%.1f mm in x and y, its shaft moving with it (8 positions)" % tol, not bad,
            ("all 0 mm3" if not bad else ", ".join("%s: %s into %s %.3f mm3" % (v, n, k, vol) for v, vol, n, k in bad[:8])) +
            "; nearest wall in each position: " + ", ".join(lines))

    # ---- 2.5 shaft moved
    ty, tz = sf["tolerance_y"], sf["tolerance_z"]
    bad, lines = [], []
    shaft_min = (1e9, "")
    for dy in (-ty, 0.0, ty):
        for dz in (-tz, 0.0, tz):
            if dy == 0 and dz == 0:
                continue
            name = "shaft_%+.1f_%+.1f" % (dy, dz)
            hits, nb, nbool = _fit_variant(ctx, name, groups={"shaft"}, shaft_shift=(dy, dz))
            bad += [(name,) + h for h in hits]
            d = min(_clearance(ctx, t, keys=("lid",), spacing=0.5)[0] for n, g, t in ctx.variant(name) if g == "shaft")
            lines.append("(%+.1f, %+.1f): %.3f" % (dy, dz, d))
            if d < shaft_min[0]:
                shaft_min = (d, "shaft moved (y %+.1f, z %+.1f) to the lid" % (dy, dz))
    R.check("2.5", "fit with the volume shaft moved +/-%.1f mm in y and +/-%.1f mm in z (8 positions)" % (ty, tz), not bad,
            ("all 0 mm3" if not bad else ", ".join("%s: %s into %s %.3f mm3" % (v, n, k, vol) for v, vol, n, k in bad[:8])) +
            "; clearance to the notch in each position: " + ", ".join(lines))

    # ---- 2.6 clearances, as numbers
    rows = []
    for pname, group, tris in ctx.variant("nominal"):
        if group == "board":
            continue
        d, key = _clearance(ctx, tris)
        rows.append((d, pname, key))
    rows.sort()
    # the board slab: sideways gap to the pocket, measured on its side faces only
    slab = [t for n, g, t in ctx.variant("nominal") if g == "board"][0]
    nrm, _a = ml.tri_normals_areas(slab)
    side = slab[np.abs(nrm[:, 2]) < 0.5]
    pts = ml.sample_surface(side, 1.0)
    pts = pts[np.abs(pts[:, 2] + ctx.bt / 2) < ctx.bt / 2 - 0.3]          # mid thickness band
    board_gap = min(ml.nearest(ctx.tree["tray"], p) for p in pts)
    smallest = rows[0]
    worst_case = min([(smallest[0], "%s to the %s, as drawn" % (smallest[1], smallest[2])), amp_min, shaft_min,
                      (board_gap, "board edge to the pocket wall")])
    R.check("2.6", "clearances measured (report; passes when every one is above zero)", worst_case[0] > 0 and board_gap > 0,
            "as drawn the five tightest are: %s; board edge to pocket wall %.3f; tightest with the amplifier moved: %.3f (%s); "
            "tightest with the shaft moved: %.3f (%s); SMALLEST CLEARANCE FOUND %.3f mm (%s)" % (
                ", ".join("%s %.3f (%s)" % (n, d, k) for d, n, k in rows[:5]), board_gap, amp_min[0], amp_min[1],
                shaft_min[0], shaft_min[1], worst_case[0], worst_case[1]))
    ctx.smallest_clearance = worst_case

    # ---- 2.7 keepouts that ask for a distance to the case walls (the Q2 heatsink)
    for k in pl.get("keepouts", []):
        if "min_distance_to_case_wall" not in k:
            continue
        x0, y0, x1, y1 = k["rect"]
        hgt = k.get("heatsink_height_allow", k.get("max_height", 0.0))
        need = k["min_distance_to_case_wall"]
        side = (1e9, "")
        per = [(x, y0) for x in np.linspace(x0, x1, 7)] + [(x, y1) for x in np.linspace(x0, x1, 7)] + \
              [(x0, y) for y in np.linspace(y0, y1, 5)] + [(x1, y) for y in np.linspace(y0, y1, 5)]
        for z in np.arange(1.0, max(hgt, 2.0), 3.0):
            for (x, y) in per:
                for kk in range(16):
                    ang = kk * math.pi / 8
                    for key in ("lid", "tray"):
                        loc, dist, _i = ml.ray(ctx.tree[key], bm(x, y, z), (math.cos(ang), math.sin(ang), 0.0))
                        if loc is not None and dist < side[0]:
                            side = (dist, "%s at height %.0f" % (key, z))
        top, n_open, n_all = 1e9, 0, 0
        for x in np.arange(x0 + 0.125, x1, 0.25):
            for y in np.arange(y0 + 0.125, y1, 0.25):
                loc, dist, _i = ml.ray(ctx.tree["lid"], bm(x, y, hgt), (0, 0, 1))
                n_all += 1
                if loc is None:
                    n_open += 1
                else:
                    top = min(top, dist)
        R.check("2.7", "%s keepout (%s): at least %.0f mm to every side wall" % (k["owner"], k["purpose"], need),
                side[0] >= need - 1e-3 and top > 0,
                "keepout x %.2f..%.2f, y %.2f..%.2f, %.0f mm tall; nearest side wall %.2f mm (%s); the lid's top is %.2f mm above a "
                "heatsink of the allowed %.0f mm, and %.0f mm above one up to %.1f mm tall (the lid height is kept as it is; the "
                "README's advice: a heatsink no taller than 25 mm, or none below 3 A of UV light); open vent slot straight above "
                "the keepout: %.1f mm2" % (x0, x1, y0, y1, hgt, side[0], side[1], top, hgt, need, hgt + top - need, n_open * 0.0625))

    # ---- 2.8 everything at once: the amplifier at each corner of its tolerance (the shaft is fixed to it and moves
    #      with it), the shaft moved further by each corner of its own tolerances, and every part and plug grown
    g = s["grow_parts"]
    e_ = sf.get("edge", "E")
    bad = []
    comb = (1e9, "")
    side_min, top_min = (1e9, ""), (1e9, "")
    amp_c, shaft_c = 1e9, 1e9
    ext = [1e9, -1e9, -1e9]                     # bushing: least y, greatest y, greatest z over all cases
    notch_seen = None
    n_cases = 0
    for ax in (-1, 1):
        for ay in (-1, 1):
            for hy in (-1, 1):
                for hz in (-1, 1):
                    dx, dy, sy_, sz_ = ax * tol, ay * tol, hy * ty, hz * tz
                    name = "all_%+d%+d%+d%+d" % (ax, ay, hy, hz)
                    case = "amplifier (%+.1f, %+.1f), shaft a further (y %+.1f, z %+.1f)" % (dx, dy, sy_, sz_)
                    hits, nb, nbool = _fit_variant(ctx, name, amp_shift=(dx, dy), shaft_shift=(sy_, sz_), grow=g,
                                                   grow_board=s["grow_board"])
                    n_cases += 1
                    bad += ["%s: %s into %s %.3f mm3" % (case, n, k_, v) for v, n, k_ in hits]
                    var = ctx.variant(name)
                    amp_c = min([amp_c] + [_clearance(ctx, t)[0] for n, gr, t in var if gr == "amp"])
                    shaft_c = min([shaft_c] + [_clearance(ctx, t, keys=("lid",), spacing=0.25)[0] for n, gr, t in var if gr == "shaft"])
                    # the bushing as it is in the file on disk, against the notch as it is in lid.stl
                    bt = [t for n, gr, t in var if n == "volume bushing"][0].reshape(-1, 3)
                    by0, by1, bz1 = float(-bt[:, 1].max()), float(-bt[:, 1].min()), float(bt[:, 2].max())
                    ext = [min(ext[0], by0), max(ext[1], by1), max(ext[2], bz1)]
                    yc, zc = (by0 + by1) / 2, float((bt[:, 2].max() + bt[:, 2].min()) / 2)
                    emp, _s = ctx.profile("lid", e_, zc)
                    gap = [(n0, n1) for n0, n1 in emp if n0 <= yc <= n1]
                    if gap:
                        notch_seen = gap[0]
                        d_side = min(by0 - gap[0][0], gap[0][1] - by1)
                    else:
                        d_side = -1.0
                    d_top = min(_notch_top(ctx, e_, y_) for y_ in (by0 + 0.05, yc, by1 - 0.05)) - bz1
                    if d_side < side_min[0]:
                        side_min = (d_side, case)
                    if d_top < top_min[0]:
                        top_min = (d_top, case)
    for d_, what in ((amp_c, "the amplifier to the lid"), (shaft_c, "the volume bushing or shaft to its notch (nearest point)"),
                     (side_min[0], "the volume bushing to the side of its notch; " + side_min[1]),
                     (top_min[0], "the volume bushing to the top of its notch; " + top_min[1])):
        if d_ < comb[0]:
            comb = (d_, what)
    R.check("2.8", "fit with everything at once: amplifier moved +/-%.1f in x and y with its shaft, the shaft a further +/-%.1f along "
            "the wall and +/-%.1f in height, every part and plug grown %.1f mm (%d cases)" % (tol, ty, tz, g, n_cases),
            not bad and side_min[0] > 0 and top_min[0] > 0,
            ("all 0 mm3" if not bad else "; ".join(bad[:6])) +
            "; bushing as read back from the moved-and-grown files: y from %.3f to %.3f, top up to z %.3f; notch in lid.stl: y %s, "
            "top z %.3f; CLEARANCE TO THE SIDE OF THE NOTCH at least %.3f mm; CLEARANCE TO THE TOP OF THE NOTCH at least %.3f mm; "
            "nearest point, sampled: amplifier %.3f mm, bushing and shaft %.3f mm; SMALLEST CLEARANCE, MOVED AND GROWN: %.3f mm (%s)" % (
                ext[0], ext[1], ext[2], ("%.3f to %.3f" % notch_seen) if notch_seen else "NOT FOUND",
                _notch_top(ctx, e_, sf["y"]), side_min[0], top_min[0], amp_c, shaft_c, comb[0], comb[1]))
    ctx.combined_clearance = comb
    ctx.combined_side, ctx.combined_top = side_min[0], top_min[0]


# ============================================================ 3 openings
def _opening_box(ctx, o, z0, z1, over=0.3):
    a0 = o["centre_along_edge"] - o["width"] / 2 - o["tolerance_along_edge"]
    a1 = o["centre_along_edge"] + o["width"] / 2 + o["tolerance_along_edge"]
    e = o["edge"]
    if e == "W":
        return (ctx.out_x0 - over, ctx.in_x0 + over, a0, a1, z0, z1)
    if e == "E":
        return (ctx.in_x1 - over, ctx.out_x1 + over, a0, a1, z0, z1)
    if e == "N":
        return (a0, a1, ctx.out_y0 - over, ctx.in_y0 + over, z0, z1)
    return (a0, a1, ctx.in_y1 - over, ctx.out_y1 + over, z0, z1)


def check_openings(ctx, R):
    s = SPEC
    blocked, lines = [], []
    for o in ctx.pl["case_openings"]:
        zlo, zhi = o["z_bottom"] - o["tolerance_z"], o["z_top"] + o["tolerance_z"]
        bx = _opening_box(ctx, o, zlo, zhi)
        tris = box_b(*bx)
        vl, _b = ml.intersection_volume(tris, ctx.mt["lid"])
        vt, _b = ml.intersection_volume(tris, ctx.mt["tray"])
        # second opinion: sample points, no boolean
        n_in = 0
        for x in np.arange(bx[0] + 0.1, bx[1], 0.4):
            for y in np.arange(bx[2] + 0.05, bx[3], 0.5):
                for z in np.arange(bx[4] + 0.05, bx[5], 0.45):
                    if ctx.inside("lid", x, y, z) or ctx.inside("tray", x, y, z):
                        n_in += 1
        full = (bx[1] - bx[0]) * (bx[3] - bx[2]) * (bx[5] - bx[4])
        lines.append("%s %.2f x %.2f (z %.2f..%.2f): lid %.4f, tray %.4f mm3, %d sample points in plastic" % (
            o["ref"], bx[3] - bx[2] if o["edge"] in "WE" else bx[1] - bx[0], bx[5] - bx[4], bx[4], bx[5], vl, vt, n_in))
        if vl > s["vol_eps"] or vt > s["vol_eps"] or n_in:
            blocked.append("%s (%.2f of %.1f mm3 blocked: lid %.2f, tray %.2f)" % (o["ref"], vl + vt, full, vl, vt))
    R.check("3.1", "every opening rectangle with its tolerances is free of lid and tray material through the whole wall "
            "(the whole rectangle, below the split line too)",
            not blocked, ("all free; " if not blocked else "BLOCKED: " + ", ".join(blocked) + "; ") + "; ".join(lines))


    # ---- measured notches
    meas = {e: ctx.notches_measured(e) for e in "WSEN"}
    R.info("notches measured in lid.stl at z = 0.3: " + "; ".join(
        "%s wall: %s" % (e, ", ".join("%.2f..%.2f (%.2f wide)" % (a, b, b - a) for a, b in meas[e]) or "none") for e in "WSEN"))
    narrow, lines = [], []
    for o in ctx.pl["case_openings"]:
        pw = plug_width(o["plug_allowed"])
        hit = [(a, b) for a, b in meas[o["edge"]] if a <= o["centre_along_edge"] <= b]
        w = (hit[0][1] - hit[0][0]) if hit else 0.0
        need = max(o["width"] + 2 * o["tolerance_along_edge"], (pw + s["plug_margin"]) if pw else 0.0)
        why = (" (plug %.2f + %.1f)" % (pw, s["plug_margin"])) if pw else ""
        if o.get("part") == "amplifier" and pw:
            # the shaft: its bushing, moved by the shaft's own tolerance AND the amplifier's, grown, plus the margin
            amp = ctx.pl["amplifier"]
            tol_s = max(o["tolerance_along_edge"], amp["shaft"]["tolerance_y"])
            need2 = pw + 2 * (tol_s + amp["outline_tolerance"]) + 2 * s["grow_parts"] + s["plug_margin"]
            if need2 > need:
                need = need2
                why = " (bushing %.1f + 2 x (%.1f + %.1f) + 2 x %.1f + %.1f)" % (pw, tol_s, amp["outline_tolerance"], s["grow_parts"],
                                                                                s["plug_margin"])
        lines.append("%s notch %.2f wide, needs %.2f%s" % (o["ref"], w, need, why))
        if w < need - 0.02:
            narrow.append(o["ref"])
    R.check("3.2", "each notch is at least the opening width with tolerance, never narrower than its plug + 1 mm, and the shaft "
            "notch wide enough for the bushing with both tolerances and the growth",
            not narrow, "; ".join(lines) + ("" if not narrow else "; TOO NARROW: " + ", ".join(narrow)))
    strips, thin = [], []
    for e in "WSEN":
        ms = sorted(meas[e])
        for (a0, a1), (b0, b1) in zip(ms, ms[1:]):
            strips.append("%s %.2f" % (e, b0 - a1))
            if b0 - a1 < s["strip_min"] - 0.01:
                thin.append("%s wall %.2f mm at %.1f" % (e, b0 - a1, a1))
    R.check("3.3", "every strip of wall between two notches is at least %.0f mm wide" % s["strip_min"], not thin,
            "strips: " + ", ".join(strips) + ("" if not thin else "; TOO THIN: " + ", ".join(thin)))
    # AUX: a south notch that holds no opening centre
    cents = [o["centre_along_edge"] for o in ctx.pl["case_openings"] if o["edge"] == "S"]
    free = [(a, b) for a, b in meas["S"] if not any(a <= c <= b for c in cents)]
    ok, det = False, "no free notch found in the south wall"
    if len(free) == 1:
        a, b = free[0]
        top = _notch_top(ctx, "S", (a + b) / 2)
        ok = abs((b - a) - s["aux_w"]) < 0.05 and abs(top - s["aux_h"]) < 0.05
        det = "x %.2f..%.2f, %.2f wide, %.2f tall" % (a, b, b - a, top)
    elif free:
        det = "%d free notches: %s" % (len(free), free)
    R.check("3.4", "one extra AUX notch, %.0f mm wide and %.0f mm tall, in a free part of the south wall" % (s["aux_w"], s["aux_h"]), ok, det)
    # open at the bottom edge and tall enough
    bad, lines = [], []
    for o in ctx.pl["case_openings"]:
        e, c = o["edge"], o["centre_along_edge"]
        low = [(a, b) for a, b in ctx.notches_measured(e, z=ctx.tray_top + 0.02) if a <= c <= b]
        top = _notch_top(ctx, e, c)
        need = o["z_top"] + o["tolerance_z"]
        lines.append("%s top %.2f (needs %.2f)" % (o["ref"], top, need))
        if not low or top < need - 0.02:
            bad.append(o["ref"])
    R.check("3.5", "every notch is open at the lid's bottom edge and runs up to z_top + tolerance_z", not bad,
            ", ".join(lines) + ("" if not bad else "; BAD: " + ", ".join(bad)))
    # ---- 3.6 the tray wall is cut only by the shallow reliefs
    exp = []
    for o in ctx.pl["case_openings"]:
        band = o["tolerance_z"] - o["z_bottom"]
        if band > 1e-9:
            half = o["width"] / 2 + o["tolerance_along_edge"]
            exp.append([o["edge"], o["centre_along_edge"] - half, o["centre_along_edge"] + half, band + s["relief_margin"], [o["ref"]]])
    want = []
    for e in "WSEN":
        cur = None
        for r in sorted([r for r in exp if r[0] == e], key=lambda r: r[1]):
            if cur is not None and r[1] - cur[2] < s["strip_min"]:      # closer than 4 mm: one relief, like the notch above
                cur[2], cur[3] = max(cur[2], r[2]), max(cur[3], r[3])
                cur[4] += r[4]
            else:
                cur = [r[0], r[1], r[2], r[3], list(r[4])]
                want.append(cur)
    zbot = float(ctx.mV["tray"][:, 2].min())
    fl, _d, _i = ml.ray(ctx.tree["tray"], bm(ctx.bw / 2, ctx.bh / 2, -ctx.bt - 0.5), (0, 0, -1))
    floor_top = fl.z if fl is not None else 0.0
    found = []
    for e in "WSEN":
        emp, _s = ctx.profile("tray", e, ctx.tray_top - 0.05)
        lo, hi = ctx.wall_span(e)
        for a0, a1 in emp:
            if not (a0 > lo - 1.0 and a1 < hi + 1.0):
                continue
            if e in "WE":
                o0, o1 = (ctx.out_x0, ctx.in_x0) if e == "W" else (ctx.in_x1, ctx.out_x1)
            else:
                o0, o1 = (ctx.out_y0, ctx.in_y0) if e == "N" else (ctx.in_y1, ctx.out_y1)
            deps = []
            for al in np.arange(a0 + 0.15, a1 - 0.1, 0.7):
                for off in (o0 + 0.3, (o0 + o1) / 2, o1 - 0.3):          # outer face, middle, inner face of the wall
                    pnt = (off, al) if e in "WE" else (al, off)
                    loc, _d, _i = ml.ray(ctx.tree["tray"], bm(pnt[0], pnt[1], ctx.tray_top + 1.0), (0, 0, -1))
                    deps.append(ctx.tray_top - (loc.z if loc is not None else -99.0))
            found.append((e, a0, a1, min(deps), max(deps)))
    lines, bad = [], []
    used = set()
    for w in want:
        m = [f for f in found if f[0] == w[0] and abs(f[1] - w[1]) < 0.05 and abs(f[2] - w[2]) < 0.05]
        if not m:
            bad.append("no relief found under %s (%s wall %.2f..%.2f)" % ("+".join(w[4]), w[0], w[1], w[2]))
            continue
        f = m[0]
        used.add(f)
        left = (ctx.tray_top - f[4]) - zbot
        above_floor = (ctx.tray_top - f[4]) - floor_top
        lines.append("under %s: %s wall %.2f..%.2f, %.2f wide, lowered %.3f to %.3f mm (wanted %.2f = band %.2f + %.1f), "
                     "%.2f mm of wall left, %.2f mm above the tray's inside floor" % (
                         "+".join(w[4]), f[0], f[1], f[2], f[2] - f[1], f[3], f[4], w[3], w[3] - s["relief_margin"], s["relief_margin"],
                         left, above_floor))
        if abs(f[3] - w[3]) > 0.03 or abs(f[4] - w[3]) > 0.03 or left < s["relief_min_wall"] - 1e-3 or above_floor < 1.0:
            bad.append("relief under %s has the wrong depth or leaves too little wall" % "+".join(w[4]))
    for f in found:
        if f not in used:
            bad.append("the tray wall is cut where no relief belongs: %s wall %.2f..%.2f, %.2f deep" % (f[0], f[1], f[2], f[4]))
    R.check("3.6", "tray wall: cut only by one shallow relief under each opening whose band goes below the board's top "
            "(band + %.1f deep, at least %.0f mm of wall left, floor not reached)" % (s["relief_margin"], s["relief_min_wall"]),
            not bad, "%d reliefs wanted, %d cuts found in the tray wall's top; %s%s" % (
                len(want), len(found), "; ".join(lines) or "none", "" if not bad else "; WRONG: " + "; ".join(bad)))
    ctx.reliefs_measured = found

    # ---- 3.7 every barrel jack (12V IN J1, UV OUT J7) has its opening on its plug's axis.  The axis is taken from
    #      the jack itself (parts[...].mating: the middle of its plug face and axis_z), not from case_openings.
    w = s["wall"]
    lines, bad = [], []
    by_ref = {}
    for o in ctx.pl["case_openings"]:
        by_ref[o["ref"]] = o
        if "part" in o:
            by_ref.setdefault(o["part"], o)
    jacks = [p for p in ctx.pl["parts"] if "plug_diameter" in p.get("mating", {})]
    for p in jacks:
        m = p["mating"]
        e = m["side"]
        k_ = 1 if e in "WE" else 0                                 # the face runs along y (W, E) or along x (S, N)
        ax = (m["face"][0][k_] + m["face"][1][k_]) / 2
        zc = m["axis_z"]
        o = by_ref.get(p["ref"])
        pw = plug_width(o["plug_allowed"]) if o else None
        r = max(m["plug_diameter"], pw or 0.0) / 2
        need = r + s["plug_margin"] / 2                           # plug radius + half the plug margin, all round
        name = "%s (%s)" % (p["ref"], o["label"] if o else p.get("label", "?"))
        if o is None:
            bad.append("%s has no opening in case_openings" % p["ref"])
            lines.append("%s: NO OPENING in the placement file" % name)
            continue
        if o["edge"] != e:
            bad.append("%s opening is on the %s wall, its plug comes out of the %s side" % (p["ref"], o["edge"], e))
        off_a = o["centre_along_edge"] - ax
        off_z = (o["z_bottom"] + o["z_top"]) / 2 - zc
        # measured in lid.stl at the axis height: the notch that holds the axis, and how much room on each side
        emp, _s = ctx.profile("lid", e, zc)
        lo, hi = ctx.wall_span(e)
        hit = [(a_, b_) for a_, b_ in emp if a_ <= ax <= b_ and a_ > lo - 1.0 and b_ < hi + 1.0]
        if hit:
            left, right = ax - hit[0][0], hit[0][1] - ax
            top = _notch_top(ctx, e, ax)
        else:
            left = right = -1.0
            top = 0.0
        # a disc of radius `need` round the axis, through the whole wall (inner face, middle, outer face), lid and tray
        if e in "WE":
            offs = (ctx.out_x0 + 0.3, ctx.in_x0 - w / 2, ctx.in_x0 - 0.3) if e == "W" else (ctx.in_x1 + 0.3, ctx.in_x1 + w / 2, ctx.out_x1 - 0.3)
        else:
            offs = (ctx.out_y0 + 0.3, ctx.in_y0 - w / 2, ctx.in_y0 - 0.3) if e == "N" else (ctx.in_y1 + 0.3, ctx.in_y1 + w / 2, ctx.out_y1 - 0.3)
        n_pts, n_in = 0, 0
        for off in offs:
            for rr in (0.0, r / 2, r, need - 0.01):
                for kk in range(24 if rr > 0 else 1):
                    th = kk * math.pi / 12
                    al, zz = ax + rr * math.cos(th), zc + rr * math.sin(th)
                    pnt = (off, al) if e in "WE" else (al, off)
                    n_pts += 1
                    if ctx.inside("lid", pnt[0], pnt[1], zz) or ctx.inside("tray", pnt[0], pnt[1], zz):
                        n_in += 1
        lines.append("%s: axis at %s %.3f, z %.2f (from the jack); opening in the placement file centred %.3f mm off along the "
                     "wall and %.3f mm off in height; notch in lid.stl at the axis height %s, room each side of the axis %.3f / %.3f "
                     "(needs %.2f = plug %.1f / 2 + %.1f / 2), notch top %.2f (needs %.2f); disc of %.2f mm round the axis through "
                     "the wall: %d of %d points in plastic" % (
                         name, EDGE_AXIS[e], ax, zc, off_a, off_z,
                         ("%.3f..%.3f" % hit[0]) if hit else "NOT FOUND", left, right, need, 2 * r, s["plug_margin"], top,
                         zc + need, 2 * need, n_in, n_pts))
        if abs(off_a) > 0.05 or abs(off_z) > 0.05 or not hit or min(left, right) < need - 0.02 or top < zc + need - 0.02 or n_in:
            bad.append(name)
    R.check("3.7", "every barrel jack opening (%s) lines up with its plug's axis: centred on the jack's axis in the placement file, "
            "room for the plug + %.0f mm round the axis in lid.stl, and a disc that size free through the whole wall" % (
                ", ".join("%s %s" % (p["ref"], by_ref[p["ref"]]["label"]) if p["ref"] in by_ref else p["ref"] for p in jacks),
                s["plug_margin"]),
            bool(jacks) and not bad, "%d barrel jacks; %s%s" % (len(jacks), "; ".join(lines) or "none",
                                                               "" if not bad else "; OFF THE AXIS OR BLOCKED: " + ", ".join(bad)))



def _notch_top(ctx, edge, along):
    """Height of the first plastic above the split line in the lid wall's centre."""
    w = SPEC["wall"]
    off = {"W": ctx.in_x0 - w / 2, "E": ctx.in_x1 + w / 2, "N": ctx.in_y0 - w / 2, "S": ctx.in_y1 + w / 2}[edge]
    p = (off, along) if edge in "WE" else (along, off)
    loc, dist, _i = ml.ray(ctx.tree["lid"], bm(p[0], p[1], ctx.tray_top - 0.5), (0, 0, 1))
    return (loc.z if loc is not None else 1e9)


# ============================================================ 4 seating
def _round_loops(loops, d, tol=0.12):
    """Loops that are circles of about diameter d."""
    out = []
    for L in loops:
        r = (L["r_min"] + L["r_max"]) / 2
        if L["closed"] and L["r_max"] - L["r_min"] < 0.05 and abs(2 * r - d) < tol:
            out.append(L)
    return out


def check_seating(ctx, R):
    s, pl = SPEC, ctx.pl
    tt, mk = ctx.tree["tray"], ctx.tree["mock"]
    posts = pl["holes"][:4]
    # 4.1 rests on all four posts
    lines, bad = [], []
    for h in posts:
        gaps = []
        for k in range(8):
            a = k * math.pi / 4 + 0.2
            x, y = h["x"] + 2.4 * math.cos(a), h["y"] + 2.4 * math.sin(a)
            up, _d, _i = ml.ray(mk, bm(x, y, -ctx.bt - 3.0), (0, 0, 1))          # board underside
            dn, _d, _i = ml.ray(tt, bm(x, y, 5.0), (0, 0, -1))                    # post top
            gaps.append((up.z if up is not None else 9e9) - (dn.z if dn is not None else -9e9))
        g = max(abs(v) for v in gaps)
        lines.append("%s gap %.4f" % (h["ref"], g))
        if g > 0.01:
            bad.append(h["ref"])
    R.check("4.1", "the board's underside rests on all four posts", not bad,
            "largest gap between board underside and post top, 8 points per post: " + ", ".join(lines))
    # 4.2 pilot coaxial with the board hole
    zs = -ctx.bt - 2.0
    loops = ml.slice_loops(ctx.mV["tray"], ctx.F["tray"], zs)
    pil = _round_loops(loops, s["pilot_d"])
    pst = _round_loops(loops, s["post_d"])
    lines, bad = [], []
    post_r = {}
    for h in posts:
        hx, hy = h["x"], -h["y"]
        pc = [L for L in pil if math.hypot(L["centroid"][0] - hx, L["centroid"][1] - hy) < 2.0]
        oc = [L for L in pst if math.hypot(L["centroid"][0] - hx, L["centroid"][1] - hy) < 2.0]
        if not pc or not oc:
            bad.append(h["ref"])
            lines.append("%s: no %.1f mm pilot / %.0f mm post found within 2 mm of the board hole" % (h["ref"], s["pilot_d"], s["post_d"]))
            continue
        off = math.hypot(pc[0]["centroid"][0] - hx, pc[0]["centroid"][1] - hy)
        offp = math.hypot(oc[0]["centroid"][0] - hx, oc[0]["centroid"][1] - hy)
        dp = 2 * pc[0]["r_max"]
        do = 2 * oc[0]["r_max"]
        post_r[h["ref"]] = (oc[0]["centroid"], oc[0]["r_max"])
        bot, _d, _i = ml.ray(tt, bm(h["x"], h["y"], 5.0), (0, 0, -1))
        top, _d, _i = ml.ray(tt, bm(h["x"] + 2.4, h["y"], 5.0), (0, 0, -1))
        depth = (top.z - bot.z) if (bot is not None and top is not None) else 0.0
        flo, _d, _i = ml.ray(tt, bm(h["x"] + (8.0 if h["x"] < ctx.bw / 2 else -8.0), h["y"] + (8.0 if h["y"] < ctx.bh / 2 else -8.0), 5.0), (0, 0, -1))
        ph = (top.z - flo.z) if (flo is not None and top is not None) else 0.0
        lines.append("%s pilot axis off by %.4f, pilot d %.3f x %.2f deep, post d %.3f (axis off %.4f), post height %.3f" % (
            h["ref"], off, dp, depth, do, offp, ph))
        if off > s["coax_tol"] or offp > s["coax_tol"] or abs(dp - s["pilot_d"]) > 0.05 or abs(do - s["post_d"]) > 0.05 \
                or depth < s["post_pilot_min"] - 0.01 or abs(ph - s["post_h"]) > 0.02:
            bad.append(h["ref"])
    R.check("4.2", "each post: %.0f mm across, %.0f mm tall, %.1f mm pilot hole coaxial with its board hole within %.2f mm, at least %.0f mm deep" % (
        s["post_d"], s["post_h"], s["pilot_d"], s["coax_tol"], s["post_pilot_min"]), not bad, "; ".join(lines))
    # 4.3 pads
    near = []
    for p in pl["parts"]:
        for pin in p["pins"]:
            pr = max(pin.get("pad_size") or [pin.get("pad", 0.0)]) / 2.0
            if "pad_size" in pin and pin["pad_size"]:
                pr = math.hypot(pin["pad_size"][0], pin["pad_size"][1]) / 2.0
            for h in posts:
                (cx, cy), r = post_r.get(h["ref"], ((h["x"], -h["y"]), s["post_d"] / 2))
                gap = math.hypot(pin["x"] - cx, -pin["y"] - cy) - pr - r
                near.append((gap, "%s pin %s to post %s" % (p["ref"], pin["name"], h["ref"])))
    stand = []
    for h in pl["holes"][4:]:
        for hp in posts:
            (cx, cy), r = post_r.get(hp["ref"], ((hp["x"], -hp["y"]), s["post_d"] / 2))
            gap = math.hypot(h["x"] - cx, -h["y"] - cy) - h["clear_diameter"] / 2 - r
            stand.append((gap, "%s to post %s" % (h["ref"], hp["ref"])))
    near.sort()
    stand.sort()
    R.check("4.3", "no solder pad lies over a post or within %.0f mm of one" % s["pad_post_gap"],
            near[0][0] >= s["pad_post_gap"] and stand[0][0] > 0,
            "%d pad-to-post distances; the three nearest: %s; also (not a pad): the amplifier standoff screw's %.0f mm clear area "
            "under the board is %.2f mm from a post (%s) and must only stay off it" % (
                len(near), "; ".join("%s %.2f mm" % (n, g) for g, n in near[:3]), pl["holes"][4]["clear_diameter"], stand[0][0], stand[0][1]))
    # 4.4 air under the board
    low = (1e9, None)
    n = 0
    for x in np.arange(0.5, ctx.bw, 1.5):
        for y in np.arange(0.5, ctx.bh, 1.5):
            if any(math.hypot(x - c[0], -y - c[1]) < r + 0.25 for c, r in post_r.values()) or \
                    (not post_r and any(math.hypot(x - h["x"], y - h["y"]) < s["post_d"] / 2 + 0.25 for h in posts)):
                continue
            loc, d, _i = ml.ray(tt, bm(x, y, -ctx.bt - 1e-4), (0, 0, -1))
            n += 1
            d = d if loc is not None else 1e9
            if d < low[0]:
                low = (d, (x, y))
    R.check("4.4", "at least %.0f mm of air under the board everywhere off the posts" % s["air_under_min"], low[0] >= s["air_under_min"] - 1e-6,
            "%d points on a 1.5 mm grid; least air %.3f mm at (%.1f, %.1f)" % (n, low[0], low[1][0], low[1][1]))
    # 4.5 tray walls stop at the board's top; floor and wall thickness
    c = bm(ctx.bw / 2, ctx.bh / 2, -ctx.bt - 2.0)
    f1, _d, _i = ml.ray(tt, c, (0, 0, -1))
    hits = ml.all_hits(tt, c, (0, 0, -1))
    floor_t = hits[1] - hits[0] if len(hits) >= 2 else 0.0
    walls = {}
    for name, d in (("W", (-1, 0, 0)), ("E", (1, 0, 0)), ("N", (0, 1, 0)), ("S", (0, -1, 0))):
        hh = ml.all_hits(tt, bm(ctx.bw / 2 + 3.0, ctx.bh / 2 + 3.0, -ctx.bt - 2.0), d)
        walls[name] = (hh[0], hh[1] - hh[0]) if len(hh) >= 2 else (0.0, 0.0)
    pocket = (ctx.bw / 2 + 3.0 - walls["W"][0], ctx.bw / 2 + 3.0 + walls["E"][0], ctx.bh / 2 + 3.0 - walls["N"][0], ctx.bh / 2 + 3.0 + walls["S"][0])
    gaps = (0 - pocket[0], pocket[1] - ctx.bw, 0 - pocket[2], pocket[3] - ctx.bh)
    ok = abs(ctx.tray_top) < 0.01 and abs(floor_t - s["floor"]) < 0.02 and all(abs(w[1] - s["wall"]) < 0.02 for w in walls.values()) \
        and all(abs(g - s["clearance"]) < 0.02 for g in gaps)
    R.check("4.5", "tray: walls stop at the board's top surface, floor %.1f, walls %.1f, pocket %.1f mm clear all round" % (
        s["floor"], s["wall"], s["clearance"]), ok,
        "tray wall top is %.4f mm from the board's top; floor %.3f thick; walls W %.3f E %.3f N %.3f S %.3f; "
        "pocket x %.3f..%.3f, y %.3f..%.3f (gaps to the board W %.3f E %.3f N %.3f S %.3f)" % (
            ctx.tray_top, floor_t, walls["W"][1], walls["E"][1], walls["N"][1], walls["S"][1],
            pocket[0], pocket[1], pocket[2], pocket[3], gaps[0], gaps[1], gaps[2], gaps[3]))


def _cluster(intervals, gap):
    """Join intervals that are closer than `gap` (a hole through a column or a
    tab splits it in two on the sampling line)."""
    out = []
    for a, b in sorted(intervals):
        if out and a - out[-1][1] < gap:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _subtract(intervals, cuts):
    out = []
    for a, b in intervals:
        parts = [(a, b)]
        for c0, c1 in cuts:
            nxt = []
            for p0, p1 in parts:
                if c1 <= p0 or c0 >= p1:
                    nxt.append((p0, p1))
                else:
                    if c0 > p0:
                        nxt.append((p0, c0))
                    if c1 < p1:
                        nxt.append((c1, p1))
            parts = nxt
        out += parts
    return out


# ============================================================ 5 lid on tray
def _screw_axes(ctx):
    """Find the lid screw holes and the tray pilot holes by slicing the meshes."""
    s = SPEC
    zl = ctx.tray_top + 2.0
    lid_lo = ml.slice_loops(ctx.mV["lid"], ctx.F["lid"], zl)
    # a clearance hole is a loop round EMPTY space: since B.5 the 4.37 x 2.4 mm strip of lid wall between the UV OUT
    # notch and the long south notch is a solid loop of nearly the same size and area, and must not be counted
    clear = [L for L in lid_lo if L["closed"] and abs(L["area"] - s["col_clear"] ** 2) < 1.2 and
             (L["bbox"][1] - L["bbox"][0]) < 4.5 and (L["bbox"][3] - L["bbox"][2]) < 4.5 and
             not ml.inside(ctx.tree["lid"], (L["centroid"][0], L["centroid"][1], zl))]
    zc = (ctx.lid_top + ctx.tray_top) / 2 + 6.0
    cb = _round_loops(ml.slice_loops(ctx.mV["lid"], ctx.F["lid"], zc), s["cbore_d"])
    zt = ctx.tray_top - 3.0
    tp = [L for L in _round_loops(ml.slice_loops(ctx.mV["tray"], ctx.F["tray"], zt), s["pilot_d"])
          if not (ctx.in_x0 < L["centroid"][0] < ctx.in_x1 and -ctx.in_y1 < L["centroid"][1] < -ctx.in_y0)]
    return clear, cb, tp


def check_lid_tray(ctx, R):
    s = SPEC
    lt, tt = ctx.tree["lid"], ctx.tree["tray"]
    vol, box = ml.intersection_volume(ctx.mt["lid"], ctx.mt["tray"])
    R.check("5.1", "lid and tray do not cut into each other", vol <= s["vol_eps"], "intersection volume %.6f mm3" % vol)
    # 5.2 contact on the split plane
    tris = ctx.mt["lid"]
    nrm, area = ml.tri_normals_areas(tris)
    zmin = float(ctx.mV["lid"][:, 2].min())
    rim = (nrm[:, 2] < -0.99) & (np.abs(tris[:, :, 2] - zmin).max(axis=1) < 1e-4)
    rim_area = float(area[rim].sum())
    rng = np.random.default_rng(5)
    touch = tot = 0.0
    for t, a_ in zip(tris[rim], area[rim]):
        k = max(1, int(a_ / 0.5))
        u = rng.random((k, 2))
        fl = u.sum(axis=1) > 1
        u[fl] = 1 - u[fl]
        pts = t[0] + u[:, :1] * (t[1] - t[0]) + u[:, 1:] * (t[2] - t[0])
        for p in pts:
            tot += a_ / k
            if ml.nearest(tt, p) < 1e-3:
                touch += a_ / k
    R.check("5.2", "lid stands on the tray's walls: they touch on the split plane, which is the board's top surface",
            abs(zmin - ctx.tray_top) < 1e-6 and abs(ctx.tray_top) < 0.01 and touch > 200.0,
            "lid's lowest face z %.4f, tray's highest face z %.4f (board top = 0); lid rim area %.1f mm2, of which %.1f mm2 "
            "rests on tray plastic" % (zmin, ctx.tray_top, rim_area, touch))
    # 5.3 coaxial
    clear, cb, tp = _screw_axes(ctx)
    lines, bad = [], []
    pairs = []
    for L in tp:
        cx, cy = L["centroid"]
        c1 = min(clear, key=lambda q: math.hypot(q["centroid"][0] - cx, q["centroid"][1] - cy)) if clear else None
        c2 = min(cb, key=lambda q: math.hypot(q["centroid"][0] - cx, q["centroid"][1] - cy)) if cb else None
        o1 = math.hypot(c1["centroid"][0] - cx, c1["centroid"][1] - cy) if c1 else 9e9
        o2 = math.hypot(c2["centroid"][0] - cx, c2["centroid"][1] - cy) if c2 else 9e9
        cw = min(c1["bbox"][1] - c1["bbox"][0], c1["bbox"][3] - c1["bbox"][2]) if c1 else 0.0
        lines.append("at (%.2f, %.2f): pilot d %.3f; lid hole %.3f across, axis off %.4f; counterbore d %.3f, axis off %.4f" % (
            cx, -cy, 2 * L["r_max"], cw, o1, 2 * c2["r_max"] if c2 else 0.0, o2))
        if o1 > s["coax_tol"] or o2 > s["coax_tol"] or cw < s["col_clear"] - 0.05:
            bad.append((cx, cy))
        pairs.append((cx, cy))
    ok = len(tp) == 4 and len(clear) == 4 and len(cb) == 4 and not bad
    R.check("5.3", "four lid screw holes (%.1f clearance, %.1f counterbore) coaxial with the tray's %.1f pilot holes within %.2f mm" % (
        s["col_clear"], s["cbore_d"], s["pilot_d"], s["coax_tol"]), ok,
        "found %d tray pilots, %d lid clearance holes, %d counterbores; %s" % (len(tp), len(clear), len(cb), "; ".join(lines)))
    ctx.screw_axes = pairs
    # 5.4 wall round each hole
    lines = []
    worst = 1e9
    for (cx, cy) in pairs:
        wl = 1e9
        for z in (ctx.tray_top + 2.0, ctx.tray_top + 8.0, (ctx.lid_top + ctx.tray_top) / 2, ctx.lid_top - 3.0):
            for k in range(72):
                a = k * math.pi / 36 + 0.01
                hh = ml.all_hits(lt, (cx, cy, z), (math.cos(a), math.sin(a), 0))
                if len(hh) >= 2:
                    wl = min(wl, hh[1] - hh[0])
                else:
                    wl = 0.0
        wt = 1e9
        for z in (ctx.tray_top - 2.0, ctx.tray_top - 6.0):
            for k in range(72):
                a = k * math.pi / 36 + 0.01
                hh = ml.all_hits(tt, (cx, cy, z), (math.cos(a), math.sin(a), 0))
                if len(hh) >= 2:
                    wt = min(wt, hh[1] - hh[0])
                else:
                    wt = 0.0
        lines.append("(%.1f, %.1f): lid %.3f, tray %.3f" % (cx, -cy, wl, wt))
        worst = min(worst, wl, wt)
    R.check("5.4", "column wall at least %.0f mm thick all round each screw hole" % s["col_wall_min"],
            len(pairs) == 4 and worst >= s["col_wall_min"] - 1e-3,
            "thinnest wall round each hole, 72 directions at several heights: %s; thinnest overall %.3f mm" % ("; ".join(lines), worst))
    # 5.5 screw reach
    lines, bad = [], []
    for (cx, cy) in pairs:
        seat = None
        for dx, dy in ((0, 2.4), (0, -2.4), (2.4, 0), (-2.4, 0)):
            loc, _d, _i = ml.ray(lt, (cx + dx, cy + dy, ctx.lid_top + 5.0), (0, 0, -1))
            if loc is not None:
                seat = loc.z if seat is None else max(seat, loc.z)
        thru, _d, _i = ml.ray(lt, (cx, cy, ctx.lid_top + 5.0), (0, 0, -1))
        pb, _d, _i = ml.ray(tt, (cx, cy, ctx.tray_top + 5.0), (0, 0, -1))
        depth = ctx.tray_top - pb.z if pb is not None else 0.0
        reach = s["screw_len"] - (seat - ctx.tray_top) if seat is not None else -1.0
        head_below = ctx.lid_top - (seat + s["screw_head_h"]) if seat is not None else -1.0
        lines.append("(%.1f, %.1f): head seat at z %.3f, screw reaches %.3f mm into the tray, pilot %.3f deep, head top %.2f below the lid's top%s" % (
            cx, -cy, seat if seat is not None else float("nan"), reach, depth, head_below, "" if thru is None else " [HOLE NOT THROUGH]"))
        if reach < s["reach_min"] - 1e-3 or depth < s["col_pilot_min"] - 1e-3 or depth < reach + 0.5 - 1e-3 or head_below < 0 or thru is not None:
            bad.append((cx, cy))
    R.check("5.5", "M3 x %.0f: head below the lid's top, reaches at least %.0f mm into the tray column, pilot at least %.0f mm deep" % (
        s["screw_len"], s["reach_min"], s["col_pilot_min"]), len(pairs) == 4 and not bad, "; ".join(lines))
    # 5.6 columns against notches
    lines, bad = [], []
    for e in "WSEN":
        _emp, sol = ctx.profile("lid", e, ctx.tray_top + 0.3, out=0.5)
        notches = ctx.notches_measured(e)
        for c0, c1 in _cluster(sol, 4.0):
            gaps = [max(a - c1, c0 - b) for a, b in notches]
            g = min(gaps) if gaps else 1e9
            lines.append("%s wall column %.2f..%.2f: %s" % (e, c0, c1, ("%.2f mm to the nearest notch" % g) if gaps else "no notch on this wall"))
            if g < s["col_notch_gap"] - 0.01:
                bad.append("%s %.2f..%.2f (%.2f)" % (e, c0, c1, g))
    R.check("5.6", "screw columns stand outside the walls and stay at least %.0f mm from every notch" % s["col_notch_gap"],
            not bad and len(lines) == 8, "; ".join(lines) + ("" if not bad else "; TOO CLOSE: " + ", ".join(bad)))
    # 5.7 same footprint, wall and top thickness, inside height
    def outer(loops):
        return max(loops, key=lambda L: L["area"]) if loops else None
    lo = outer(ml.slice_loops(ctx.mV["lid"], ctx.F["lid"], ctx.lid_top - SPEC["lid_top"] - 3.0))
    to = outer(ml.slice_loops(ctx.mV["tray"], ctx.F["tray"], ctx.tray_top - 2.0))
    dbb = max(abs(a - b) for a, b in zip(lo["bbox"], to["bbox"]))
    c = bm(ctx.bw / 2 + 3.0, ctx.bh / 2 + 3.0, ctx.lid_top - SPEC["lid_top"] - 3.0)
    walls = {}
    for name, d in (("W", (-1, 0, 0)), ("E", (1, 0, 0)), ("N", (0, 1, 0)), ("S", (0, -1, 0))):
        hh = ml.all_hits(lt, c, d)
        walls[name] = (hh[0], hh[1] - hh[0]) if len(hh) >= 2 else (0.0, 0.0)
    up = ml.all_hits(lt, bm(10.0, 40.0, 1.0), (0, 0, 1))
    in_h = 1.0 + up[0] - ctx.tray_top if up else 0.0
    top_t = up[1] - up[0] if len(up) >= 2 else 0.0
    cav = (ctx.bw / 2 + 3.0 - walls["W"][0], ctx.bw / 2 + 3.0 + walls["E"][0], ctx.bh / 2 + 3.0 - walls["N"][0], ctx.bh / 2 + 3.0 + walls["S"][0])
    ok = dbb < 0.02 and abs(lo["area"] - to["area"]) < 1.0 and all(abs(w[1] - s["wall"]) < 0.02 for w in walls.values()) \
        and abs(top_t - s["lid_top"]) < 0.02 and abs(in_h - ctx.lid_in_h_spec) < 0.02
    R.check("5.7", "lid: same outer footprint as the tray, walls %.1f, top %.1f, inside height = tallest part + %.1f" % (
        s["wall"], s["lid_top"], s["headroom"]), ok,
        "outline with columns: lid %.3f x %.3f (area %.1f), tray %.3f x %.3f (area %.1f), largest edge difference %.4f; "
        "lid walls W %.3f E %.3f N %.3f S %.3f; top %.3f; inside height %.3f (tallest thing: %s %.2f + %.1f = %.3f); "
        "cavity x %.3f..%.3f, y %.3f..%.3f" % (
            lo["bbox"][1] - lo["bbox"][0], lo["bbox"][3] - lo["bbox"][2], lo["area"], to["bbox"][1] - to["bbox"][0],
            to["bbox"][3] - to["bbox"][2], to["area"], dbb, walls["W"][1], walls["E"][1], walls["N"][1], walls["S"][1], top_t, in_h,
            ctx.tallest[0], ctx.tallest[1], s["headroom"], ctx.lid_in_h_spec, cav[0], cav[1], cav[2], cav[3]))


# ============================================================ 6 access
def _free_radius(trees, cx, cy, z0, z1, step=1.0):
    """Smallest horizontal distance from a vertical axis to anything, between z0 and z1."""
    best = 1e9
    z = z0
    while z <= z1:
        for k in range(36):
            a = k * math.pi / 18 + 0.03
            for t in trees:
                loc, d, _i = ml.ray(t, (cx, cy, z), (math.cos(a), math.sin(a), 0), 60.0)
                if loc is not None:
                    best = min(best, d)
        z += step
    return best


def _tab_holes(ctx):
    zt = float(ctx.mV["tray"][:, 2].min()) + 1.5
    loops = _round_loops(ml.slice_loops(ctx.mV["tray"], ctx.F["tray"], zt), SPEC["tab_hole_d"])
    return [L for L in loops if not (ctx.out_x0 < L["centroid"][0] < ctx.out_x1 and -ctx.out_y1 < L["centroid"][1] < -ctx.out_y0)]


def check_access(ctx, R):
    s = SPEC
    r = s["driver_d"] / 2
    top = ctx.lid_top + 120.0
    lines, bad = [], []
    for h in ctx.pl["holes"][:4]:
        vm, _b = ml.intersection_volume(cyl_b(h["x"], h["y"], r, 0.05, top), ctx.mt["mock"])
        vt, _b = ml.intersection_volume(cyl_b(h["x"], h["y"], r, 0.05, top), ctx.mt["tray"])
        fr = _free_radius([ctx.tree["mock"], ctx.tree["tray"]], h["x"], -h["y"], 0.5, 45.0)
        lines.append("%s: %.4f mm3 of the board mock and %.4f mm3 of tray in the column, free radius %.2f mm" % (h["ref"], vm, vt, fr))
        if vm > s["vol_eps"] or vt > s["vol_eps"]:
            bad.append(h["ref"])
    R.check("6.1", "lid off, amplifier fitted: a %.0f mm screwdriver column straight above each of H1-H4 is free" % s["driver_d"],
            not bad, "; ".join(lines))
    if not hasattr(ctx, "screw_axes"):
        clear, cb, tp = _screw_axes(ctx)
        ctx.screw_axes = [L["centroid"] for L in tp]
    lines, bad = [], []
    for (cx, cy) in ctx.screw_axes:
        seat = None
        for dx, dy in ((0, 2.4), (0, -2.4)):
            loc, _d, _i = ml.ray(ctx.tree["lid"], (cx + dx, cy + dy, ctx.lid_top + 5.0), (0, 0, -1))
            if loc is not None:
                seat = loc.z if seat is None else max(seat, loc.z)
        z0 = (seat if seat is not None else ctx.tray_top) + 0.05
        col = ml.cyl_tris(cx, cy, r, z0, top)
        vols = [ml.intersection_volume(col, ctx.mt[k])[0] for k in ("lid", "tray", "mock")]
        fr = _free_radius([ctx.tree[k] for k in ("lid", "tray", "mock")], cx, cy, z0 + 0.5, ctx.lid_top + 30.0)
        lines.append("(%.1f, %.1f): lid %.4f, tray %.4f, plugs and board %.4f mm3 in the column; free radius %.2f mm" % (
            cx, -cy, vols[0], vols[1], vols[2], fr))
        if max(vols) > s["vol_eps"]:
            bad.append((cx, cy))
    R.check("6.2", "lid on: a %.0f mm column above each of the four lid screws is free of lid, tray, plugs and cables" % s["driver_d"],
            len(ctx.screw_axes) == 4 and not bad, "; ".join(lines))
    holes = _tab_holes(ctx)
    hr = s["wall_screw_head_d"] / 2
    lines, bad = [], []
    for L in holes:
        cx, cy = L["centroid"]
        tp_, _d, _i = ml.ray(ctx.tree["tray"], (cx + 3.4, cy, top), (0, 0, -1))
        for dx, dy in ((-3.4, 0), (0, 3.4), (0, -3.4)):
            if tp_ is None:
                tp_, _d, _i = ml.ray(ctx.tree["tray"], (cx + dx, cy + dy, top), (0, 0, -1))
        z0 = (tp_.z if tp_ is not None else ctx.tray_top) + 0.05
        col = ml.cyl_tris(cx, cy, hr, z0, top)
        vols = [ml.intersection_volume(col, ctx.mt[k])[0] for k in ("lid", "tray", "mock")]
        fr = _free_radius([ctx.tree[k] for k in ("lid", "tray", "mock")], cx, cy, z0 + 0.5, ctx.lid_top + 30.0)
        lines.append("hole at (%.1f, %.1f): lid %.4f, tray %.4f, plugs and cables %.4f mm3 in a %.0f mm column; free radius %.2f mm" % (
            cx, -cy, vols[0], vols[1], vols[2], s["wall_screw_head_d"], fr))
        if max(vols) > s["vol_eps"]:
            bad.append((cx, cy))
    R.check("6.3", "lid on: a %.0f mm column (screw head and driver) above each wall-mount hole is free of lid, tray, plugs and cables" % (
        s["wall_screw_head_d"]), len(holes) == s["tab_count"] and not bad, "%d holes; %s" % (len(holes), "; ".join(lines)))
    # 6.4 tabs: flat, at floor level, away from notches
    zbot = float(ctx.mV["tray"][:, 2].min())
    lines, bad, ntabs = [], [], 0
    for e in "WSEN":
        _emp, sol = ctx.profile("tray", e, zbot + 1.5, out=4.0)
        _emp, cols = ctx.profile("tray", e, ctx.tray_top - 1.0, out=4.0)       # above the tabs: only the screw columns
        cols = [(a - 0.05, b + 0.05) for a, b in cols]
        notches = ctx.notches_measured(e)
        for t0, t1 in [p for p in _subtract(sol, cols) if p[1] - p[0] > 3.0]:
            ntabs += 1
            mid = (t0 + t1) / 2
            off = {"W": ctx.out_x0 - 4.0, "E": ctx.out_x1 + 4.0, "N": ctx.out_y0 - 4.0, "S": ctx.out_y1 + 4.0}[e]
            p = (off, t0 + 1.0) if e in "WE" else (t0 + 1.0, off)
            up, _d, _i = ml.ray(ctx.tree["tray"], bm(p[0], p[1], zbot - 5.0), (0, 0, 1))
            dn, _d, _i = ml.ray(ctx.tree["tray"], bm(p[0], p[1], ctx.lid_top + 5.0), (0, 0, -1))
            thick = (dn.z - up.z) if (up is not None and dn is not None) else 0.0
            flush = abs(up.z - zbot) if up is not None else 9e9
            gaps = [max(a - t1, t0 - b) for a, b in notches]
            g = min(gaps) if gaps else 1e9
            lines.append("%s side from %.2f to %.2f: %.2f thick, underside %.3f from the floor's underside, %s" % (
                e, t0, t1, thick, flush, ("%.2f mm from the nearest notch" % g) if gaps else "no notch on this wall"))
            if g < s["tab_notch_gap"] - 0.01 or flush > 0.01 or thick > 6.0 or thick < 2.0:
                bad.append("%s %.1f" % (e, mid))
    dh = [2 * L["r_max"] for L in holes]
    R.check("6.4", "four flat wall-mount tabs at floor level, %.1f mm holes, none under or within %.0f mm of a notch" % (
        s["tab_hole_d"], s["tab_notch_gap"]),
        ntabs == s["tab_count"] and len(holes) == s["tab_count"] and not bad and all(abs(d - s["tab_hole_d"]) < 0.05 for d in dh),
        "%d tabs, hole diameters %s; %s%s" % (ntabs, ", ".join("%.3f" % d for d in dh), "; ".join(lines),
                                             "" if not bad else "; BAD: " + ", ".join(bad)))


# ============================================================ 7 printability
def _label_boxes_raw(ctx):
    """Label boxes in raw lid.stl coordinates (X = x, Y = +y), a little enlarged."""
    return [(L["box"][0] - 0.15, L["box"][1] + 0.15, L["box"][2] - 0.15, L["box"][3] + 0.15) for L in ctx.man.get("labels", [])] \
        if ctx.man.get("labels_in_mesh") else []


def _span(tree, p, n_dir=16, drop=0.03):
    """Shortest straight gap, in the horizontal plane just below point p, between
    two pieces of plastic: the distance a bridge has to cross there."""
    best = 1e9
    for k in range(n_dir):
        a = k * math.pi / n_dir
        d = (math.cos(a), math.sin(a), 0.0)
        o = (p[0], p[1], p[2] - drop)
        l1, d1, _i = ml.ray(tree, o, d)
        l2, d2, _i = ml.ray(tree, o, (-d[0], -d[1], 0.0))
        if l1 is not None and l2 is not None:
            best = min(best, d1 + d2)
    return best


def check_print(ctx, R):
    s = SPEC
    lim = math.cos(math.radians(s["overhang_deg"]))
    for key, fn in (("tray", "tray.stl"), ("lid", "lid.stl")):
        tris, V, tree = ctx.raw[key], ctx.V[key], ctx.rawtree[key]
        lo, hi = V.min(axis=0), V.max(axis=0)
        size = hi - lo
        fit = size[0] <= s["bed"][0] - 2 * s["bed_margin"] and size[1] <= s["bed"][1] - 2 * s["bed_margin"] and size[2] <= s["bed"][2] - s["bed_margin"]
        R.check("7.1", "%s fits the %g x %g x %g bed with %g mm to spare, standing on z = 0" % (fn, s["bed"][0], s["bed"][1], s["bed"][2], s["bed_margin"]),
                fit and abs(lo[2]) < 1e-4,
                "%.2f x %.2f x %.2f mm; spare %.1f and %.1f mm at the sides, %.1f above; lowest z %.4f" % (
                    size[0], size[1], size[2], (s["bed"][0] - size[0]) / 2, (s["bed"][1] - size[1]) / 2, s["bed"][2] - size[2], lo[2]))
        nrm, area = ml.tri_normals_areas(tris)
        cen = tris.mean(axis=1)
        # ---- 7.2 thinnest wall
        boxes = _label_boxes_raw(ctx) if key == "lid" else []
        depth = s["label_depth"] + 0.05
        skip = np.zeros(len(tris), dtype=bool)
        if boxes:
            # the pressed-in letters: side walls of the 0.6 mm recesses (lid top is on the bed, z = 0)
            in_z = tris[:, :, 2].max(axis=1) <= depth
            for (x0, x1, y0, y1) in boxes:
                skip |= in_z & (cen[:, 0] > x0) & (cen[:, 0] < x1) & (cen[:, 1] > y0) & (cen[:, 1] < y1) & (np.abs(nrm[:, 2]) < 0.5)
        rng = np.random.default_rng(7)
        thin = (1e9, None)
        nsamp = 0
        hist = []
        lands = []
        for i in range(len(tris)):
            if area[i] < 1e-6:
                continue
            k = 1 + int(area[i] / 3.0)
            u = rng.random((k, 2))
            fl = u.sum(axis=1) > 1
            u[fl] = 1 - u[fl]
            pts = np.vstack([cen[i][None, :], tris[i, 0] + u[:, :1] * (tris[i, 1] - tris[i, 0]) + u[:, 1:] * (tris[i, 2] - tris[i, 0])])
            for p in pts:
                loc, d, _j = ml.ray(tree, p - nrm[i] * 1e-4, -nrm[i])
                d = (d + 1e-4) if loc is not None else 0.0
                if skip[i]:
                    lands.append(d)
                    continue
                nsamp += 1
                hist.append(d)
                if d < thin[0]:
                    thin = (d, p)
        hist = np.array(hist)
        R.check("7.2", "%s thinnest wall at least %.1f mm" % (fn, s["min_wall"]), thin[0] >= s["min_wall"] - 1e-3,
                "%d thickness rays; thinnest %.3f mm at (%.2f, %.2f, %.2f) in the STL's own coordinates; %d rays under 2.0 mm%s" % (
                    nsamp, thin[0], thin[1][0], thin[1][1], thin[1][2], int((hist < 2.0).sum()),
                    "" if not boxes else "; left out as lettering, not wall: the side faces of the pressed-in letters (%d faces); the "
                    "raised lands between strokes there are 0.6 mm tall and typically %.2f mm wide (median), running to nothing in "
                    "letter corners" % (int(skip.sum()), float(np.median(lands)) if lands else 0.0)))
        if key == "lid":
            ctx.thinnest = min(getattr(ctx, "thinnest", 1e9), thin[0])
        else:
            ctx.thinnest = thin[0]
        # ---- 7.3 overhangs
        down = (nrm[:, 2] < -lim - 1e-6) & (area > 1e-9)
        on_bed = tris[:, :, 2].max(axis=1) < 1e-4
        cand = np.where(down & ~on_bed)[0]
        bridges = []
        if key == "lid":
            zmaxr = hi[2]
            for b in ctx.man.get("bridges", []):
                x0, x1, y0, y1, z0, z1 = b["box"]
                bridges.append({"name": b["name"], "box": (x0, x1, y0, y1, zmaxr - z1, zmaxr - z0), "area": 0.0, "span": 0.0, "n": 0})
        loose_area = 0.0
        loose = []
        for i in cand:
            c = cen[i]
            owner = None
            for b in bridges:
                x0, x1, y0, y1, z0, z1 = b["box"]
                if x0 <= c[0] <= x1 and y0 <= c[1] <= y1 and z0 <= c[2] <= z1:
                    owner = b
                    break
            if abs(nrm[i, 2]) > 0.999:
                # widest place of this face: centre, corners and edge middles (pulled 2% inward)
                t3 = tris[i]
                pts7 = [c] + [c + 0.98 * (q - c) for q in (t3[0], t3[1], t3[2], (t3[0] + t3[1]) / 2, (t3[1] + t3[2]) / 2, (t3[2] + t3[0]) / 2)]
                sp = max(_span(tree, q) for q in pts7)
            else:
                sp = 1e9
            if owner is not None and sp < s["bridge_max"]:
                owner["area"] += area[i]
                owner["span"] = max(owner["span"], sp)
                owner["n"] += 1
            else:
                loose_area += area[i]
                loose.append((area[i], c, sp, owner["name"] if owner else None))
        loose.sort(key=lambda t: -t[0])
        used = [b for b in bridges if b["n"]]
        big = max([b["span"] for b in used], default=0.0)
        det = "bed-contact faces left out; downward faces steeper than %.0f degrees off the bed: %d (%.1f mm2), of which %.2f mm2 " \
              "are not a named bridge (limit %.1f mm2)" % (s["overhang_deg"], len(cand), float(area[cand].sum()), loose_area, s["overhang_max_area"])
        if used:
            det += "; named bridges, each measured: " + "; ".join("%s: %.1f mm2, span %.2f mm" % (b["name"], b["area"], b["span"]) for b in used)
            det += "; LARGEST BRIDGE %.2f mm" % big
        if loose:
            det += "; UNSUPPORTED: " + "; ".join("%.2f mm2 at (%.1f, %.1f, %.1f) gap %s%s" % (
                a_, c[0], c[1], c[2], ("%.1f mm" % sp) if sp < 1e8 else "open", (" [in '%s' but too wide]" % nm) if nm else "") for a_, c, sp, nm in loose[:10])
        R.check("7.3", "%s needs no support: no overhang beyond 45 degrees except named bridges under %.0f mm" % (fn, s["bridge_max"]),
                loose_area < s["overhang_max_area"], det)
        if key == "lid":
            ctx.largest_bridge = big
            ctx.loose_overhang = loose_area
        bed = on_bed & (nrm[:, 2] < -0.99)
        R.check("7.4", "%s bed contact" % fn, float(area[bed].sum()) > 1000.0, "bed-contact area %.1f mm2 (%.1f cm2)" % (
            float(area[bed].sum()), float(area[bed].sum()) / 100.0))


# ============================================================ 8 vents, holes, labels
def check_vents(ctx, R):
    s, pl = SPEC, ctx.pl
    zm = ctx.lid_top - s["lid_top"] / 2
    loops = ml.slice_loops(ctx.mV["lid"], ctx.F["lid"], zm)
    loops.sort(key=lambda L: -L["area"])
    outer, inner = loops[0], loops[1:]
    rounds = [L for L in inner if L["r_max"] - L["r_min"] < 0.05]
    slots = [L for L in inner if L["r_max"] - L["r_min"] >= 0.05]
    recs = []
    for L in slots:
        x0, x1, y0, y1 = L["bbox"]
        recs.append({"x0": x0, "x1": x1, "y0": -y1, "y1": -y0, "w": min(x1 - x0, y1 - y0), "len": max(x1 - x0, y1 - y0),
                     "area": L["area"], "rect": abs(L["area"] - (x1 - x0) * (y1 - y0)) < 0.05})
    area = sum(r["area"] for r in recs)
    R.check("8.1", "vents: at least %d slots, open area at least %.0f mm2" % (s["vent_count_min"], s["vent_area_min"]),
            len(recs) >= s["vent_count_min"] and area >= s["vent_area_min"],
            "%d slots found by cutting lid.stl through the middle of its top plate; OPEN AREA %.1f mm2" % (len(recs), area))
    ws = sorted(r["w"] for r in recs)
    R.check("8.2", "every slot is %.1f to %.1f mm wide" % s["vent_w"],
            bool(recs) and all(s["vent_w"][0] - 1e-3 <= w <= s["vent_w"][1] + 1e-3 for w in ws) and all(r["rect"] for r in recs),
            "widths %.3f to %.3f mm; lengths %.1f to %.1f mm; all plain rectangles: %s" % (
                ws[0] if ws else 0, ws[-1] if ws else 0, min([r["len"] for r in recs], default=0), max([r["len"] for r in recs], default=0),
                all(r["rect"] for r in recs)))
    # 8.3 distance to walls, columns, holes
    least = (1e9, "")
    for r in recs:
        dw = min(r["x0"] - ctx.in_x0, ctx.in_x1 - r["x1"], r["y0"] - ctx.in_y0, ctx.in_y1 - r["y1"])
        if dw < least[0]:
            least = (dw, "slot at x %.1f to the inside wall face" % r["x0"])
        for L in rounds:
            cx, cy = L["centroid"][0], -L["centroid"][1]
            rad = L["r_max"]
            dx = max(r["x0"] - cx, 0, cx - r["x1"])
            dy = max(r["y0"] - cy, 0, cy - r["y1"])
            inside_cav = ctx.in_x0 < cx < ctx.in_x1 and ctx.in_y0 < cy < ctx.in_y1
            d = math.hypot(dx, dy) - (rad if inside_cav else ctx.design["col_d"] / 2)
            if d < least[0]:
                least = (d, "slot at x %.1f to the %s at (%.1f, %.1f)" % (r["x0"], "hole" if inside_cav else "screw column", cx, cy))
    # labels: look for pressed-in lettering round every slot (rays from above, every 0.3 mm)
    lt_ = ctx.tree["lid"]
    band = s["vent_label_keep"] - 0.01
    lab = (1e9, "")
    n_rays = 0
    for r in recs:
        xs = list(np.arange(r["x0"] - band, r["x1"] + band, 0.25)) + [r["x1"] + band]
        ys = list(np.arange(r["y0"] - band, r["y1"] + band, 0.25)) + [r["y1"] + band]
        for x in xs:
            for y in ys:
                dd = math.hypot(max(r["x0"] - x, 0.0, x - r["x1"]), max(r["y0"] - y, 0.0, y - r["y1"]))
                if dd < 0.1 or dd > band + 1e-9:
                    continue
                loc, _d, _i = ml.ray(lt_, bm(x, y, ctx.lid_top + 1.0), (0, 0, -1), 3.0)
                n_rays += 1
                if loc is not None and loc.z < ctx.lid_top - 0.2 and dd < lab[0]:
                    lab = (dd, "slot at x %.1f, lettering at (%.1f, %.1f)" % (r["x0"], x, y))
    R.check("8.3", "no slot within %.0f mm of a wall, column, hole or label" % s["vent_keep"],
            bool(recs) and least[0] >= s["vent_keep"] - 1e-3 and lab[0] > band,
            "nearest wall, column or hole: %.3f mm (%s); pressed-in lettering within %.2f mm of a slot: %s (%d rays)" % (
                least[0], least[1], band, "none" if lab[0] > band else "%.2f mm away, %s" % lab, n_rays))
    # 8.4 over the amplifier, over U3, and over every part that has a heatsink keep-out (the UV switch Q2)
    a = pl["amplifier"]["shape"]
    parts_ = {p["ref"]: p for p in pl["parts"]}
    u3 = parts_["U3"]["shape"]

    def over(z_):
        return [r for r in recs if r["x0"] >= z_["x0"] and r["x1"] <= z_["x1"] and r["y0"] >= z_["y0"] and r["y1"] <= z_["y1"]]
    ra, ru = over(a), over(u3)
    rest = [r for r in recs if r not in ra and r not in ru]
    hot_ok, hot_lines, rh_all = True, [], []
    for k in pl.get("keepouts", []):
        if "heatsink_height_allow" not in k or k["owner"] not in parts_:
            continue
        ps = parts_[k["owner"]]["shape"]
        zx0, zx1 = min(k["rect"][0], ps["x0"]), max(k["rect"][2], ps["x1"])
        zy0, zy1 = min(k["rect"][1], ps["y0"]), max(k["rect"][3], ps["y1"])
        # the slots over it: wholly straight above that area, equal, evenly spaced, and centred on it
        rh = sorted([r for r in rest if r["x0"] >= zx0 - 0.01 and r["x1"] <= zx1 + 0.01 and r["y0"] >= zy0 - 0.01 and
                     r["y1"] <= zy1 + 0.01], key=lambda r: r["x0"])
        if rh:
            lens = [r["y1"] - r["y0"] for r in rh]
            wids = [r["x1"] - r["x0"] for r in rh]
            gaps = [b_["x0"] - a_["x1"] for a_, b_ in zip(rh, rh[1:])]
            offx = abs((rh[0]["x0"] + rh[-1]["x1"]) / 2 - (zx0 + zx1) / 2)
            offy = max(abs((r["y0"] + r["y1"]) / 2 - (zy0 + zy1) / 2) for r in rh)
            equal = max(lens) - min(lens) < 0.05 and max(wids) - min(wids) < 0.05 and (not gaps or max(gaps) - min(gaps) < 0.05)
            hot_lines.append("%d slots over %s and its heatsink keep-out (x %.2f..%.2f, y %.2f..%.2f), all wholly above it: "
                             "%.2f x %.2f to %.2f mm, bars between them %s mm, %.1f mm2; centred %.3f mm off in x and %.3f mm off in y" % (
                                 len(rh), k["owner"], zx0, zx1, zy0, zy1, wids[0], min(lens), max(lens),
                                 ("%.2f" % min(gaps)) if gaps else "-", sum(r["area"] for r in rh), offx, offy))
            hot_ok = hot_ok and len(rh) >= s["hot_slots_min"] and equal and offx < 0.05 and offy < 0.05
        else:
            hot_lines.append("NO slot wholly above %s and its heatsink keep-out (x %.2f..%.2f, y %.2f..%.2f)" % (
                k["owner"], zx0, zx1, zy0, zy1))
            hot_ok = False
        rh_all += rh
    stray = [r for r in rest if r not in rh_all]
    R.check("8.4", "vent slots over the amplifier, over the regulator U3, and at least %d equal slots centred over the UV switch and "
            "its heatsink keep-out, wholly above it" % (
        s["hot_slots_min"]), len(ra) >= 1 and len(ru) >= 1 and hot_ok and not stray,
        "%d slots (%.1f mm2) inside the amplifier's outline, %d slots (%.1f mm2) inside U3's outline, %s, %d elsewhere" % (
            len(ra), sum(r["area"] for r in ra), len(ru), sum(r["area"] for r in ru), "; ".join(hot_lines) or "no heatsink keep-out",
            len(stray)))
    ctx.vent_area = area
    # 8.5 button and LED holes
    parts = {p["ref"]: p for p in pl["parts"]}
    lines, bad = [], []
    for ref, d in (("SW1", s["sw_hole_d"]), ("LED1", s["led_hole_d"])):
        sh = parts[ref]["shape"]
        cx, cy = (sh["cx"], sh["cy"]) if sh["type"] == "circle" else ((sh["x0"] + sh["x1"]) / 2, (sh["y0"] + sh["y1"]) / 2)
        near = [L for L in rounds if math.hypot(L["centroid"][0] - cx, -L["centroid"][1] - cy) < 1.5]
        if not near:
            bad.append(ref)
            lines.append("%s: no hole within 1.5 mm of (%.2f, %.2f)" % (ref, cx, cy))
            continue
        L = near[0]
        off = math.hypot(L["centroid"][0] - cx, -L["centroid"][1] - cy)
        dm = 2 * L["r_max"]
        lines.append("%s: hole d %.3f, centre off by %.4f mm from the part's centre (%.3f, %.3f)" % (ref, dm, off, cx, cy))
        if abs(dm - d) > 0.05 or off > 0.05:
            bad.append(ref)
    R.check("8.5", "a %.0f mm hole above the staff button SW1 and a %.0f mm hole above LED1" % (s["sw_hole_d"], s["led_hole_d"]), not bad, "; ".join(lines))
    # 8.6 labels
    labs = ctx.man.get("labels", [])
    texts = [L["text"] for L in labs]
    missing = [t for t in s["labels"] if t not in texts]
    if not ctx.man.get("labels_in_mesh"):
        svg = os.path.exists(os.path.join(ctx.case_dir, "labels.svg"))
        R.check("8.6", "labels (NOT in the mesh: sticker sheet instead)", svg and not missing,
                "labels were left out of lid.stl; labels.svg present: %s; texts missing: %s" % (svg, missing or "none"))
        ctx.labels_in_mesh = False
        return
    ctx.labels_in_mesh = True
    lt = ctx.tree["lid"]
    lines, bad = [], []
    openings = {o["ref"]: o for o in pl["case_openings"]}
    boxes = []
    for L in labs:
        x0, x1, y0, y1 = L["box"]
        zs = []
        for x in np.arange(x0 + 0.1, x1, 0.21):
            for y in np.arange(y0 + 0.1, y1, 0.21):
                loc, _d, _i = ml.ray(lt, bm(x, y, ctx.lid_top + 3.0), (0, 0, -1))
                if loc is not None:
                    zs.append(loc.z)
        zs = np.array(zs)
        deep = ctx.lid_top - zs.min() if len(zs) else 0.0
        frac = float((zs < ctx.lid_top - 0.3).mean()) if len(zs) else 0.0
        txt_h = (x1 - x0) if L["rot"] else (y1 - y0)
        where = ""
        o = openings.get(L["ref"])
        okpos = True
        if o is not None:
            if o["edge"] in "WE":
                offc = abs((y0 + y1) / 2 - o["centre_along_edge"])
                dist = (x0 - ctx.in_x0) if o["edge"] == "W" else (ctx.in_x1 - x1)
            else:
                offc = abs((x0 + x1) / 2 - o["centre_along_edge"])
                dist = (ctx.in_y1 - y1) if o["edge"] == "S" else (y0 - ctx.in_y0)
            okpos = offc < 0.3 and 0.5 <= dist <= 6.0
            where = ", centred %.2f mm off its opening, %.1f mm from the %s wall%s" % (
                offc, dist, o["edge"], ", lying flat along the wall" if (o["edge"] in "SN" and not L["rot"]) else "")
        elif L["ref"] in parts:
            # a label of a hole: just above (north of) the hole over that part
            sh = parts[L["ref"]]["shape"]
            hx, hy = (sh["cx"], sh["cy"]) if sh["type"] == "circle" else ((sh["x0"] + sh["x1"]) / 2, (sh["y0"] + sh["y1"]) / 2)
            hd = {"SW1": s["sw_hole_d"], "LED1": s["led_hole_d"]}.get(L["ref"], 0.0)
            offc = abs((x0 + x1) / 2 - hx)
            dist = (hy - hd / 2) - y1
            okpos = offc < 0.3 and s["label_clear"] - 1e-3 <= dist <= 4.0
            where = ", centred %.2f mm off its hole, %.2f mm from the hole's edge" % (offc, dist)
        lines.append("%s: recess %.2f deep, %.0f%% of the box pressed in, letters %.2f tall%s" % (L["text"], deep, 100 * frac, txt_h, where))
        if abs(deep - s["label_depth"]) > 0.03 or frac < 0.05 or abs(txt_h - s["label_h"]) > 0.4 or not okpos:
            bad.append(L["text"])
        boxes.append((L["text"], (x0, x1, y0, y1)))
    clash = []

    def ov(p, q, g):
        return not (p[1] + g <= q[0] or q[1] + g <= p[0] or p[3] + g <= q[2] or q[3] + g <= p[2])
    for i, (ta, ba) in enumerate(boxes):
        for tb, bb in boxes[i + 1:]:
            if ov(ba, bb, 1.0):
                clash.append("%s / %s" % (ta, tb))
        gc = s["label_clear"] - 1e-3
        for r in recs:
            if ov(ba, (r["x0"], r["x1"], r["y0"], r["y1"]), gc):
                clash.append("%s / vent at x %.1f" % (ta, r["x0"]))
        for L in rounds:
            cx, cy, rad = L["centroid"][0], -L["centroid"][1], L["r_max"]
            if ov(ba, (cx - rad, cx + rad, cy - rad, cy + rad), gc):
                clash.append("%s / hole at (%.1f, %.1f)" % (ta, cx, cy))
        if ba[0] < ctx.in_x0 + 1 or ba[1] > ctx.in_x1 - 1 or ba[2] < ctx.in_y0 + 1 or ba[3] > ctx.in_y1 - 1:
            clash.append("%s / edge of the flat top" % ta)
    R.check("8.6", "labels pressed %.1f mm into the lid's top, about %.0f mm tall, at their own opening or hole, %.0f mm clear of every "
            "slot and hole, 1 mm clear of each other" % (
        s["label_depth"], s["label_h"], s["label_clear"]), not bad and not clash and not missing,
        "%d labels in the mesh; %s; texts missing: %s; clashes (closer than %.0f mm to a slot or hole, or 1 mm to another label): %s" % (
            len(labs), "; ".join(lines), missing or "none", s["label_clear"], clash or "none"))


# ============================================================ driver
GROUPS = [("1", "MESH", check_mesh), ("2", "FIT", check_fit), ("3", "OPENINGS", check_openings), ("4", "SEATING", check_seating),
          ("5", "LID ON TRAY", check_lid_tray), ("6", "ACCESS", check_access), ("7", "PRINTABILITY", check_print),
          ("8", "VENTS, HOLES, LABELS", check_vents)]


def run_checks(case_dir, only=None, quiet=False, placement_path=None, work=None):
    R = Results(quiet=quiet)
    try:
        ctx = Ctx(case_dir, placement_path=placement_path, work=work)
    except Exception as e:  # noqa: BLE001
        R.check("0", "files load and the pieces can be put together", False, repr(e))
        return R, None
    R.say("pieces put together: board rests at raw tray z %.3f (board top = z 0); tray top at z %.4f; lid top at z %.3f" % (
        ctx.rest_raw, ctx.tray_top, ctx.lid_top))
    for gid, title, fn in GROUPS:
        if only and gid not in only:
            continue
        t0 = time.time()
        R.say("")
        R.say("== %s. %s " % (gid, title) + "=" * (60 - len(title)))
        try:
            fn(ctx, R)
        except Exception as e:  # noqa: BLE001
            import traceback
            R.check(gid + ".x", "check group %s ran to the end" % gid, False, "crashed: %r\n%s" % (e, traceback.format_exc()))
        R.say("        (%.1f s)" % (time.time() - t0))
    return R, ctx


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    case_dir, only, mutants, placement = CASE, None, True, None
    it = iter(argv)
    for a in it:
        if a == "--case":
            case_dir = next(it)
        elif a == "--only":
            only = set(next(it).split(","))
        elif a == "--no-mutants":
            mutants = False
        elif a == "--placement":
            placement = next(it)
        else:
            raise SystemExit("unknown option %r" % a)
    t0 = time.time()
    print("CASE CHECKS on the STL files in %s" % case_dir)
    print("placement: %s" % (placement or os.path.join(ROOT, "design", "placement.json")))
    R, ctx = run_checks(case_dir, only=only, placement_path=placement)
    mut_rows = []
    if mutants and (only is None or "9" in only):
        import mutants as mu
        print("")
        print("== 9. SEEDED FAULTS (MUTANTS) " + "=" * 40)
        mut_rows = mu.run_mutants(case_dir, run_checks, R, placement or os.path.join(ROOT, "design", "placement.json"))
    if only is None or "10" in only:
        import mutants as mu
        print("")
        print("== 10. REHEARSAL: THE PLACEMENT FILE CHANGES " + "=" * 25)
        mu.run_rehearsal(run_checks, R, placement or os.path.join(ROOT, "design", "placement.json"))
    failed = R.failed()
    print("")
    print("=" * 78)
    print("SUMMARY")
    print("=" * 78)
    ids = sorted({r[0] for r in R.rows}, key=lambda s_: [int(p) if p.isdigit() else 0 for p in s_.split(".")])
    print("checks run: %d results under %d check numbers; passed %d, FAILED %d" % (
        len(R.rows), len(ids), sum(1 for r in R.rows if r[2]), len(failed)))
    if mut_rows:
        print("mutants: %d seeded, %d caught, %d MISSED" % (len(mut_rows), sum(1 for m in mut_rows if m[1]), sum(1 for m in mut_rows if not m[1])))
    if ctx is not None:
        for label, attr, fmt in (("smallest clearance found", "smallest_clearance", None),
                                 ("... moved AND grown at once", "combined_clearance", None), ("thinnest wall", "thinnest", "%.3f mm"),
                                 ("vent area", "vent_area", "%.1f mm2"),
                                 ("largest bridge", "largest_bridge", "%.2f mm"), ("unsupported overhang area (lid)", "loose_overhang", "%.2f mm2")):
            if hasattr(ctx, attr):
                v = getattr(ctx, attr)
                print("%-34s %s" % (label + ":", ("%.3f mm (%s)" % v) if fmt is None else fmt % v))
    for n in R.notes:
        print("NOTE: " + n)
    if failed:
        print("FAILED: " + ", ".join(failed))
    print("total time %.0f s" % (time.time() - t0))
    open_ = [n for n in R.notes if "NOT PROVEN" in n.upper() or "FAILS" in n]
    if failed:
        print("RESULT: FAIL")
    elif open_:
        print("RESULT: EVERY CHECK PASSES AS BUILT, BUT %d THING%s NOT PROVEN (the NOTE lines above)" % (
            len(open_), " IS" if len(open_) == 1 else "S ARE"))
    else:
        print("RESULT: ALL PASS")
    sys.stdout.flush()
    sys.exit(0 if not failed else 1)


if __name__ == "__main__":
    main()
