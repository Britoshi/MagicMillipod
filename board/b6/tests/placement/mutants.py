#!/usr/bin/env python3
"""Planted errors: does the checker catch each one, and by the check that is meant for it?

Every mutant starts from the clean synthetic placement made by make_synthetic.build (the same writer, so pins, outlines and
copper areas are written again consistently and no single catch-all check such as 0f or 3g fires for every mutant), changes ONE thing,
and states the id of the check that must turn to FAIL. A control run (nothing changed) must have no FAIL at all.

    $KP -I mutants.py            # runs everything in parallel workers (leaves 2 cores free), about a minute
    $KP -I mutants.py --list     # names, rules and expected checks only
Exit 0 only if the control is clean and every mutant is caught by its own check.
"""
import copy
import json
import os
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
KPY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
try:
    import pcbnew  # noqa: F401
except ImportError:
    if os.path.exists(KPY) and os.path.realpath(sys.executable) != os.path.realpath(KPY) and not os.environ.get("B6_REEXEC"):
        os.environ["B6_REEXEC"] = "1"
        os.execv(KPY, [KPY, "-I", os.path.abspath(sys.argv[0])] + sys.argv[1:])
    raise
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE in sys.path:
    sys.path.remove(HERE)
sys.path.insert(0, HERE)
import check_placement as C  # noqa: E402
import make_synthetic as S  # noqa: E402

FUNC = {0: "c_inventory", 1: "c_mega", 2: "c_edges", 3: "c_areas", 4: "c_uv_path", 5: "c_jack_heat", 6: "c_switching_loop", 7: "c_gate_drive", 8: "c_bypass",
        9: "c_guards", 10: "c_sound", 11: "c_under", 12: "c_sides", 13: "c_reach", 14: "c_clearances", 15: "c_testpoints"}
SCRATCH = "SCRATCH/b6placecheck"
os.makedirs(SCRATCH, exist_ok=True)
MUTANTS = []


def mutant(name, rule, expect, lay=None, doc=None, mention=None, notes=None):
    MUTANTS.append({"name": name, "rule": rule, "expect": expect, "lay": lay, "doc": doc, "mention": mention})
    if notes is not None:
        MUTANTS[-1]["notes"] = notes


def d(L, v):
    return L.H - v


def mv(L, ref, dx=0.0, dy=0.0):
    L.p[ref][0] += dx
    L.p[ref][1] += dy


def put(L, ref, x, y, rot=None):
    L.p[ref][0], L.p[ref][1] = x, y
    if rot is not None:
        L.p[ref][2] = rot


def part(P, ref):
    return next(e for e in P["parts"] + P["holes"] if e["ref"] == ref)


def drop(P, ref):
    for k in ("parts", "holes"):
        P[k] = [e for e in P[k] if e["ref"] != ref]


def pin(e, name):
    return next(p for p in e["pins"] if p["name"] == name)


def area(L, owner):
    return next(a for a in L.areas if a["owner"] == owner)


# ----------------------------------------------------------------------------------------------------------------- inventory (brief D list)
mutant("a part missing (C27 gone, not in not_placed)", "inventory", "0a", doc=lambda L, P: drop(P, "C27"))
mutant("a part placed twice (C27 listed again elsewhere)", "inventory", "0b", doc=lambda L, P: P["parts"].append(dict(part(P, "C27"), x=200.0, y=30.0)))
mutant("H11 left out (settled answer 1: it is a bare hole, not optional)", "rule 1", "0c",
       doc=lambda L, P: (drop(P, "H11"), P["not_placed"].append({"ref": "H11", "reason": "no standoff"})))
