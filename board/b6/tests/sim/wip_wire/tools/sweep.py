"""sweep.py <tag> <mm,mm,...> <circ,circ,...>: each (length, circuit) in its own process, ncpu-2 at a time."""
import sys, os, subprocess
from concurrent.futures import ThreadPoolExecutor
S=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tag, mms, cs = sys.argv[1:4]
def go(j):
    mm,c=j; out=f"{S}/runs/{tag}_{mm}_c{c}.json"
    p=subprocess.run([sys.executable,"-I",f"{S}/tools/job.py",os.environ.get("TREE","work"),out,c,f"FR_WIRE_MM={mm}"],capture_output=True,text=True)
    line=(p.stdout+p.stderr).strip().splitlines()[-1:]; open(f"{S}/runs/{tag}.log","a").write(f"{mm} c{c} {line}\n")
# slow circuits first
jobs=sorted(((m,c) for m in mms.split(",") for c in cs.split(",")), key=lambda j:{"9":0,"6":1,"7":2}.get(j[1],3))
with ThreadPoolExecutor(os.cpu_count()-2) as ex: list(ex.map(go,jobs))
open(f"{S}/runs/{tag}.log","a").write("done\n")
