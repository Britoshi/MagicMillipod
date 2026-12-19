#!/usr/bin/env python3
"""Proof of the checker's geometry, in two parts.

  A. Against KiCad itself: the same footprint is turned (0, 90, 180, 270 and 30 degrees) and put on the top and on the bottom side by KiCad
     (FOOTPRINT.SetOrientationDegrees, Flip left-right), and by check_placement.build_part. Pads (position, size, corners),
     courtyards (area, corners) and the 'fab' outline are compared. KiCad's pad positions are read relative to its first pad, because
     check_placement puts a part by its anchor pin and KiCad by its origin.
  B. Hand-worked small cases for the area and the width functions (the arithmetic is in the comments next to each case).

    $KP -I prove_geometry.py        (exit 0 only if every case agrees; about 20 s)
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE in sys.path:
    sys.path.remove(HERE)
sys.path.insert(0, HERE)
import pcbnew  # noqa: E402
import check_placement as C  # noqa: E402

N, PM = C.design()
BOARD = pcbnew.BOARD()
TOL = 0.005          # mm: KiCad keeps nanometres, the checker rounds shapes to 0.004
bad, done = [], 0


def say(ok, text):
    global done
    done += 1
    if not ok:
        bad.append(text)
    print("%s  %s" % ("ok  " if ok else "FAIL", text))


def kicad_part(fpid, x, y, rot, bottom):
    lib, name = fpid.split(":", 1)
    path = os.path.join(C.B6, "kicad", "MagicMillipod.pretty") if lib == "MagicMillipod" else os.path.join(C.FOOTPRINTS, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    pos = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
    BOARD.Add(fp)                                              # a footprint outside a board crashes KiCad's Flip
    fp.SetPosition(pos)
    fp.SetOrientationDegrees(rot)
    if bottom:
        fp.Flip(pos, pcbnew.FLIP_DIRECTION_LEFT_RIGHT)         # the F key in Pcbnew: the checker's convention for side "bottom" (rotation, then flip)
    fp.BuildCourtyardCaches()
    return fp


def mm(v):
    return (v.x / 1e6, v.y / 1e6)


def poly_pts(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.COutline(i)
        out.append([(o.CPoint(k).x / 1e6, o.CPoint(k).y / 1e6) for k in range(o.PointCount())])
    return out


def compare(ref, rot, bottom):
    pm = PM["parts"][ref]
    fp = kicad_part(pm["footprint"], 100.0, 50.0, rot, bottom)
    q = C.build_part(ref, {"ref": ref, "x": 100.0, "y": 50.0, "rotation": rot, "side": "bottom" if bottom else "top"}, pm, N["parts"][ref])
    pads_k = [p for p in fp.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.B_Cu)]
    pads_k = [p for p in pads_k if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or p.GetNumber() != "" or True]
    # pair the pads by order of the footprint file; the checker keeps the same order (it skips paste-only pads: so do we)
    ours = q.pads
    if len(ours) != len(pads_k):
        say(False, "%s: %d pads in KiCad, %d in the checker" % (ref, len(pads_k), len(ours)))
        return
    k0 = mm(pads_k[0].GetPosition())
    o0 = ours[0]["pos"]
    worst, worst_bb = 0.0, 0.0
    for pk, po in zip(pads_k, ours):
        a = mm(pk.GetPosition())
        da = (a[0] - k0[0], a[1] - k0[1])
        db = (po["pos"][0] - o0[0], po["pos"][1] - o0[1])
        worst = max(worst, math.hypot(da[0] - db[0], da[1] - db[1]))
        if po["kind"] != "npth":
            bb = pk.GetBoundingBox()
            kb = (bb.GetLeft() / 1e6 - k0[0], bb.GetTop() / 1e6 - k0[1], bb.GetRight() / 1e6 - k0[0], bb.GetBottom() / 1e6 - k0[1])
            mb = po["sh"].bb
            ob = (mb[0] - o0[0], mb[1] - o0[1], mb[2] - o0[0], mb[3] - o0[1])
            worst_bb = max(worst_bb, max(abs(kb[i] - ob[i]) for i in range(4)))
    say(worst <= TOL, "%-4s rot %3d %-6s pad centres (%d pads): worst %.4f mm" % (ref, rot, "bottom" if bottom else "top", len(ours), worst))
    say(worst_bb <= 0.02, "%-4s rot %3d %-6s pad outlines (bounding boxes): worst %.4f mm" % (ref, rot, "bottom" if bottom else "top", worst_bb))
    # courtyard: the layer the footprint's front courtyard lands on
    for side in ("F", "B"):
        ks = fp.GetCourtyard(pcbnew.F_CrtYd if side == "F" else pcbnew.B_CrtYd)
        ma = sum(C.ps_area(C.ps_shape(s)) for s in q.cy.get(side, []))
        if ks.OutlineCount() == 0:
            say(ma < 1e-6, "%-4s rot %3d %-6s no courtyard on %s.CrtYd in KiCad, checker area %.3f" % (ref, rot, "bottom" if bottom else "top", side, ma))
            continue
        ka = sum(C.shoelace(o) for o in poly_pts(ks))
        kb = [p for o in poly_pts(ks) for p in o]
        mb = [v for s in q.cy.get(side, []) for v in (s.bb[:2], s.bb[2:])]
        if not kb or not mb:
            say(False, "%s %s courtyard: KiCad area %.3f, checker area %.3f" % (ref, side, ka, ma))
            continue
        kx = (min(p[0] for p in kb) - k0[0], min(p[1] for p in kb) - k0[1], max(p[0] for p in kb) - k0[0], max(p[1] for p in kb) - k0[1])
        mx = (min(p[0] for p in mb) - o0[0], min(p[1] for p in mb) - o0[1], max(p[0] for p in mb) - o0[0], max(p[1] for p in mb) - o0[1])
        dxy = max(abs(kx[i] - mx[i]) for i in range(4))
        say(abs(ka - ma) <= max(0.02, 0.002 * ka) and dxy <= 0.02,
            "%-4s rot %3d %-6s courtyard on %s.CrtYd: area %.3f / %.3f mm2, corners differ by %.4f mm" % (ref, rot, "bottom" if bottom else "top", side, ka, ma, dxy))


def part_a():
    print("A. against KiCad")
    for ref, rots, sides in (("Q5", (0, 90, 180, 270, 30), (False, True)), ("J2", (0, 90, 180, 270), (False, True)), ("D4", (0, 90, 270), (False, True)),
                             ("U2", (0, 90, 180, 270), (False,)), ("J4", (0, 180), (False, True)), ("U11", (0, 90, 180), (False, True)), ("H5", (0,), (False,)),
                             ("C18", (0, 90), (False, True))):
        for rot in rots:
            for b in sides:
                compare(ref, rot, b)


# ----------------------------------------------------------------------------------------------------------------- B. hand cases
def near(a, b, tol, text):
    say(abs(a - b) <= tol, "%s: checker %.4f, by hand %.4f (tolerance %.3f)" % (text, a, b, tol))


def part_b():
    print("B. hand-worked cases")
    S, A = C.Sh, C.ps_area
    sq = C.ps_of([(0, 0), (20, 0), (20, 20), (0, 20)])
    near(A(sq), 400.0, 1e-6, "B1 area of a 20 x 20 square")
    # B2: a foreign round pad, radius 1.0, clearance 0.25, well inside: 400 - pi * 1.25^2
    r = C.ps_minus(sq, C.ps_shape(S([(10, 10)], 1.0), 0.25))
    near(A(r), 400 - math.pi * 1.25 ** 2, 0.02, "B2 square minus a round pad r 1.0 with 0.25 clearance (400 - 4.9087)")
    # B3: a foreign rectangular pad 2 x 3 with 0.25 clearance: the clearance zone is the pad grown by 0.25 with round corners:
    #     (2 + 0.5)(3 + 0.5) - (4 - pi) * 0.25^2 = 8.75 - 0.0537
    r = C.ps_minus(sq, C.ps_shape(C.rect(9, 8.5, 11, 11.5), 0.25))
    near(A(r), 400 - (8.75 - (4 - math.pi) * 0.0625), 0.02, "B3 square minus a 2 x 3 pad with 0.25 clearance (400 - 8.6963)")
    # B4: the pad sticks out over the edge: only the part inside is taken: a 2 x 2 pad centred on the edge x = 20, clearance 0.25,
    #     inside part: x from 18.75 to 20, y from 8.75 to 11.25 -> 1.25 x 2.5 = 3.125, less the two rounded corners at x = 19:
    #     2 x (1 - pi/4) x 0.25^2 = 0.0268, so 3.0982 is taken off
    r = C.ps_minus(sq, C.ps_shape(C.rect(19, 9, 21, 11), 0.25))
    near(A(r), 400 - (3.125 - 2 * (1 - math.pi / 4) * 0.0625), 0.01, "B4 pad over the copper's edge (400 - 3.0982)")
    # B5: two overlapping pads are taken off once: pads (2 x 2) at x 5-7 and x 6-8, y 5-7, clearance 0: union is 3 x 2 = 6
    r = C.ps_minus(sq, C.ps_union([C.ps_shape(C.rect(5, 5, 7, 7)), C.ps_shape(C.rect(6, 5, 8, 7))]))
    near(A(r), 394.0, 1e-3, "B5 two overlapping pads taken off once (400 - 6)")
    # B6: width of a plain strip: 4.25 wide, 40 long: the widest disc that gets through is 4.25
    strip = C.ps_of([(0, 0), (40, 0), (40, 4.25), (0, 4.25)])
    t1, t2 = [{"sh": C.rect(-1, 1, 1, 3)}], [{"sh": C.rect(39, 1, 41, 3)}]
    near(C.width_between(strip, t1, t2, 0.6, 0.6), 4.25, 0.01, "B6 width of a plain 4.25 strip")
    # B7: the same strip, a foreign pad 1 mm square pushed 0.5 into its side, 0.25 clearance: free width is 4.25 - 0.5 - 0.25 = 3.50
    notch = C.ps_shape(C.rect(19.5, 3.75, 20.5, 5.0), 0.25)
    narrowed = C.ps_minus(strip, notch)
    near(C.width_between(narrowed, t1, t2, 0.6, 0.6), 3.50, 0.01, "B7 4.25 strip with a pad 0.5 inside its edge and 0.25 clearance (4.25 - 0.75)")
    # B8: the pad does not touch the strip but stands 0.1 from it: the clearance still takes 0.15 of it: width 4.10
    notch = C.ps_shape(C.rect(19.5, 4.35, 20.5, 5.0), 0.25)
    near(C.width_between(C.ps_minus(strip, notch), t1, t2, 0.6, 0.6), 4.10, 0.01, "B8 pad 0.1 off the strip, clearance bites 0.15 (4.25 - 0.15)")
    # B9: a pad further than the clearance leaves the whole 4.25
    notch = C.ps_shape(C.rect(19.5, 4.6, 20.5, 5.5), 0.25)
    near(C.width_between(C.ps_minus(strip, notch), t1, t2, 0.6, 0.6), 4.25, 0.01, "B9 pad 0.35 off the strip: no bite")
    # B10: THE CASE FROM THE HANDOVER. A 4.25 wide PGND_UV strip, x 97.25 to 101.5, running along y; Q5's gate pad (UV_GATE, another net)
    #      has its centre at (101.00, 49.16): pad 1.0 wide so x 100.5 to 101.5. With 0.25 clearance the free copper beside it is
    #      100.25 - 97.25 = 3.00 wide. The checker must measure 3.00, not 4.25.
    P = {"board": {"width": 200, "height": 100}, "Y_OFF": 60.0, "not_placed": [], "keepouts": [], "clip_leads": [],
         "parts": [{"ref": "Q5", "x": 103.75, "y": 49.16 - 1.91, "rotation": 0, "side": "top"}],
         "copper_areas": [{"owner": "J2 strip", "net": "PGND_UV", "layers": ["F.Cu"], "polygon": [[97.25, 30], [101.5, 30], [101.5, 70], [97.25, 70]]}]}
    M = C.Model(P, N, PM)
    g = M.pad("Q5", "G")[0]["sh"].bb
    say(abs((g[0] + g[2]) / 2 - 101.0) < 0.01 and abs((g[1] + g[3]) / 2 - 49.16) < 0.01, "B10 set-up: Q5's gate pad is centred at (%.3f, %.3f), x %.2f to %.2f" % ((g[0] + g[2]) / 2, (g[1] + g[3]) / 2, g[0], g[2]))
    reg = M.real("PGND_UV", "F", None, 0.25)
    w = C.width_between(reg, [{"sh": C.rect(97.5, 29, 101.3, 31)}], [{"sh": C.rect(97.5, 69, 101.3, 71)}], 0.6, 0.6)
    near(w, g[0] - 0.25 - 97.25, 0.01, "B10 4.25 strip beside Q5's gate pad (its left edge %.3f) with 0.25 clearance: %.3f - 97.25 = %.3f" % (g[0], g[0] - 0.25, g[0] - 0.25 - 97.25))
    say(w < C.UV_WIDTH, "B10 and that is below the %.1f the rules ask for, so rule 4 would fail it" % C.UV_WIDTH)
    # B11: the control: the same strip 1.0 further from the gate pad is clean
    P["copper_areas"][0]["polygon"] = [[96.0, 30], [100.25, 30], [100.25, 70], [96.0, 70]]
    reg = C.Model(P, N, PM).real("PGND_UV", "F", None, 0.25)
    w = C.width_between(reg, [{"sh": C.rect(96.2, 29, 100.0, 31)}], [{"sh": C.rect(96.2, 69, 100.0, 71)}], 0.6, 0.6)
    near(w, 4.25, 0.01, "B11 same strip moved to just clear of the gate pad's 0.25: full 4.25")
    # B12: area of a drawn copper polygon with a foreign through-hole... a drawn 25 x 28 rectangle with nothing in it is 700
    P2 = {"board": {"width": 200, "height": 100}, "Y_OFF": 60.0, "not_placed": [], "keepouts": [], "clip_leads": [],
          "parts": [{"ref": "Q5", "x": 150.0, "y": 50.0, "rotation": 0, "side": "top"}],
          "copper_areas": [{"owner": "Q5 drain", "net": "UV_SW", "layers": ["F.Cu"], "polygon": [[20, 20], [45, 20], [45, 48], [20, 48]]}]}
    r = C.Model(P2, N, PM).real("UV_SW", "F", None, 0.25)
    near(C.ps_area(r), 700.0, 1e-3, "B12 a 25 x 28 drawn polygon far from every pad")
    # B13: a round test point (TP1, a through-hole pad of another net) 0.9 outside the copper's edge: its clearance circle R = r + 0.25 reaches
    #      into the copper by R - 0.9; the bite is a circular segment: R^2 acos(h / R) - h sqrt(R^2 - h^2), h = 0.9
    P3 = {"board": {"width": 200, "height": 100}, "Y_OFF": 60.0, "not_placed": [], "keepouts": [], "clip_leads": [],
          "parts": [{"ref": "TP1", "x": 45.9, "y": 34.0, "rotation": 0, "side": "top"}],
          "copper_areas": [{"owner": "Q5 drain", "net": "UV_SW", "layers": ["F.Cu"], "polygon": [[20, 20], [45, 20], [45, 48], [20, 48]]}]}
    M3 = C.Model(P3, N, PM)
    pb = M3.pad("TP1", None) or M3.parts["TP1"].pads
    b = pb[0]["sh"].bb
    rad, cx = (b[2] - b[0]) / 2, (b[0] + b[2]) / 2
    Rr, h = rad + 0.25, cx - 45.0
    hand = Rr * Rr * math.acos(h / Rr) - h * math.sqrt(Rr * Rr - h * h)
    near(700.0 - C.ps_area(M3.real("UV_SW", "F", None, 0.25)), hand, 0.01, "B13 test point (pad r %.3f) %.3f off the edge bites a segment of %.4f mm2" % (rad, h, hand))
    # B14: the same point 0.25 + r + 0.01 away takes nothing
    P3["parts"][0]["x"] = 45.9 + 1.0
    near(C.ps_area(C.Model(P3, N, PM).real("UV_SW", "F", None, 0.25)), 700.0, 1e-3, "B14 same test point 1.0 further out: no bite")


def main():
    part_a()
    part_b()
    print("\n%d comparisons, %d disagree" % (done, len(bad)))
    for b in bad:
        print("  DISAGREE:", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
