"""Mesh kernel, STL and text helpers, copied from B.5 case/case.py (copied, not imported, so B.5 stays untouched)."""
import math
import struct

import bpy
import bmesh
import numpy as np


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
