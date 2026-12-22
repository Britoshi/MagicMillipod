"""MagicMillipod B.6 case: tray + lid around the ELEGOO Mega 2560 R3 with our 150 x 100 shield on top.

    sh b6/case/build.sh
    Blender --background --factory-startup --python b6/case/case.py -- [--out DIR] [--set KEY=VALUE] [--no-render]

BOARD frame (placement.json): x right, y DOWN, z up from the board's top surface.  MODEL = (x, -y, z).
tray.stl = MODEL lifted so the floor's underside is z = 0.  lid.stl = turned 180 degrees about X, top on z = 0.
Every [NC] figure is NOT CONFIRMED on a real part; see README.md."""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kernel import *          # noqa: E402,F401,F403
import kernel as K            # noqa: E402

PLACEMENT = os.path.join(HERE, "..", "design", "placement.json")

DESIGN = {
    "wall": 2.4, "floor": 2.4, "lid_top": 2.4, "clearance": 0.5, "corner_r": 3.0, "lid_headroom": 2.5,
    # the stack under our board
    "mega_gap": 11.04,        # board underside to Mega top: 8.5 socket + 2.54 header plastic (parts_mechanical 22) [NC]
    "mega_t": 1.6,
    "mega_under": 5.0,        # floor to Mega underside: its solder leads and the H9/H10/H12 screw heads [NC]
    "pad_gap": 0.5,           # Mega rest pads stop this far short, so the stack height error cannot bow anything
    "pad_d": 6.0, "peg_d": 2.5, "peg_h": 1.4,
    "west_in": -20.0,         # USB-B face at board x -18.5 (FACTS 5, scaled +/-1) + 1.5 [NC]
    "post_d": 7.0, "pilot_d": 2.8, "post_pilot_depth": 7.0,
    "col_d": 11.0, "col_out": 1.5, "col_pilot_depth": 8.6, "col_clear": 3.4, "col_cbore_d": 6.5,
    "screw_seat_z": 5.0, "bridge_layer": 0.2,
    "tab_t": 3.0, "tab_w": 12.0, "tab_hole_d": 4.5, "tab_hole_out": 9.0, "tab_y": [10.0, 88.0],
    "min_strip": 1.5,         # openings closer than this become one notch
    "relief_margin": 0.5,
    "vent_w": 2.2, "vent_pitch": 4.5, "vent_min_len": 5.0, "vent_max_len": 28.0, "vent_tie": 2.0,
    "vent_wall_keep": 3.0, "vent_label_keep": 2.0, "vent_hole_keep": 3.0, "vent_grow": 3.0,
    "label_cap_h": 3.2, "label_depth": 0.6, "label_bold": 0.012,
    "sw_hole_d": 7.0, "led_hole_d": 5.0, "seg": 64,
    # VOL+ / VOL- poke holes, each with a guide tube down toward its button
    "vol_hole_d": 5.0, "tube_wall": 1.2, "tube_above": 3.0, "tube_keep": 1.0,
    # ---- mutant hooks (all off)
    "opening_shift": {}, "opening_skip": [], "label_x": {}, "label_text": {}, "vent_skip": [], "dc_hole": False, "post_shift": {},
    "top_hole_skip": [], "top_hole_shift": {}, "tube_extra": 0.0, "label_skip": [],
}

# What gets an air slot: the UV section and the power jacks (decisions.md 4.5), the other FETs and regulators.
VENT_REFS = ["Q3", "Q4", "Q5", "D4", "XF2", "C15", "C16", "C17", "C18", "J1", "J2", "J7", "J3", "J12",
             "Q1", "Q2", "Q6", "Q7", "Q8", "U11", "U3", "U5"]