mutant("a required field dropped (C5 has no side)", "format", "0d", doc=lambda L, P: part(P, "C5").pop("side"))
mutant("a part turned 180 degrees, its listed pins left as they were (U7)", "brief D", "0f", doc=lambda L, P: part(P, "U7").update(rotation=180))
mutant("a listed pin 1 mm off (Q8 gate)", "format", "0f", doc=lambda L, P: pin(part(P, "Q8"), "G").update(x=pin(part(P, "Q8"), "G")["x"] + 1.0))
# ----------------------------------------------------------------------------------------------------------------- rule 1
mutant("Q5 turned 180 through the writer (pins rewritten): its drain pad leaves its area", "rule 3; brief D", "3f", lay=lambda L: L.p["Q5"].__setitem__(2, 180))
mutant("Mega header J16 one pin pitch (2.54) off", "rule 1; brief D", "1a", lay=lambda L: mv(L, "J16", dx=2.54))
mutant("Mega header J15 mirrored (put on the bottom side)", "rule 1; brief D", "1a", lay=lambda L: L.side.update(J15="bottom"))
mutant("Y_OFF changed for the headers, not for the holes", "rule 1; brief D", "1b", lay=lambda L: [mv(L, h, dy=1.0) for h in C.HEADERS])
mutant("Y_OFF field says 123, the parts were placed for 120", "rule 1", "1b", doc=lambda L, P: P.update(Y_OFF=P["Y_OFF"] + 3.0))
mutant("hole H9 1 mm off the Mega's hole", "rule 1", "1c", lay=lambda L: mv(L, "H9", dx=1.0))
mutant("H11 (the bare hole) 5 mm off", "rule 1; settled 1", "1d", lay=lambda L: mv(L, "H11", dx=5.0))
# ----------------------------------------------------------------------------------------------------------------- rule 2
mutant("jack J2 facing inwards (turned 180)", "rule 2; brief D", "2a", lay=lambda L: put(L, "J2", 110.0, L.H - 27.4, 180))
mutant("jack J7 pulled 6 mm in from the edge", "rule 2", "2a", lay=lambda L: mv(L, "J7", dy=-6.0))
mutant("terminal J5 15 mm away from the top edge", "rule 2", "2b", lay=lambda L: mv(L, "J5", dy=15.0))
mutant("J8 25 mm away from the top edge", "rule 2", "2c", lay=lambda L: mv(L, "J8", dy=25.0))
mutant("two plugs too close (J7 8 mm from J2)", "rule 2; brief D", "2d", lay=lambda L: put(L, "J7", 118.0, L.H))
mutant("something in J11's plug lane (R5)", "rule 10", "2e", lay=lambda L: put(L, "R5", 50.0, L.Y - 72.0 + 12.0))
# ----------------------------------------------------------------------------------------------------------------- rule 3
mutant("Q3's area drawn 20 x 20 = 400 mm2", "rule 3", "3a", lay=lambda L: area(L, "Q3 drain").update(polygon=[[116, d(L, 62)], [136, d(L, 62)], [136, d(L, 42)], [116, d(L, 42)]]))
mutant("Q4's area drawn 15 x 20 = 300 mm2", "rule 3", "3b", lay=lambda L: area(L, "Q4 drain").update(polygon=[[151.5, d(L, 62)], [166.5, d(L, 62)], [166.5, d(L, 42)], [151.5, d(L, 42)]]))
mutant("Q5's area drawn 20 x 25 = 500 mm2", "rule 3", "3c", lay=lambda L: area(L, "Q5 drain").update(polygon=[[139, d(L, 33)], [159, d(L, 33)], [159, d(L, 8)], [139, d(L, 8)]]))
mutant("U11's copper only on the bottom layer (the top is the gate)", "settled 7", "3d", lay=lambda L: area(L, "U11 tab").update(layers=["B.Cu"]))
mutant("U11's copper 20 x 25 = 500 mm2", "rule 3", "3d", lay=lambda L: area(L, "U11 tab").update(polygon=[[72.8, L.Y + 6.0], [92.8, L.Y + 6.0], [92.8, L.Y + 31.0], [72.8, L.Y + 31.0]]))
mutant("a through-hole pad of another net inside Q4's area (TP2)", "rule 3; brief D", "3e", lay=lambda L: put(L, "TP2", 165.0, d(L, 50.0)))
mutant("Q5's area drawn over its source pads, not its drain", "rule 3", "3f", lay=lambda L: area(L, "Q5 drain").update(polygon=[[121, d(L, 33)], [138.2, d(L, 33)], [138.2, d(L, 8)], [121, d(L, 8)]]))
mutant("Q4's copper area listed as 99999 mm2 while it is 676", "brief D", "3g", doc=lambda L, P: P["copper_areas"][3].update(area_mm2=99999))
mutant("a copper area that covers a foreign SMD/through-hole pad (UV_12V over the fuse holder's UV_IN pins)", "brief D", "3e",
       lay=lambda L: area(L, "Q4 drain").update(polygon=[[105.0, d(L, 62)], [178, d(L, 62)], [178, d(L, 36.5)], [105.0, d(L, 36.5)]]))
