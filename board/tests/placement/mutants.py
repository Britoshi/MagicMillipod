#!/usr/bin/env python3
"""Seeded faults for the placement checks.

    python3 -I tests/placement/mutants.py

Each fault is put into a COPY of the placement in memory (nothing on disk is changed),
one at a time, and the checks of test_placement.py are run on the result. A fault counts
as caught only if the check that is meant to notice it reports an error. Exit code 0 only
if the unchanged placement passes every check and every fault is caught.

Most faults are seeded in the source table (design/placement.py's placements(), a
footprint, the hole list or the amplifier position) and the placement is rebuilt from it,
so the faulty data is as self-consistent as a real mistake would be. A few are edits of
the built data (a renamed pin, a shifted case opening).
"""

import json
import os
import sys

sys.dont_write_bytecode = True    # leave no __pycache__ beside the design files

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "design"))

import placement as pl            # noqa: E402
import test_placement as tp       # noqa: E402


def rebuilt(table=None, holes=None, amp=None):
    return json.loads(json.dumps(pl.build(table=table, holes=holes, amp=amp)))


def table():
    return [list(t) for t in pl.placements()]


def row(t, ref):
    for r in t:
        if r[0] == ref:
            return r
    raise KeyError(ref)


def move(t, ref, dx=0.0, dy=0.0):
    r = row(t, ref)
    r[3] += dx
    r[4] += dy
    return t


def put(t, ref, x, y, rot=None):
    r = row(t, ref)
    r[3], r[4] = x, y
    if rot is not None:
        r[5] = rot
    return t


def pins(t, ref):
    return row(t, ref)[2]["pins"]


# ---- the faults ----------------------------------------------------------------------

def m_overlap():
    return rebuilt(move(table(), "R23", dy=-1.905))


def m_courtyard_overlap():
    # SW1 back against the Pico: the bodies are still 0.76 mm apart, but the courtyards overlap by 0.10
    return rebuilt(move(table(), "SW1", dx=-0.635))


def m_courtyard_touching():
    # F1 back where its courtyard's north edge lies exactly on the Pico's courtyard: touching is not enough
    return rebuilt(move(table(), "F1", dy=-0.635))


def m_gang_not_declared():
    p = rebuilt()
    p["ganged"] = []                               # J2/J10 overlap by 1.00 mm with nothing to say why
    return p


def m_gang_to_hide_an_overlap():
    p = rebuilt(move(table(), "SW1", dx=-0.635))
    p["ganged"].append({"refs": ["SW1", "U1"], "courtyards_overlap_by": 0.1,
                        "reason": "declared as ganged only to make a real overlap go away"})
    return p


def m_gang_pushed_together():
    t = table()
    move(t, "J10", dy=-0.635)                      # the two blocks 0.6 mm into each other
    return rebuilt(t)


def m_connector_inside():
    return rebuilt(move(table(), "J4", dy=-3.0))


def m_sound_board_rows_mirrored():
    t = table()
    p = pins(t, "U2")
    for group in (p[:11], p[11:]):
        names = [q["name"] for q in group]
        for q, n in zip(group, reversed(names)):
            q["name"] = n
    return rebuilt(t)


def m_to220_mirrored():
    t = table()
    p = pins(t, "Q2")
    p[0]["name"], p[2]["name"] = p[2]["name"], p[0]["name"]
    return rebuilt(t)


def m_q2_turned_180():
    # on the same three holes, so gate and source change places and the tab faces R18
    return rebuilt(put(table(), "Q2", 90.805, 80.01, rot=180))


def m_regulator_turned_180():
    # on the same five holes, read from the other end
    return rebuilt(put(table(), "U3", 24.13, 92.075, rot=90))


def m_j8_turned_180():
    # the other way round on the same two holes: slotted face east, deep side toward the Pico
    t = put(table(), "J8", 57.15, 52.07, rot=90)
    row(t, "J8")[6] = dict(row(t, "J8")[6], grid_pin="1")
    return rebuilt(t)


