"""row-by-row: old_c*.json against the new tree at a length. argv: rel-threshold file..."""
import json,sys,glob
S="SCRATCH/simwire/"
sys.path.insert(0,S+"old/b6/tests/sim"); sys.dont_write_bytecode=True
import run_sim as rs
th=float(sys.argv[1]); old={}
for f in glob.glob(S+"runs/old_c*.json"):
    for r in json.load(open(f))["rows"]: old[r["id"]]=r
n=m=0; newids=[]; seen=set()
for f in sys.argv[2:]:
    for r in json.load(open(f))["rows"]:
        seen.add(r["id"]); o=old.get(r["id"])
        if o is None: newids.append(r["id"]); continue
        n+=1; a,b=o["sim"],r["sim"]
        if o["status"]!=r["status"]: print("STATUS",r["id"],o["status"],"->",r["status"])
        if a is None or b is None: 
            if a!=b: print("NONE",r["id"],a,b)
            continue
        d=abs(b-a); rel=d/max(abs(a),1e-30)
        if d and rel>th: m+=1; print(f"{r['id']:7} {r['status']} {rs.fmt(a,r['unit']):>11} -> {rs.fmt(b,r['unit']):>11} ({rel*100:.2g}%) limit {r['limit']and r['limit'][:2]} {r['quantity'][:100]}")
print(f"{n} rows compared, {m} moved by more than {th*100:g}%; new rows: {newids}")