# label text: decisions.md 2.1, 4.3, 5.1, 5.4 (the voltages); the words are the board's silkscreen names
LABEL = {"J1": "SETUP 9V", "J2": "UV 12V IN", "J7": "UV OUT 12V", "J3": "FRIDGE 24V IN", "J12": "FRIDGE OUT 24V",
         "J4": "BUTTON + RING 3", "J5": "RING 1", "J6": "RING 2", "J8": "STAFF BTN CABLE", "J11": "SPEAKER",
         "U2-USB": "SOUND USB", "MEGA-USB": "MEGA USB", "SW1": "STAFF", "LED1": "PWR",
         "SW3": "VOL+", "SW4": "VOL-"}
LABEL_X = {"J8": 8.9, "SW1": 18.8, "J4": 29.0}   # moved sideways so the STAFF hole, its label and J8's label keep apart


def openings(pl, D):
    """Every opening, in the BOARD frame.  along = x for N and S walls, y for W."""
    parts = {p["ref"]: p for p in pl["parts"]}
    out = []

    def add(ref, edge, c, w, z0, z1, src):
        if ref in D["opening_skip"]:
            return
        c += D["opening_shift"].get(ref, 0.0)
        out.append({"ref": ref, "edge": edge, "c": c, "a0": c - w / 2.0, "a1": c + w / 2.0, "z0": z0, "z1": z1,
                    "label": D["label_text"].get(ref, LABEL[ref]), "source": src})

    # barrel jacks: axis height above the board, plug body allowance [NC]
    for ref, axis, w, src in (("J1", 5.0, 12.0, "PJ-063AH sheet p2; plug body 11 [NC]"),
                              ("J2", 5.1, 12.0, "GlobTek Rev E p2; plug body 11 [NC]"),
                              ("J7", 5.1, 12.0, "GlobTek Rev E p2; plug body 11 [NC]"),
                              ("J3", 5.1, 12.0, "GlobTek Rev E p2; plug body 11 [NC]"),
                              ("J12", 4.7, 9.2, "PJ-031DH sheet p2; 3.5 mm plug body 8.5 [NC]")):
        add(ref, "S", parts[ref]["x"], w, axis - w / 2.0, axis + w / 2.0, src)
    # pluggable terminals: as wide as the header body + 0.5 a side, plug top 12.5 [NC]
    for ref in ("J4", "J5", "J6", "J11"):
        b = parts[ref]["body"]
        add(ref, "N", (b[0] + b[2]) / 2.0, b[2] - b[0] + 1.0, 0.0, 13.0, "parts_mechanical 19; plug top 12.5 [NC]")
    b = parts["J8"]["body"]
    add("J8", "N", (b[0] + b[2]) / 2.0, 5.6, 0.0, 12.0, "cable notch for the vertical JST-XH; cable 4 mm [NC]")
    # sound board micro-USB: module on 11.04 sockets, connector centre 1.1 above its top (B.5) [NC]
    u = parts["U2"]
    cz = D["mega_gap"] + 1.6 + 1.1
    add("U2-USB", "W", u["y"] + 10.16, 13.0, cz - 5.5, cz + 5.5, "Adafruit board file; height [NC]")
    # Mega USB-B: Mega y 32..43.5 (FACTS 5, scaled), shell 11 high (forum figure), plug body 12 x 11 [NC]
    top = -pl["board"]["thickness"] - D["mega_gap"]
    y = pl["Y_OFF"] - (32.0 + 43.5) / 2.0
    add("MEGA-USB", "W", y, 16.0, top + 5.5 - 7.0, 0.0, "FACTS 5 [NC]")
    return out