def m_pico_turned_180():
    # same outline on the board, turned end for end
    return rebuilt(put(table(), "U1", 51.435, 48.26, rot=270))


def m_pico_pins_turned_usb_claim_kept():
    # the pins are turned end for end but the data still claims the USB points west
    P = rebuilt()
    u = next(p for p in P["parts"] if p["ref"] == "U1")
    xs = [q["x"] for q in u["pins"]]
    ys = [q["y"] for q in u["pins"]]
    cx, cy = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0
    for q in u["pins"]:
        q["x"], q["y"] = round(2 * cx - q["x"], 4), round(2 * cy - q["y"], 4)
    return P


def m_tall_cap_under_amp():
    return rebuilt(put(table(), "C1", 100.33, 30.48))


def m_hole_under_part():
    holes = [list(h) for h in pl.HOLES]
    holes[0][1], holes[0][2] = 20.0, 20.0          # H1 under the sound board
    return rebuilt(holes=[tuple(h) for h in holes])


def m_part_on_hole():
    return rebuilt(put(table(), "TP3", 146.05, 95.885))


def m_hole_near_edge():
    holes = [list(h) for h in pl.HOLES]
    holes[2][1], holes[2][2] = 3.0, 97.0           # H3 only 3 mm from two edges
    return rebuilt(holes=[tuple(h) for h in holes])


def m_j4_j5_swapped():
    t = table()
    a, b = row(t, "J4"), row(t, "J5")
    a[3], b[3] = b[3], a[3]
    return rebuilt(t)


def m_part_deleted():
    return rebuilt([r for r in table() if r[0] != "R13"])


def m_extra_part():
    t = table()
    t.append(["R99", "a resistor nobody asked for", pl.fp_res(), 80.01, 64.77, 0, {}])
    return rebuilt(t)


def m_regulator_row_reversed():
    t = table()
    p = pins(t, "U3")
    names = [q["name"] for q in p]
    for q, n in zip(p, reversed(names)):
        q["name"] = n
    return rebuilt(t)


def m_pitch_381_to_508():
    t = table()
    for i, q in enumerate(pins(t, "J6")):
        q["x"] = 5.08 * i
    return rebuilt(t)


def m_screw_terminal_pitch_500():
    t = table()
    for i, q in enumerate(pins(t, "J1B")):
        q["x"] = 5.0 * i
    return rebuilt(t)


def m_xh_pitch_254():
    t = table()
    for i, q in enumerate(pins(t, "J3")):
        q["x"] = -2.54 * i
    return rebuilt(t)


def m_xh_mirrored():
    t = table()
    p = pins(t, "J3")
    p[0]["name"], p[2]["name"] = p[2]["name"], p[0]["name"]
    return rebuilt(t)


def m_pluggable_mirrored():
    t = table()
    p = pins(t, "J4")
    names = [q["name"] for q in p]
    for q, n in zip(p, reversed(names)):
        q["name"] = n
    return rebuilt(t)


def m_dip14_row_spacing():
    t = table()
    for q in pins(t, "U4")[7:]:
        q["x"] = 10.16
    return rebuilt(t)


def m_dip14_mirrored():
    t = table()
    p = pins(t, "U4")
    for i in range(7):
        p[i]["name"], p[13 - i]["name"] = p[13 - i]["name"], p[i]["name"]
    return rebuilt(t)


def m_barrel_jack_mirrored():
    t = table()
    for q in pins(t, "J1"):
        q["x"] = -q["x"]
    return rebuilt(t)


def m_uv_jack_mirrored():
    t = table()
    for q in pins(t, "J7"):
        q["x"] = -q["x"]
    return rebuilt(t)


def m_uv_jack_takes_adapter_plug():
    # J7 given the 2.0 mm-pin jack (J1's part): the 12 V adapter's plug would fit UV OUT
    t = table()
    row(t, "J7")[2] = pl.fp_barrel()
    return rebuilt(t)


