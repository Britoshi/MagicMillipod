"""where does the -65 V on the unpowered motor input come from? argv: tree mm [step-limit us] [extra opts]"""
import sys; sys.dont_write_bytecode=True
tree,mm,tm=sys.argv[1:4]; ex=" ".join(sys.argv[4:])
sys.path.insert(0,f"SCRATCH/simwire/{tree}/b6/tests/sim")
import run_sim as rs
nl=rs.load_netlist(); rs.FR_WIRE_MM=float(mm); keep=[]
sim0=rs.simulate
class Stop(Exception): pass
def spy(nl_,title,w,an,**k):
    if title!="row 18: S9 in J7, nothing else": 
        raise rs.SimError("skipped")
    p=an.split(); p[4]=f"{float(tm)*1e-6:g}" if float(tm) else p[4]; an=" ".join(p); k["opts"]=k["opts"]+" "+ex
    s=sim0(nl_,title,w,an,**k); keep.append(s); raise Stop
rs.simulate=spy
try: rs.run_all(nl,only=["9"])
except Stop: pass
s=keep[0]; t=s.t(); lab=f"{tree} {mm}mm tmax{tm}us {ex}"
v=s.net("VIN_PROT"); 
print(lab,f"VIN_PROT {min(v):.4g}..{max(v):.4g}, points {len(t)}")
k0=next((k for k in range(len(t)) if abs(v[k])>0.5),None)
if k0:
    for n in ("VIN_PROT","VIN_SETUP_F","SRC_S","GATE_S","VCAP_S","5V","+5V","V5","UV_12V","PGND_UV","PGND_FR","UV_IN_F"):
        try: y=s.net(n)
        except Exception: continue
        print(f"  {n:12}",[f"{t[j]*1e6:.4f}us {y[j]:.4g}" for j in range(max(0,k0-3),k0+4)])
