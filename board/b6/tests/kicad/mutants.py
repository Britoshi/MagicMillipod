#!/usr/bin/env python3
"""Planted-fault test for check_board.py (B.6).

    python3 b6/tests/kicad/mutants.py [--board FILE] [--only NAME,NAME] [--list] [--jobs N]

Default board: b6/tests/kicad/_work/synthetic.kicad_pcb (built by make_synthetic.py if it is not there).  The faults in power
copper use that board's coordinates: on another board they may be reported as NOT PLANTED or MISSED without meaning anything.
FAULTS   each plants one fault in a copy; every check ID named for it must FAIL on the copy and pass on the untouched board.
ALLOWED  changes a correct board may have; none may add a failing check.
STOCK    KiCad's own library footprints (drawn by other people) laid against pads.py: right way round must pass at four
         rotations, numbered the wrong way round must fail.
Every copy goes to b6/tests/kicad/_work/mutants/; copies of caught faults are removed again, one file each.
Exit 0 only if everything is caught, nothing allowed is refused, and the board file is unchanged.
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD_PY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
FOOTPRINTS = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/"
try:
    import pcbnew
except ImportError:
    if os.path.realpath(sys.executable) != os.path.realpath(KICAD_PY):
        os.execv(KICAD_PY, [KICAD_PY, "-I", os.path.abspath(__file__)] + sys.argv[1:])
    raise
sys.path.insert(0, HERE)
import pads as T    # noqa: E402

F, B = pcbnew.F_Cu, pcbnew.B_Cu
WORK = Path(HERE) / "_work"
mm, nm = pcbnew.ToMM, pcbnew.FromMM


def V(x, y):
    return pcbnew.VECTOR2I(int(round(nm(float(x)))), int(round(nm(float(y)))))


# --------------------------------------------------------------------------------------------------------- helpers
def fp(b, ref):
    return next(f for f in b.GetFootprints() if f.GetReference() == ref)


def pads(b, ref, *nums):
    ps = [p for p in fp(b, ref).Pads() if not nums or p.GetNumber() in nums]
    assert ps, "no such pad: %s %s" % (ref, nums)
    return ps


def net(b, name):
    n = b.FindNet(name)
    if n is None:
        n = pcbnew.NETINFO_ITEM(b, name)
        b.Add(n)
    return n


def swap(b, ref, one, two):
    """Exchange the nets of two groups of pads."""
    a, c = pads(b, ref, *one), pads(b, ref, *two)
    na, nc = a[0].GetNetname(), c[0].GetNetname()
    assert na != nc
    for p in a:
        p.SetNet(net(b, nc))
    for p in c:
        p.SetNet(net(b, na))


def put(b, ref, name, *nums):
    for p in pads(b, ref, *nums):
        assert p.GetNetname() != name
        p.SetNet(net(b, name))


def half_turn_nets(b, ref, n):
    """The nets as they would be with the IC drawn in turned by half a turn."""
    for k in range(1, n // 2 + 1):
        a, c = pads(b, ref, str(k))[0], pads(b, ref, str(k + n // 2))[0]
        na, nc = a.GetNet(), c.GetNet()
        a.SetNet(nc)
        c.SetNet(na)


def half_turn_numbers(b, ref, n):
    """Numbers AND nets turned, the print left as it was: only the pin 1 mark can tell."""
    half_turn_nets(b, ref, n)
    for p in pads(b, ref):
        k = int(p.GetNumber())
        p.SetNumber(str((k - 1 + n // 2) % n + 1))


def turn_print(b, ref):
    """Turn a footprint by half a turn and give every pad back the place, net and number it had: only the print has turned."""
    f = fp(b, ref)
    ps = list(f.Pads())
    c = (sum(p.GetPosition().x for p in ps) / len(ps), sum(p.GetPosition().y for p in ps) / len(ps))
    was = [(p, p.GetPosition()) for p in ps]
    f.Rotate(pcbnew.VECTOR2I(int(c[0]), int(c[1])), pcbnew.EDA_ANGLE(180.0, pcbnew.DEGREES_T))
    for p, xy in was:
        p.SetPosition(xy)


def shift(b, ref, dx, dy):
    fp(b, ref).Move(V(dx, dy))


def drop(b, items):
    items = list(items)
    assert items, "nothing to remove"
    for i in items:
        b.Delete(i)
    return len(items)


def tracks(b, name, via=False):
    return [t for t in b.GetTracks() if t.GetNetname() == name and (t.GetClass() == "PCB_VIA") == via]


def near_vias(b, name, x, y, r):
    return [v for v in tracks(b, name, True) if abs(mm(v.GetPosition().x) - x) < r and abs(mm(v.GetPosition().y) - y) < r]


def track(b, name, pts, w, layer):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(*a))
        t.SetEnd(V(*c))
        t.SetWidth(nm(w))
        t.SetLayer(layer)
        b.Add(t)
        if name:
            t.SetNetCode(net(b, name).GetNetCode())


def no_fill(b, layers, *rects):
    """Keep every zone's copper out of these rectangles."""
    for x0, y0, x1, y1 in rects:
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True)
        ls = pcbnew.LSET()
        for l in layers:
            ls.AddLayer(l)
        z.SetLayerSet(ls)
        z.SetDoNotAllowZoneFills(True)
        for s in (z.SetDoNotAllowFootprints, z.SetDoNotAllowPads, z.SetDoNotAllowTracks, z.SetDoNotAllowVias):
            s(False)
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            z.AppendCorner(V(x, y), -1)
        b.Add(z)


def bridge(b, one, two, layer):
    """Bare copper, without a net, from a via or plated pad of one net to the nearest one of the other.  It must touch such a
    barrel, because KiCad's filler keeps every zone clear of copper without a net; and it is written as text, because pcbnew
    would give it a net, and the barrel at its far end as well."""
    ends = []
    for n in (one, two):
        ends.append([v.GetPosition() for v in tracks(b, n, True)] + [p.GetPosition() for f in b.GetFootprints() for p in f.Pads()
                    if p.GetNetname() == n and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH])
    p, q = min(((p, q) for p in ends[0] for q in ends[1]), key=lambda t: (t[0].x - t[1].x) ** 2 + (t[0].y - t[1].y) ** 2)
    return '\t(gr_line (start %s %s) (end %s %s) (stroke (width 0.4) (type default)) (layer "%s") (uuid "0b6c0de0-0000-4000-8000-000000000999"))\n' % (
        round(mm(p.x), 4), round(mm(p.y), 4), round(mm(q.x), 4), round(mm(q.y), 4), layer)


