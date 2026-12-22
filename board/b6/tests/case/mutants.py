"""Planted faults the checker must catch.   python3 -I b6/tests/case/mutants.py
Each fault is built into its own folder under the scratch area; the intended check ID must FAIL (and the same group
passes on the real case, which run_checks.py shows)."""
import concurrent.futures
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
B6 = os.path.dirname(os.path.dirname(HERE))
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
WORK = os.environ.get("MUTANT_DIR", "SCRATCH/n/mutants")
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")

# name, intended check, generator overrides
MUTANTS = [
    ("labels J7 and J12 swapped", "5.2", {"label_text": {"J7": "FRIDGE OUT 24V", "J12": "UV OUT 12V"}}),
    ("labels RING 1 and RING 2 swapped", "5.2", {"label_text": {"J5": "RING 2", "J6": "RING 1"}}),
    ("USB labels swapped", "5.2", {"label_text": {"MEGA-USB": "SOUND USB", "U2-USB": "MEGA USB"}}),
    ("STAFF label crowded again", "5.3", {"label_x": {"SW1": 17.8, "J4": 26.0}}),
    ("J2 opening moved 4 mm off its jack", "4.2", {"opening_shift": {"J2": 4.0}}),
    ("J7 opening missing", "4.1", {"opening_skip": ["J7"]}),
    ("opening at the Mega's DC jack", "4.3", {"dc_hole": True}),
    ("no vent over Q3", "6.1", {"vent_skip": ["Q3"]}),
    ("post at H1 moved 5 mm", "2.1", {"post_shift": {"H1": [5.0, 0.0]}}),
    ("lid 4 mm too low", "3.3", {"lid_headroom": -1.5}),
    ("stack 3 mm too short", "3.1", {"mega_gap": 8.0}),
    ("VOL- poke hole left out", "7.1", {"top_hole_skip": ["SW4"]}),
    ("VOL+ poke hole moved 2 mm", "7.1", {"top_hole_shift": {"SW3": [0.0, 2.0]}}),
    ("guide tubes 4 mm too long", "7.2", {"tube_extra": 4.0}),
    ("VOL- label left out", "7.3", {"label_skip": ["SW4"]}),
]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV, timeout=300)
    return r.stdout + r.stderr


def checker(case_dir, group, placement=None):
    cmd = [BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python",
           os.path.join(HERE, "run_checks.py"), "--", "--case", case_dir, "--only", group]
    return run(cmd + (["--placement", placement] if placement else []))


def build_and_check(i, name, cid, over):
    d = os.path.join(WORK, "m%02d" % i)
    cmd = [BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python",
           os.path.join(B6, "case", "case.py"), "--", "--out", d, "--no-render"]
    for k, v in over.items():
        cmd += ["--set", "%s=%s" % (k, json.dumps(v))]
    log = run(cmd)
    if "lid.stl:" not in log:
        return name, cid, False, "did not build: " + log[-400:]
    out = checker(d, cid[0])
    line = next((ln for ln in out.splitlines() if re.match(r"FAIL %s\b" % re.escape(cid), ln)), None)
    return name, cid, line is not None and "RESULT: FAIL" in out, (line or out[-400:])[:200]


def tall_part():
    """A part taller than the lid: the meshes stay, F1 grows to 29 mm in a copy of the placement file."""
    with open(os.path.join(B6, "design", "placement.json")) as f:
        pl = json.load(f)
    for p in pl["parts"]:
        if p["ref"] == "F1":
            p["height"] = 29.0
    path = os.path.join(WORK, "tall_placement.json")
    with open(path, "w") as f:
        json.dump(pl, f)
    out = checker(os.path.join(B6, "case"), "3", path)
    line = next((ln for ln in out.splitlines() if ln.startswith("FAIL 3.3") and "F1" in ln), None)
    return "F1 taller than the lid", "3.3", line is not None, (line or out[-400:])[:200]


def main():
    os.makedirs(WORK, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        jobs = [ex.submit(build_and_check, i, *m) for i, m in enumerate(MUTANTS)] + [ex.submit(tall_part)]
        res = [j.result() for j in jobs]
    for name, cid, ok, detail in res:
        print("%s %-38s check %s | %s" % ("CAUGHT" if ok else "MISSED", name, cid, detail))
    n = sum(ok for _a, _b, ok, _d in res)
    print("RESULT: %d of %d planted faults caught" % (n, len(res)))
    sys.exit(0 if n == len(res) else 1)


main()
