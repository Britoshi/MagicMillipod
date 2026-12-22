"""Pictures of the case (called by case.py).  Camera and render helpers copied from B.5 case/render.py."""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import case as gen  # noqa: E402
import kernel as K  # noqa: E402

WIDTH = 1600
COL = {"tray": (0.16, 0.19, 0.24, 1.0), "lid": (0.93, 0.56, 0.16, 1.0), "ink": (0.03, 0.03, 0.03, 1.0),
       "board": (0.10, 0.42, 0.22, 1.0), "mega": (0.05, 0.30, 0.45, 1.0), "part": (0.80, 0.76, 0.62, 1.0),
       "sound": (0.72, 0.16, 0.14, 1.0), "metal": (0.78, 0.80, 0.84, 1.0), "jack": (0.12, 0.12, 0.14, 1.0)}


def _mat(name, rgba):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    m.roughness = 0.6
    try:
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Roughness"].default_value = 0.6
    except Exception:
        pass
    return m


def _obj_from_tris(name, tris, mat):
    tris = np.asarray(tris, dtype=np.float64)
    v = tris.reshape(-1, 3)
    uniq, inv = np.unique(v.astype(np.float32), axis=0, return_inverse=True)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, p)) for p in uniq], [], [tuple(map(int, f)) for f in inv.reshape(-1, 3)])
    me.update()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _apply(M, tris):
    M = np.asarray(M, dtype=np.float64)
    return tris @ M[:3, :3].T + M[:3, 3]


def build_scene(out_dir, P, place):
    K.reset_scene()
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    mats = {k: _mat(k, c) for k, c in COL.items()}
    objs = {}
    for key in ("tray", "lid"):
        t, _ = K.read_stl(os.path.join(out_dir, key + ".stl"))
        objs[key] = _obj_from_tris(key, _apply(P["stl_frames"][key + ".stl"], t), mats[key])
    # dark floors in the pressed-in lettering, so it can be read in the pictures
    for key, axis, level in (("lid", 2, P["lid_top"] - P["design"]["label_depth"]),
                             ("tray", 0, P["out"]["x0"] + P["design"]["label_depth"])):
        me = objs[key].data
        me.materials.append(mats["ink"])
        for f in me.polygons:
            if all(abs(me.vertices[v].co[axis] - level) < 0.01 for v in f.vertices):
                f.material_index = 1
    with open(place) as f:
        pl = json.load(f)
    objs["mock"] = []
    for n, (group, x0, x1, y0, y1, z0, z1) in enumerate(gen.mock_prims(pl, P)):
        o = K.box_b(x0, x1, y0, y1, z0, z1, "mock%d" % n)
        o.data.materials.append(mats[group])
        objs["mock"].append(o)
    return objs


def _setup_render(engine):
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    if sc.world is None:
        sc.world = bpy.data.worlds.new("World")
    sc.world.color = (0.94, 0.95, 0.96)
    try:
        sc.world.use_nodes = True
        bg = sc.world.node_tree.nodes.get("Background")
        if bg is not None:
            bg.inputs[0].default_value = (0.94, 0.95, 0.96, 1.0)
            bg.inputs[1].default_value = 1.0
    except Exception:
        pass
    if engine == "BLENDER_WORKBENCH":
        sh = sc.display.shading
        sh.light = "STUDIO"
        sh.color_type = "MATERIAL"
        sh.show_cavity = True
        sh.cavity_type = "BOTH"
        sh.show_shadows = True
        sh.shadow_intensity = 0.35
        sh.show_object_outline = True
        sh.object_outline_color = (0.05, 0.05, 0.05)
        sh.show_specular_highlight = False
        try:
            sc.display.render_aa = "16"
        except Exception:
            pass
    else:
        # a sun and a fill light for EEVEE
        for name, rot, energy in (("sun", (math.radians(50), 0, math.radians(30)), 3.0),
                                  ("fill", (math.radians(60), 0, math.radians(200)), 1.2)):
            ld = bpy.data.lights.new(name, "SUN")
            ld.energy = energy
            lo = bpy.data.objects.new(name, ld)
            lo.rotation_euler = rot
            sc.collection.objects.link(lo)