def one_thin_track(b, ref, num, to, w):
    """The pad cut off from its zones and joined by one thin track instead.  Same net, so pcbnew may draw it."""
    p = pads(b, ref, num)[0]
    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_NONE)
    for t in tracks(b, p.GetNetname()):
        if any(p.HitTest(e) for e in (t.GetStart(), t.GetEnd())):
            b.Delete(t)
    track(b, p.GetNetname(), [(mm(p.GetPosition().x), mm(p.GetPosition().y)), to], w, F)


def written(*segs):
    """Tracks written straight into the saved file: pcbnew would give a track that crosses another net that net before saving."""
    out = ""
    for i, (name, x0, y0, x1, y1, w, layer) in enumerate(segs):
        out += '\t(segment (start %s %s) (end %s %s) (width %s) (layer "%s") (net "%s") (uuid "0b6c0de0-0000-4000-8000-%012d"))\n' % (x0, y0, x1, y1, w, layer, name, i)
    return out


def barrel(b, name, k=0):
    v = tracks(b, name, True)[k].GetPosition()
    return round(mm(v.x), 4), round(mm(v.y), 4)


def spokes(b, ref, num, w=1.0):
    for p in pads(b, ref, num):
        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        for z in b.Zones():
            if z.GetNetname() == p.GetNetname():
                z.SetThermalReliefGap(nm(0.5))
                z.SetThermalReliefSpokeWidth(nm(w))


# --- faults that need more than one line
def mirror_one(b, ref):
    ps = pads(b, ref)
    c = (min(p.GetPosition().x for p in ps) + max(p.GetPosition().x for p in ps))
    for p in ps:
        p.SetPosition(pcbnew.VECTOR2I(c - p.GetPosition().x, p.GetPosition().y))


def mirror_all(b, _=None):
    for h in T.HEADERS:
        for p in pads(b, h):
            p.SetPosition(pcbnew.VECTOR2I(nm(110.0) - p.GetPosition().x, p.GetPosition().y))


def header_on_top(b, ref):
    f = fp(b, ref)
    was = [(p, p.GetPosition()) for p in f.Pads()]
    f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    for p, xy in was:
        p.SetPosition(xy)


def shift_nets(b, ref):
    ps = sorted(pads(b, ref), key=lambda p: int(p.GetNumber()))
    n = [p.GetNet() for p in ps]
    for p, q in zip(ps, n[1:] + n[:1]):
        p.SetNet(q)


def resize_board(b, w, h):
    for d in list(b.GetDrawings()):
        if d.GetLayer() == pcbnew.Edge_Cuts:
            d.SetEnd(V(w, h))


def drop_icsp(b):
    drop(b, [z for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowFootprints()])