def derive(pl, overrides=None):
    D = dict(DESIGN)
    for k, v in (overrides or {}).items():
        if k not in D:
            raise KeyError("unknown design key %r" % k)
        D[k] = v
    b = pl["board"]
    W, H, T = b["width"], b["height"], b["thickness"]
    c, w = D["clearance"], D["wall"]
    P = {"design": D, "board": {"w": W, "h": H, "t": T}}
    P["in"] = {"x0": D["west_in"], "x1": W + c, "y0": -c, "y1": H + c}
    P["out"] = {"x0": D["west_in"] - w, "x1": W + c + w, "y0": -c - w, "y1": H + c + w}
    P["mega_top"] = -T - D["mega_gap"]
    P["mega_bot"] = P["mega_top"] - D["mega_t"]
    P["floor_top"] = P["mega_bot"] - D["mega_under"]
    P["floor_bot"] = P["floor_top"] - D["floor"]
    tall = max(pl["parts"], key=lambda p: p["height"])
    P["tallest"] = [tall["ref"], tall["height"]]
    P["lid_in_h"] = tall["height"] + D["lid_headroom"]
    P["lid_top"] = P["lid_in_h"] + D["lid_top"]
    parts = {p["ref"]: p for p in pl["parts"]}
    P["posts"] = []
    for ref in ("H1", "H2", "H3", "H4"):
        dx, dy = D["post_shift"].get(ref, [0, 0])
        P["posts"].append({"ref": ref, "x": parts[ref]["x"] + dx, "y": parts[ref]["y"] + dy})
    # Mega holes that carry no standoff (FACTS 5, y up) -> rest pad with a locating peg
    P["pads"] = [{"x": mx - 12.5, "y": pl["Y_OFF"] - my} for mx, my in ((13.97, 2.54), (15.24, 50.80), (90.17, 50.80))]
    o = P["out"]
    co = D["col_out"]
    P["columns"] = [{"x": x, "y": y} for x in (o["x0"] - co, o["x1"] + co) for y in (o["y0"] - co, o["y1"] + co)]
    P["openings"] = openings(pl, D)
    # notches: lid = the part above z 0 (open at the bottom), tray = the part below (open at the top)
    for key, pick in (("lid_notches", lambda q: q["z1"] > 0), ("tray_notches", lambda q: q["z0"] < 0)):
        res = []
        for e in "NSW":
            cur = None
            for q in sorted([q for q in P["openings"] if q["edge"] == e and pick(q)], key=lambda q: q["a0"]):
                lo = q["z0"] - D["relief_margin"] if key == "tray_notches" else 0.0
                if cur is not None and q["a0"] - cur["a1"] < D["min_strip"]:
                    cur["refs"].append(q["ref"])
                    cur["a1"] = max(cur["a1"], q["a1"])
                    cur["z0"] = min(cur["z0"], lo)
                    cur["z1"] = max(cur["z1"], q["z1"])
                else:
                    cur = {"edge": e, "refs": [q["ref"]], "a0": q["a0"], "a1": q["a1"], "z0": lo,
                           "z1": 0.0 if key == "tray_notches" else q["z1"]}
                    res.append(cur)
        P[key] = res
    holes = []
    for ref, d in (("SW1", D["sw_hole_d"]), ("LED1", D["led_hole_d"])):
        bb = parts[ref]["body"]
        holes.append({"ref": ref, "x": (bb[0] + bb[2]) / 2.0, "y": (bb[1] + bb[3]) / 2.0, "d": d})
    holes += [button_hole(pl, D, ref) for ref in ("SW3", "SW4")]
    P["top_holes"] = holes
    return P


def button_hole(pl, D, ref):
    """Poke hole over a button, with the height its guide tube ends at."""
    parts = {p["ref"]: p for p in pl["parts"]}
    bb = parts[ref]["body"]
    x, y = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
    r_out = D["vol_hole_d"] / 2.0 + D["tube_wall"]
    z_end, limit = parts[ref]["height"] + D["tube_above"], None
    for p in pl["parts"]:
        q = p.get("body")
        if p["ref"] == ref or not q:
            continue
        near = math.hypot(max(q[0] - x, x - q[2], 0.0), max(q[1] - y, y - q[3], 0.0)) <= r_out + D["tube_keep"]
        if near and p["height"] > 0 and p["height"] + D["tube_keep"] > z_end:
            z_end, limit = p["height"] + D["tube_keep"], p["ref"]
    dx, dy = D["top_hole_shift"].get(ref, [0, 0])
    return {"ref": ref, "x": x + dx, "y": y + dy, "d": D["vol_hole_d"], "tube_r": r_out,
            "tube_end": z_end - D["tube_extra"], "tube_limit": limit}