def _camera(name="cam"):
    cd = bpy.data.cameras.new(name)
    co = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(co)
    bpy.context.scene.camera = co
    cd.clip_start = 1.0
    cd.clip_end = 5000.0
    return co


def _visible_points(objs):
    pts = []
    for o in objs:
        if o.hide_render:
            continue
        me = o.data
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3).astype(np.float64)
        co += np.array(o.location)
        pts.append(co)
    return np.concatenate(pts)


def _shoot(path, cam, objs, direction, up, ortho=True, margin=1.06):
    """Camera looks along `direction` (a vector pointing from the camera to the
    scene); frames everything visible."""
    sc = bpy.context.scene
    d = Vector(direction).normalized()
    upv = Vector(up).normalized()
    right = d.cross(upv).normalized()
    upv = right.cross(d).normalized()
    pts = _visible_points(objs)
    R = np.array(right)
    U = np.array(upv)
    Dn = np.array(d)
    pr, pu, pd = pts @ R, pts @ U, pts @ Dn
    w = (pr.max() - pr.min()) * margin
    h = (pu.max() - pu.min()) * margin
    centre = R * (pr.max() + pr.min()) / 2 + U * (pu.max() + pu.min()) / 2 + Dn * (pd.max() + pd.min()) / 2
    dist = (pd.max() - pd.min()) / 2 + 600.0
    cam.location = Vector(centre) - d * dist
    # camera axes: -Z looks along d, Y is up
    from mathutils import Matrix
    rot = Matrix((right, upv, -d)).transposed()
    cam.rotation_euler = rot.to_euler()
    cam.data.type = "ORTHO" if ortho else "PERSP"
    height = max(int(round(WIDTH * h / w / 2.0)) * 2, 200)
    sc.render.resolution_x = WIDTH
    sc.render.resolution_y = height
    sc.render.resolution_percentage = 100
    if ortho:
        cam.data.ortho_scale = max(w, h * WIDTH / height)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return os.path.exists(path)


def _set_visible(objs, tray=True, lid=True, mock=True, lid_lift=0.0):
    objs["tray"].hide_render = not tray
    objs["lid"].hide_render = not lid
    objs["lid"].location = (0, 0, lid_lift)
    for o in objs["mock"]:
        o.hide_render = not mock


VIEWS = [
    # name, visibility, direction (camera -> scene, MODEL frame), up
    ("01_top", dict(), (0, 0, -1), (0, 1, 0)),
    ("02_long_side_bottom_power_jacks", dict(), (0, 1, 0), (0, 0, 1)),
    ("03_long_side_top_terminals", dict(), (0, -1, 0), (0, 0, 1)),
    ("04_west_usb_side", dict(), (1, 0, 0), (0, 0, 1)),
    ("05_lid_off_from_above", dict(lid=False), (0, 0, -1), (0, 1, 0)),
    ("06_lid_off_three_quarter", dict(lid=False), (0.62, 0.55, -0.56), (0, 0, 1)),
    ("07_closed_three_quarter", dict(), (0.62, 0.55, -0.56), (0, 0, 1)),
    ("08_lid_top", dict(tray=False, mock=False), (0, 0, -1), (0, 1, 0)),
    ("09_lid_from_below", dict(tray=False, mock=False), (0.35, 0.45, 0.82), (0, 1, 0)),
]


def render_all(out_dir, P, place):
    rdir = os.path.join(out_dir, "renders")
    os.makedirs(rdir, exist_ok=True)
    objs = build_scene(out_dir, P, place)
    _setup_render("BLENDER_WORKBENCH")
    cam = _camera()
    everything = [objs["tray"], objs["lid"]] + objs["mock"]
    for name, vis, direction, up in VIEWS:
        _set_visible(objs, **vis)
        if not _shoot(os.path.join(rdir, name + ".png"), cam, everything, direction, up):
            raise RuntimeError("no picture written for %s" % name)
    print("pictures: %d written to %s" % (len(VIEWS), rdir))