mutant("two coppers of different nets 0.22 mm apart (Q3's area edge against the SRC_UV strip)", "settled 8", "3i",
       lay=lambda L: area(L, "Q3 drain").update(polygon=[[116, d(L, 62)], [141.78, d(L, 62)], [141.78, d(L, 34)], [116, d(L, 34)]]), mention=["UV_IN_F", "SRC_UV"])
mutant("copper of two nets overlapping (Q3's area runs into Q4's)", "rule 4, gate G6", "3i", lay=lambda L: area(L, "Q3 drain").update(polygon=[[116, d(L, 62)], [155, d(L, 62)], [155, d(L, 34)], [116, d(L, 34)]]))
# ----------------------------------------------------------------------------------------------------------------- rule 4
mutant("the UV_IN copper not drawn (J2 to the fuse)", "rule 4", "4a", lay=lambda L: L.areas.remove(area(L, "J2 strip")))
mutant("UV_IN_F area not touching the fuse holder", "rule 4", "4b", lay=lambda L: area(L, "Q3 drain").update(polygon=[[130, d(L, 62)], [141.5, d(L, 62)], [141.5, d(L, 34)], [130, d(L, 34)]]))
mutant("SRC_UV strip only 3 mm wide", "rule 4", "4c", lay=lambda L: area(L, "Q3-Q4 source").update(polygon=[[142, d(L, 47.9)], [150.5, d(L, 47.9)], [150.5, d(L, 44.9)], [142, d(L, 44.9)]]))
mutant("J7's centre strip only 3 mm wide", "rule 4", "4d", lay=lambda L: area(L, "J7 centre strip").update(polygon=[[168.5, d(L, 37)], [171.5, d(L, 37)], [171.5, d(L, 10.5)], [168.5, d(L, 10.5)]]))
mutant("the UV_SW link to J7's sleeve not drawn", "rule 4", "4e", lay=lambda L: [L.areas.remove(area(L, "J7 sleeve link")), area(L, "Q5 drain").update(polygon=[[139, d(L, 33)], [155, d(L, 33)], [155, d(L, 8)], [139, d(L, 8)]])])
mutant("PGND_UV strip only 3.95 wide", "rule 4", "4f", lay=lambda L: (area(L, "Q5 source").update(polygon=[[120, d(L, 13.0)], [137.75, d(L, 13.0)], [137.75, d(L, 9.05)], [120, d(L, 9.05)]]),
                                                                     L.areas.remove(area(L, "J2 sleeve link")), L.areas.remove(area(L, "J2 sleeve link 2")),
                                                                     L.areas.append({"owner": "link", "net": "PGND_UV", "layers": ["F.Cu", "B.Cu"], "polygon": [[107, d(L, 13.0)], [120.5, d(L, 13.0)], [120.5, d(L, 3)], [107, d(L, 3)]]})))