def label_plan(P):
    """Lid-top labels: (ref, text, rot, anchor, x, y)."""
    i = P["in"]
    plan = []
    lx = dict(LABEL_X, **P["design"]["label_x"])
    for q in P["openings"]:
        ref = q["ref"]
        x = lx.get(ref, q["c"])
        if q["edge"] == "S":
            plan.append((ref, q["label"], 90, "south", x, i["y1"] - 1.5))
        elif q["edge"] == "N":
            plan.append((ref, q["label"], 90, "north", x, i["y0"] + 1.5))
        elif ref == "U2-USB":
            plan.append((ref, q["label"], 0, "left", i["x0"] + 1.5, q["c"]))
    for h in P["top_holes"]:
        ref = h["ref"]
        text = P["design"]["label_text"].get(ref, LABEL[ref])
        off = h["d"] / 2.0 + 2.2
        # the two VOL holes are only 8 mm apart: each name goes beside its own hole, on the outer side
        if ref == "SW3":
            plan.append((ref, text, 0, "left", lx.get(ref, h["x"] + off), h["y"]))
        elif ref == "SW4":
            plan.append((ref, text, 0, "right", lx.get(ref, h["x"] - off), h["y"]))
        else:
            plan.append((ref, text, 0, "below", lx.get(ref, h["x"]), h["y"] + off))
    return [q for q in plan if q[0] not in P["design"]["label_skip"]]


def placed_text(P, text, rot, anchor, x, y, z0, z1):
    """Text solid on the lid top, reading east (rot 0) or north (rot 90).  Returns (object, BOARD box)."""
    D = P["design"]
    ob, w, h = text_solid(text, D["label_cap_h"], D["label_bold"], z0, z1)
    if rot == 0:
        bx0 = x if anchor == "left" else x - w if anchor == "right" else x - w / 2.0
        by0 = y if anchor == "below" else y - h / 2.0
        for v in ob.data.vertices:
            v.co.x, v.co.y = v.co.x + bx0, v.co.y - (by0 + h)
        box = [bx0, bx0 + w, by0, by0 + h]
    else:
        by1 = y if anchor == "south" else y + w
        for v in ob.data.vertices:
            u, t = v.co.x, v.co.y
            v.co.x, v.co.y = x + h / 2.0 - t, u - by1
        box = [x - h / 2.0, x + h / 2.0, by1 - w, by1]
    ob.data.update()
    return ob, box


def wall_text(P, text, along_y, z_mid):
    """Text pressed into the OUTSIDE of the west wall, read from outside (left to right = board +y)."""
    D = P["design"]
    ob, w, h = text_solid(text, D["label_cap_h"], D["label_bold"], -D["label_depth"], 1.0)
    face = P["out"]["x0"]
    for v in ob.data.vertices:
        u, t, d = v.co.x, v.co.y, v.co.z          # local +z points out of the wall (model -X)
        v.co.x, v.co.y, v.co.z = face - d, -(along_y - w / 2.0 + u), z_mid - h / 2.0 + t
    ob.data.update()
    return ob


