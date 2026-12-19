import json,sys
sys.path.insert(0,"SCRATCH/simwire/old/b6/tests/sim"); sys.dont_write_bytecode=True
import run_sim as rs
pat=sys.argv[1].split(",")
for f in sys.argv[2:]:
    d=json.load(open(f)); print("==",f.split("/")[-1],f"{d['secs']:.0f}s")
    for r in d["rows"]:
        if any(r["id"].startswith(p) for p in pat): print(f"{r['status']:5}{r['id']:6} {rs.fmt(r['sim'],r['unit']):>12} {r['quantity'][:110]} | {(r['note'] or '')[:330]} {r['why']}")