mutant("a foreign through-hole pad (TP8) in the middle of the PGND_UV strip, so only 2.1 mm lanes are left", "rule 4", "4f", lay=lambda L: put(L, "TP8", 128.0, d(L, 12.4)), mention=["2.15"])  # (6.75 - 2.45) / 2 by hand
# ----------------------------------------------------------------------------------------------------------------- rules 5-9
mutant("jack J2 moved 18 mm towards Q5", "rule 5", "5a", lay=lambda L: put(L, "J2", 128.0, L.H))
mutant("C18 and C15 swapped: a bulk capacitor closes the fast loop", "rule 6", "6b", lay=lambda L: swap(L, "C18", "C15"))
mutant("U7 moved next to Q8 (away from Q5)", "rule 7", "7a", lay=lambda L: put(L, "U7", L.p["Q8"][0] - 14.0, L.p["Q8"][1] + 1.0))
mutant("R14 left near U7, far from Q8's gate", "rule 7", "7b", lay=lambda L: put(L, "R14", 128.0, L.Y + 20.0))
mutant("the FR_DRV_OUT wire longer than 230 mm (Q8, R14, R15 moved to the far corner)", "settled 6", "7d",
       lay=lambda L: far_q8(L))
mutant("PGND_FR copper drawn at NT2 only, not from Q8's source pins", "settled 6", "7e",
       lay=lambda L: L.areas.append({"owner": "link", "net": "PGND_FR", "layers": ["F.Cu"], "polygon": nt2_poly(L)}))
mutant("bypass capacitor C26 12 mm from U4's supply pin", "rule 8; brief D", "8a", lay=lambda L: mv(L, "C26", dx=12.0, dy=0.0))
mutant("C8 in the SETUP zone beside U3 (settled answer 4: it goes at the sound board's Vin pin)", "settled 4", "8d", lay=lambda L: c8_in_setup(L), mention=["C8"])
mutant("C8 stays 10.6 mm from Vin but the notes no longer say so", "rule 8", "8a", notes="", mention=["C8"])
mutant("guard TVS D2 (UV) put beside J1's controller U8", "rule 9", "9a", lay=lambda L: put(L, "D2", 30.0, L.Y + 28.0))
# ----------------------------------------------------------------------------------------------------------------- rule 10
mutant("sound board's hole H5 1 mm off", "rule 10", "10b", lay=lambda L: mv(L, "H5", dx=1.0))
mutant("sound board 35 mm to the right (not over the left half)", "rule 10", "10a", lay=lambda L: mv(L, "U2", dx=35.0))
mutant("a 12.5 mm high capacitor (C4) under the sound board", "rule 10", "10c", lay=lambda L: put(L, "C4", 33.0, L.Y - 32.0))
mutant("a small resistor under the sound board's battery end", "settled 5", "10d", lay=lambda L: put(L, "R5", 7.0, L.Y - 36.0))
mutant("a 22 mm high capacitor in front of the sound board's USB socket", "rule 10", "10e", lay=lambda L: put(L, "C15", 0.5, L.Y - 35.0))
# ----------------------------------------------------------------------------------------------------------------- rule 11
mutant("a through-hole diode (D9) with its lead over the ICSP1 keep-out", "rule 11; brief D", "11b", lay=lambda L: put(L, "D9", 2.0, L.Y - 47.0))
mutant("the second ICSP keep-out not listed", "settled 2", "11a", doc=lambda L, P: P["keepouts"].pop())
mutant("a long-lead capacitor (C8) over the Mega, not in clip_leads", "rule 11", "11d", lay=lambda L: put(L, "C8", 60.0, L.Y - 12.0))
mutant("a through-hole pad (TP2) under J13's plastic", "rule 11", "11c", lay=lambda L: put(L, "TP2", 15.0, L.Y - 50.8))
# ----------------------------------------------------------------------------------------------------------------- rule 12-15
mutant("an SMD part (C9) on the bottom side", "rule 12; brief D", "12a", lay=lambda L: L.side.update(C9="bottom"))
mutant("a through-hole body (C4) on the bottom side", "rule 12", "12b", lay=lambda L: L.side.update(C4="bottom"))
mutant("the fuse holder XF2 under the sound board", "rule 13", "13a", lay=lambda L: put(L, "XF2", 20.0, L.Y - 30.0))
mutant("button SW1 under the sound board", "rule 13", "13a", lay=lambda L: put(L, "SW1", 30.0, L.Y - 33.0))
mutant("two resistors' bodies overlapping (R5 on R42)", "rule 14", "14a", lay=lambda L: put(L, "R5", L.p["R42"][0] + 4.0, L.p["R42"][1]))
mutant("pads of two parts 0.3 mm apart (C1 beside C3)", "rule 14", "14b", lay=lambda L: pad_close(L))
mutant("courtyards overlapping (C25 on C24)", "rule 14", "14c", lay=lambda L: mv_over(L))
mutant("a body 0.3 mm from the board edge (R17)", "rule 14", "14d", lay=lambda L: edge_at(L, "R17", "body", 0.3))
mutant("a pad 0.2 mm from the board edge (R18)", "rule 14", "14e", lay=lambda L: edge_at(L, "R18", "pad", 0.2))
mutant("a part inside the 7 mm ring of H1 (R1)", "rule 14", "14f", lay=lambda L: put(L, "R1", 8.0, 8.0))
mutant("a part inside the ring of H12 (R2)", "rule 14", "14g", lay=lambda L: put(L, "R2", 96.52 - C.LEFT + 3.0, L.Y - 2.54))
mutant("test point TP5 under the sound board", "rule 15", "15a", lay=lambda L: put(L, "TP5", 30.0, L.Y - 30.0))


