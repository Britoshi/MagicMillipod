"""Check group 9: seeded faults.

Each mutant is one deliberate fault, made either through a generator
parameter (the whole case is rebuilt with it), by editing a copy of a good
STL file, or by editing a copy of the placement file.  The named check must
FAIL on it.  A mutant that still passes is a hole in the checks, and makes the
whole run fail.

Nothing here touches case/*.stl: every mutant lives in
tests/case/_work/mutants/<name>/.
"""
import os
import json
import copy
import shutil

import numpy as np

import meshlib as ml
import case as gen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PLACEMENT = os.path.join(ROOT, "design", "placement.json")
FILES = ("tray.stl", "lid.stl", "board_mock.stl", "case_manifest.json")


# ------------------------------------------------------------ mesh edits
def m_scale_inch(d):
    t, _n = ml.read_stl(os.path.join(d, "lid.stl"))
    ml.write_stl(os.path.join(d, "lid.stl"), t * 25.4)


def m_delete_face(d):
    t, _n = ml.read_stl(os.path.join(d, "tray.stl"))
    ml.write_stl(os.path.join(d, "tray.stl"), np.delete(t, 100, axis=0))


def m_mirror(d):
    """Lid mirrored north-south about the board's centre line (winding kept outward)."""
    with open(os.path.join(d, "case_manifest.json")) as f:
        bh = json.load(f)["board"]["h"]
    t, _n = ml.read_stl(os.path.join(d, "lid.stl"))
    t = t.copy()
    t[:, :, 1] = bh - t[:, :, 1]
    ml.write_stl(os.path.join(d, "lid.stl"), t[:, ::-1, :])


def m_flip(d):
    t, _n = ml.read_stl(os.path.join(d, "tray.stl"))
    ml.write_stl(os.path.join(d, "tray.stl"), t[:, ::-1, :])


def m_drag_vertex(d):
    """One vertex of the lid's outer top face dragged 12 mm through the top plate."""
    t, _n = ml.read_stl(os.path.join(d, "lid.stl"))
    V, F = ml.weld(t)
    on_top = np.where(np.abs(V[:, 2] - V[:, 2].min()) < 1e-4)[0]
    target = np.array([75.0, 72.0, 0.0])
    v = on_top[np.argmin(np.linalg.norm(V[on_top] - target, axis=1))]
    V = V.copy()
    V[v, 2] += 12.0
    ml.write_stl(os.path.join(d, "lid.stl"), V[F])


def m_loose_shell(d):
    """A separate 5 mm cube floating inside the lid."""
    t, _n = ml.read_stl(os.path.join(d, "lid.stl"))
    cube = ml.box_tris(20.0, 25.0, 50.0, 55.0, 15.0, 20.0)
    ml.write_stl(os.path.join(d, "lid.stl"), np.concatenate([t, cube]))


def m_bare_mock(d):
    """board_mock.stl replaced by the bare board slab: no parts, no plugs."""
    with open(os.path.join(d, "case_manifest.json")) as f:
        b = json.load(f)["board"]
    ml.write_stl(os.path.join(d, "board_mock.stl"), ml.box_tris(0.0, b["w"], -b["h"], 0.0, -b["t"], 0.0))


def p_pad_on_post(pl):
    """A solder pad 4 mm from H1's centre: its edge is over the post."""
    h = [x for x in pl["holes"] if x["ref"] == "H1"][0]
    for part in pl["parts"]:
        if part["pins"]:
            pin = copy.deepcopy(part["pins"][0])
            pin["name"] = "MUTANT"
            pin["x"], pin["y"] = h["x"] + 4.0, h["y"]
            part["pins"].append(pin)
            return