def thin_tie(b, ref):
    for g in fp(b, ref).GraphicalItems():
        if g.GetLayer() == F:
            y = g.GetStart().y + g.GetEnd().y
            g.SetStart(pcbnew.VECTOR2I(g.GetStart().x, y // 2 - nm(0.25)))
            g.SetEnd(pcbnew.VECTOR2I(g.GetEnd().x, y // 2 + nm(0.25)))


def open_tie(b, ref):
    f = fp(b, ref)
    for g in list(f.GraphicalItems()):
        if g.GetLayer() == F:
            f.Delete(g)


def second_tie(b):
    f = pcbnew.FOOTPRINT(b)
    f.SetReference("NT3")
    b.Add(f)
    for k, (x, n) in enumerate(((34.8, "GND"), (37.2, "PGND_FR"))):
        p = pcbnew.PAD(f)
        p.SetNumber(str(k + 1))
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetLayerSet(p.SMDMask())
        p.SetShape(pcbnew.PAD_SHAPE_RECT)
        p.SetSize(V(1.2, 1.2))
        p.SetPosition(V(x, 95))
        p.SetNet(net(b, n))
        f.Add(p)
    s = pcbnew.PCB_SHAPE(f, pcbnew.SHAPE_T_RECT)
    s.SetStart(V(34.8, 94.5))
    s.SetEnd(V(37.2, 95.5))
    s.SetFilled(True)
    s.SetWidth(0)
    s.SetLayer(F)
    f.Add(s)
    f.AddNetTiePadGroup("1,2")


def shared_sound_ground(b):
    for ref in ("U2", "C8", "C9"):
        for p in pads(b, ref):
            if p.GetNetname() == "GND":
                p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    drop(b, [z for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowZoneFills()])


def thin(b, name, w):
    ts = tracks(b, name)
    assert ts
    for t in ts:
        t.SetWidth(nm(w))


def small_vias(b, name, d, drill):
    vs = tracks(b, name, True)
    assert vs
    for v in vs:
        v.SetWidth(nm(d))
        v.SetDrill(nm(drill))


def cut(b, name):
    ts = tracks(b, name)
    drop(b, [max(ts, key=lambda t: t.GetLength())])


def to_smd(b, ref):
    for p in pads(b, ref):
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetLayerSet(p.SMDMask())


def spacing(b, ref, d):
    a, c = pads(b, ref)
    k = d / (mm(abs(c.GetPosition().x - a.GetPosition().x) + abs(c.GetPosition().y - a.GetPosition().y)))
    c.SetPosition(pcbnew.VECTOR2I(int(a.GetPosition().x + k * (c.GetPosition().x - a.GetPosition().x)), int(a.GetPosition().y + k * (c.GetPosition().y - a.GetPosition().y))))


def to_tht(b, ref):
    for p in pads(b, ref):
        p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        p.SetLayerSet(p.PTHMask())
        p.SetDrillSize(V(0.6, 0.6))


def ring_excluded(b):
    """A via with a 0.02 mm ring, and KiCad's own way of writing that this error is to be ignored."""
    v = tracks(b, "VOL_DN", True)[0]
    v.SetWidth(nm(0.34))
    return {"drc_exclusions": [["annular_width|%d|%d|%s|00000000-0000-0000-0000-000000000000" % (v.GetPosition().x, v.GetPosition().y, v.m_Uuid.AsString()), ""]]}


def project(path, settings):
    """A project file of our own beside the copy (pcbnew does not always write one when many copies are saved at once)."""
    Path(path).with_suffix(".kicad_pro").write_text(json.dumps({"board": {"design_settings": settings}, "meta": {"filename": Path(path).with_suffix(".kicad_pro").name, "version": 3}}))


EMPTY_SCH = '(kicad_sch (version 20250114) (generator "mutants") (uuid "0b6c0de0-0000-4000-8000-00000000aaaa") (paper "A4") (lib_symbols) (sheet_instances (path "/" (page "1"))))\n'


# ---------------------------------------------------------------------------------------------------------- faults
# name: (level, [check IDs that must fail], what is planted, function(board), flags)     flags: "stale" = do not refill, "pro" = project file
FAULTS = {
    # ---- pads and nets
    "jack_J2_swapped": ("unrouted", ["A.net:J2.centre", "A.net:J2.sleeve"], "UV input jack: centre and sleeve swapped", lambda b: swap(b, "J2", "1", "2")),
    "jack_J1_swapped": ("unrouted", ["A.net:J1.centre"], "SETUP jack: centre and sleeve swapped", lambda b: swap(b, "J1", "1", "2")),
    "jack_J12_swapped": ("unrouted", ["A.net:J12.centre"], "fridge output jack: centre and sleeve swapped", lambda b: swap(b, "J12", "1", "2")),
    "switched_sleeve_J7_gnd": ("unrouted", ["A.net:J7.sleeve"], "strip jack's switched sleeve on GND", lambda b: put(b, "J7", "GND", "2")),
    "switched_sleeve_J12_gnd": ("unrouted", ["A.net:J12.sleeve"], "fridge jack's switched sleeve on GND", lambda b: put(b, "J12", "GND", "2")),
    "lug_J7_gnd": ("unrouted", ["A.lug:J7.1"], "strip jack's case lugs on GND", lambda b: put(b, "J7", "GND", "case")),
    "jack_J12_switch_gnd": ("unrouted", ["A.net:J12.switch"], "fridge jack's switch contact on GND (closes onto the sleeve)", lambda b: put(b, "J12", "GND", "3")),
    "dfn_Q5_gate_source": ("unrouted", ["A.net:Q5.G", "A.net:Q5.S"], "Q5: gate and source swapped", lambda b: swap(b, "Q5", "4", "123")),
    "dfn_Q3_gate_end": ("unrouted", ["A.net:Q3.G"], "Q3: gate taken to pin 1 instead of pin 4", lambda b: swap(b, "Q3", "1", "4")),
    "dfn_Q4_drain_source": ("unrouted", ["A.net:Q4.D"], "Q4: drain and source swapped", lambda b: swap(b, "Q4", "5", "123")),
    "dfn_Q6_mark": ("unrouted", ["A.mark:Q6"], "Q6: pin 1 printed at the gate's end", lambda b: turn_print_fet(b, "Q6")),
    "ic_U7_turned": ("unrouted", ["A.net:U7.VDD", "A.net:U7.GND"], "gate driver U7 wired turned by 180 degrees", lambda b: half_turn_nets(b, "U7", 8)),
    "ic_U8_turned_mark": ("unrouted", ["A.mark:U8"], "U8 numbered and wired the other way round than it is printed", lambda b: half_turn_numbers(b, "U8", 8)),
    "ic_U4_mirrored": ("unrouted", ["A.geom:U4"], "U4 drawn from below (mirrored)", lambda b: mirror_one(b, "U4")),
    "ic_U9_gate_ov": ("unrouted", ["A.net:U9.GATE"], "U9: GATE and OV swapped", lambda b: swap(b, "U9", "6", "7")),
    "to263_in_out": ("unrouted", ["A.net:U11.IN"], "U11: IN and OUT swapped", lambda b: swap(b, "U11", "1", "3")),
    "to263_tab_floating": ("unrouted", ["A.net:U11.GND_TAB"], "U11: tab on the output instead of GND", lambda b: put(b, "U11", "V8_REG", "TAB")),
    "oki_U3_in_out": ("unrouted", ["A.net:U3.VIN"], "U3: Vin and Vout swapped", lambda b: swap(b, "U3", "1", "3")),
    "oki_U5_print": ("unrouted", ["A.mark:U5"], "U5: body printed turned round", lambda b: turn_print(b, "U5")),
    "elko_C15_reversed": ("unrouted", ["A.net:C15.1"], "electrolytic C15 reversed", lambda b: swap(b, "C15", "1", "2")),
    "elko_C6_plus_print": ("unrouted", ["A.mark:C6"], "C6: the plus printed at the minus end", lambda b: turn_print(b, "C6")),
    "diode_D4_reversed": ("unrouted", ["A.net:D4.K"], "flyback diode D4 reversed", lambda b: swap(b, "D4", "1", "2")),
    "diode_D6_band": ("unrouted", ["A.mark:D6"], "D6: band printed at the anode", lambda b: turn_print(b, "D6")),
    "led_reversed": ("unrouted", ["A.net:LED1.K"], "LED1 reversed", lambda b: swap(b, "LED1", "1", "2")),
    "fuse_XF2_pairs": ("unrouted", ["A.net:XF2"], "fuse holder: the tails 13.5 mm apart taken as one clip", lambda b: cross_clips(b)),
    "fuse_F3_spacing": ("unrouted", ["A.geom:F3"], "polyfuse F3 with its leads 7.6 mm apart", lambda b: spacing(b, "F3", 7.6)),
    "dip_poles_crossed": ("unrouted", ["A.net:SW2.1", "A.net:SW2.2"], "DIP switch: poles 1 and 2 crossed", lambda b: swap(b, "SW2", "1", "2")),
    "button_SW1_sides": ("unrouted", ["A.net:SW1"], "push button: both nets on each contact", lambda b: cross_button(b)),
    "sound_rows_swapped": ("unrouted", ["A.net:U2.VIN", "A.net:U2.RST"], "sound board: the two rows swapped", lambda b: swap_rows(b)),
    "sound_one_off": ("unrouted", ["A.net:U2.RX"], "sound board: TX and RX swapped", lambda b: swap(b, "U2", ["TX"], ["RX"])),
    "resistor_wrong_net": ("unrouted", ["A.net:R12"], "R12 on another net", lambda b: put(b, "R12", "GND", "1")),
    "testpoint_wrong_net": ("unrouted", ["A.net:TP5"], "TP5 on GND", lambda b: put(b, "TP5", "GND", "1")),
    # ---- the Mega's headers
    "header_J19_mirrored": ("unrouted", ["A.net:J19.D22", "A.net:J19.D23"], "double header J19 mirrored", lambda b: mirror_one(b, "J19")),
    "headers_all_mirrored": ("unrouted", ["M.mirror"], "all seven headers mirrored", mirror_all),
    "header_J15_net_shift": ("unrouted", ["A.net:J15.D18", "A.net:J15.D19"], "J15 wired one pin further", lambda b: shift_nets(b, "J15")),
    "header_J17_pin_shift": ("unrouted", ["M.pos:J17.A0", "M.stray:J17.8"], "J17 moved by one pin", lambda b: shift(b, "J17", 2.54, 0)),
    "header_J13_0.3mm": ("unrouted", ["M.pos:J13.D13"], "J13 moved by 0.3 mm", lambda b: shift(b, "J13", 0.3, 0)),
    "header_J14_on_top": ("unrouted", ["P.side:J14"], "J14 on the top side: it cannot plug down", lambda b: header_on_top(b, "J14")),
    "mega_1mm_left": ("unrouted", ["M.left_edge"], "all headers 1 mm further right against the board edge", lambda b: [shift(b, h, 1.0, 0) for h in T.HEADERS]),
    # ---- mechanics and parts
    "outline_155": ("unrouted", ["M.outline"], "board 155 mm wide", lambda b: resize_board(b, 155, 100)),
    "sound_hole_moved": ("unrouted", ["M.soundholes", "A.mark:U2"], "H6 moved by 1 mm", lambda b: shift(b, "H6", 1, 0)),
    "mega_hole_moved": ("unrouted", ["M.hole:H10"], "H10 moved by 0.5 mm", lambda b: shift(b, "H10", 0.5, 0)),
    "h11_silent": ("unrouted", ["P.part:H11"], "the H11 hole forgotten; the board only says it has no standoff", lambda b: drop(b, [fp(b, "H11")])),
    "smd_on_bottom": ("unrouted", ["P.side:C24"], "C24 on the bottom side", lambda b: fp(b, "C24").Flip(fp(b, "C24").GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)),
    "icsp_open": ("unrouted", ["M.icsp"], "no keep-out over the Mega's ICSP header", drop_icsp),
    "jack_J3_backwards": ("unrouted", ["M.jack:J3"], "fridge input jack facing into the board", lambda b: fp(b, "J3").Rotate(V(42, 92), pcbnew.EDA_ANGLE(180.0, pcbnew.DEGREES_T))),
    "jack_J2_set_back": ("unrouted", ["M.jack:J2"], "UV input jack 2 mm behind the edge", lambda b: shift(b, "J2", 0, -2)),
    "ring_row_inside": ("unrouted", ["M.top_edge:J5"], "ring connector J5 in the middle of the board", lambda b: shift(b, "J5", 0, 40)),
    "fet_near_jack": ("unrouted", ["M.jack_fet:J7-Q5"], "Q5 moved 14 mm toward the strip jack", lambda b: shift(b, "Q5", 14, 10)),
    "driver_cap_far": ("unrouted", ["N.near:C24-U7"], "U7's capacitor C24 moved to U11", lambda b: fp(b, "C24").SetPosition(V(11, 57.5))),
    "tie_away_from_U7": ("unrouted", ["N.near:NT1-U7"], "NT1 moved from U7 to U11", lambda b: shift(b, "NT1", -50, -20)),
    "resistor_axial": ("unrouted", ["P.class:R3"], "R3 still drawn as a through-hole resistor", lambda b: to_tht(b, "R3")),
    "part_missing": ("unrouted", ["P.part:R12"], "R12 left out", lambda b: drop(b, [fp(b, "R12")])),
    "part_extra": ("unrouted", ["P.extra:R99"], "an extra resistor", lambda b: extra(b)),
    "dnp_lost": ("unrouted", ["P.dnp:J9"], "spare row J9 marked as fitted", lambda b: fp(b, "J9").SetDNP(False)),
    "tht_as_smd": ("unrouted", ["P.class:D4"], "D4 drawn as an SMD part", lambda b: to_smd(b, "D4")),
    "fuse_holes_small": ("unrouted", ["A.hole:XF2"], "fuse holder drilled 1.2 mm, the tails need 1.6", lambda b: [p.SetDrillSize(V(1.2, 1.2)) for p in pads(b, "XF2")]),
    "pad_at_edge": ("unrouted", ["M.inside"], "a test pad over the board edge", lambda b: pads(b, "TP1")[0].SetPosition(V(0.4, 50))),
    "four_layers": ("unrouted", ["M.layers"], "four copper layers", lambda b: b.SetCopperLayerCount(4)),
    "board_1mm": ("unrouted", ["M.thickness"], "board 1.0 mm thick", lambda b: b.GetDesignSettings().SetBoardThickness(nm(1.0))),
    # ---- power copper
    "uv_neck_bottom": ("power", ["G1.B:UV_12V"], "UV_12V necked to 3 mm on the bottom only", lambda b: no_fill(b, [B], (130, 78, 134, 80))),
    "uv_neck_top": ("power", ["G1.F:UV_IN_F"], "UV_IN_F necked to 3 mm on the top only", lambda b: no_fill(b, [F], (85, 42, 90, 44))),
    "uv_vias_missing": ("power", ["G1.vias:Q4.S"], "SRC_UV: via group at Q4 missing", lambda b: drop(b, near_vias(b, "SRC_UV", 129.3, 22, 4))),
    "uv_jack_spokes": ("power", ["G1.land:J2.centre/F.Cu", "G1.land:J2.centre/B.Cu"], "J2's centre pin on thermal spokes", lambda b: spokes(b, "J2", "1")),
    "drain_Q5_500": ("power", ["G2.F:Q5"], "Q5: top drain copper cut to about 500 mm2, path still wide", lambda b: no_fill(b, [F], (119, 65, 131, 91.2))),
    "drain_Q5_500_bottom": ("power", ["G2.B:Q5"], "Q5: the same on the bottom", lambda b: no_fill(b, [B], (119, 65, 131, 91.2))),
    "drain_Q3_spokes": ("power", ["G2.solid:Q3", "G2.F:Q3"], "Q3: drain pad on thermal spokes", lambda b: spokes(b, "Q3", "5")),
    "drain_Q4_neck": ("power", ["G2.F:Q4"], "Q4: drain area hangs on a 2 mm neck", lambda b: no_fill(b, [F], (134.2, 28.5, 146.4, 30))),
    "drain_Q3_stitching": ("power", ["G2.stitch:Q3"], "Q3: stitching vias missing", lambda b: drop(b, near_vias(b, "UV_IN_F", 109, 20, 6))),
    "drain_via_in_pad": ("power", ["G2.via_in_pad:Q4"], "a via in Q4's drain pad", lambda b: [near_vias(b, "UV_12V", 136.5, 24, 6)[0].SetPosition(V(136.5, 24))]),
    "tab_U11_small": ("power", ["G3.F:U11"], "U11: tab copper cut to 430 mm2", lambda b: no_fill(b, [F], (17.9, 39.4, 40.6, 40), (17.9, 60, 40.6, 60.6), (40, 39.4, 40.6, 60.6), (17.9, 39.4, 18.5, 60.6))),
    "tab_U11_spokes": ("power", ["G3.solid:U11"], "U11: tab on thermal spokes", lambda b: spokes(b, "U11", "TAB")),
    "fridge_neck": ("power", ["G4.width:FR_SW:J12-Q8"], "FR_SW necked to 1.1 mm", lambda b: no_fill(b, [F, B], (61.9, 90, 62.5, 97.9))),
    "second_join_uv": ("power", ["G5.one:PGND_UV"], "a patch of bare copper joins PGND_UV to GND", lambda b: bridge(b, "PGND_UV", "GND", "B.Cu")),
    "second_join_track": ("power", ["G5.one:PGND_FR"], "a GND track runs onto a PGND_FR via", lambda b: written(("GND",) + barrel(b, "PGND_FR") + (barrel(b, "PGND_FR")[0], 60.0, 0.5, "B.Cu"))),
    "second_join_fr": ("power", ["G5.one:PGND_FR", "P.extra:NT3"], "a second net tie joins PGND_FR to GND", second_tie),
    "tie_thin": ("power", ["G5.width:NT1"], "net tie NT1 only 0.5 mm wide", lambda b: thin_tie(b, "NT1")),
    "tie_open": ("power", ["G5.one:PGND_UV"], "net tie NT1 without its bridge", lambda b: open_tie(b, "NT1")),
    "tie_undeclared": ("power", ["G10.tie:NT2"], "NT2 not declared as a net tie", lambda b: fp(b, "NT2").ClearNetTiePadGroups()),
    "loop_over_gnd": ("power", ["G6.loop"], "UV return: J2's sleeve on GND", lambda b: put(b, "J2", "GND", "2")),
    "sound_ground_shared": ("power", ["G7.own"], "the sound board's ground pins sit in the common ground fill", shared_sound_ground),
    "switch_under_sound": ("power", ["G8.module:UV_SW"], "UV_SW copper under the sound board", lambda b: written(("UV_SW", 20, 30, 26, 30, 1.0, "B.Cu"))),
    "track_renamed": ("power", ["R.file_nets"], "a UV_SW track across GND copper, which KiCad turns into GND when it opens the file", lambda b: written(("UV_SW", 20, 30, 26, 30, 1.0, "B.Cu"))),
    # ---- routed
    "net_cut": ("routed", ["R.net:UV_PWM"], "one track of UV_PWM missing", lambda b: cut(b, "UV_PWM")),
    "net_unrouted": ("routed", ["R.net:VOL_UP"], "VOL_UP not routed at all", lambda b: drop(b, tracks(b, "VOL_UP") + tracks(b, "VOL_UP", True))),
    "via_lost": ("routed", ["R.net:VOL_DN"], "a layer change of VOL_DN without its via", lambda b: drop(b, tracks(b, "VOL_DN", True)[:1])),
    "nets_shorted": ("routed", ["R.short"], "a SPARE_A2 track runs over J17's pins", lambda b: track(b, "SPARE_A2", [(40, 61.46), (52, 61.46)], 0.25, B)),
    "tracks_crossing": ("routed", ["R.short"], "a +5V track runs from a +5V via onto a VIN_PROT via", lambda b: written(("+5V",) + barrel(b, "+5V") + barrel(b, "VIN_PROT") + (0.3, "F.Cu"))),
    "ic_U7_turned_on_copper": ("routed", ["R.short"], "U7 turned by 180 degrees on finished copper", lambda b: fp(b, "U7").Rotate(V(74, 74), pcbnew.EDA_ANGLE(180.0, pcbnew.DEGREES_T))),
    "stray_copper": ("routed", ["R.stray:no_net"], "a track without a net", lambda b: track(b, None, [(60, 11), (63, 11)], 0.25, F)),
    "thin_5V": ("routed", ["W.+5V:U3.VOUT-J4.1"], "+5V tracks 0.25 mm wide", lambda b: thin(b, "+5V", 0.25)),
    "thin_VIN_PROT": ("routed", ["W.VIN_PROT:Q2.D-U3.VIN"], "VIN_PROT tracks 0.25 mm wide", lambda b: thin(b, "VIN_PROT", 0.25)),
    "thin_star": ("power", ["W.land.GND:U3.GND-J1.sleeve"], "J1's sleeve joined to GND by one 0.25 mm track", lambda b: [one_thin_track(b, "J1", "2", (14.5, 96.5), 0.25)]),
    "fridge_pad_thin": ("power", ["G4.land:FR_24V:Q7-F4"], "F4 joined to FR_24V by one 0.5 mm track", lambda b: one_thin_track(b, "F4", "1", (59.5, 76), 0.5)),
    "thin_via_5V": ("routed", ["W.vias.+5V:U3.VOUT-J4.1"], "+5V changes layer through a 0.2 mm via", lambda b: small_vias(b, "+5V", 0.5, 0.2)),
    "link_thin": ("power", ["G5.link.width:PGND_FR:Q8-NT2"], "the PGND_FR link to NT2 only 0.8 mm wide", lambda b: thin(b, "PGND_FR", 0.8)),
    "link_vias": ("power", ["G5.link.vias:PGND_FR:Q8-NT2"], "that link goes to the top through one 0.3 mm via", lambda b: drop(b, near_vias(b, "PGND_FR", 70, 67, 2)[1:])),
    "stale_fill": ("power", ["Z.fill"], "stored zone fills out of date", lambda b: no_fill(b, [F, B], (10, 2, 14, 8), (110, 3, 130, 14)), "stale"),
    "drc_pads_close": ("drc", ["D.drc:clearance"], "U8's pads 0.1 mm apart", lambda b: pads(b, "U8", "2")[0].SetSize(V(1.05, 0.65))),
    "drc_via_ring": ("drc", ["D.drc:annular_width"], "a via with a 0.02 mm ring", lambda b: [tracks(b, "VOL_DN", True)[0].SetWidth(nm(0.34))]),
    "drc_open": ("drc", ["D.unconnected"], "KiCad itself sees a missing track", lambda b: cut(b, "VOL_DN")),
    "drc_silenced": ("drc", ["D.severities"], "clearance rule switched off in the project file", lambda b: None, "silenced"),
    "drc_excluded": ("drc", ["D.excluded"], "a rule error excluded by hand, no reason given", lambda b: ring_excluded(b), "excluded"),
    "parity_broken": ("drc", ["D.parity"], "an empty schematic beside the board", lambda b: None, "sch"),
}


def turn_print_fet(b, ref):
    f = fp(b, ref)
    s = [p for p in pads(b, ref) if p.GetNumber() in "1234"]
    c = (sum(p.GetPosition().x for p in s) // 4, sum(p.GetPosition().y for p in s) // 4)
    was = [(p, p.GetPosition()) for p in f.Pads()]
    f.Rotate(pcbnew.VECTOR2I(int(c[0]), int(c[1])), pcbnew.EDA_ANGLE(180.0, pcbnew.DEGREES_T))
    for p, xy in was:
        p.SetPosition(xy)


def cross_clips(b):
    ps = sorted(pads(b, "XF2"), key=lambda p: (p.GetPosition().y, p.GetPosition().x))
    ps[0].SetNet(net(b, "UV_IN"))
    ps[1].SetNet(net(b, "UV_IN_F"))
    ps[2].SetNet(net(b, "UV_IN"))
    ps[3].SetNet(net(b, "UV_IN_F"))


def cross_button(b):
    ps = sorted(pads(b, "SW1"), key=lambda p: p.GetPosition().x)
    n = sorted({p.GetNetname() for p in ps})
    for p, k in zip(ps, (0, 0, 1, 1)):
        p.SetNet(net(b, n[k]))


def swap_rows(b):
    for a, c in zip(T.U2_TOP, T.U2_BOTTOM):
        p, q = pads(b, "U2", a)[0], pads(b, "U2", c)[0]
        n, m = p.GetNet(), q.GetNet()
        p.SetNet(m)
        q.SetNet(n)


def extra(b):
    f = fp(b, "R12").Duplicate(True)
    f = f.Cast() if hasattr(f, "Cast") else f
    f.SetReference("R99")
    b.Add(f)


# ------------------------------------------------------------------------------------------------- allowed changes
def names_on_headers(b):
    keys = {}
    for h, k, x, y in T.mega_pins():
        keys.setdefault(h, []).append(k)
    for h in T.HEADERS:
        for p, k in zip(sorted(pads(b, h), key=lambda p: int(p.GetNumber())), keys[h]):
            p.SetNumber(k)


def h11_left_out(b):
    drop(b, [fp(b, "H11")])
    for d in b.GetDrawings():
        if hasattr(d, "GetText") and "H11" in d.GetText():
            d.SetText("H11 dropped")


def slash_nets(b):
    n = 0
    for code in range(1, b.GetNetCount()):
        x = b.FindNet(code)
        if x and x.GetNetname() and not x.GetNetname().startswith(("unconnected", "/")) and x.GetNetname() not in ("GND", "+5V"):
            x.SetNetname("/" + x.GetNetname())
            n += 1
    assert n > 50


def led_names(b):
    for ref in ("LED1", "D4", "C15"):
        one, two = ("+", "-") if ref == "C15" else ("K", "A")
        p, q = pads(b, ref, "1")[0], pads(b, ref, "2")[0]
        p.SetNumber(one)
        q.SetNumber(two)


POURED = {"GND", "UV_IN", "UV_IN_F", "SRC_UV", "UV_12V", "UV_SW", "PGND_UV", "FR_IN", "FR_IN_F", "SRC_FR", "FR_24V", "FR_OUT_P", "FR_SW", "PGND_FR",
          "VIN_SETUP", "VIN_SETUP_F", "SRC_S", "VIN_PROT"}
ALLOWED = {
    "saved_again": ("routed", "the board loaded and saved, nothing changed", lambda b: None),
    "moved_on_sheet": ("power", "the whole board 30 mm right and 20 mm down on the sheet", lambda b: b.Move(V(30, 20)), "reload"),
    "header_pin_names": ("unrouted", "header pads named D22, A0, ... instead of 1, 2, ...", names_on_headers),
    "h11_dropped": ("unrouted", "H11 left out and the board says so (a NOTCONF line, not a FAIL)", h11_left_out),
    "net_slash": ("power", "net names with a leading slash, as KiCad writes them from a schematic", slash_nets),
    "pad_names_KA": ("unrouted", "diode and LED pads named K and A, electrolytic + and -", led_names),
    "signals_not_routed": ("power", "power copper poured, the signals not routed yet", lambda b: drop(b, [t for t in b.GetTracks() if t.GetNetname() not in POURED])),
    "switch_on_sleeve": ("unrouted", "J12's switch contact on its own sleeve", lambda b: put(b, "J12", "FR_SW", "3")),
    "lugs_open": ("unrouted", "case lugs left without a net", lambda b: [p.SetNetCode(0) for p in pads(b, "J7", "case")]),
    "resistor_turned": ("unrouted", "a resistor the other way round", lambda b: swap(b, "R12", "1", "2")),
}

# ----------------------------------------------------------------------------------------- KiCad's stock footprints
KA, PM = {"1": "K", "2": "A"}, {"1": "1", "2": "2"}


def num(pat):
    return {q[0]: q[1] for q in pat["pads"]}


STOCK = [  # (a part of ours that uses the case, library, footprint, pad number -> function from the DATASHEET, pads to exchange for the negative, its check)
    ("D6", "Diode_THT", "D_DO-35_SOD27_P7.62mm_Horizontal", KA, "flip", "A.mark"), ("D4", "Diode_THT", "D_DO-201AD_P12.70mm_Horizontal", KA, "flip", "A.mark"),
    ("D7", "Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal", KA, "flip", "A.mark"), ("C15", "Capacitor_THT", "CP_Radial_D10.0mm_P5.00mm", PM, "flip", "A.mark"),
    ("C4", "Capacitor_THT", "CP_Radial_D8.0mm_P3.50mm", PM, "flip", "A.mark"), ("LED1", "LED_THT", "LED_D3.0mm", KA, "flip", "A.mark"),
    ("U7", "Package_SO", "SOIC-8_3.9x4.9mm_P1.27mm", num(T.UCC27524), "half", "A.mark"), ("U8", "Package_TO_SOT_SMD", "SOT-23-8", num(T.LM74502), "half", "A.mark"),
    ("U4", "Package_DIP", "DIP-14_W7.62mm", num(T.AHCT125), "half", "A.mark"), ("SW2", "Button_Switch_THT", "SW_DIP_SPSTx04_Slide_9.78x12.34mm_W7.62mm_P2.54mm", num(T.DIPSW), "half", "A.mark"),
    ("U11", "Package_TO_SOT_SMD", "TO-263-3_TabPin2", {"1": "IN", "2": "GND", "3": "OUT"}, "ends", "A.net"),
    ("Q3", "Package_TO_SOT_SMD", "TDSON-8-1", {"1": "S", "2": "S", "3": "S", "4": "G", "5": "D"}, "ends", "A.net"),
    ("U3", "Converter_DCDC", "Converter_DCDC_Murata_OKI-78SR_Vertical", num(T.OKI), "ends", "A.mark"),
    ("J1", "Connector_BarrelJack", "BarrelJack_CUI_PJ-063AH_Horizontal", {"1": "centre", "2": "sleeve"}, "flip", "A.net"),
    ("SW1", "Button_Switch_THT", "SW_TH_Tactile_Omron_B3F-100x", PM, None, None),
    ("J8", "Connector_JST", "JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical", PM, None, None),
    ("J10", "TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal", PM, None, None),
]


def stock_one(K, parts, case, ang, wrong):
    ref, lib, name, fn, how, _ = case
    b = pcbnew.BOARD()
    f = pcbnew.FootprintLoad(FOOTPRINTS + lib + ".pretty", name)
    f.SetReference(ref)
    b.Add(f)
    n = len({p.GetNumber() for p in f.Pads() if p.GetNumber()})
    last = {"ends": {"1": str(max(int(k) for k in fn if k != "5")), str(max(int(k) for k in fn if k != "5")): "1"}, "flip": {"1": "2", "2": "1"},
            "half": {str(k + 1): str((k + n // 2) % n + 1) for k in range(n)}}.get(how, {}) if wrong else {}
    for p in f.Pads():
        k = last.get(p.GetNumber(), p.GetNumber())
        if wrong and case[5] == "A.mark":
            p.SetNumber(k)                     # number and net both turned: only the print can tell
        want = {"GND": "GND"}.get(fn.get(k)) if ref == "U11" and k == "2" else parts[ref]["pins"].get(fn.get(k))
        if want:
            p.SetNet(net(b, want))
    f.SetOrientationDegrees(ang)
    X, R = K.Ctx(), K.Results()
    X.board, X.parts, X.org, X.fps, X.hole = b, {ref: parts[ref]}, (0, 0), {ref: [f]}, {}
    X.ep, X.netpads, X.pin, X.known, X.tf = {ref: []}, {}, {}, set(), {}
    for p in f.Pads():
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH and (p.IsOnLayer(F) or p.IsOnLayer(B)):
            X.ep[ref].append(K.Pad(p, (0, 0)))
    K.group_a(R, X)
    return [i for i in R.items if i["status"] in ("FAIL", "NOTCONF")]


def stock():
    import check_board as K
    parts = json.loads((K.ROOT / "b6" / "design" / "netlist.json").read_text())["parts"]
    out = []
    for case in STOCK:
        bad = [(a, i) for a in (0, 90, 180, 270) for i in stock_one(K, parts, case, a, False)]
        out.append({"name": "%s as %s" % (case[2], case[0]), "ok": not bad, "why": "; ".join("%d deg %s: %s" % (a, i["id"], i["msg"][:120]) for a, i in bad[:2]) or "passes at 4 rotations"})
        if case[4]:
            hit = [i["id"] for i in stock_one(K, parts, case, 0, True) if i["status"] == "FAIL"]
            out.append({"name": "%s as %s, wrong way round" % (case[2], case[0]), "ok": any(h.startswith(case[5]) for h in hit), "why": ", ".join(hit) or "NOT CAUGHT"})
    return out


# ------------------------------------------------------------------------------------------------------ one copy
def one(name, board, out):
    """Runs in its own process: plant, save, check.  Writes out/<name>.json."""
    import check_board as K
    d = FAULTS.get(name)
    level, fn, flags = (d[0], d[3], d[4:]) if d else (ALLOWED[name][0], ALLOWED[name][2], ALLOWED[name][3:]) if name in ALLOWED else ("drc", lambda b: None, ("asis",))
    path = Path(out) / (name + ".kicad_pcb")
    if "asis" in flags:
        path.write_bytes(Path(board).read_bytes())
    else:
        b = pcbnew.LoadBoard(str(board))
        try:
            text = fn(b)
        except Exception as e:  # noqa: BLE001
            path.with_suffix(".json").write_text(json.dumps({"not_planted": "%s: %s" % (type(e).__name__, e)}))
            return
        if "reload" in flags:
            pcbnew.SaveBoard(str(path), b)
            b = pcbnew.LoadBoard(str(path))
        if level != "unrouted" and "stale" not in flags:
            pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        pcbnew.SaveBoard(str(path), b)
        if isinstance(text, str):
            s = path.read_text(encoding="utf-8").rstrip()
            assert s.endswith(")")
            path.write_text(s[:-1] + text + ")\n", encoding="utf-8")
        if "silenced" in flags:
            project(path, {"rule_severities": {"clearance": "ignore"}})
        if "excluded" in flags:
            project(path, text)
        if "sch" in flags:
            path.with_suffix(".kicad_sch").write_text(EMPTY_SCH)
    sys.argv = ["check_board.py", str(path), "--" + ("routed" if level == "drc" else level), "--json", str(path.with_suffix(".json"))] + (["--no-drc"] if level == "routed" else [])
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        K.main()


def run(name, board, out):
    t = time.time()
    p = subprocess.run([KICAD_PY, "-I", os.path.abspath(__file__), "--one", name, "--board", str(board), "--out", str(out)], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
    j = Path(out) / (name + ".json")
    if not j.exists():
        return name, None, "did not run: " + (p.stderr.strip().splitlines() or ["?"])[-1][:200], time.time() - t
    d = json.loads(j.read_text())
    if "not_planted" in d:
        return name, None, "NOT PLANTED on this board: " + d["not_planted"][:160], time.time() - t
    return name, d["items"], "", time.time() - t


def tidy(out, name):
    """Take away the copy this script made for one case."""
    for ext in (".kicad_pcb", ".json", ".kicad_pro", ".kicad_prl", ".kicad_sch"):
        q = Path(out) / (name + ext)
        if q.exists():
            q.unlink()


def family(cid):
    """W.vias.NET:... -> W.vias, G1.F:UV_IN -> G1.F: one rule, whatever net it is applied to."""
    m = cid.split(":")[0]
    return "W.vias" if m.startswith("W.vias.") else "W.land" if m.startswith("W.land.") else "W" if m.startswith("W.") else m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", default=str(WORK / "synthetic.kicad_pcb"))
    ap.add_argument("--only", help="names, comma separated")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--verbose", action="store_true", help="print what the checker measured for every caught fault")
    ap.add_argument("--jobs", type=int, default=max(2, (os.cpu_count() or 4) - 1))
    ap.add_argument("--out", default=str(WORK / "mutants"))
    ap.add_argument("--one", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.one:
        return one(a.one, a.board, a.out)
    if a.list:
        for n, d in FAULTS.items():
            print("%-24s %-9s %s  ->  %s" % (n, d[0], d[2], ", ".join(d[1])))
        return 0
    t0 = time.time()
    board = Path(a.board)
    if not board.exists():
        subprocess.run([KICAD_PY, "-I", os.path.join(HERE, "make_synthetic.py"), str(board)], check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    sha = hashlib.sha256(board.read_bytes()).hexdigest()
    os.makedirs(a.out, exist_ok=True)
    for q in Path(a.out).glob("*.json"):        # results of an earlier run of this script
        q.unlink()
    pick = a.only.split(",") if a.only else list(FAULTS) + list(ALLOWED)
    order = sorted(pick, key=lambda n: {"drc": 0, "routed": 1, "power": 2}.get((FAULTS.get(n) or ALLOWED.get(n))[0], 3))
    with ThreadPoolExecutor(a.jobs) as ex:
        res = {n: (i, w, t) for n, i, w, t in ex.map(lambda n: run(n, board, a.out), ["control"] + order)}
    base, why, _ = res["control"]
    if base is None:
        print("control " + why)
        return 1
    fails = lambda items: {i["id"] for i in items if i["status"] == "FAIL"}      # noqa: E731
    passed = {i["id"] for i in base if i["status"] == "PASS"}
    b0 = fails(base)
    print("control: %d checks, %d failing%s" % (len(base), len(b0), ": " + ", ".join(sorted(b0)[:10]) if b0 else ""))
    good, missed = 0, []
    for n in [x for x in pick if x in FAULTS]:
        d, (items, why, t) = FAULTS[n], res[n]
        new = fails(items) - b0 if items is not None else set()
        ok = items is not None and all(i in new for i in d[1])
        good += ok
        if not ok:
            missed.append(n)
        else:
            tidy(a.out, n)
        print("%-7s %-24s %-58s %s%s" % ("caught" if ok else "MISSED", n, d[2][:58], ", ".join(d[1]), "" if ok else "   <- new failures: %s %s" % (", ".join(sorted(new)[:8]) or "none", why)) +
              ("   (+%d more)" % len(new - set(d[1])) if ok and new - set(d[1]) else ""))
        if ok and a.verbose:
            for i in items:
                if i["id"] in d[1] and i["status"] == "FAIL":
                    print("          %s  %s" % (i["id"], i["msg"][:230]))
    allow = 0
    for n in [x for x in pick if x in ALLOWED]:
        items, why, t = res[n]
        new = fails(items) - b0 if items is not None else {why}
        allow += not new
        if not new:
            tidy(a.out, n)
        print("%-7s %-24s %s%s" % ("ok" if not new else "REFUSED", n, ALLOWED[n][1], "" if not new else "   <- " + ", ".join(sorted(new)[:8])))
    st = stock() if not a.only else []
    for s in st:
        print("%-7s stock: %s  (%s)" % ("ok" if s["ok"] else "WRONG", s["name"], s["why"]))
    same = hashlib.sha256(board.read_bytes()).hexdigest() == sha
    nf, na = len([x for x in pick if x in FAULTS]), len([x for x in pick if x in ALLOWED])
    print("\nRESULT: %d of %d faults caught by the named check, %d of %d allowed changes accepted, %d of %d stock footprint tests right, control %s, board file %s, %.0f s"
          % (good, nf, allow, na, sum(s["ok"] for s in st), len(st), "clean" if not b0 else "has %d failures" % len(b0), "unchanged" if same else "CHANGED", time.time() - t0))
    seen = {family(i) for d in FAULTS.values() for i in d[1]}
    print("kinds of check with no fault planted against them: " + ", ".join(sorted({family(i) for i in passed} - seen)))
    return 0 if not missed and allow == na and all(s["ok"] for s in st) and same else 1


if __name__ == "__main__":
    sys.exit(main())