def edge_at(L, ref, what, dist):
    """Move a part sideways, onto the left edge, so that its body (or its first pad) is `dist` from x = 0."""
    q = L.model(ref, L.p[ref][2])
    xs = [s.bb[0] for s, _, _ in q.bodies] if what == "body" else [p["sh"].bb[0] for p in q.pads]
    L.p[ref][0] = dist - min(xs)
    L.p[ref][1] = 100.0


def swap(L, a, b):
    ca, cb = L.p[a][:], L.p[b][:]
    L.p[a], L.p[b] = cb[:2] + [ca[2]], ca[:2] + [cb[2]]


def far_q8(L):
    dx, dy = 326.0 - L.p["Q8"][0], 22.0 - L.p["Q8"][1]
    for r in ("Q8", "R14", "R15"):
        mv(L, r, dx, dy)


def nt2_poly(L):
    x, y = L.pad_abs("NT2", "1")
    return [[x - 2, y - 2], [x + 2, y - 2], [x + 2, y + 2], [x - 2, y + 2]]


def pad_close(L):
    """Put C1 on the same row as C3 so that the nearest pads are 0.3 mm apart (a pad is about 1 mm; the courtyards would overlap too)."""
    x3, y3, r3 = L.p["C3"]
    q3, q1 = L.model("C3", r3), L.model("C1", L.p["C1"][2])
    right3 = max(p["sh"].bb[2] for p in q3.pads) + x3
    left1 = min(p["sh"].bb[0] for p in q1.pads)
    L.p["C1"][0] = right3 + 0.3 - left1
    L.p["C1"][1] = y3


def c8_in_setup(L):
    """C8 away from the sound board's Vin pin, into the SETUP zone beside U3's input pin."""
    x, y = L.pad_abs("U3", "VIN")
    L.pad_to("C8", "1", x - 6.0, y + 7.0, 0)


def mv_over(L):
    L.p["C25"][0], L.p["C25"][1] = L.p["C24"][0] + 0.5, L.p["C24"][1]


# ------------------------------------------------------------------------------------------------------------------- running
def clone(base):
    import copy as cp
    L = cp.copy(base)
    L.p = {k: list(v) for k, v in base.p.items()}
    L.areas = cp.deepcopy(base.areas)
    L.side = dict(base.side)
    L.clip = list(getattr(base, "clip", []))
    return L


