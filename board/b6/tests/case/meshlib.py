"""Mesh tools for the case checks.  Everything works on triangles read back
from STL files on disk.  numpy for topology, mathutils.bvhtree for rays, and
Blender's exact boolean only for intersection volumes."""
import math
import struct

import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


# ----------------------------------------------------------------- STL
def read_stl(path):
    """Binary STL -> (triangles (n,3,3) float64, stored normals (n,3))."""
    with open(path, "rb") as f:
        head = f.read(80)
        if head[:5] == b"solid" and b"facet" in f.read(200):
            raise ValueError("%s is an ASCII STL; binary expected" % path)
        f.seek(80)
        (n,) = struct.unpack("<I", f.read(4))
        raw = f.read()
    if len(raw) != n * 50:
        raise ValueError("%s: %d bytes of triangles, %d expected" % (path, len(raw), n * 50))
    rec = np.frombuffer(raw, dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    return rec["v"].astype(np.float64), rec["n"].astype(np.float64)


def write_stl(path, tris):
    tris = np.asarray(tris, dtype=np.float32)
    a, b, c = (tris[:, i].astype(np.float64) for i in range(3))
    nrm = np.cross(b - a, c - a)
    ln = np.linalg.norm(nrm, axis=1)
    ln[ln == 0] = 1.0
    rec = np.zeros(len(tris), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"] = (nrm / ln[:, None]).astype(np.float32)
    rec["v"] = tris
    with open(path, "wb") as f:
        f.write(b"test mesh".ljust(80, b" "))
        f.write(struct.pack("<I", len(tris)))
        f.write(rec.tobytes())


def weld(tris):
    """Merge corners with exactly equal float32 coordinates."""
    v = tris.reshape(-1, 3).astype(np.float32)
    uniq, inv = np.unique(v, axis=0, return_inverse=True)
    return uniq.astype(np.float64), inv.reshape(-1, 3).astype(np.int64)


def tri_normals_areas(tris):
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    cr = np.cross(b - a, c - a)
    ln = np.linalg.norm(cr, axis=1)
    n = cr / np.where(ln == 0, 1.0, ln)[:, None]
    return n, 0.5 * ln


def signed_volume(tris):
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def topology(V, F):
    """Edge and vertex manifoldness, orientation, connected components."""
    n = len(F)
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])           # directed edges
    face_of = np.concatenate([np.arange(n)] * 3)
    und = np.sort(e, axis=1)
    key = und[:, 0] * (len(V) + 1) + und[:, 1]
    order = np.argsort(key, kind="stable")
    ks = key[order]
    uniq, start, counts = np.unique(ks, return_index=True, return_counts=True)
    not2 = int((counts != 2).sum())
    boundary = int((counts == 1).sum())
    over = int((counts > 2).sum())
    # orientation: the two uses of an edge must run in opposite directions
    dkey = e[:, 0] * (len(V) + 1) + e[:, 1]
    _, dcounts = np.unique(dkey, return_counts=True)
    dup_directed = int((dcounts != 1).sum())
    # components over faces (union-find through shared edges)
    parent = np.arange(n)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    two = np.where(counts == 2)[0]
    f1 = face_of[order[start[two]]]
    f2 = face_of[order[start[two] + 1]]
    for a, b in zip(f1.tolist(), f2.tolist()):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    roots = {find(i) for i in range(n)}
    # vertex fans: the faces round a vertex must form one fan
    cpar = {}

    def cfind(k):
        while cpar.setdefault(k, k) != k:
            cpar[k] = cpar[cpar[k]]
            k = cpar[k]
        return k

    ea = e[order[start[two]]]
    for (u, v), a, b in zip(ea.tolist(), f1.tolist(), f2.tolist()):
        for w in (u, v):
            ra, rb = cfind((w, a)), cfind((w, b))
            if ra != rb:
                cpar[ra] = rb
    fans = {}
    for fi in range(n):
        for w in F[fi].tolist():
            fans.setdefault(w, set()).add(cfind((w, fi)))
    bad_fans = sum(1 for s in fans.values() if len(s) != 1)
    # duplicate faces
    fs = np.sort(F, axis=1)
    dup_faces = len(fs) - len(np.unique(fs, axis=0))
    return {"faces": n, "vertices": int(len(V)), "edges": int(len(uniq)), "edges_not_2": not2,
            "boundary_edges": boundary, "edges_over_2": over, "misoriented_edges": dup_directed,
            "components": len(roots), "bad_vertex_fans": bad_fans, "duplicate_faces": int(dup_faces)}


# ----------------------------------------------------------------- rays
def make_tree(V, F):
    return BVHTree.FromPolygons([tuple(p) for p in V.tolist()], [tuple(f) for f in F.tolist()], all_triangles=True, epsilon=0.0)


_DIRS = [Vector(d).normalized() for d in ((0.3015, 0.6030, 0.7385), (-0.7071, 0.2357, 0.6667), (0.5145, -0.6860, -0.5145))]