# ------------------------------------------------------------ the list
# kind "gen": generator parameters; "mesh": edit of a good STL copy; "placement": edit of a placement copy.
# The first 13 are the faults the owner listed.
MUTANTS = [
    ("opening_shifted_3mm", "SOUND USB notch shifted 3 mm along the west wall", "gen", {"notch_shift": {"U2-USB": 3.0}}, "3.1", "3"),
    ("opening_3mm_too_narrow", "12V IN notch 3 mm too narrow", "gen", {"notch_narrow": {"J1": 3.0}}, "3.2", "3"),
    ("lid_5mm_too_low", "lid inside height 5 mm too low", "gen", {"lid_in_h_delta": -5.0}, "2.2", "2,5"),
    ("post_moved_1mm", "post under H1 moved 1 mm", "gen", {"post_shift": {"H1": [1.0, 0.0]}}, "4.2", "4"),
    ("pocket_1mm_too_small", "board pocket 1 mm too small (no clearance left)", "gen", {"pocket_shrink": 1.0}, "2.3", "2,4"),
    ("shaft_notch_removed", "volume shaft notch removed", "gen", {"notch_skip": ["VOL"]}, "3.1", "2,3"),
    ("stl_scaled_25_4", "lid.stl scaled by 25.4 (inches mistaken for millimetres)", "mesh", m_scale_inch, "1.7", "1"),
    ("face_deleted", "one triangle deleted from tray.stl", "mesh", m_delete_face, "1.1", "1"),
    ("lid_column_on_notch", "south-west lid column moved onto the 12V IN (J1B) notch", "gen", {"lid_col_shift": {"SW": [18.4, 0.0]}}, "5.6", "3,5"),
    ("tab_under_south_notch", "wall-mount tab placed under the long south notch", "gen",
     {"tabs": [["N", 30.0], ["N", 120.0], ["W", 95.5], ["S", 100.0]]}, "6.4", "6"),
    ("walls_0_8mm", "walls 0.8 mm thick", "gen", {"wall": 0.8}, "7.2", "7"),
    ("vent_slot_4mm", "one vent slot 4 mm wide", "gen", {"vent_w_override": {"3": 4.0}}, "8.2", "8"),
    ("ledge_inside_lid", "overhanging ledge inside the lid", "gen", {"ledge": True}, "7.3", "7"),
    # ---- more, to give the other checks teeth
    ("lid_mirrored", "lid.stl mirrored north-south (same bounding box)", "mesh", m_mirror, "1.8", "1"),
    ("normals_flipped", "every face of tray.stl turned inside out", "mesh", m_flip, "1.2", "1"),
    ("vertex_dragged", "one lid vertex dragged through the top plate", "mesh", m_drag_vertex, "1.5", "1"),
    ("loose_shell", "a separate cube floating inside lid.stl", "mesh", m_loose_shell, "1.6", "1"),
    ("bare_board_mock", "board_mock.stl without parts or plugs", "mesh", m_bare_mock, "2.1", "2"),
    ("pad_over_post", "a solder pad placed over post H1 (placement copy)", "placement", p_pad_on_post, "4.3", "4"),
    ("post_2mm_short", "posts 4 mm tall: 4 mm of air under the board", "gen", {"post_h": 4.0}, "4.4", "4"),
    ("lid_hole_off_axis", "north-east lid screw hole 0.2 mm off the tray pilot", "gen", {"lid_col_shift": {"NE": [0.2, 0.0]}}, "5.3", "5"),
    ("thin_column", "screw columns 9 mm across: 1.25 mm wall round the counterbore", "gen", {"col_d": 9.0}, "5.4", "5"),
    ("screw_seat_too_high", "screw head seat 3 mm higher: screw reaches 4 mm", "gen", {"screw_seat_z": 8.0}, "5.5", "5"),
    ("tab_hole_at_wall", "wall-mount holes 3 mm from the wall: the lid is in the screwdriver's way", "gen", {"tab_hole_out": 3.0}, "6.3", "6"),
    ("tray_too_wide", "wall-mount holes 22 mm out: tray wider than the bed allows", "gen", {"tab_hole_out": 22.0}, "7.1", "7"),
    # (was 30 mm apart; with the three slots over the UV switch that still left 9 slots and 450 mm2, a pass)
    ("few_vents", "amplifier vent slots 80 mm apart: one slot left over the amplifier, too few and too little area", "gen",
     {"vent_pitch": 80.0}, "8.1", "8"),
    ("button_hole_small", "staff button hole 5 mm instead of 7 mm", "gen", {"sw_hole_d": 5.0}, "8.5", "8"),
    ("labels_too_deep", "labels pressed 1.5 mm deep", "gen", {"label_depth": 1.5}, "8.6", "8"),
    # ---- for the reliefs, the combined fit and the vents over the UV switch
    ("relief_removed", "tray relief under BUTTON (J4) left out", "gen", {"relief_skip": ["J4"]}, "3.1", "3"),
    ("relief_too_deep", "tray reliefs 7 mm deep: 3 mm of wall left", "gen", {"tray_relief_margin": 6.5}, "3.6", "3"),
    ("vol_notch_old_width", "volume notch back to its old width (11 mm): the shaft rule switched off", "gen",
     {"shaft_notch_rule": False}, "2.8", "2"),
    ("vol_notch_1p2mm_narrow", "volume notch 1.2 mm narrower: only the worst moved-and-grown case touches it", "gen",
     {"notch_narrow": {"VOL": 1.2}}, "2.8", "2"),
    ("no_slots_over_uv_switch", "no vent slots over the UV switch Q2", "gen", {"vent_q2": False}, "8.4", "8"),
    ("uv_slots_off_centre", "the slots over the UV switch 1.5 mm to the east: no longer centred or wholly above it", "gen",
     {"vent_q2_shift": 1.5}, "8.4", "8"),
    ("speaker_label_not_moved", "SPEAKER label left reading north: the slots over the UV switch cut through it", "gen",
     {"label_yield": False}, "8.3", "8"),
    ("label_close_to_hole", "STAFF and PWR labels 1.5 mm from their holes", "gen", {"label_hole_gap": 1.5}, "8.6", "8"),
    ("slot_close_to_label", "vent slots allowed 0.5 mm from a label", "gen", {"vent_label_keep": 0.5}, "8.3", "8"),
    # ---- revision B.5: the UV light plugs into a DC jack, UV OUT (J7), on the south wall, like 12V IN (J1) on the west
    ("uv_out_missing", "UV OUT (J7) opening missing: no notch for the UV light's plug", "gen", {"notch_skip": ["J7"]}, "3.7", "2,3"),
    ("uv_out_shifted", "UV OUT (J7) opening shifted 1 mm along the south wall, off the plug's axis", "gen",
     {"notch_shift": {"J7": 1.0}}, "3.7", "2,3"),
]