def run_one(base, notes0, m, k):
    notes = m.get("notes", notes0)
    L = clone(base)
    if m["lay"]:
        m["lay"](L)
    path = os.path.join(SCRATCH, "mut_%d.json" % k)
    P = S.write(L, path)
    if m["doc"]:
        m["doc"](L, P)
    num = int(re.match(r"\d+", m["expect"]).group())
    N, PM = S.N, S.PM
    t = time.time()
    M, rows = C.run(P, N, PM, (), notes, None, only=[FUNC[num]])
    fails = [r.id for r in rows if r.status == "FAIL"]
    row = next((r for r in rows if r.id == m["expect"]), None)
    text = " ".join([row.what, str(row.measured)] + [str(x) for x in row.details]) if row else ""
    toks = m.get("mention") or re.findall(r"\b(?:[A-Z]{1,3}\d{1,2}|XF2|NT[12])\b", m["name"])
    named = (not toks) or any(re.search(r"\b%s\b" % re.escape(t), text) for t in toks)
    return {"k": k, "name": m["name"], "rule": m["rule"], "expect": m["expect"], "caught": (m["expect"] in fails) and named, "fails": fails, "s": round(time.time() - t, 1),
            "detail": ([] if named else ["FAILED, but the message does not name any of %s" % toks]) + (row.details[:1] if row else [])}


def control(name, notes_dir=SCRATCH):
    W, H, Y = S.BOARDS[name]
    L = S.finalise(name)
    P = S.write(L, os.path.join(SCRATCH, "ctl_%s.json" % name))
    notes = S.notes_for(P)
    M, rows = C.run(P, S.N, S.PM, (), notes)
    bad = [r.id for r in rows if r.status == "FAIL"]
    return {"board": name, "pass": sum(1 for r in rows if r.status == "PASS"), "fail": bad}


def worker(i, n, out):
    L = S.finalise("large")
    P = S.write(L, os.path.join(SCRATCH, "w%d.json" % i))
    notes = S.notes_for(P)
    res = []
    if i == 0:
        res.append({"control": [control("large"), control("small")]})
    for k, m in enumerate(MUTANTS):
        if k % n == i:
            try:
                res.append(run_one(L, notes, m, k))
            except Exception as e:                      # a crash is a failure to catch, never a pass
                res.append({"k": k, "name": m["name"], "rule": m["rule"], "expect": m["expect"], "caught": False, "fails": ["CRASH " + repr(e)[:120]], "s": 0, "detail": []})
    with open(out, "w") as f:
        json.dump(res, f)


def main(argv):
    if "--list" in argv:
        for k, m in enumerate(MUTANTS):
            print("%2d  %-5s %-22s %s" % (k, m["expect"], m["rule"], m["name"]))
        print(len(MUTANTS), "planted errors")
        return 0
    if "--worker" in argv:
        i = argv.index("--worker")
        worker(int(argv[i + 1]), int(argv[i + 2]), argv[i + 3])
        return 0
    n = max(1, min(6, (os.cpu_count() or 4) - 2))
    procs = []
    for i in range(n):
        out = os.path.join(SCRATCH, "mut_out_%d.json" % i)
        procs.append((subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__), "--worker", str(i), str(n), out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), out))
    res, ctl = [], []
    for p, out in procs:
        p.wait()
        try:
            for r in json.load(open(out)):
                (ctl.extend(r["control"]) if "control" in r else res.append(r))
        except Exception as e:
            print("worker output missing:", out, e)
    res.sort(key=lambda r: r["k"])
    ok = True
    for c in ctl:
        print("control %-5s: %d checks pass, FAIL: %s" % (c["board"], c["pass"], ", ".join(c["fail"]) or "none"))
        ok = ok and not c["fail"] and c["pass"] > 0
    caught = 0
    for r in res:
        caught += r["caught"]
        print("%-6s %-5s %-20s %s%s" % ("caught" if r["caught"] else "MISSED", r["expect"], r["rule"], r["name"], "" if r["caught"] else "   (failed: %s) %s" % (", ".join(r["fails"]) or "nothing", r["detail"])))
    print("\n%d of %d planted errors caught by the check meant for them; control clean on %d boards: %s" % (caught, len(MUTANTS), len(ctl), "yes" if ok else "NO"))
    return 0 if ok and caught == len(MUTANTS) and len(res) == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
