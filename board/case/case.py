"""MagicMillipod carrier board case: parametric generator (tray + lid + board mock).

ONE COMMAND (regenerates every file in case/ from design/placement.json):

    /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
        --python case/case.py

or simply   sh case/build.sh

Options (after a lone "--"):
    --placement FILE     placement file (default ../design/placement.json)
    --out DIR            output folder (default: this folder)
    --set KEY=VALUE      override one design number (VALUE is JSON), repeatable
    --no-render          skip the pictures
    --no-labels          leave the pressed-in labels out of the lid

Frames
    BOARD frame (placement.json): x right 0..150, y DOWN 0..100, z UP from the
    board's TOP surface.  That frame is left-handed.
    MODEL frame (every mesh in this file): X = x, Y = -y, Z = z.  Right-handed.
    The ONLY conversion is b2m() / the *_b helpers below.
    tray.stl  = MODEL moved up so the floor's underside is on Z = 0.
    lid.stl   = MODEL turned 180 degrees about the X axis (a rotation, not a
                mirror) and moved up so the lid's top is on Z = 0.
    board_mock.stl = MODEL, unmoved (board top at Z = 0).

Units: millimetres everywhere; 1 STL unit = 1 mm.
"""
import sys
import os
import re
import json
import math
import struct
import time

import bpy
import bmesh
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# --------------------------------------------------------------------------
# The owner's design numbers (mm).  Every one can be overridden with --set.
# --------------------------------------------------------------------------
DESIGN = {
    # shell
    "wall": 2.4,                 # tray and lid walls
    "floor": 2.4,                # tray floor
    "lid_top": 2.4,              # lid top plate
    "clearance": 0.5,            # board to pocket wall, all round
    "corner_r": 3.0,             # outside vertical corners
    "lid_headroom": 2.5,         # air above the tallest thing
    # board posts (under H1-H4)
    "post_d": 7.0,
    "post_h": 6.0,               # = air under the board
    "pilot_d": 2.8,              # M3 threading into plastic
    "post_pilot_depth": 7.0,     # >= 6; leaves floor - 1.0 = 1.4 mm closed
    # lid-to-tray screw columns (outside the walls, at the four corners)
    "col_d": 11.0,               # 6.5 counterbore + 2 x 2.25 wall
    "col_out": 1.5,              # column axis this far outside the corner, in x and in y
    "col_pilot_depth": 8.6,      # tray column pilot (>= 8, leaves 1.4 closed)
    "col_clear": 3.4,            # lid clearance hole (square, see README)
    "col_cbore_d": 6.5,
    "lid_screw_len": 12.0,       # M3 x 12
    "screw_seat_z": 5.0,         # underside of the screw head above the split line
    "bridge_layer": 0.2,         # one printed layer
    # notches
    "notch_min_strip": 4.0,      # narrower strips between notches are merged away
    "plug_margin": 1.0,          # notch never narrower than plug + this
    "fit_grow": 0.4,             # every part may be this much bigger all round (the fit checks grow them by it)
    "shaft_notch_rule": True,    # the amplifier's shaft notch: bushing + 2 x (shaft tolerance + amplifier
                                 # outline tolerance) + 2 x fit_grow + plug_margin.  False = the plain rule only
    "aux_w": 8.0,
    "aux_h": 6.0,
    "aux_strip": 4.5,            # wall left at least between AUX and any other notch
    "aux_edge_band": 1.7,        # the AUX cable's inside end lies on the board this close to the south edge:
                                 # no part may reach into that band where the cable lies
    "aux_centre": None,          # None = automatic (see derive())
    "col_notch_gap": 4.0,        # columns stay this far from any notch
    # wall-mount tabs
    "tab_t": 3.0,
    "tab_w": 12.0,
    "tab_hole_d": 4.5,
    "tab_hole_out": 9.0,         # hole centre outside the wall's outer face
    "tab_notch_gap": 8.0,
    "tab_north_x": [30.0, 120.0],
    "tab_side_y": None,          # None = automatic (first place 8 mm south of the west notches)
    "tabs": None,                # full override: [[side, position], ...]
    # lid top
    "vent_w": 2.2,
    "vent_pitch": 6.0,
    "vent_margin_amp": 5.0,      # slots stay this far inside the amplifier outline
    "vent_margin_u3": 2.0,
    "vent_pitch_u3": 5.0,
    "vent_keep": 3.0,            # from walls, columns, holes
    "vent_label_keep": 3.0,      # from label boxes
    "vent_q2": True,             # slots over every part that has a heatsink keep-out (the UV switch Q2)
    "vent_pitch_q2": 5.0,        # ... at this pitch, or closer if needed to fit vent_q2_min slots
    "vent_q2_min": 3,            # ... at least this many, equal, centred over the part and its keep-out
    "vent_q2_shift": 0.0,        # (mutant hook) moves those slots sideways
    "vent_min_len": 10.0,
    "sw_hole_d": 7.0,
    "led_hole_d": 5.0,
    "labels": True,
    "label_depth": 0.6,
    "label_cap_h": 4.0,
    "label_bold": 0.012,         # stroke thickening, as a fraction of the font size
    "label_inset": 2.5,          # from the inside wall face to the text
    "label_hole_gap": 2.2,       # from a lid hole's edge to its label
    "label_clear": 2.0,          # labels stay this far from vent slots and holes
    "label_yield": True,         # a label in the way of the slots over a heatsink keep-out is laid flat along its wall
    # tray relief: where an opening's tolerance band reaches below the board's
    # top surface, the tray wall's top edge is lowered under that opening by
    # the band's depth + this margin, across the opening's width with its
    # tolerance.  0 = no relief at all.
    "tray_relief_margin": 0.5,
    "tray_relief_min_wall": 4.0,     # tray wall height that must remain under a relief
    # board mock assumptions (not in placement.json)
    "mock_out": 15.0,            # plugs and cables reach this far outside the wall
    "terminal_plug_underside": 0.5,   # parts_mechanical.md 6c: "about 0.5 header floor" (estimate)
    "terminal_plug_nose": [6.8, 6.2], # length into the header, height
    "usb_shell_h": 3.0,
    "wire_od": 3.6,              # insulated 2.5 mm2 wire
    "aux_cable": 4.0,
    "bushing_d": 7.0,            # "threaded bushing up to 7 mm"
    "bushing_len": 6.0,
    # mesh resolution
    "seg": 64,
    # ---- mutant hooks (all off) ----
    "strict": True,              # False = build even when a design rule is broken
    "notch_shift": {},           # {opening ref: mm along the edge}
    "notch_narrow": {},          # {opening ref: mm}
    "notch_skip": [],            # [opening ref]
    "relief_skip": [],           # [opening ref]: no tray relief under this opening
    "post_shift": {},            # {"H1": [dx, dy]}
    "lid_col_shift": {},         # {"SW": [dx, dy]}
    "pocket_shrink": 0.0,        # pocket smaller by this much in x and in y (centred)
    "lid_in_h_delta": 0.0,
    "vent_w_override": {},       # {"slot index": width}
    "ledge": False,              # an overhanging ledge inside the lid
}

EDGE_ALONG = {"W": "y", "E": "y", "N": "x", "S": "x"}


def log(*a):
    print(*a)
    sys.stdout.flush()


# --------------------------------------------------------------------------
# Frame conversion (the only place the y axis is flipped)
# --------------------------------------------------------------------------
def b2m(x, y, z=None):
    """BOARD (x, y down, z) -> MODEL (X, Y, Z)."""
    if z is None:
        return (x, -y)
    return (x, -y, z)


def m2b(X, Y, Z=None):
    if Z is None:
        return (X, -Y)
    return (X, -Y, Z)


def poly_area(p):
    a = 0.0
    n = len(p)
    for i in range(n):
        x0, y0 = p[i]
        x1, y1 = p[(i + 1) % n]
        a += x0 * y1 - x1 * y0
    return 0.5 * a


def poly_b(pts):
    """BOARD polygon -> MODEL polygon, counter-clockwise seen from +Z."""
    q = [b2m(x, y) for x, y in pts]
    if poly_area(q) < 0:
        q.reverse()
    return q


def rect_pts(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rrect_pts(x0, x1, y0, y1, r, seg=10):
    if r <= 0:
        return rect_pts(x0, x1, y0, y1)
    pts = []
    for cx, cy, a0 in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90.0 * k / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def circle_pts(cx, cy, r, n, circumscribe=False):
    if circumscribe:
        r = r / math.cos(math.pi / n)
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


# --------------------------------------------------------------------------
# Mesh kernel (MODEL frame)
# --------------------------------------------------------------------------
_counter = [0]


def _name(prefix):
    _counter[0] += 1
    return "%s_%04d" % (prefix, _counter[0])


def reset_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for c in list(bpy.data.curves):
        bpy.data.curves.remove(c)


def obj_from(verts, faces, name="solid"):
    me = bpy.data.meshes.new(_name(name))
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def prism_vf(poly, c0, c1, axes="xyz"):
    """Extrude a counter-clockwise polygon given in the (a, b) plane from c0 to c1.
    axes is a cyclic permutation of 'xyz': (a, b, c)."""
    assert axes in ("xyz", "yzx", "zxy"), axes
    assert c1 > c0
    if poly_area(poly) < 0:
        poly = list(reversed(poly))
    n = len(poly)
    idx = {"x": 0, "y": 1, "z": 2}
    ia, ib, ic = idx[axes[0]], idx[axes[1]], idx[axes[2]]
    verts = []
    for c in (c0, c1):
        for a, b in poly:
            v = [0.0, 0.0, 0.0]
            v[ia], v[ib], v[ic] = a, b, c
            verts.append(v)
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, j + n, i + n))
    return verts, faces


def prism(poly, z0, z1, name="prism"):
    v, f = prism_vf(poly, z0, z1, "xyz")
    return obj_from(v, f, name)


def box_b(x0, x1, y0, y1, z0, z1, name="box"):
    """Box given in BOARD coordinates."""
    assert x1 > x0 and y1 > y0 and z1 > z0, (name, x0, x1, y0, y1, z0, z1)
    return prism(poly_b(rect_pts(x0, x1, y0, y1)), z0, z1, name)