# mathutils works in single precision: near 200 mm one step of a float is about
# 0.000015 mm.  After a hit the ray is restarted this far past it.
STEP = 2e-4


def _hits(tree, origin, d, limit=400):
    """Distances from origin of every surface crossing along unit vector d.

    After each hit the ray is restarted a little past it.  "A little" is
    measured ACROSS the face that was hit, not along the ray: a ray that meets
    a wall at 4 degrees moves only 7% of its step through the wall, and a
    restart that lands (after single-precision rounding) on the near side
    would count the same wall twice.  A second hit on the same face within
    0.01 mm is such a repeat and is not counted."""
    o0 = np.asarray(origin, dtype=np.float64)
    dn = np.asarray(d, dtype=np.float64)
    dv = Vector(d)
    out = []
    travelled = 0.0
    last = -1
    for _ in range(limit):
        loc, nrm, idx, dist = tree.ray_cast(Vector(o0 + dn * travelled), dv)
        if loc is None:
            break
        step = min(STEP / max(abs(nrm.dot(dv)), 0.02), 1e-2)
        if idx == last and dist < 1e-2:
            travelled += dist + step
            continue
        out.append(travelled + dist)
        last = idx
        travelled += dist + step
    return out


def inside(tree, p):
    """Point in solid, by ray parity in three skew directions (majority)."""
    votes = 0
    for d in _DIRS:
        votes += len(_hits(tree, p, d)) & 1
    return votes >= 2


def ray(tree, origin, direction, max_dist=1e9):
    """First hit: (point Vector or None, distance, face index)."""
    loc, _n, idx, dist = tree.ray_cast(Vector(origin), Vector(direction).normalized(), max_dist)
    return loc, dist, idx


def all_hits(tree, origin, direction, limit=64):
    d = Vector(direction).normalized()
    return _hits(tree, origin, d, limit)


def nearest(tree, p):
    loc, _n, _i, dist = tree.find_nearest(Vector(p))
    return dist


def self_intersections(V, F, min_len=1e-3):
    """Pairs of triangles that cut through each other.  Blender's overlap test
    on one tree ignores triangles that share an edge, and counts triangles that
    share one vertex only when they also cross along a line longer than
    min_len (the tree's epsilon is that length squared); with epsilon 0 the
    rounding noise of single precision would count as a crossing."""
    tree = BVHTree.FromPolygons([tuple(p) for p in V.tolist()], [tuple(f) for f in F.tolist()], all_triangles=True,
                                epsilon=min_len * min_len)
    pairs = tree.overlap(tree)
    return sorted({(min(a, b), max(a, b)) for a, b in pairs if a != b})


# ----------------------------------------------------------------- slices
def slice_loops(V, F, level, axis=2):
    """Cross-section of a closed mesh at coordinate `level` on `axis`.
    Returns a list of loops: dict(pts (N,2), area, centroid, bbox, perimeter).
    The plane must not pass through a vertex; it is nudged if it does."""
    co = V[:, axis]
    for k in range(50):
        lv = level + k * 1.37e-5
        if np.abs(co - lv).min() > 1e-7:
            break
    level = lv
    oth = [i for i in range(3) if i != axis]
    side = co > level
    fs = side[F]
    cross = np.where(fs.any(axis=1) & ~fs.all(axis=1))[0]
    pts = {}
    adj = {}

    def point(i, j):
        k = (i, j) if i < j else (j, i)
        if k not in pts:
            a, b = V[k[0]], V[k[1]]
            t = (level - a[axis]) / (b[axis] - a[axis])
            p = a + t * (b - a)
            pts[k] = (p[oth[0]], p[oth[1]])
        return k

    for fi in cross:
        f = F[fi]
        ks = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if side[f[a]] != side[f[b]]:
                ks.append(point(int(f[a]), int(f[b])))
        if len(ks) == 2:
            adj.setdefault(ks[0], []).append(ks[1])
            adj.setdefault(ks[1], []).append(ks[0])
    loops = []
    seen = set()
    for k0 in adj:
        if k0 in seen:
            continue
        loop = [k0]
        seen.add(k0)
        prev, cur = None, k0
        closed = False
        while True:
            nxt = [q for q in adj[cur] if q != prev]
            if not nxt:
                break
            q = nxt[0]
            if q == k0:
                closed = True
                break
            if q in seen:
                break
            seen.add(q)
            loop.append(q)
            prev, cur = cur, q
        P = np.array([pts[k] for k in loop])
        if len(P) < 3:
            continue
        x, y = P[:, 0], P[:, 1]
        x1, y1 = np.roll(x, -1), np.roll(y, -1)
        crs = x * y1 - x1 * y
        A = crs.sum() / 2.0
        if abs(A) < 1e-12:
            continue
        cx = ((x + x1) * crs).sum() / (6 * A)
        cy = ((y + y1) * crs).sum() / (6 * A)
        per = float(np.hypot(x1 - x, y1 - y).sum())
        r = np.hypot(x - cx, y - cy)
        loops.append({"pts": P, "area": abs(float(A)), "centroid": (float(cx), float(cy)),
                      "bbox": (float(x.min()), float(x.max()), float(y.min()), float(y.max())),
                      "perimeter": per, "closed": closed, "r_min": float(r.min()), "r_max": float(r.max())})
    return loops


