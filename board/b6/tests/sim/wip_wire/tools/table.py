import json,sys
S="SCRATCH/simwire/"; sys.path.insert(0,S+"old/b6/tests/sim"); sys.dont_write_bytecode=True
import run_sim as rs
ids="5.03 5.04 5.06 5.07 5.10 5.13 5.14 5.14n 5.15 5.16 5.17 5.18 5.19 5.20 5.21 5.22 5.23 5.24 5.25 5.26 5.27 6.41 6.42 6.46 6.47 6.50 6.51 6.55 6.57 7.06 7.07 7.08 9.31c 9.31d 9.38c 9.38d 9.NT2 9.NT2p 9.41t 9.41u".split()
D={}
for mm in ("0","155","232.5","400"):
    for f in (f"n2_{mm}_c5",f"n2_{mm}_c6",f"n2_{mm}_c7",f"n3_{mm}_c9"):
        for r in json.load(open(S+f"runs/{f}.json"))["rows"]: D.setdefault(r["id"],{})[mm]=r
old={r["id"]:r for c in range(10) for r in json.load(open(S+f"runs/old_c{c}.json"))["rows"]}
for i in ids:
    if i not in D: print(i,"absent"); continue
    r=D[i]["232.5"]; print(f"{i:6}|{rs.fmt(old[i]['sim'],r['unit']) if i in old else '-':>10}|"+"|".join(f"{rs.fmt(D[i][m]['sim'],r['unit']):>10}" for m in ("0","155","232.5","400")),"|",r["status"],(r["limit"] or ["no limit",""])[:2],"|",r["quantity"][:105])
tot={m:{} for m in ("0","155","232.5","400")}
for i,d in D.items():
    for m,r in d.items(): tot[m][r["status"]]=tot[m].get(r["status"],0)+1
print("circuits 5,6,7,9:",tot)