def m_uv_jack_recessed():
    return rebuilt(move(table(), "J7", dy=-2.54))


def m_uv_jack_far():
    # J7 6.35 mm east: the UV light's plus lead from Q3 gets long
    return rebuilt(move(table(), "J7", dx=6.35))


def m_resistor_short_pitch():
    t = table()
    pins(t, "R1")[1]["x"] = 7.62
    return rebuilt(t)


def m_d5_as_do41():
    t = table()
    row(t, "D5")[2] = pl.fp_do41()
    return rebuilt(t)


def m_amp_terminals_east():
    amp = dict(pl.AMP)
    amp["terminals_face"], amp["inputs_face"] = "E", "W"
    return rebuilt(amp=amp)


def m_amp_against_north_edge():
    amp = dict(pl.AMP)
    amp["y_holes_n"] = 3.43 + 0.5                  # outline 0.5 mm from the north edge: covers H2
    return rebuilt(amp=amp)


def m_amp_back_at_east_edge():
    amp = dict(pl.AMP)
    amp["x_holes_w"] = 69.215                      # where it was before the case fit test: 0.65 mm inside
    return rebuilt(amp=amp)


def m_amp_wrong_hole_rectangle():
    amp = dict(pl.AMP)
    amp["hole_dy"] = 43.18
    return rebuilt(amp=amp)


def m_j2_too_close_to_amp():
    t = table()
    move(t, "J2", dx=5.08)
    move(t, "J10", dx=5.08)
    return rebuilt(t)


def m_j10_numbered_like_j2():
    t = table()
    row(t, "J10")[2] = pl.fp_screw_terminal(2)     # wires to R+ and R- would cross
    return rebuilt(t)


def m_part_in_wire_path():
    return rebuilt(put(table(), "C2", 59.69, 31.75))


def m_pico_recessed():
    return rebuilt(move(table(), "U1", dx=2.54))


def m_module_off_grid():
    return rebuilt(move(table(), "U2", dx=-0.3))


def m_c5_far_from_regulator():
    return rebuilt(put(table(), "C5", 50.8, 66.04))


def m_r29_far():
    return rebuilt(put(table(), "R29", 67.31, 64.77))


def m_q2_near_wall():
    # the whole UV switch corner pushed against the south edge is not possible; Q2 alone moved north-east
    return rebuilt(put(table(), "Q2", 137.16, 5.08))


def m_c3_far_from_u4():
    return rebuilt(put(table(), "C3", 137.16, 78.74))


def m_regulator_near_audio():
    return rebuilt(put(table(), "U3", 57.15, 6.35, rot=0))


def m_heatsink_blocked():
    return rebuilt(put(table(), "TP3", 88.265, 73.66))


def m_pads_too_close():
    # bodies 0.55 mm apart (allowed), so the pads of JP3 and JP1 are also 0.55 mm apart (not allowed)
    return rebuilt(put(table(), "JP1", 47.27, 13.335))


def m_part_off_board():
    return rebuilt(put(table(), "R25", 149.225, 72.39))


def m_south_housings_too_close():
    return rebuilt(move(table(), "J11", dx=-3.81))


def m_w1_back():
    # revision B.4's ONE SUPPLY link put back (drawn with a resistor footprint: same 10.16 mm holes)
    t = table()
    t.append(["W1", "wire link ONE SUPPLY (not fitted)", pl.fp_res(), 55.88, 50.8, 0, {"label": "ONE SUPPLY"}])
    return rebuilt(t)


def m_f2_far():
    return rebuilt(put(table(), "F2", 127.0, 45.72, rot=0))


def m_b4_text_back():
    P = rebuilt()
    P["labels"].append({"ref": "J7", "text": "UV SUPPLY HERE, OR FIT W1 (NOT BOTH)", "extra": True})
    return P