def vent_plan(pl, P, boxes):
    """North-south slots on a fixed grid, only over VENT_REFS, clear of labels, holes and walls."""
    D = P["design"]
    parts = {p["ref"]: p for p in pl["parts"]}
    g, vw, i = D["vent_grow"], D["vent_w"], P["in"]
    keep = [(b[0] - D["vent_label_keep"], b[1] + D["vent_label_keep"], b[2] - D["vent_label_keep"],
             b[3] + D["vent_label_keep"]) for b in boxes]
    for h in P["top_holes"]:
        r = h["d"] / 2.0 + D["vent_hole_keep"]
        keep.append((h["x"] - r, h["x"] + r, h["y"] - r, h["y"] + r))
    zones = []
    for ref in VENT_REFS:
        if ref not in D["vent_skip"]:
            b = parts[ref]["body"]
            zones.append((b[0] - g, b[2] + g, b[1] - g, b[3] + g))
    slots = []
    x = i["x0"] + D["vent_wall_keep"]
    while x + vw <= i["x1"] - D["vent_wall_keep"]:
        spans = []
        for zx0, zx1, zy0, zy1 in zones:
            if zx0 <= x and x + vw <= zx1:
                spans.append([max(zy0, i["y0"] + D["vent_wall_keep"]), min(zy1, i["y1"] - D["vent_wall_keep"])])
        merged = []
        for a, b in sorted(spans):
            if merged and a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        for kx0, kx1, ky0, ky1 in keep:
            if x + vw <= kx0 or x >= kx1:
                continue
            nxt = []
            for a, b in merged:
                if ky1 <= a or ky0 >= b:
                    nxt.append([a, b])
                    continue
                if ky0 > a:
                    nxt.append([a, ky0])
                if ky1 < b:
                    nxt.append([ky1, b])
            merged = nxt
        for a, b in merged:
            n = max(1, int(math.ceil((b - a) / D["vent_max_len"])))
            step = (b - a + D["vent_tie"]) / n
            for k in range(n):
                s0 = a + k * step
                s1 = s0 + step - D["vent_tie"]
                if s1 - s0 >= D["vent_min_len"]:
                    slots.append([x, x + vw, s0, s1])
        x += D["vent_pitch"]
    return slots


def notch_solid(P, n, over=1.0):
    o, i = P["out"], P["in"]
    z0, z1 = n["z0"], n["z1"]
    if n["edge"] == "W":
        return box_b(o["x0"] - over, i["x0"] + over, n["a0"], n["a1"], z0, z1)
    if n["edge"] == "N":
        return box_b(n["a0"], n["a1"], o["y0"] - over, i["y0"] + over, z0, z1)
    return box_b(n["a0"], n["a1"], i["y1"] - over, o["y1"] + over, z0, z1)


def box_b(x0, x1, y0, y1, z0, z1, name="box"):
    return K.box_b(x0, x1, y0, y1, z0, z1, name)


def build_tray(P):
    D = P["design"]
    seg = D["seg"]
    o, i = P["out"], P["in"]
    zb, zf = P["floor_bot"], P["floor_top"]
    tray = prism(poly_b(rrect_pts(o["x0"], o["x1"], o["y0"], o["y1"], D["corner_r"])), zb, 0.0)
    adds = [cyl_b(c["x"], c["y"], D["col_d"] / 2.0, zb, 0.0, seg + 32) for c in P["columns"]]
    hw, ho = D["tab_w"] / 2.0, D["tab_hole_out"]
    tabs = []
    for side, face, sgn in (("W", o["x0"], -1), ("E", o["x1"], 1)):
        for y in D["tab_y"]:
            pts = [(face - sgn, y - hw), (face + sgn * ho, y - hw)]
            pts += [(face + sgn * (ho + hw * math.sin(math.pi * k / 24)), y - hw * math.cos(math.pi * k / 24)) for k in range(1, 24)]
            pts += [(face + sgn * ho, y + hw), (face - sgn, y + hw)]
            adds.append(prism(poly_b(pts), zb, zb + D["tab_t"]))
            tabs.append((face + sgn * ho, y))
    tray = boolean(tray, adds, "UNION")
    tray = boolean(tray, [box_b(i["x0"], i["x1"], i["y0"], i["y1"], zf, 1.0)], "DIFFERENCE")
    pad_top = P["mega_bot"] - D["pad_gap"]
    up = [cyl_b(p["x"], p["y"], D["post_d"] / 2.0, zf - 0.5, -P["board"]["t"], seg) for p in P["posts"]]
    up += [cyl_b(p["x"], p["y"], D["pad_d"] / 2.0, zf - 0.5, pad_top, seg) for p in P["pads"]]
    tray = boolean(tray, up, "UNION")
    tray = boolean(tray, [cyl_b(p["x"], p["y"], D["peg_d"] / 2.0, pad_top - 0.5, P["mega_bot"] + D["peg_h"], 32)
                          for p in P["pads"]], "UNION")
    zt = -P["board"]["t"]
    cuts = [cyl_b(p["x"], p["y"], D["pilot_d"] / 2.0, zt - D["post_pilot_depth"], zt + 1.0, seg) for p in P["posts"]]
    cuts += [cyl_b(c["x"], c["y"], D["pilot_d"] / 2.0, -D["col_pilot_depth"], 1.0, seg) for c in P["columns"]]
    cuts += [cyl_b(x, y, D["tab_hole_d"] / 2.0, zb - 1.0, zb + D["tab_t"] + 1.0, seg) for x, y in tabs]
    for n in P["tray_notches"]:
        cuts.append(notch_solid(P, dict(n, z1=1.0)))
    if D["dc_hole"]:     # mutant: an opening at the Mega's own DC jack
        cuts.append(box_b(o["x0"] - 1, i["x0"] + 1, 62.0, 71.0, P["mega_top"], 1.0))
    q = [q for q in P["openings"] if q["ref"] == "MEGA-USB"]
    if q:
        cuts.append(wall_text(P, q[0]["label"], q[0]["c"], (q[0]["z0"] - D["relief_margin"] + zf) / 2.0))
    tray = boolean(tray, cuts, "DIFFERENCE")
    return clean(tray)