def point_in_poly(pt, P):
    x, y = pt
    xs, ys = P[:, 0], P[:, 1]
    x1, y1 = np.roll(xs, -1), np.roll(ys, -1)
    cond = (ys > y) != (y1 > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xi = xs + (y - ys) * (x1 - xs) / (y1 - ys)
    return bool((cond & (x < xi)).sum() & 1)


# ----------------------------------------------------------------- solids
def box_tris(x0, x1, y0, y1, z0, z1):
    v = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                  [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], dtype=np.float64)
    f = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5),
         (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    return v[np.array(f)]


def cyl_tris(cx, cy, r, z0, z1, n=48):
    ang = np.arange(n) * 2 * math.pi / n
    ring = np.stack([cx + r * np.cos(ang), cy + r * np.sin(ang)], axis=1)
    tris = []
    for i in range(n):
        j = (i + 1) % n
        a0 = (ring[i, 0], ring[i, 1], z0)
        b0 = (ring[j, 0], ring[j, 1], z0)
        a1 = (ring[i, 0], ring[i, 1], z1)
        b1 = (ring[j, 0], ring[j, 1], z1)
        tris += [(a0, b0, b1), (a0, b1, a1), ((cx, cy, z0), b0, a0), ((cx, cy, z1), a1, b1)]
    return np.array(tris, dtype=np.float64)


def apply(M, tris):
    M = np.asarray(M, dtype=np.float64)
    return tris @ M[:3, :3].T + M[:3, 3]


# ----------------------------------------------------------------- Blender boolean
_n = [0]


def _obj(tris):
    V, F = weld(np.asarray(tris, dtype=np.float64))
    _n[0] += 1
    me = bpy.data.meshes.new("chk%05d" % _n[0])
    me.from_pydata([tuple(p) for p in V.tolist()], [], [tuple(f) for f in F.tolist()])
    me.update()
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _del(ob):
    me = ob.data
    bpy.data.objects.remove(ob, do_unlink=True)
    if me.users == 0:
        bpy.data.meshes.remove(me)


def intersection_volume(tris_a, tris_b, solver="EXACT"):
    """Volume of (A intersect B) by Blender's exact boolean.  Returns
    (volume, bbox or None)."""
    a, b = _obj(tris_a), _obj(tris_b)
    mod = a.modifiers.new("i", "BOOLEAN")
    mod.operation = "INTERSECT"
    mod.operand_type = "OBJECT"
    mod.object = b
    mod.solver = solver
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(a.evaluated_get(dg), depsgraph=dg)
    vol, box = 0.0, None
    if len(me.polygons):
        me.calc_loop_triangles()
        nv = len(me.vertices)
        co = np.empty(nv * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(nv, 3).astype(np.float64)
        nt = len(me.loop_triangles)
        ti = np.empty(nt * 3, dtype=np.int32)
        me.loop_triangles.foreach_get("vertices", ti)
        t = co[ti.reshape(nt, 3)]
        vol = abs(signed_volume(t))
        box = (co.min(axis=0).round(3).tolist(), co.max(axis=0).round(3).tolist())
    bpy.data.meshes.remove(me)
    a.modifiers.remove(mod)
    _del(a)
    _del(b)
    return vol, box


def blender_import_bbox(path):
    """Bounding box as Blender's own STL importer sees the file (scale 1)."""
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=path, global_scale=1.0, use_scene_unit=False, forward_axis="Y", up_axis="Z")
    new = [o for o in bpy.data.objects if o not in before]
    lo = np.array([1e30] * 3)
    hi = -lo
    for o in new:
        for v in o.data.vertices:
            w = o.matrix_world @ v.co
            lo = np.minimum(lo, w)
            hi = np.maximum(hi, w)
    unit = bpy.context.scene.unit_settings
    info = "%d object(s), scene unit scale %g" % (len(new), unit.scale_length)
    for o in new:
        _del(o)
    return lo, hi, info


def sample_surface(tris, spacing):
    """Points spread over a triangle mesh: corners, centroids and a regular
    barycentric grid fine enough for `spacing`."""
    out = [tris.reshape(-1, 3), tris.mean(axis=1)]
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    longest = np.maximum.reduce([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)])
    for i in np.where(longest > spacing)[0]:
        k = int(min(math.ceil(longest[i] / spacing), 60))
        u, v = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        m = (u + v) <= k
        u, v = u[m] / k, v[m] / k
        out.append(a[i] + u[:, None] * (b[i] - a[i]) + v[:, None] * (c[i] - a[i]))
    return np.concatenate(out)