def _prepare(case_dir, mdir):
    os.makedirs(mdir, exist_ok=True)
    for fn in FILES:
        shutil.copyfile(os.path.join(case_dir, fn), os.path.join(mdir, fn))


def run_mutants(case_dir, run_checks, R, PLACEMENT=PLACEMENT):
    base = os.path.join(HERE, "_work", "mutants")
    os.makedirs(base, exist_ok=True)
    rows = []
    # ---- control: the same machinery with no fault must pass everything
    cdir = os.path.join(base, "control_no_fault")
    os.makedirs(cdir, exist_ok=True)
    gen.generate(PLACEMENT, cdir, {}, quiet=True)
    Rc, _ctx = run_checks(cdir, only=None, quiet=True, work=cdir)
    R.check("9.00", "control: a case rebuilt with no fault passes every check (the mutant machinery itself breaks nothing)",
            not Rc.failed(), "%d results, failed: %s" % (len(Rc.rows), ", ".join(Rc.failed()) or "none"))
    for i, (name, what, kind, how, expect, groups) in enumerate(MUTANTS, 1):
        mdir = os.path.join(base, name)
        placement = PLACEMENT
        try:
            if kind == "gen":
                ov = dict(how)
                ov["strict"] = False
                os.makedirs(mdir, exist_ok=True)
                gen.generate(PLACEMENT, mdir, ov, quiet=True)
            elif kind == "mesh":
                _prepare(case_dir, mdir)
                how(mdir)
            else:
                _prepare(case_dir, mdir)
                with open(PLACEMENT) as f:
                    pl = json.load(f)
                how(pl)
                placement = os.path.join(mdir, "placement.json")
                with open(placement, "w") as f:
                    json.dump(pl, f, indent=1)
            Rm, _ctx = run_checks(mdir, only=set(groups.split(",")), quiet=True, placement_path=placement, work=mdir)
            failed = Rm.failed()
            caught = expect in failed
            why = [r[3] for r in Rm.rows if r[0] == expect and not r[2]]
            detail = "check %s %s" % (expect, "FAILED as it should" if caught else "STILL PASSES: MUTANT MISSED")
            if why:
                detail += " (" + why[0][:260].replace("\n", " ") + ("..." if len(why[0]) > 260 else "") + ")"
            others = sorted(set(failed) - {expect})
            if others:
                detail += "; also failed: " + ", ".join(others)
        except BaseException as e:  # noqa: BLE001  (SystemExit from the generator included)
            caught = False
            detail = "the mutant could not be built or checked: %r" % (e,)
        R.check("9.%02d" % i, "mutant %-24s %s" % (name, what), caught, detail)
        rows.append((name, caught, expect, detail))
    return rows


