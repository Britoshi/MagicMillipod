import sys; sys.dont_write_bytecode=True
sys.path.insert(0,"SCRATCH/simwire/new_v5/b6/tests/sim")
import run_sim as rs, math
nl=rs.load_netlist(); M=float(sys.argv[1])*1e-9; mm=float(sys.argv[2]); rs.FR_WIRE_MM=mm
Lg=rs.fr_wire()[("U7","OUTB")][0]; k=M/math.sqrt(10e-9*Lg); out=[]
for d in (0,1):
    name,vdd,ip,sc=rs.GATE_DRIVERS[d]
    w=rs.both_world(nl,rs.pwm(320),vdd); w.lines.append(f"KMAG LP_Q5_S LF_U7_OUTB {k:.6g}")
    try:
        s=rs.simulate(nl,"m",w,".tran 1n 30u 0 1n",tstop=30e-6,temp=60.0,para={**rs.para_uv(),**rs.para_fr()},opts=rs.OPTS_WIRE,scale=sc,iparams=ip,nodeset={**rs.op_guess("UV"),**rs.op_guess("FR")},sense=[("Q5","D")])
        t,pins,die,nets,outb=rs.fr_gate(s); i=s.isense("Q5","D"); di=max(abs((i[j]-i[j-1])/(t[j]-t[j-1])) for j in range(1,len(t)) if t[j]>1e-6 and t[j]-t[j-1]>2e-10)
        out.append(f"drv{d}: die {max(die):.3f} pins {max(pins):.3f} (max dI5/dt {di*1e-9:.2f} A/ns)")
    except Exception as e: out.append("FAILED "+str(e)[:60])
print(f"M {M*1e9:+6.1f} nH, {mm:g} mm (k {k:+.3f}):"," | ".join(out),flush=True)
