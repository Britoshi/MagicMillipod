import sys; sys.dont_write_bytecode=True
sys.path.insert(0,"SCRATCH/simwire/new/b6/tests/sim")
import run_sim as rs
ng=rs.NgSpice.get()
deck=["* gnd pin test",".subckt T a gnd","R1 a gnd 1k",".ends T","V1 in 0 DC 10","X1 in mid T","R2 mid 0 1k",".op"]
def show(tag):
    v=ng.run(deck); print(tag,"V(mid) =",v["mid"][0],"(5 V if the subcircuit's gnd pin is connected, 0 V if it is ignored)")
show("as run_sim.py runs it now:")
ng._cmd("set no_auto_gnd"); show("with 'set no_auto_gnd':  ")