# ------------------------------------------------------------ rehearsal
def rehearsal_placement(pl):
    """The kind of change the owner will make after measuring the real
    amplifier and USB boards.  Returns a list of what was changed."""
    a = pl["amplifier"]
    dx, dy = -1.0, 0.6
    sh = a["shape"]
    sh["x0"] += dx; sh["x1"] += dx; sh["y0"] += dy; sh["y1"] += dy
    a["outline"] = [[x + dx, y + dy] for x, y in a["outline"]]
    a["input_edge_x"] += dx
    a["terminal_edge_x"] += dx
    a["outline_tolerance"] = 0.3
    a["top_height"] = 29.0
    a["shaft"].update({"y": 21.2, "z_above_board_top": 15.4, "protrusion": 16.0, "tolerance_y": 0.5, "tolerance_z": 1.0})
    for o in pl["case_openings"]:
        if o["ref"] == "VOL":
            o.update({"centre_along_edge": 21.2, "z_bottom": 11.4, "z_top": 19.4, "tolerance_along_edge": 0.5, "tolerance_z": 1.0})
        if o["ref"] == "U2-USB":
            o["z_bottom"] += 0.8
            o["z_top"] += 0.8
    for p in pl["parts"]:
        if p["ref"] == "U2" and "usb" in p:
            p["usb"]["connector_centre_z"] += 0.8
    return ("amplifier outline 1.0 mm west and 0.6 mm south, tolerance 0.3; amplifier top 29.0; volume shaft at y 21.2, z 15.4, "
            "16 long, tolerances 0.5 and 1.0, VOL opening moved with it; SOUND USB connector 0.8 mm higher")


def run_rehearsal(run_checks, R, PLACEMENT=PLACEMENT):
    """Build from a changed placement file with the ordinary generator and run
    every check on the result.  Proves the case follows the file."""
    rdir = os.path.join(HERE, "_work", "rehearsal")
    os.makedirs(rdir, exist_ok=True)
    try:
        with open(PLACEMENT) as f:
            pl = json.load(f)
        what = rehearsal_placement(pl)
        ppath = os.path.join(rdir, "placement.json")
        with open(ppath, "w") as f:
            json.dump(pl, f, indent=1)
        P, _summary = gen.generate(ppath, rdir, {}, quiet=True)
        Rr, _ctx = run_checks(rdir, only=None, quiet=True, placement_path=ppath, work=rdir)
        bad = Rr.failed()
        vol = [n for n in P["notches"] if "VOL" in n["refs"]][0]
        detail = ("changed: %s. Rebuilt: lid height %.2f, volume notch y %.2f..%.2f up to z %.2f, %d vent slots %.0f mm2, labels in "
                  "the mesh: %s. %d check results, failed: %s" % (what, P["lid_h"], vol["a0"], vol["a1"], vol["z1"], len(P["vents"]),
                                                               P["vent_area"], P["labels_in_mesh"], len(Rr.rows), ", ".join(bad) or "none"))
        for r in Rr.rows:
            if not r[2]:
                detail += "\n          %s %s: %s" % (r[0], r[1], r[3][:400])
        R.check("10.1", "a case rebuilt from a changed placement file passes every check", not bad, detail)
    except BaseException as e:  # noqa: BLE001
        import traceback
        R.check("10.1", "a case rebuilt from a changed placement file passes every check", False,
                "could not be built or checked: %r\n%s" % (e, traceback.format_exc()))