def build_lid(pl, P):
    D = P["design"]
    seg = D["seg"]
    o, i = P["out"], P["in"]
    zt, zi = P["lid_top"], P["lid_in_h"]
    lay = D["bridge_layer"]
    lid = prism(poly_b(rrect_pts(o["x0"], o["x1"], o["y0"], o["y1"], D["corner_r"])), 0.0, zt)
    lid = boolean(lid, [cyl_b(c["x"], c["y"], D["col_d"] / 2.0, 0.0, zt, seg + 32) for c in P["columns"]], "UNION")
    lid = boolean(lid, [box_b(i["x0"], i["x1"], i["y0"], i["y1"], -1.0, zi)], "DIFFERENCE")
    lid = boolean(lid, [notch_solid(P, dict(n, z0=-1.0)) for n in P["lid_notches"]], "DIFFERENCE")
    holes = [h for h in P["top_holes"] if h["ref"] not in D["top_hole_skip"]]
    tubes = [cyl_b(h["x"], h["y"], h["tube_r"], h["tube_end"], zi + 0.5, seg) for h in holes if "tube_end" in h]
    lid = boolean(lid, tubes, "UNION")
    labels, objs = [], []
    for ref, text, rot, anchor, x, y in label_plan(P):
        ob, box = placed_text(P, text, rot, anchor, x, y, zt - D["label_depth"], zt + 1.0)
        objs.append(ob)
        labels.append({"ref": ref, "text": text, "box": box})
    P["labels"] = labels
    P["vents"] = vent_plan(pl, P, [L["box"] for L in labels])
    cuts = [box_b(a, b, c, d, zi - 1.0, zt + 1.0) for a, b, c, d in P["vents"]]
    cuts += [cyl_b(h["x"], h["y"], h["d"] / 2.0, h.get("tube_end", zi) - 1.0, zt + 1.0, seg) for h in holes]
    lid = boolean(lid, cuts, "DIFFERENCE")
    lid = boolean(lid, objs, "DIFFERENCE")
    # screw columns: counterbore from the top, two staged bridge layers, then a square clearance hole
    s, cl, r = D["screw_seat_z"], D["col_clear"] / 2.0, D["col_cbore_d"] / 2.0
    for c in P["columns"]:
        x, y = c["x"], c["y"]
        lid = boolean(lid, [cyl_b(x, y, r, s, zt + 1.0, seg)], "DIFFERENCE")
        half = math.sqrt(r * r - cl * cl)
        a = math.asin(cl / r)
        strip = [(x + r * math.cos(t), y + r * math.sin(t)) for t in [-a + 2 * a * k / 8 for k in range(9)]]
        strip += [(x + r * math.cos(t), y + r * math.sin(t)) for t in [math.pi - a + 2 * a * k / 8 for k in range(9)]]
        assert half > cl
        lid = boolean(lid, [prism(poly_b(strip), s - lay, s + 0.01)], "DIFFERENCE")
        lid = boolean(lid, [box_b(x - cl, x + cl, y - cl, y + cl, -1.0, s - lay + 0.01)], "DIFFERENCE")
    return clean(lid)