def cyl_b(cx, cy, r, z0, z1, n, name="cyl"):
    return prism(poly_b(circle_pts(cx, cy, r, n)), z0, z1, name)


def mesh_from_eval(ob):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    return bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=False, depsgraph=dg)


def delete_obj(ob):
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    if me is not None and me.users == 0:
        if isinstance(me, bpy.types.Mesh):
            bpy.data.meshes.remove(me)
        elif isinstance(me, bpy.types.Curve):
            bpy.data.curves.remove(me)


def boolean(base, others, op, solver="EXACT"):
    """base = base OP (all of others).  others are consumed."""
    others = [o for o in others if o is not None]
    if not others:
        return base
    coll = bpy.data.collections.new(_name("ops"))
    for o in others:
        coll.objects.link(o)
    mod = base.modifiers.new("b", "BOOLEAN")
    mod.operation = op
    mod.operand_type = "COLLECTION"
    mod.collection = coll
    mod.solver = solver
    me = mesh_from_eval(base)
    base.modifiers.remove(mod)
    old = base.data
    base.data = me
    bpy.data.meshes.remove(old)
    for o in others:
        delete_obj(o)
    bpy.data.collections.remove(coll)
    return base


def clean(ob, weld=1e-3):
    """Weld, merge coplanar faces, triangulate.  Leaves a triangle mesh.
    The weld distance is one micrometre: where a column's circle crosses the
    rounded corner of the wall the boolean leaves corners 0.0002 mm apart,
    and the splinter faces between them are thinner than an STL number can
    hold at this size."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.02), use_dissolve_boundaries=False,
                             verts=bm.verts, edges=bm.edges, delimit=set())
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.dissolve_degenerate(bm, dist=weld, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return ob


def tris_of(ob):
    """(n, 3, 3) float64 array of triangle corners (object must be triangulated)."""
    me = ob.data
    nv = len(me.vertices)
    co = np.empty(nv * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(nv, 3)
    npoly = len(me.polygons)
    tot = np.empty(npoly, dtype=np.int32)
    me.polygons.foreach_get("loop_total", tot)
    assert (tot == 3).all(), "mesh is not triangulated"
    li = np.empty(npoly * 3, dtype=np.int32)
    me.polygons.foreach_get("vertices", li)
    return co[li.reshape(npoly, 3)].astype(np.float64)


def write_stl(path, tris, header=b"MagicMillipod case, millimetres"):
    tris = np.asarray(tris, dtype=np.float32)
    n = len(tris)
    a, b, c = tris[:, 0].astype(np.float64), tris[:, 1].astype(np.float64), tris[:, 2].astype(np.float64)
    nrm = np.cross(b - a, c - a)
    ln = np.linalg.norm(nrm, axis=1)
    ln[ln == 0] = 1.0
    nrm = (nrm / ln[:, None]).astype(np.float32)
    rec = np.zeros(n, dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"] = nrm
    rec["v"] = tris
    with open(path, "wb") as f:
        f.write(header.ljust(80, b" ")[:80])
        f.write(struct.pack("<I", n))
        f.write(rec.tobytes())


def read_stl(path):
    with open(path, "rb") as f:
        f.read(80)
        (n,) = struct.unpack("<I", f.read(4))
        rec = np.frombuffer(f.read(n * 50), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    return rec["v"].astype(np.float64), rec["n"].astype(np.float64)


def quick_topology(tris):
    """Cheap self-check used while generating (the real checks are in tests/case)."""
    v = tris.reshape(-1, 3).astype(np.float32)
    uniq, inv = np.unique(v, axis=0, return_inverse=True)
    f = inv.reshape(-1, 3)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    key = np.sort(e, axis=1)
    _, counts = np.unique(key, axis=0, return_counts=True)
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    vol = float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)
    return {
        "triangles": int(len(f)),
        "vertices": int(len(uniq)),
        "edges_not_2": int((counts != 2).sum()),
        "zero_area": int((area < 1e-9).sum()),
        "volume": vol,
        "bbox_min": tris.reshape(-1, 3).min(axis=0).round(4).tolist(),
        "bbox_max": tris.reshape(-1, 3).max(axis=0).round(4).tolist(),
    }


# --------------------------------------------------------------------------
# Derived dimensions
# --------------------------------------------------------------------------
def plug_size(text):
    """Stated plug size (across the edge direction, height) from an opening's
    plug_allowed text.  Returns (width or None, height or None).  Unknown text
    is an error on purpose: a changed sentence must not be ignored silently."""
    t = text.lower()
    m = re.search(r"body up to ([\d.]+) x ([\d.]+) mm", t)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.search(r"body up to ([\d.]+) mm across", t)
    if m:
        return float(m.group(1)), float(m.group(1))
    m = re.search(r"([\d.]+) wide x ([\d.]+) tall", t)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.search(r"bushing up to ([\d.]+) mm", t)
    if m:
        return float(m.group(1)), float(m.group(1))
    if "bare wires" in t:
        return None, None
    raise ValueError("plug_allowed text not understood: %r" % text)


def load_placement(path):
    with open(path) as f:
        return json.load(f)


def derive(pl, overrides=None):
    """All derived dimensions, in the BOARD frame.  Returns a plain dict."""
    D = dict(DESIGN)
    for k, v in (overrides or {}).items():
        if k not in D:
            raise KeyError("unknown design key %r" % k)
        D[k] = v
    P = {"design": D}
    b = pl["board"]
    W, H, T = b["width"], b["height"], b["thickness"]
    c, w = D["clearance"], D["wall"]
    P["board"] = {"w": W, "h": H, "t": T, "r": b.get("corner_radius", 0.0)}
    P["in"] = {"x0": -c, "x1": W + c, "y0": -c, "y1": H + c}          # cavity / pocket
    P["out"] = {"x0": -c - w, "x1": W + c + w, "y0": -c - w, "y1": H + c + w}
    s = D["pocket_shrink"] / 2.0
    P["pocket"] = {"x0": -c + s, "x1": W + c - s, "y0": -c + s, "y1": H + c - s}
    P["z_split"] = 0.0
    P["z_board_bot"] = -T
    P["z_floor_top"] = -T - D["post_h"]
    P["z_floor_bot"] = P["z_floor_top"] - D["floor"]
    amp = pl["amplifier"]
    tall = [("amplifier top_height", amp["top_height"])]
    for p in pl["parts"]:
        tall.append((p["ref"], max(p.get("height", 0.0), p.get("mated_height", 0.0))))
    tall.sort(key=lambda t: -t[1])
    P["tallest"] = {"what": tall[0][0], "z": tall[0][1]}
    P["lid_in_h"] = tall[0][1] + D["lid_headroom"] + D["lid_in_h_delta"]
    P["z_lid_top"] = P["lid_in_h"] + D["lid_top"]
    P["tray_h"] = -P["z_floor_bot"]
    P["lid_h"] = P["z_lid_top"]

    # ---- board posts
    holes = {h["ref"]: h for h in pl["holes"]}
    P["posts"] = []
    for ref in ("H1", "H2", "H3", "H4"):
        h = holes[ref]
        dx, dy = D["post_shift"].get(ref, [0.0, 0.0])
        P["posts"].append({"ref": ref, "x": h["x"] + dx, "y": h["y"] + dy, "hole_x": h["x"], "hole_y": h["y"],
                           "d": D["post_d"], "pilot_d": D["pilot_d"],
                           "z_top": P["z_board_bot"], "z_bot": P["z_floor_top"],
                           "pilot_depth": D["post_pilot_depth"]})

    # ---- notches (one per opening, then merged where the strip would be < notch_min_strip)
    raw = []
    for o in pl["case_openings"]:
        ref = o["ref"]
        if ref in D["notch_skip"]:
            continue
        half = o["width"] / 2.0 + o["tolerance_along_edge"]
        pw, ph = plug_size(o["plug_allowed"])
        widened = False
        if pw is not None and 2 * half < pw + D["plug_margin"]:
            half = (pw + D["plug_margin"]) / 2.0
            widened = True
        shaft_rule = None
        if o.get("part") == "amplifier" and pw is not None:
            # the shaft sits on the amplifier: it moves with the amplifier's outline tolerance AND by its own
            amp = pl["amplifier"]
            tol_s = max(o["tolerance_along_edge"], amp.get("shaft", {}).get("tolerance_y", 0.0))
            need = pw + 2.0 * (tol_s + amp["outline_tolerance"]) + 2.0 * D["fit_grow"] + D["plug_margin"]
            shaft_rule = {"bushing_d": pw, "shaft_tolerance": tol_s, "amplifier_tolerance": amp["outline_tolerance"],
                          "grow": D["fit_grow"], "margin": D["plug_margin"], "width": need, "plain_width": 2 * half,
                          "used": bool(D["shaft_notch_rule"])}
            P["bushing_d"] = pw
            if D["shaft_notch_rule"] and 2 * half < need:
                half = need / 2.0
                widened = True
        half -= D["notch_narrow"].get(ref, 0.0) / 2.0
        cc = o["centre_along_edge"] + D["notch_shift"].get(ref, 0.0)
        raw.append({"refs": [ref], "labels": [o["label"]], "edge": o["edge"], "a0": cc - half, "a1": cc + half,
                    "z0": 0.0, "z1": o["z_top"] + o["tolerance_z"], "plug_w": pw, "widened": widened,
                    "shaft_rule": shaft_rule, "need_below": max(0.0, o["tolerance_z"] - o["z_bottom"])})
    notches = []
    for edge in "WSEN":
        grp = sorted([n for n in raw if n["edge"] == edge], key=lambda n: n["a0"])
        cur = None
        for n in grp:
            if cur is not None and n["a0"] - cur["a1"] < D["notch_min_strip"]:
                cur["refs"] += n["refs"]
                cur["labels"] += n["labels"]
                cur["a1"] = max(cur["a1"], n["a1"])
                cur["z1"] = max(cur["z1"], n["z1"])
                cur["need_below"] = max(cur["need_below"], n["need_below"])
                cur["shaft_rule"] = cur.get("shaft_rule") or n.get("shaft_rule")
            else:
                cur = dict(n)
                cur["refs"] = list(n["refs"])
                cur["labels"] = list(n["labels"])
                notches.append(cur)
    # AUX (the staff-button cable): its own notch in the south wall, centred in
    # the widest stretch of the south edge where (1) no part reaches into the
    # band the cable's inside end lies in (aux_edge_band from the edge) and
    # (2) the notch keeps aux_strip of wall to every other south notch.
    # Revision B.5: the stretch between U3 and F2, in front of C2.  (Up to B.4
    # the rule was "aux_strip west of the longest south notch"; in B.5 that
    # lands on the UV OUT jack J7.)
    P["aux_free"] = []
    if D["aux_centre"] is not None:
        ac = D["aux_centre"]
    else:
        band_y = H - D["aux_edge_band"]
        blocked = []
        for p in pl["parts"]:
            hgt = max(p.get("height", 0.0), p.get("mated_height", 0.0))
            if not p.get("fitted", True):
                hgt = max(hgt, p.get("height_if_fitted", 0.0))
            s_ = p["shape"]
            if s_["type"] == "circle":
                bx0, bx1, by1 = s_["cx"] - s_["r"], s_["cx"] + s_["r"], s_["cy"] + s_["r"]
            else:
                bx0, bx1, by1 = s_["x0"], s_["x1"], s_["y1"]
            if hgt > 0 and by1 > band_y:
                blocked.append((bx0 - D["aux_cable"] / 2.0, bx1 + D["aux_cable"] / 2.0))
        hw = D["aux_w"] / 2.0 + D["aux_strip"]
        blocked += [(n["a0"] - hw, n["a1"] + hw) for n in notches if n["edge"] == "S"]
        blocked += [(-1e9, D["aux_cable"] / 2.0), (W - D["aux_cable"] / 2.0, 1e9)]
        for cx_ in (P["out"]["x0"] - D["col_out"], P["out"]["x1"] + D["col_out"]):    # the two south screw columns
            r_ = D["col_d"] / 2.0 + D["col_notch_gap"] + D["aux_w"] / 2.0
            blocked.append((cx_ - r_, cx_ + r_))
        free, cur = [], -1e9
        for b0, b1 in sorted(blocked):
            if b0 > cur:
                free.append((cur, b0))
            cur = max(cur, b1)
        free = [(a, b_) for a, b_ in free if b_ > a and a > -1e8]
        P["aux_free"] = [[round(a, 4), round(b_, 4)] for a, b_ in free]
        if free:
            a, b_ = max(free, key=lambda f: f[1] - f[0])
            ac = (a + b_) / 2.0
        else:
            ac = W / 2.0       # nowhere free: rule_problems() reports it
    notches.append({"refs": ["AUX"], "labels": ["AUX"], "edge": "S", "a0": ac - D["aux_w"] / 2.0,
                    "a1": ac + D["aux_w"] / 2.0, "z0": 0.0, "z1": D["aux_h"], "plug_w": None,
                    "widened": False, "shaft_rule": None, "need_below": 0.0})
    notches.sort(key=lambda n: ("WSEN".index(n["edge"]), n["a0"]))
    for n in notches:
        n["name"] = "+".join(n["refs"])
    P["notches"] = notches

    # ---- tray reliefs: one under every opening whose tolerance band goes below
    # the board's top (z = 0), as wide as the opening with its tolerance, as deep
    # as the band + tray_relief_margin.  Reliefs closer than notch_min_strip are
    # joined (the same rule as for the notches above them).
    rel = []
    if D["tray_relief_margin"] > 0:
        for o in pl["case_openings"]:
            below = o["tolerance_z"] - o["z_bottom"]
            if below <= 1e-9 or o["ref"] in D["relief_skip"] or o["ref"] in D["notch_skip"]:
                continue
            half = o["width"] / 2.0 + o["tolerance_along_edge"]
            rel.append({"refs": [o["ref"]], "edge": o["edge"], "a0": o["centre_along_edge"] - half,
                        "a1": o["centre_along_edge"] + half, "band": below, "depth": below + D["tray_relief_margin"]})
    reliefs = []
    for edge in "WSEN":
        cur = None
        for r in sorted([r for r in rel if r["edge"] == edge], key=lambda r: r["a0"]):
            if cur is not None and r["a0"] - cur["a1"] < D["notch_min_strip"]:
                cur["refs"] += r["refs"]
                cur["a1"] = max(cur["a1"], r["a1"])
                cur["band"] = max(cur["band"], r["band"])
                cur["depth"] = max(cur["depth"], r["depth"])
            else:
                cur = dict(r)
                cur["refs"] = list(r["refs"])
                reliefs.append(cur)
    for r in reliefs:
        r["name"] = "+".join(r["refs"])
        r["wall_left"] = P["tray_h"] - r["depth"]
    P["reliefs"] = reliefs

    # ---- lid-to-tray columns
    o_ = P["out"]
    co = D["col_out"]
    P["columns"] = []
    for name, cx, cy in (("NW", o_["x0"] - co, o_["y0"] - co), ("NE", o_["x1"] + co, o_["y0"] - co),
                         ("SW", o_["x0"] - co, o_["y1"] + co), ("SE", o_["x1"] + co, o_["y1"] + co)):
        dx, dy = D["lid_col_shift"].get(name, [0.0, 0.0])
        P["columns"].append({"name": name, "x": cx, "y": cy, "lid_x": cx + dx, "lid_y": cy + dy,
                             "d": D["col_d"], "pilot_d": D["pilot_d"], "pilot_depth": D["col_pilot_depth"],
                             "clear": D["col_clear"], "cbore_d": D["col_cbore_d"], "seat_z": D["screw_seat_z"]})
    P["screw_reach"] = D["lid_screw_len"] - D["screw_seat_z"]
    P["cbore_depth"] = P["z_lid_top"] - D["screw_seat_z"]

    # ---- wall-mount tabs
    if D["tabs"] is not None:
        tabs = [(s_, float(p_)) for s_, p_ in D["tabs"]]
    else:
        side_y = D["tab_side_y"]
        if side_y is None:
            wn = [n for n in notches if n["edge"] == "W"]
            lowest = max([n["a1"] for n in wn]) if wn else H / 2.0
            side_y = math.ceil((lowest + D["tab_notch_gap"] + D["tab_w"] / 2.0 + 0.25) * 2.0) / 2.0
        tabs = [("N", D["tab_north_x"][0]), ("N", D["tab_north_x"][1]), ("W", side_y), ("E", side_y)]
    P["tabs"] = []
    for side, pos in tabs:
        if side == "N":
            hx, hy = pos, o_["y0"] - D["tab_hole_out"]
        elif side == "S":
            hx, hy = pos, o_["y1"] + D["tab_hole_out"]
        elif side == "W":
            hx, hy = o_["x0"] - D["tab_hole_out"], pos
        else:
            hx, hy = o_["x1"] + D["tab_hole_out"], pos
        P["tabs"].append({"side": side, "pos": pos, "hole_x": hx, "hole_y": hy, "w": D["tab_w"],
                          "hole_d": D["tab_hole_d"], "t": D["tab_t"], "name": "%s%g" % (side, pos)})

    # ---- lid top holes
    parts = {p["ref"]: p for p in pl["parts"]}

    def centre_of(p):
        s_ = p["shape"]
        if s_["type"] == "circle":
            return s_["cx"], s_["cy"]
        return (s_["x0"] + s_["x1"]) / 2.0, (s_["y0"] + s_["y1"]) / 2.0

    sx, sy = centre_of(parts["SW1"])
    lx, ly = centre_of(parts["LED1"])
    P["top_holes"] = [{"name": "STAFF", "ref": "SW1", "x": sx, "y": sy, "d": D["sw_hole_d"]},
                      {"name": "PWR", "ref": "LED1", "x": lx, "y": ly, "d": D["led_hole_d"]}]

    # ---- label plan (text boxes are measured when the text is built)
    short = {"RING 1 FRONT": "RING 1", "RING 2 BACK": "RING 2"}
    plan = []
    ins = D["label_inset"]
    for o in pl["case_openings"]:
        txt = short.get(o["label"], o["label"])
        e, cc = o["edge"], o["centre_along_edge"]
        if e == "W":
            plan.append({"text": txt, "ref": o["ref"], "rot": 0, "anchor": "left", "x": P["in"]["x0"] + ins, "y": cc})
        elif e == "E":
            plan.append({"text": txt, "ref": o["ref"], "rot": 0, "anchor": "right", "x": P["in"]["x1"] - ins, "y": cc})
        elif e == "S":
            plan.append({"text": txt, "ref": o["ref"], "rot": 90, "anchor": "south", "x": cc, "y": P["in"]["y1"] - ins})
        else:
            plan.append({"text": txt, "ref": o["ref"], "rot": 90, "anchor": "north", "x": cc, "y": P["in"]["y0"] + ins})
    plan.append({"text": "AUX", "ref": "AUX", "rot": 90, "anchor": "south", "x": ac, "y": P["in"]["y1"] - ins})
    for h in P["top_holes"]:
        plan.append({"text": h["name"], "ref": h["ref"], "rot": 0, "anchor": "above_hole", "x": h["x"],
                     "y": h["y"] - h["d"] / 2.0 - D["label_hole_gap"]})
    P["label_plan"] = plan

    # ---- hot zones: every part that has a heatsink keep-out, with that keep-out (the UV switch Q2)
    def bbox_of(s_):
        if s_["type"] == "circle":
            return s_["cx"] - s_["r"], s_["cx"] + s_["r"], s_["cy"] - s_["r"], s_["cy"] + s_["r"]
        return s_["x0"], s_["x1"], s_["y0"], s_["y1"]
    P["hot_zones"] = []
    for k in pl.get("keepouts", []):
        if "heatsink_height_allow" not in k or k["owner"] not in parts:
            continue
        kx0, ky0, kx1, ky1 = k["rect"]
        px0, px1, py0, py1 = bbox_of(parts[k["owner"]]["shape"])
        P["hot_zones"].append({"owner": k["owner"], "x0": min(kx0, px0), "x1": max(kx1, px1),
                               "y0": min(ky0, py0), "y1": max(ky1, py1)})
    P["hot_vents"] = []    # filled by plan_hot_vents
    P["vent_q2"] = []
    P["labels"] = []       # filled by build_lid
    P["vents"] = []        # filled by plan_vents (needs the label boxes)
    P["bridges"] = []      # named bridges, filled by build_lid
    return P


def _vent_frame(P, label_keep=None):
    """(limits inside the walls, boxes to keep out of) for vent planning."""
    D = P["design"]
    keep_boxes = []
    if label_keep is not None:
        for L in P["labels"]:
            g = label_keep
            keep_boxes.append((L["box"][0] - g, L["box"][1] + g, L["box"][2] - g, L["box"][3] + g))
    for h in P["top_holes"]:
        g = D["vent_keep"] + h["d"] / 2.0
        keep_boxes.append((h["x"] - g, h["x"] + g, h["y"] - g, h["y"] + g))
    inn = P["in"]
    lim = (inn["x0"] + D["vent_keep"], inn["x1"] - D["vent_keep"], inn["y0"] + D["vent_keep"], inn["y1"] - D["vent_keep"])
    return lim, keep_boxes


def _zone_slots(P, lim, keep_boxes, x0, x1, y0, y1, pitch, tag):
    """North-south slots, vent_w wide, spread evenly across x0..x1 and centred in
    it, cut back where a keep box is in the way."""
    D = P["design"]
    vw = D["vent_w"]
    x0, x1 = max(x0, lim[0]), min(x1, lim[1])
    y0, y1 = max(y0, lim[2]), min(y1, lim[3])
    out = []
    n = int(math.floor((x1 - x0 - vw) / pitch + 1e-9)) + 1
    if n < 1:
        return out
    start = x0 + ((x1 - x0) - ((n - 1) * pitch + vw)) / 2.0
    for k in range(n):
        sx0 = start + k * pitch
        segs = [(y0, y1)]
        for bx0, bx1, by0, by1 in keep_boxes:
            if sx0 + vw <= bx0 or sx0 >= bx1:
                continue
            nxt = []
            for a, b_ in segs:
                if by1 <= a or by0 >= b_:
                    nxt.append((a, b_))
                    continue
                if by0 > a:
                    nxt.append((a, by0))
                if by1 < b_:
                    nxt.append((by1, b_))
            segs = nxt
        segs = [s_ for s_ in segs if s_[1] - s_[0] >= D["vent_min_len"]]
        if segs:
            a, b_ = max(segs, key=lambda s_: s_[1] - s_[0])
            out.append({"zone": tag, "x0": sx0, "x1": sx0 + vw, "y0": a, "y1": b_})
    return out


def plan_hot_vents(pl, P):
    """Slots over every hot zone (a part with a heatsink keep-out, and that
    keep-out): vent_q2_min or more equal slots, centred, wholly above the zone.
    These are planned BEFORE the labels: a label in the way gives way."""
    D = P["design"]
    vw = D["vent_w"]
    lim, keep_boxes = _vent_frame(P, None)
    P["hot_vents"], P["vent_q2"] = [], []
    for z in P["hot_zones"]:
        got = []
        nmin = int(D["vent_q2_min"])
        pitch = D["vent_pitch_q2"]
        if nmin > 1:
            pitch = min(pitch, (z["x1"] - z["x0"] - vw) / (nmin - 1))
        if D["vent_q2"]:
            got = _zone_slots(P, lim, keep_boxes, z["x0"], z["x1"], z["y0"], z["y1"], pitch, z["owner"])
            for v in got:
                v["x0"] += D["vent_q2_shift"]
                v["x1"] += D["vent_q2_shift"]
        full = bool(got) and all(abs(v["y0"] - z["y0"]) < 1e-9 and abs(v["y1"] - z["y1"]) < 1e-9 for v in got)
        P["vent_q2"].append({"owner": z["owner"], "zone": [z["x0"], z["x1"], z["y0"], z["y1"]], "pitch": pitch,
                             "slots": len(got), "full_length": full,
                             "area": sum((v["x1"] - v["x0"]) * (v["y1"] - v["y0"]) for v in got)})
        P["hot_vents"] += got
    return P["hot_vents"]


def plan_vents(pl, P):
    """Vent slots (BOARD rectangles) over the amplifier and over U3, kept clear
    of walls, holes and label boxes; then the hot-zone slots planned earlier."""
    D = P["design"]
    lim, keep_boxes = _vent_frame(P, D["vent_label_keep"])
    a = pl["amplifier"]["shape"]
    m = D["vent_margin_amp"]
    vents = _zone_slots(P, lim, keep_boxes, a["x0"] + m, a["x1"] - m, a["y0"] + m, a["y1"] - m, D["vent_pitch"], "amplifier")
    u3 = [p for p in pl["parts"] if p["ref"] == "U3"][0]["shape"]
    m = D["vent_margin_u3"]
    vents += _zone_slots(P, lim, keep_boxes, u3["x0"] + m, u3["x1"] - m, u3["y0"] + m, u3["y1"] - m, D["vent_pitch_u3"], "U3")
    vents += [dict(v) for v in P["hot_vents"]]
    for i, v in enumerate(vents):
        ov = D["vent_w_override"].get(str(i))
        if ov is not None:
            cx = (v["x0"] + v["x1"]) / 2.0
            v["x0"], v["x1"] = cx - ov / 2.0, cx + ov / 2.0
        v["index"] = i
        v["area"] = (v["x1"] - v["x0"]) * (v["y1"] - v["y0"])
    P["vents"] = vents
    P["vent_area"] = sum(v["area"] for v in vents)
    return vents


# --------------------------------------------------------------------------
# Design-rule self check (the proof is tests/case; this stops an obviously
# broken build early)
# --------------------------------------------------------------------------
def col_span_on_edge(P, col, edge, lid=True):
    """Interval along the edge that the column covers."""
    x = col["lid_x"] if lid else col["x"]
    y = col["lid_y"] if lid else col["y"]
    r = col["d"] / 2.0
    c = y if EDGE_ALONG[edge] == "y" else x
    return c - r, c + r


def col_touches_edge(P, col, edge, lid=True):
    """True when the column stands against this wall."""
    x = col["lid_x"] if lid else col["x"]
    y = col["lid_y"] if lid else col["y"]
    reach = col["d"] / 2.0 + P["design"]["wall"]
    o_ = P["out"]
    if edge == "W":
        return abs(x - o_["x0"]) < reach
    if edge == "E":
        return abs(x - o_["x1"]) < reach
    if edge == "N":
        return abs(y - o_["y0"]) < reach
    return abs(y - o_["y1"]) < reach


def rule_problems(P):
    D = P["design"]
    bad = []
    by_edge = {}
    for n in P["notches"]:
        by_edge.setdefault(n["edge"], []).append(n)
    for e, ns in by_edge.items():
        ns = sorted(ns, key=lambda n: n["a0"])
        for a, b in zip(ns, ns[1:]):
            if b["a0"] - a["a1"] < D["notch_min_strip"] - 1e-9:
                bad.append("strip between notches %s and %s is %.3f mm" % (a["name"], b["name"], b["a0"] - a["a1"]))
        for n in ns:
            for col in P["columns"]:
                if not col_touches_edge(P, col, e):
                    continue
                c0, c1 = col_span_on_edge(P, col, e)
                gap = max(n["a0"] - c1, c0 - n["a1"])
                if gap < D["col_notch_gap"] - 1e-9:
                    bad.append("column %s is %.3f mm from notch %s" % (col["name"], gap, n["name"]))
            for t in P["tabs"]:
                if t["side"] != e:
                    continue
                gap = max(n["a0"] - (t["pos"] + t["w"] / 2.0), (t["pos"] - t["w"] / 2.0) - n["a1"])
                if gap < D["tab_notch_gap"] - 1e-9:
                    bad.append("tab %s is %.3f mm from notch %s" % (t["name"], gap, n["name"]))
    for r in P["reliefs"]:
        if r["wall_left"] < D["tray_relief_min_wall"] - 1e-9:
            bad.append("tray relief under %s leaves only %.2f mm of wall" % (r["name"], r["wall_left"]))
        if -r["depth"] <= P["z_floor_top"] + 1e-9:
            bad.append("tray relief under %s reaches the floor" % r["name"])
    for n in P["notches"]:
        r = n.get("shaft_rule")
        if r and r["used"] and (n["a1"] - n["a0"]) < r["width"] - 1e-9:
            bad.append("shaft notch %s is %.2f mm wide, the shaft rule needs %.2f" % (n["name"], n["a1"] - n["a0"], r["width"]))
    if D["aux_centre"] is None and not P.get("aux_free"):
        bad.append("no free place on the south wall for the AUX notch (every stretch has a part at the edge or another notch)")
    if P["screw_reach"] < 6.0:
        bad.append("lid screw reaches only %.2f mm into the tray" % P["screw_reach"])
    if D["col_pilot_depth"] < P["screw_reach"] + 0.5:
        bad.append("tray pilot hole is shallower than the screw reach + 0.5")
    return bad


# --------------------------------------------------------------------------
# Text (labels)
# --------------------------------------------------------------------------
_cap_scale = [None]


def _text_mesh_2d(text, size, bold):
    cu = bpy.data.curves.new(_name("txt"), "FONT")
    cu.body = text
    cu.size = size
    cu.align_x = "LEFT"
    cu.align_y = "BOTTOM_BASELINE"
    cu.offset = bold * size
    cu.resolution_u = 6
    cu.fill_mode = "BOTH"
    ob = bpy.data.objects.new(cu.name, cu)
    bpy.context.scene.collection.objects.link(ob)
    me = mesh_from_eval(ob)
    delete_obj(ob)
    return me


def text_solid(text, cap_h, bold, z0, z1):
    """Solid text, cap height cap_h, lower-left of its box at the origin, in the
    XY plane, readable from +Z.  Returns (object, width, height)."""
    if _cap_scale[0] is None:
        me = _text_mesh_2d("H", 1.0, bold)
        ys = [v.co.y for v in me.vertices]
        _cap_scale[0] = 1.0 / (max(ys) - min(ys))
        bpy.data.meshes.remove(me)
    size = cap_h * _cap_scale[0]
    me = _text_mesh_2d(text, size, bold)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    x0, y0 = min(xs), min(ys)
    wdt, hgt = max(xs) - x0, max(ys) - y0
    for v in bm.verts:
        v.co.x -= x0
        v.co.y -= y0
        v.co.z = z0
    ret = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    for g in ret["geom"]:
        if isinstance(g, bmesh.types.BMVert):
            g.co.z = z1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob, wdt, hgt


def label_box(wdt, hgt, L):
    """BOARD box (x0, x1, y0, y1) of a label of the given text size."""
    x, y = L["x"], L["y"]
    if L["rot"] == 0:
        if L["anchor"] == "left":
            bx0, by0 = x, y - hgt / 2.0
        elif L["anchor"] == "right":
            bx0, by0 = x - wdt, y - hgt / 2.0
        elif L["anchor"] == "flat_north":      # centred on x, top of the text at y
            bx0, by0 = x - wdt / 2.0, y
        else:  # above_hole, flat_south: centred on x, bottom of the text at y
            bx0, by0 = x - wdt / 2.0, y - hgt
        return (bx0, bx0 + wdt, by0, by0 + hgt)
    if L["anchor"] == "south":
        return (x - hgt / 2.0, x + hgt / 2.0, y - wdt, y)
    return (x - hgt / 2.0, x + hgt / 2.0, y, y + wdt)


def label_flat(L):
    """The other place for a label that reads north at the south or north wall:
    flat along that wall, still centred on its opening.  None if there is none."""
    if L["rot"] == 90 and L["anchor"] in ("south", "north"):
        alt = dict(L)
        alt["rot"] = 0
        alt["anchor"] = "flat_" + L["anchor"]
        return alt
    return None


def box_gap(a, b):
    """Distance between two BOARD boxes (0 if they touch or overlap)."""
    dx = max(b[0] - a[1], a[0] - b[1], 0.0)
    dy = max(b[2] - a[3], a[2] - b[3], 0.0)
    return math.hypot(dx, dy)


def place_label(ob, wdt, hgt, L):
    """Move the text object to its place.  Returns its BOARD box (x0, x1, y0, y1)."""
    me = ob.data
    rot = L["rot"]
    x, y = L["x"], L["y"]
    if rot == 0:
        # reading direction +x; BOARD box
        box = label_box(wdt, hgt, L)
        bx0, by0 = box[0], box[2]
        # model: lower-left of the text is (bx0, -(by0 + hgt))
        tx, ty = bx0, -(by0 + hgt)
        for v in me.vertices:
            v.co.x += tx
            v.co.y += ty
    else:
        # reading direction north (model +Y): rotate +90 degrees about Z
        if L["anchor"] == "south":
            by1 = y
            box = (x - hgt / 2.0, x + hgt / 2.0, by1 - wdt, by1)
        else:  # north
            by0 = y
            box = (x - hgt / 2.0, x + hgt / 2.0, by0, by0 + wdt)
        # rotated text: local (u, v) -> model (-v, u); its box is X [-hgt, 0], Y [0, wdt]
        tx = box[1]
        ty = -box[3]
        for v in me.vertices:
            u, w_ = v.co.x, v.co.y
            v.co.x = -w_ + tx
            v.co.y = u + ty
    me.update()
    return box


# --------------------------------------------------------------------------
# TRAY
# --------------------------------------------------------------------------
def tab_poly_b(P, t, seg):
    o_ = P["out"]
    D = P["design"]
    hw = t["w"] / 2.0
    ho = D["tab_hole_out"]
    loc = [(-hw, -1.0), (hw, -1.0), (hw, ho)]
    n = max(8, seg // 2)
    for k in range(1, n):
        a = math.pi * k / n
        loc.append((hw * math.cos(a), ho + hw * math.sin(a)))
    loc.append((-hw, ho))
    pts = []
    for u, v in loc:
        if t["side"] == "N":
            pts.append((t["pos"] + u, o_["y0"] - v))
        elif t["side"] == "S":
            pts.append((t["pos"] + u, o_["y1"] + v))
        elif t["side"] == "W":
            pts.append((o_["x0"] - v, t["pos"] + u))
        else:
            pts.append((o_["x1"] + v, t["pos"] + u))
    return pts


def notch_box(P, n, z0, z1, over=1.0):
    """BOARD box (x0, x1, y0, y1, z0, z1) that cuts notch n through its wall."""
    o_, i_ = P["out"], P["in"]
    if n["edge"] == "W":
        return (o_["x0"] - over, i_["x0"] + over, n["a0"], n["a1"], z0, z1)
    if n["edge"] == "E":
        return (i_["x1"] - over, o_["x1"] + over, n["a0"], n["a1"], z0, z1)
    if n["edge"] == "N":
        return (n["a0"], n["a1"], o_["y0"] - over, i_["y0"] + over, z0, z1)
    return (n["a0"], n["a1"], i_["y1"] - over, o_["y1"] + over, z0, z1)


def build_tray(P):
    D = P["design"]
    seg = D["seg"]
    o_, pk = P["out"], P["pocket"]
    zb, zf = P["z_floor_bot"], P["z_floor_top"]
    shell = prism(poly_b(rrect_pts(o_["x0"], o_["x1"], o_["y0"], o_["y1"], D["corner_r"])), zb, 0.0, "tray_shell")
    adds = [cyl_b(c["x"], c["y"], c["d"] / 2.0, zb, 0.0, seg + 32, "tray_col") for c in P["columns"]]
    adds += [prism(poly_b(tab_poly_b(P, t, seg)), zb, zb + t["t"], "tab") for t in P["tabs"]]
    tray = boolean(shell, adds, "UNION")
    tray = boolean(tray, [box_b(pk["x0"], pk["x1"], pk["y0"], pk["y1"], zf, 1.0, "pocket")], "DIFFERENCE")
    posts = [cyl_b(p["x"], p["y"], p["d"] / 2.0, zf - 0.5, p["z_top"], seg, "post") for p in P["posts"]]
    tray = boolean(tray, posts, "UNION")
    cuts = [cyl_b(p["x"], p["y"], p["pilot_d"] / 2.0, p["z_top"] - p["pilot_depth"], p["z_top"] + 1.0, seg, "post_pilot")
            for p in P["posts"]]
    cuts += [cyl_b(c["x"], c["y"], c["pilot_d"] / 2.0, -c["pilot_depth"], 1.0, seg, "col_pilot") for c in P["columns"]]
    cuts += [cyl_b(t["hole_x"], t["hole_y"], t["hole_d"] / 2.0, zb - 1.0, zb + t["t"] + 1.0, seg, "tab_hole") for t in P["tabs"]]
    for r in P["reliefs"]:
        cuts.append(box_b(*notch_box(P, r, -r["depth"], 1.0), name="relief"))
    tray = boolean(tray, cuts, "DIFFERENCE")
    return clean(tray)


# --------------------------------------------------------------------------
# LID
# --------------------------------------------------------------------------
def build_lid(pl, P):
    D = P["design"]
    seg = D["seg"]
    o_, i_ = P["out"], P["in"]
    zt, zi = P["z_lid_top"], P["lid_in_h"]
    lay = D["bridge_layer"]

    shell = prism(poly_b(rrect_pts(o_["x0"], o_["x1"], o_["y0"], o_["y1"], D["corner_r"])), 0.0, zt, "lid_shell")
    cols = [cyl_b(c["lid_x"], c["lid_y"], c["d"] / 2.0, 0.0, zt, seg + 32, "lid_col") for c in P["columns"]]
    lid = boolean(shell, cols, "UNION")
    lid = boolean(lid, [box_b(i_["x0"], i_["x1"], i_["y0"], i_["y1"], -1.0, zi, "cavity")], "DIFFERENCE")
    if D["ledge"]:
        lid = boolean(lid, [box_b(60.0, 80.0, i_["y0"] - 0.5, i_["y0"] + 5.0, 20.0, 22.0, "ledge")], "UNION")

    # ---- order: the slots over the hot zones, then the labels (one in the way
    # of those slots is laid flat along its wall), then the other vents (they
    # keep clear of the labels)
    plan_hot_vents(pl, P)
    hot = [(v["x0"], v["x1"], v["y0"], v["y1"]) for v in P["hot_vents"]]
    keep = D["vent_label_keep"]
    label_objs = []
    P["labels"] = []
    for L in P["label_plan"]:
        if D["labels"]:
            ob, wdt, hgt = text_solid(L["text"], D["label_cap_h"], D["label_bold"], zt - D["label_depth"], zt + 1.0)
        else:   # boxes are still planned (for the sticker sheet and the vent layout)
            ob, wdt, hgt = text_solid(L["text"], D["label_cap_h"], D["label_bold"], 0.0, 1.0)
        moved = ""
        box = label_box(wdt, hgt, L)
        if D["label_yield"] and any(box_gap(box, h) < keep - 1e-9 for h in hot):
            alt = label_flat(L)
            if alt is not None and not any(box_gap(label_box(wdt, hgt, alt), h) < keep - 1e-9 for h in hot):
                L = alt
                moved = "laid flat along its wall: reading north it would be %.2f mm from the vent slots over %s" % (
                    min(box_gap(box, h) for h in hot), "/".join(z["owner"] for z in P["hot_zones"]))
        box = place_label(ob, wdt, hgt, L)
        if D["labels"]:
            label_objs.append(ob)
        else:
            delete_obj(ob)
        P["labels"].append({"text": L["text"], "ref": L["ref"], "rot": L["rot"], "anchor": L["anchor"], "moved": moved,
                            "box": [round(v, 4) for v in box]})
    plan_vents(pl, P)

    cuts = []
    for n in P["notches"]:
        cuts.append(box_b(*notch_box(P, n, -1.0, n["z1"]), name="notch"))
    for c in P["columns"]:
        cuts.append(cyl_b(c["lid_x"], c["lid_y"], c["cbore_d"] / 2.0, c["seat_z"] - lay, zt + 1.0, seg, "cbore"))
    for v in P["vents"]:
        cuts.append(box_b(v["x0"], v["x1"], v["y0"], v["y1"], zi - 1.0, zt + 1.0, "vent"))
    for h in P["top_holes"]:
        cuts.append(cyl_b(h["x"], h["y"], h["d"] / 2.0, zi - 1.0, zt + 1.0, seg, "top_hole"))
    lid = boolean(lid, cuts, "DIFFERENCE")

    # counterbore roof printed as two plain bridges (lid prints upside down):
    # layer 1 leaves a slot col_clear wide across the counterbore, layer 2 closes
    # the slot down to a col_clear square, which is the clearance hole.
    P["bridges"] = []
    adds, sq = [], []
    for c in P["columns"]:
        cx, cy, hc = c["lid_x"], c["lid_y"], c["clear"] / 2.0
        rb = c["cbore_d"] / 2.0
        e = rb + 0.4
        adds.append(box_b(cx - e, cx + e, cy + hc, cy + e, c["seat_z"] - lay, c["seat_z"], "bridge1"))
        adds.append(box_b(cx - e, cx + e, cy - e, cy - hc, c["seat_z"] - lay, c["seat_z"], "bridge1"))
        sq.append(box_b(cx - hc, cx + hc, cy - hc, cy + hc, -1.0, c["seat_z"] - lay, "clear_sq"))
        chord = 2.0 * math.sqrt(max(rb * rb - hc * hc, 0.0))
        P["bridges"].append({"name": "lid screw %s counterbore roof, layer 1 (two bridges beside the slot)" % c["name"],
                             "box": [cx - rb, cx + rb, cy - rb, cy + rb, c["seat_z"] - 0.01, c["seat_z"] + 0.01],
                             "span": round(chord, 3)})
        P["bridges"].append({"name": "lid screw %s counterbore roof, layer 2 (closes the slot to the square hole)" % c["name"],
                             "box": [cx - rb, cx + rb, cy - rb, cy + rb, c["seat_z"] - lay - 0.01, c["seat_z"] - lay + 0.01],
                             "span": round(2 * hc, 3)})
    lid = boolean(lid, adds, "UNION")
    lid = boolean(lid, sq, "DIFFERENCE")
    plain = lid.data.copy()

    labels_in_mesh = False
    if label_objs:
        lid = boolean(lid, label_objs, "DIFFERENCE")
        clean(lid)
        q = quick_topology(tris_of(lid))
        if q["edges_not_2"] == 0 and q["zero_area"] == 0 and q["volume"] > 0:
            labels_in_mesh = True
            bpy.data.meshes.remove(plain)
            for L in P["labels"]:
                bx = L["box"]
                P["bridges"].append({"name": "label '%s' recess roof (bridges one stroke width)" % L["text"],
                                     "box": [bx[0] - 0.05, bx[1] + 0.05, bx[2] - 0.05, bx[3] + 0.05,
                                             zt - D["label_depth"] - 0.01, zt - D["label_depth"] + 0.01],
                                     "span": None})
        else:
            log("!! label boolean broke the lid mesh (%s): labels left out, sticker sheet written instead" % q)
            old = lid.data
            lid.data = plain
            bpy.data.meshes.remove(old)
            clean(lid)
    else:
        bpy.data.meshes.remove(plain)
        clean(lid)
    P["labels_in_mesh"] = labels_in_mesh
    return lid


# --------------------------------------------------------------------------
# BOARD MOCK
# --------------------------------------------------------------------------
def mock_primitives(pl, P, grow=0.0, grow_board=0.0, amp_shift=(0.0, 0.0), shaft_shift=(0.0, 0.0)):
    """Plain block model of the populated board, as a list of primitives in the
    BOARD frame.  kind 'prism': poly (board xy), z0, z1.  kind 'xcyl': a
    cylinder along x: x0, x1, y, z, r.
    grow       grows every part, plug and cable in all directions.
    grow_board grows the board slab sideways only (its underside rests on the
               posts and its top is the split plane).
    amp_shift  moves the amplifier slab (not its standoffs) in x and y; the
               volume shaft and its bushing move with it.
    shaft_shift moves the volume shaft in y and z, on top of amp_shift."""
    D = P["design"]
    o_ = P["out"]
    prims = []
    SINK = 0.2   # parts are sunk this far into the board so the union is one solid

    def add_rect(name, group, x0, x1, y0, y1, z0, z1, g=None):
        g = grow if g is None else g
        prims.append({"name": name, "group": group, "kind": "prism",
                      "poly": rect_pts(x0 - g, x1 + g, y0 - g, y1 + g), "z0": z0 - g, "z1": z1 + g})

    def add_circle(name, group, cx, cy, r, z0, z1):
        prims.append({"name": name, "group": group, "kind": "prism",
                      "poly": circle_pts(cx, cy, r + grow, 32, circumscribe=True), "z0": z0 - grow, "z1": z1 + grow})

    def add_xcyl(name, group, x0, x1, y, z, r):
        prims.append({"name": name, "group": group, "kind": "xcyl", "x0": x0 - grow, "x1": x1 + grow,
                      "y": y, "z": z, "r": r + grow})

    def add_ycyl(name, group, y0, y1, x, z, r):
        prims.append({"name": name, "group": group, "kind": "ycyl", "y0": y0 - grow, "y1": y1 + grow,
                      "x": x, "z": z, "r": r + grow})

    b = P["board"]
    gb = grow_board
    prims.append({"name": "board", "group": "board", "kind": "prism",
                  "poly": rrect_pts(-gb, b["w"] + gb, -gb, b["h"] + gb, b["r"] + gb, 8), "z0": -b["t"], "z1": 0.0})

    openings = {o["ref"]: o for o in pl["case_openings"]}
    for p in pl["parts"]:
        ref = p["ref"]
        h = max(p.get("height", 0.0), p.get("mated_height", 0.0))
        if not p.get("fitted", True):
            h = max(h, p.get("height_if_fitted", 0.0))
        if h > 0:
            s = p["shape"]
            if s["type"] == "circle":
                add_circle(ref, "part", s["cx"], s["cy"], s["r"], -SINK, h)
            else:
                add_rect(ref, "part", s["x0"], s["x1"], s["y0"], s["y1"], -SINK, h)
        # ---- USB plug (modules on the west edge)
        if "usb" in p and p["usb"].get("edge") == "W":
            u = p["usb"]
            cy, cz, fx = u["centre_along_edge"], u["connector_centre_z"], u["face_coord"]
            op = openings.get(ref + "-USB")
            pw, ph = plug_size(op["plug_allowed"]) if op else (11.0, 8.5)
            sh = D["usb_shell_h"] / 2.0
            add_rect(ref + " USB socket", "part", fx, u["module_pcb_edge_coord"] + 5.0, cy - u["width"] / 2.0,
                     cy + u["width"] / 2.0, cz - sh, cz + sh)
            add_rect(ref + " USB plug tongue", "plug", fx - 1.0, fx + 4.0, cy - 3.4, cy + 3.4, cz - 0.9, cz + 0.9)
            add_rect(ref + " USB plug body and cable", "plug", o_["x0"] - D["mock_out"], fx, cy - pw / 2.0, cy + pw / 2.0,
                     cz - ph / 2.0, cz + ph / 2.0)
        m = p.get("mating")
        # ---- barrel plug, west edge (J1, 12V IN): along x
        if m and "plug_diameter" in m and m["side"] == "W":
            cy = (m["face"][0][1] + m["face"][1][1]) / 2.0
            add_xcyl(ref + " barrel plug body and cable", "plug", o_["x0"] - D["mock_out"], m["face_coord"], cy,
                     m["axis_z"], m["plug_diameter"] / 2.0)
            add_xcyl(ref + " barrel plug sleeve", "plug", m["face_coord"] - 1.0, m["face_coord"] + 9.0, cy, m["axis_z"], 2.75)
        # ---- barrel plug, south edge (J7, UV OUT): the same plug along y, the cable going south
        if m and "plug_diameter" in m and m["side"] == "S":
            cx = (m["face"][0][0] + m["face"][1][0]) / 2.0
            add_ycyl(ref + " barrel plug body and cable", "plug", m["face_coord"], o_["y1"] + D["mock_out"], cx,
                     m["axis_z"], m["plug_diameter"] / 2.0)
            add_ycyl(ref + " barrel plug sleeve", "plug", m["face_coord"] - 9.0, m["face_coord"] + 1.0, cx, m["axis_z"], 2.75)
        # ---- pluggable terminal plug (south edge)
        if m and "plug_width" in m and m["side"] == "S":
            cx = (m["face"][0][0] + m["face"][1][0]) / 2.0
            fy = m["face_coord"]
            hw = m["plug_width"] / 2.0
            zu = D["terminal_plug_underside"]
            nl, nh = D["terminal_plug_nose"]
            add_rect(ref + " plug nose", "plug", cx - hw + 0.3, cx + hw - 0.3, fy - nl, fy + 1.0, zu, zu + nh)
            add_rect(ref + " plug body", "plug", cx - hw, cx + hw, fy, fy + m["plug_protrusion"], zu, m["plug_top_z"])
            add_rect(ref + " cable", "plug", cx - hw + 1.5, cx + hw - 1.5, fy + m["plug_protrusion"] - 1.0,
                     o_["y1"] + D["mock_out"], 2.5, 8.5)
        # ---- screw terminal wires (only where the terminal has a case opening)
        we = p.get("wire_entry")
        if we and we["side"] == "S" and ref in openings:
            xs = [q["x"] for q in p["pins"]]
            zc = (we["wire_z"][0] + we["wire_z"][1]) / 2.0
            add_rect(ref + " wires", "plug", min(xs) - D["wire_od"] / 2.0, max(xs) + D["wire_od"] / 2.0,
                     we["face_coord"] - 2.0, o_["y1"] + D["mock_out"], zc - D["wire_od"] / 2.0, zc + D["wire_od"] / 2.0)
    # ---- AUX (staff-button) cable
    aux = [n for n in P["notches"] if n["refs"] == ["AUX"]]
    if aux:
        ac = (aux[0]["a0"] + aux[0]["a1"]) / 2.0
        hc = D["aux_cable"] / 2.0
        add_rect("AUX cable (inside end, on the board)", "plug", ac - hc, ac + hc, b["h"] - D["aux_edge_band"], b["h"] - 0.1,
                 -SINK, 0.5 + 2 * hc)
        add_rect("AUX cable", "plug", ac - hc, ac + hc, b["h"] - 0.6, o_["y1"] + D["mock_out"], 0.5, 0.5 + 2 * hc)
    # ---- amplifier
    a = pl["amplifier"]
    s = a["shape"]
    dx, dy = amp_shift
    add_rect("amplifier", "amp", s["x0"] + dx, s["x1"] + dx, s["y0"] + dy, s["y1"] + dy, a["standoff_height"], a["top_height"])
    holes = {h["ref"]: h for h in pl["holes"]}
    for ref in a["holes"]:
        h = holes[ref]
        add_circle("standoff " + ref, "standoff", h["x"], h["y"], h["clear_diameter"] / 2.0, -SINK, a["standoff_height"] + 0.2)
    # the shaft is part of the amplifier: it moves with it (amp_shift) and by its own tolerances (shaft_shift)
    sh = a["shaft"]
    sy, sz = sh["y"] + dy + shaft_shift[0], sh["z_above_board_top"] + shaft_shift[1]
    ex = a["input_edge_x"] + dx
    bush_d = P.get("bushing_d") or D["bushing_d"]
    add_xcyl("volume bushing", "shaft", ex - 2.0, ex + D["bushing_len"], sy, sz, bush_d / 2.0)
    add_xcyl("volume shaft", "shaft", ex + D["bushing_len"] - 1.0, ex + sh["protrusion"], sy, sz, sh["diameter"] / 2.0)
    return prims


def mock_extras(pl, P, grow=0.0):
    """Allowances that are not parts but must also fit (fit test only)."""
    out = []
    for k in pl.get("keepouts", []):
        if "heatsink_height_allow" in k:
            x0, y0, x1, y1 = k["rect"]
            out.append({"name": "%s heatsink allowance" % k["owner"], "group": "allowance", "kind": "prism",
                        "poly": rect_pts(x0 - grow, x1 + grow, y0 - grow, y1 + grow), "z0": 0.0 - grow,
                        "z1": k["heatsink_height_allow"] + grow})
    return out


def prim_vf(pr):
    """One primitive -> (verts, faces) in the MODEL frame."""
    if pr["kind"] == "prism":
        return prism_vf(poly_b(pr["poly"]), pr["z0"], pr["z1"], "xyz")
    if pr["kind"] == "ycyl":
        # cylinder along y: polygon in the (Z, X) plane, extruded along MODEL Y = -y (so the ends swap)
        poly = circle_pts(pr["z"], pr["x"], pr["r"], 32, circumscribe=True)
        return prism_vf(poly, -pr["y1"], -pr["y0"], "zxy")
    # cylinder along x: polygon in the (Y, Z) plane, extruded along X
    poly = circle_pts(-pr["y"], pr["z"], pr["r"], 32, circumscribe=True)
    return prism_vf(poly, pr["x0"], pr["x1"], "yzx")


def prim_tris(pr):
    """One primitive -> (n, 3, 3) triangles, MODEL frame (fan triangulation of
    its convex faces)."""
    v, faces = prim_vf(pr)
    v = np.asarray(v, dtype=np.float64)
    tris = []
    for f in faces:
        if pr["kind"] == "prism" and len(f) > 4 and not _convex(pr["poly"]):
            raise ValueError("non-convex cap in primitive %s" % pr["name"])
        for k in range(1, len(f) - 1):
            tris.append((v[f[0]], v[f[k]], v[f[k + 1]]))
    return np.asarray(tris)


def _convex(poly):
    n = len(poly)
    sign = 0
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        x2, y2 = poly[(i + 2) % n]
        cr = (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)
        if abs(cr) < 1e-12:
            continue
        s = 1 if cr > 0 else -1
        if sign == 0:
            sign = s
        elif s != sign:
            return False
    return True


def build_mock(pl, P):
    prims = mock_primitives(pl, P)
    objs = []
    for pr in prims:
        v, f = prim_vf(pr)
        objs.append(obj_from(v, f, "mock"))
    base = objs[0]
    base = boolean(base, objs[1:], "UNION")
    return clean(base), prims


def write_mock_variant(pl, P, path_stl, path_json, **kw):
    """Write the mock as separate closed shells (one per primitive) plus an index
    of which triangles belong to which primitive.  Used by the fit tests."""
    prims = mock_primitives(pl, P, **kw) + mock_extras(pl, P, grow=kw.get("grow", 0.0))
    chunks, index, start = [], [], 0
    for pr in prims:
        t = prim_tris(pr)
        chunks.append(t)
        index.append({"name": pr["name"], "group": pr["group"], "start": start, "count": len(t)})
        start += len(t)
    write_stl(path_stl, np.concatenate(chunks), header=b"MagicMillipod board mock variant, millimetres")
    with open(path_json, "w") as f:
        json.dump({"args": {k: list(v) if isinstance(v, tuple) else v for k, v in kw.items()}, "index": index}, f, indent=1)
    return index


# --------------------------------------------------------------------------
# STL frames
# --------------------------------------------------------------------------
def tray_to_stl(tris, P):
    out = tris.copy()
    out[..., 2] += P["tray_h"]
    return out


def lid_to_stl(tris, P):
    """Rotate 180 degrees about X (X, Y, Z) -> (X, -Y, -Z), then lift."""
    out = tris.copy()
    out[..., 1] *= -1.0
    out[..., 2] *= -1.0
    out[..., 2] += P["lid_h"]
    return out            # a rotation: triangle winding stays valid


def stl_frames(P):
    """4x4 matrices STL -> MODEL (assembled).  Determinant of each rotation is +1."""
    return {
        "tray.stl": [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, -P["tray_h"]], [0, 0, 0, 1]],
        "lid.stl": [[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, P["lid_h"]], [0, 0, 0, 1]],
        "board_mock.stl": [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
    }


# --------------------------------------------------------------------------
# Sticker sheet (only when the labels could not be put into the mesh)
# --------------------------------------------------------------------------
def write_label_svg(P, path):
    o_ = P["out"]
    w, h = o_["x1"] - o_["x0"], o_["y1"] - o_["y0"]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%.1fmm" height="%.1fmm" viewBox="%.2f %.2f %.2f %.2f">'
           % (w, h, o_["x0"], o_["y0"], w, h),
           '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="white" stroke="black" stroke-width="0.2"/>'
           % (o_["x0"], o_["y0"], w, h)]
    for L in P["labels"]:
        x0, x1, y0, y1 = L["box"]
        if L["rot"] == 0:
            out.append('<text x="%.2f" y="%.2f" font-family="Helvetica,Arial,sans-serif" font-weight="bold" font-size="5.5">%s</text>'
                       % (x0, y1, L["text"]))
        else:
            out.append('<text transform="translate(%.2f %.2f) rotate(-90)" font-family="Helvetica,Arial,sans-serif" '
                       'font-weight="bold" font-size="5.5">%s</text>' % (x1, y1, L["text"]))
    out.append("</svg>")
    with open(path, "w") as f:
        f.write("\n".join(out))


# --------------------------------------------------------------------------
# Report of derived dimensions
# --------------------------------------------------------------------------
def print_dimensions(P):
    D = P["design"]
    log("=" * 78)
    log("DERIVED DIMENSIONS (mm; BOARD frame: x right, y down, z up from the board top)")
    log("=" * 78)
    log("design numbers:")
    for k in sorted(D):
        log("   %-24s %s" % (k, json.dumps(D[k])))
    b = P["board"]
    log("board                     %g x %g x %g, corner radius %g" % (b["w"], b["h"], b["t"], b["r"]))
    for k in ("in", "pocket", "out"):
        r = P[k]
        log("%-25s x %.3f .. %.3f   y %.3f .. %.3f   (%.3f x %.3f)" % (
            {"in": "lid cavity (inside)", "pocket": "tray pocket", "out": "outer walls"}[k],
            r["x0"], r["x1"], r["y0"], r["y1"], r["x1"] - r["x0"], r["y1"] - r["y0"]))
    log("split plane z             %.3f (board top)" % P["z_split"])
    log("board underside z         %.3f" % P["z_board_bot"])
    log("tray floor top z          %.3f   (air under the board %.3f)" % (P["z_floor_top"], P["z_board_bot"] - P["z_floor_top"]))
    log("tray floor underside z    %.3f   (tray height %.3f)" % (P["z_floor_bot"], P["tray_h"]))
    log("tallest thing             %s at z %.3f" % (P["tallest"]["what"], P["tallest"]["z"]))
    log("lid inside height         %.3f   lid top z %.3f   (lid height %.3f)" % (P["lid_in_h"], P["z_lid_top"], P["lid_h"]))
    log("assembled height          %.3f" % (P["tray_h"] + P["lid_h"]))
    for p in P["posts"]:
        log("post %s                   at (%.3f, %.3f) d %.2f, z %.3f .. %.3f, pilot d %.2f x %.2f deep" % (
            p["ref"], p["x"], p["y"], p["d"], p["z_bot"], p["z_top"], p["pilot_d"], p["pilot_depth"]))
    for c in P["columns"]:
        log("column %s                 axis (%.3f, %.3f) d %.2f; tray pilot d %.2f x %.2f deep; lid: %.2f square hole, "
            "%.2f counterbore down to z %.3f (%.3f deep)" % (c["name"], c["x"], c["y"], c["d"], c["pilot_d"],
                                                              c["pilot_depth"], c["clear"], c["cbore_d"], c["seat_z"], P["cbore_depth"]))
    log("lid screw                 M3 x %g, head seat at z %.3f, reaches %.3f mm into the tray column" % (
        D["lid_screw_len"], D["screw_seat_z"], P["screw_reach"]))
    for n in P["notches"]:
        r = n.get("shaft_rule")
        why = ""
        if r and r["used"] and r["width"] > r["plain_width"]:
            why = "  [shaft rule: bushing %g + 2 x (shaft %g + amplifier %g) + 2 x %g + %g = %.2f; plain rule %.2f]" % (
                r["bushing_d"], r["shaft_tolerance"], r["amplifier_tolerance"], r["grow"], r["margin"], r["width"], r["plain_width"])
        elif n["widened"]:
            why = "  [widened to plug + margin]"
        if n["refs"] == ["AUX"]:
            why = "  [centre of the widest free stretch; free places for its centre: %s]" % (
                ", ".join("%.3f .. %.3f" % (a, b_) for a, b_ in P.get("aux_free", [])) or "set by aux_centre")
        log("notch %-28s %s wall, along %s %.3f .. %.3f (%.3f wide), z 0 .. %.3f%s" % (
            n["name"], n["edge"], EDGE_ALONG[n["edge"]], n["a0"], n["a1"], n["a1"] - n["a0"], n["z1"], why))
    for r in P["reliefs"]:
        log("tray relief %-22s %s wall, along %s %.3f .. %.3f (%.3f wide), tray wall top lowered %.2f mm "
            "(band %.2f + %.2f), %.2f mm of wall left" % (
                r["name"], r["edge"], EDGE_ALONG[r["edge"]], r["a0"], r["a1"], r["a1"] - r["a0"], r["depth"], r["band"],
                D["tray_relief_margin"], r["wall_left"]))
    if not P["reliefs"]:
        log("tray relief               none")
    for t in P["tabs"]:
        log("wall-mount tab %-10s  %s side at %.3f, %g wide, %g thick, hole d %.2f at (%.3f, %.3f)" % (
            t["name"], t["side"], t["pos"], t["w"], t["t"], t["hole_d"], t["hole_x"], t["hole_y"]))
    for h in P["top_holes"]:
        log("lid top hole %-6s       d %.2f above %s at (%.3f, %.3f)" % (h["name"], h["d"], h["ref"], h["x"], h["y"]))
    for v in P["vents"]:
        log("vent slot %2d (%-9s)    x %.3f .. %.3f, y %.3f .. %.3f  (%.2f x %.2f = %.1f mm2)" % (
            v["index"], v["zone"], v["x0"], v["x1"], v["y0"], v["y1"], v["x1"] - v["x0"], v["y1"] - v["y0"], v["area"]))
    log("vent slots                %d, open area %.1f mm2" % (len(P["vents"]), P.get("vent_area", 0.0)))
    for q in P.get("vent_q2", []):
        log("vent slots over %-9s %d, pitch %.2f, %.1f mm2, all the full length of the area: %s; area of %s and its heatsink "
            "keep-out x %.3f .. %.3f, y %.3f .. %.3f" % (q["owner"], q["slots"], q["pitch"], q["area"], q["full_length"], q["owner"],
                                                       q["zone"][0], q["zone"][1], q["zone"][2], q["zone"][3]))
    for L in P["labels"]:
        log("label %-10s          %s, box x %.2f .. %.2f, y %.2f .. %.2f%s" % (
            repr(L["text"]), "reads north" if L["rot"] else "reads east", L["box"][0], L["box"][1], L["box"][2], L["box"][3],
            ("  [%s]" % L["moved"]) if L.get("moved") else ""))
    for bname in P["bridges"]:
        log("named bridge              %s%s" % (bname["name"], "" if bname["span"] is None else " (span %.2f)" % bname["span"]))


def label_problems(P):
    """Label boxes must not overlap each other, the vents, the holes or the
    counterbores, and must lie inside the lid's flat top."""
    bad = []
    Ls = P["labels"]
    i_ = P["in"]

    def overlap(a, b, g=0.0):
        return not (a[1] + g <= b[0] or b[1] + g <= a[0] or a[3] + g <= b[2] or b[3] + g <= a[2])

    for i, A in enumerate(Ls):
        a = A["box"]
        if a[0] < i_["x0"] + 1.0 or a[1] > i_["x1"] - 1.0 or a[2] < i_["y0"] + 1.0 or a[3] > i_["y1"] - 1.0:
            bad.append("label %r leaves the flat top" % A["text"])
        for B in Ls[i + 1:]:
            if overlap(a, B["box"], 1.0):
                bad.append("labels %r and %r are closer than 1 mm" % (A["text"], B["text"]))
        g = P["design"]["label_clear"] - 1e-6
        for v in P["vents"]:
            if overlap(a, (v["x0"], v["x1"], v["y0"], v["y1"]), g):
                bad.append("label %r is closer than %g mm to vent %d" % (A["text"], P["design"]["label_clear"], v["index"]))
        for v in P["hot_vents"]:
            if box_gap(a, (v["x0"], v["x1"], v["y0"], v["y1"])) < P["design"]["vent_label_keep"] - 1e-6:
                bad.append("label %r is closer than %g mm to a vent slot over %s, and laying it flat does not help" % (
                    A["text"], P["design"]["vent_label_keep"], v["zone"]))
        for h in P["top_holes"]:
            r = h["d"] / 2.0
            if overlap(a, (h["x"] - r, h["x"] + r, h["y"] - r, h["y"] + r), g):
                bad.append("label %r is closer than %g mm to the %s hole" % (A["text"], P["design"]["label_clear"], h["name"]))
    return bad


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def generate(placement_path, out_dir, overrides=None, quiet=False, write_mock=True):
    """Build everything and write the STL files + manifest into out_dir.
    Returns (P, summary)."""
    t0 = time.time()
    pl = load_placement(placement_path)
    P = derive(pl, overrides)
    D = P["design"]
    reset_scene()
    _cap_scale[0] = None
    problems = rule_problems(P)
    if problems and D["strict"]:
        raise SystemExit("DESIGN RULE BROKEN:\n  " + "\n  ".join(problems))

    tray = build_tray(P)
    lid = build_lid(pl, P)
    problems += label_problems(P)
    if len(P["vents"]) < 8 or P["vent_area"] < 400.0:
        problems.append("vents: %d slots, %.1f mm2" % (len(P["vents"]), P["vent_area"]))
    for q in P.get("vent_q2", []):
        if q["slots"] < D["vent_q2_min"] or not q["full_length"]:
            problems.append("vent slots over %s and its heatsink keep-out: %d slots, full length: %s" % (
                q["owner"], q["slots"], q["full_length"]))
    if problems and D["strict"]:
        raise SystemExit("DESIGN RULE BROKEN:\n  " + "\n  ".join(problems))
    if not quiet:
        print_dimensions(P)

    os.makedirs(out_dir, exist_ok=True)
    summary = {}
    t_tray = tray_to_stl(tris_of(tray), P)
    t_lid = lid_to_stl(tris_of(lid), P)
    write_stl(os.path.join(out_dir, "tray.stl"), t_tray, b"MagicMillipod tray, print orientation, millimetres")
    write_stl(os.path.join(out_dir, "lid.stl"), t_lid, b"MagicMillipod lid, print orientation (top on the bed), millimetres")
    files = ["tray.stl", "lid.stl"]
    if write_mock:
        mock, prims = build_mock(pl, P)
        write_stl(os.path.join(out_dir, "board_mock.stl"), tris_of(mock), b"MagicMillipod board mock, board top at z=0, millimetres")
        files.append("board_mock.stl")
        P["mock_primitives"] = [{"name": p["name"], "group": p["group"]} for p in prims]
    if not P["labels_in_mesh"]:
        write_label_svg(P, os.path.join(out_dir, "labels.svg"))
    for fn in files:
        tr, _ = read_stl(os.path.join(out_dir, fn))
        summary[fn] = quick_topology(tr)
    P["stl_frames"] = stl_frames(P)
    P["stl_summary"] = summary
    P["placement_revision"] = pl.get("revision")
    with open(os.path.join(out_dir, "case_manifest.json"), "w") as f:
        json.dump(P, f, indent=1)
    if not quiet:
        log("-" * 78)
        log("STL files written to %s and read back from disk:" % out_dir)
        for fn in files:
            s = summary[fn]
            sz = [s["bbox_max"][i] - s["bbox_min"][i] for i in range(3)]
            log("   %-15s %6d triangles, size %.3f x %.3f x %.3f mm, z from %.3f, volume %.1f mm3 (%.1f cm3), "
                "open edges %d, zero-area faces %d" % (fn, s["triangles"], sz[0], sz[1], sz[2], s["bbox_min"][2],
                                                        s["volume"], s["volume"] / 1000.0, s["edges_not_2"], s["zero_area"]))
        log("labels in the mesh: %s" % ("YES" if P["labels_in_mesh"] else "NO (see labels.svg)"))
        if problems:
            log("DESIGN RULES BROKEN (strict is off): " + "; ".join(problems))
        log("generated in %.1f s" % (time.time() - t0))
    return P, summary


def parse_args(argv):
    args = {"placement": os.path.join(ROOT, "design", "placement.json"), "out": HERE, "set": {}, "render": True}
    it = iter(argv)
    for a in it:
        if a == "--placement":
            args["placement"] = next(it)
        elif a == "--out":
            args["out"] = next(it)
        elif a == "--set":
            k, v = next(it).split("=", 1)
            try:
                args["set"][k] = json.loads(v)
            except ValueError:
                args["set"][k] = v
        elif a == "--no-render":
            args["render"] = False
        elif a == "--no-labels":
            args["set"]["labels"] = False
        else:
            raise SystemExit("unknown option %r" % a)
    return args


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    P, summary = generate(args["placement"], args["out"], args["set"])
    bad = [fn for fn, s in summary.items() if s["edges_not_2"] or s["zero_area"] or s["volume"] <= 0]
    if bad:
        log("!! mesh self-check failed for: %s" % ", ".join(bad))
        sys.exit(2)
    if args["render"]:
        sys.path.insert(0, HERE)
        import render
        render.render_all(args["out"], P)


if __name__ == "__main__":
    main()