def m_opening_shifted():
    P = rebuilt()
    next(o for o in P["case_openings"] if o["ref"] == "J5")["centre_along_edge"] += 2.0
    return P


def m_opening_too_low():
    P = rebuilt()
    next(o for o in P["case_openings"] if o["ref"] == "J4")["z_top"] = 8.0
    return P


def m_opening_missing():
    P = rebuilt()
    P["case_openings"] = [o for o in P["case_openings"] if o["ref"] != "VOL"]
    return P


def m_estimate_without_tolerance():
    P = rebuilt()
    del next(o for o in P["case_openings"] if o["ref"] == "U2-USB")["tolerance"]
    return P


def m_pin_renamed():
    P = rebuilt()
    u = next(p for p in P["parts"] if p["ref"] == "U1")
    next(q for q in u["pins"] if q["name"] == "GP14")["name"] = "GPIO14"
    return P


def m_wrong_label():
    t = table()
    row(t, "J5")[6]["label"] = "RING 2 BACK"
    return rebuilt(t)


def m_guess_marked_confirmed():
    P = rebuilt()
    next(p for p in P["parts"] if p["ref"] == "C2")["confirmed"] = True
    return P


def m_board_size():
    P = rebuilt()
    P["board"]["width"] = 160.0
    return P


MUTANTS = [
    # name, what the fault is, function, the check(s) meant to catch it
    ("overlap", "R23 moved 1.9 mm onto D1 (two parts overlapping)", m_overlap, {"no_overlap"}),
    ("courtyard_overlap", "SW1 0.6 mm west: bodies clear, courtyards of SW1 and the Pico overlap by 0.10", m_courtyard_overlap, {"courtyards"}),
    ("courtyard_touching", "F1 0.6 mm north: its courtyard touches the Pico's (gap 0)", m_courtyard_touching, {"courtyards"}),
    ("gang_not_declared", "J2/J10 courtyards overlap with no 'ganged' entry", m_gang_not_declared, {"courtyards"}),
    ("gang_hides_overlap", "SW1/U1 declared ganged to hide an overlap", m_gang_to_hide_an_overlap, {"courtyards"}),
    ("gang_pushed_together", "J10 0.6 mm into J2 (more than the ganged overlap)", m_gang_pushed_together, {"courtyards"}),
    ("connector_inside", "J4 pushed 3 mm inside the south edge", m_connector_inside, {"edge_map"}),
    ("sound_rows_mirrored", "sound board pin rows mirrored end for end", m_sound_board_rows_mirrored, {"audiofx"}),
    ("to220_mirrored", "Q2 gate and source swapped (pin row mirrored)", m_to220_mirrored, {"to220"}),
    ("pico_turned_180", "Pico turned 180 degrees in the same place", m_pico_turned_180, {"usb", "pico"}),
    ("q2_turned_180", "Q2 turned 180 degrees on the same holes", m_q2_turned_180, {"compass", "q2_heatsink"}),
    ("regulator_turned_180", "U3 turned 180 degrees on the same holes", m_regulator_turned_180, {"compass"}),
    ("j8_turned_180", "J8 turned 180 degrees on the same holes (deep side toward the Pico)", m_j8_turned_180, {"compass"}),
    ("pico_pins_turned", "Pico pins turned 180 degrees while the data still says USB west",
     m_pico_pins_turned_usb_claim_kept, {"pico"}),
    ("tall_cap_under_amp", "C1 (17.5 mm tall) placed under the amplifier", m_tall_cap_under_amp, {"under_amplifier"}),
    ("hole_under_part", "case screw H1 moved under the sound board", m_hole_under_part, {"mounting_holes"}),
    ("part_on_hole", "TP3 placed on case screw H4", m_part_on_hole, {"mounting_holes"}),
    ("hole_near_edge", "H3 only 3 mm from the edges", m_hole_near_edge, {"mounting_holes"}),
    ("j4_j5_swapped", "J4 swapped with J5", m_j4_j5_swapped, {"edge_map"}),
    ("part_deleted", "R13 deleted", m_part_deleted, {"netlist_refs"}),
    ("extra_part", "a part that is not in the netlist", m_extra_part, {"netlist_refs"}),
    ("regulator_row_reversed", "regulator row reads VOUT, GND, VIN, EN, PG", m_regulator_row_reversed, {"regulator"}),
    ("pitch_381_to_508", "J6 drawn at 5.08 mm instead of 3.81", m_pitch_381_to_508, {"connectors"}),
    ("screw_pitch_500", "J1B drawn at 5.00 mm instead of 5.08", m_screw_terminal_pitch_500, {"connectors"}),
    ("xh_pitch_254", "J3 drawn at 2.54 mm instead of 2.50", m_xh_pitch_254, {"connectors"}),
    ("xh_mirrored", "J3 pin 1 on the wrong end", m_xh_mirrored, {"connectors"}),
    ("pluggable_mirrored", "J4 pin 1 on the wrong end", m_pluggable_mirrored, {"connectors"}),
    ("dip14_row_spacing", "U4 rows 10.16 mm apart instead of 7.62", m_dip14_row_spacing, {"dip_parts"}),
    ("dip14_mirrored", "U4 numbered clockwise", m_dip14_mirrored, {"dip_parts"}),
    ("barrel_jack_mirrored", "J1 footprint mirrored (terminal 3 on the left)", m_barrel_jack_mirrored, {"dip_parts"}),
    ("uv_jack_mirrored", "J7 footprint mirrored (terminal 3 on the left)", m_uv_jack_mirrored, {"dip_parts", "compass"}),
    ("uv_jack_2mm_pin", "J7 given J1's 2.0 mm-pin jack: the adapter's plug fits UV OUT", m_uv_jack_takes_adapter_plug, {"dip_parts"}),
    ("uv_jack_recessed", "J7 2.54 mm in from the south edge (not flush)", m_uv_jack_recessed, {"edge_map"}),
    ("uv_jack_far", "J7 6.35 mm east: long lead from Q3 to UV OUT", m_uv_jack_far, {"groups"}),
    ("resistor_short_pitch", "R1 on 7.62 mm pads", m_resistor_short_pitch, {"two_lead_parts"}),
    ("d5_as_do41", "D5 given the DO-41 footprint (10.16 mm)", m_d5_as_do41, {"two_lead_parts"}),
    ("amp_terminals_east", "amplifier turned so its terminals face east", m_amp_terminals_east, {"amplifier"}),
    ("amp_against_north_edge", "amplifier against the north edge, covering H2", m_amp_against_north_edge, {"screwdriver_access"}),
    ("amp_back_at_east_edge", "amplifier put back 1.27 mm east (0.65 mm inside the east edge)", m_amp_back_at_east_edge, {"amp_east_margin"}),
    ("amp_hole_rectangle", "amplifier holes 43.18 apart instead of 43.94", m_amp_wrong_hole_rectangle, {"mounting_holes"}),
    ("j2_close_to_amp", "J2 and J10 moved 5 mm toward the amplifier (7 mm of wire room)", m_j2_too_close_to_amp, {"amp_hookup"}),
    ("j10_numbering", "J10 numbered like J2, so the speaker wires cross", m_j10_numbered_like_j2, {"amp_hookup"}),
    ("part_in_wire_path", "C2 (17.5 mm tall) in front of J2's wire holes", m_part_in_wire_path, {"amp_hookup", "terminal_access"}),
    ("pico_recessed", "Pico moved 2.54 mm in from the edge", m_pico_recessed, {"usb"}),
    ("module_off_grid", "sound board 0.3 mm off the socket grid", m_module_off_grid, {"grid"}),
    ("c5_far", "C5 far from the regulator's input", m_c5_far_from_regulator, {"groups"}),
    ("c3_far", "C3 far from U4", m_c3_far_from_u4, {"groups"}),
    ("r29_far", "R29 far from C2 and the regulator's output", m_r29_far, {"groups"}),
    ("q2_near_wall", "Q2 placed 2 mm from the north edge", m_q2_near_wall, {"q2_heatsink"}),
    ("regulator_near_audio", "regulator placed beside the audio parts", m_regulator_near_audio, {"groups"}),
    ("heatsink_blocked", "TP3 in the 8 mm space behind Q2's tab", m_heatsink_blocked, {"q2_heatsink"}),
    ("pads_too_close", "JP1's pads 0.55 mm from JP3's", m_pads_too_close, {"pad_clearance"}),
    ("part_off_board", "R25 0.1 mm from the east edge", m_part_off_board, {"inside_board"}),
    ("south_housings_close", "J11 only 2.0 mm from J7", m_south_housings_too_close, {"edge_map"}),
    ("w1_back", "revision B.4's W1 link put back", m_w1_back, {"two_lead_parts"}),
    ("f2_far", "F2 placed far from the 12 V input", m_f2_far, {"groups"}),
    ("b4_text_back", "B.4's 'UV SUPPLY HERE, OR FIT W1' text back on the board", m_b4_text_back, {"labels"}),
    ("opening_shifted", "J5's case opening 2 mm off its connector", m_opening_shifted, {"case_openings"}),
    ("opening_too_low", "J4's case opening too low for the plug", m_opening_too_low, {"case_openings"}),
    ("opening_missing", "no case opening for the volume shaft", m_opening_missing, {"case_openings"}),
    ("no_tolerance", "an estimated opening without a tolerance", m_estimate_without_tolerance, {"case_openings"}),
    ("pin_renamed", "Pico pin GP14 renamed", m_pin_renamed, {"netlist_pins"}),
    ("wrong_label", "J5 labelled RING 2 BACK", m_wrong_label, {"edge_map", "labels"}),
    ("guess_confirmed", "C2 (size assumed) marked confirmed", m_guess_marked_confirmed, {"confirmed_flags"}),
    ("board_size", "board 160 mm wide", m_board_size, {"schema"}),
]