def mock_prims(pl, P):
    """Blocks for the PICTURES only (the checker builds its own): (group, x0, x1, y0, y1, z0, z1)."""
    T = P["board"]["t"]
    out = [("board", 0, P["board"]["w"], 0, P["board"]["h"], -T, 0),
           ("mega", -12.5, 89.1, pl["Y_OFF"] - 53.3, pl["Y_OFF"], P["mega_bot"], P["mega_top"]),
           ("metal", -18.5, -2.5, 30.5, 42.0, P["mega_top"], P["mega_top"] + 11.0),
           ("part", -15.5, -1.5, 62.0, 71.0, P["mega_top"], P["mega_top"] + 11.0)]
    for p in pl["parts"]:
        if p.get("body") and p["height"] > 0 and not p["ref"].startswith("H"):
            x0, y0, x1, y1 = p["body"]
            group = "sound" if p["ref"] == "U2" else ("jack" if p["ref"].startswith("J") else "part")
            z0 = D_U2 if p["ref"] == "U2" else 0.0
            out.append((group, x0, x1, y0, y1, z0, z0 + 1.6 + 2.0 if p["ref"] == "U2" else p["height"]))
    return out


D_U2 = 11.04


def stl_frames(P):
    lift, top = -P["floor_bot"], P["lid_top"]
    return {"tray.stl": [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, -lift], [0, 0, 0, 1]],
            "lid.stl": [[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, top], [0, 0, 0, 1]]}


def generate(placement_path, out_dir, overrides=None):
    with open(placement_path) as f:
        pl = json.load(f)
    P = derive(pl, overrides)
    reset_scene()
    tray = tris_of(build_tray(P))
    tray[:, :, 2] -= P["floor_bot"]
    reset_scene()
    lid = tris_of(build_lid(pl, P))
    lid[:, :, 1] *= -1.0
    lid[:, :, 2] = P["lid_top"] - lid[:, :, 2]
    os.makedirs(out_dir, exist_ok=True)
    for name, t in (("tray.stl", tray), ("lid.stl", lid)):
        write_stl(os.path.join(out_dir, name), t)
        q = quick_topology(t)
        print("%s: %d triangles, edges not shared by two: %d, size %s" % (
            name, q["triangles"], q["edges_not_2"], [round(b - a, 2) for a, b in zip(q["bbox_min"], q["bbox_max"])]))
    P["stl_frames"] = stl_frames(P)
    with open(os.path.join(out_dir, "case_manifest.json"), "w") as f:
        json.dump(P, f, indent=1)
    o = P["out"]
    print("box body %.1f x %.1f, inside floor %.2f below the board top, lid inside %.2f above it (tallest %s %.1f)" % (
        o["x1"] - o["x0"], o["y1"] - o["y0"], -P["floor_top"], P["lid_in_h"], *P["tallest"]))
    print("%d vent slots, %d openings" % (len(P["vents"]), len(P["openings"])))
    return P


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out, over, render, place = HERE, {}, True, PLACEMENT
    it = iter(argv)
    for a in it:
        if a == "--out":
            out = next(it)
        elif a == "--placement":
            place = next(it)
        elif a == "--set":
            k, v = next(it).split("=", 1)
            over[k] = json.loads(v)
        elif a == "--no-render":
            render = False
        else:
            raise SystemExit("unknown argument %r" % a)
    P = generate(place, out, over)
    if render:
        import render as R
        R.render_all(out, P, place)


if __name__ == "__main__":
    main()
