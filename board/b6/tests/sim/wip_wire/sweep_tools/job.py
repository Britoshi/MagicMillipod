"""job.py <tree: old|work> <out.json> <circuits or module:function> [CONST=value ...] : one run in one process."""
import sys, json, os, time
sys.dont_write_bytecode = True
tree, out, circ = sys.argv[1:4]
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{S}/{tree}/b6/tests/sim")
import run_sim as rs
for a in sys.argv[4:]:
    k, v = a.split("=", 1)
    setattr(rs, k, float(v))
t = time.time()
R = rs.run_all(rs.load_netlist(), only=circ.split(","))
rows = [{k: r[k] for k in ("id", "status", "sim", "unit", "why", "note", "quantity", "limit")} for r in R.rows]
json.dump(dict(rows=rows, secs=time.time() - t, retries=rs.RETRY_LOG), open(out, "w"))
print(out, {s: sum(1 for r in rows if r["status"] == s) for s in ("PASS", "INFO", "FAIL", "ERROR")}, f"{time.time()-t:.0f}s")