def main():
    with open(tp.NETLIST_JSON, "r", encoding="utf-8") as fh:
        N = json.load(fh)
    base = rebuilt()
    with open(tp.PLACEMENT_JSON, "r", encoding="utf-8") as fh:
        on_disk = json.load(fh)
    if base != on_disk:
        print("WARNING: placement.json is not what design/placement.py builds now")
    res = tp.run_checks(base, N, skip=tp.NOT_FOR_MUTANTS)
    bad = {k: v for k, v in res.items() if v}
    if bad:
        print("The unchanged placement already fails: %s" % sorted(bad))
        for k, v in sorted(bad.items()):
            for line in v[:5]:
                print("   %s: %s" % (k, line))
        return 2
    print("unchanged placement: %d checks pass\n" % len(res))
    missed = 0
    for name, what, fn, expect in MUTANTS:
        try:
            P = fn()
        except Exception as exc:                              # noqa: BLE001
            print("%-26s COULD NOT BE BUILT: %r" % (name, exc))
            missed += 1
            continue
        res = tp.run_checks(P, N, skip=tp.NOT_FOR_MUTANTS)
        fired = sorted(k for k, v in res.items() if v)
        hit = sorted(expect & set(fired))
        if hit:
            first = res[hit[0]][0]
            others = [k for k in fired if k not in hit]
            print("%-26s caught by %s%s" % (name, ", ".join(hit), ("  (also: %s)" % ", ".join(others)) if others else ""))
            print("%-26s   fault: %s" % ("", what))
            print("%-26s   says:  %s" % ("", first[:150]))
        else:
            missed += 1
            print("%-26s MISSED  (fault: %s; wanted %s; fired: %s)" % (name, what, sorted(expect), fired or "nothing"))
    print("\n%d faults seeded, %d caught, %d missed" % (len(MUTANTS), len(MUTANTS) - missed, missed))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
