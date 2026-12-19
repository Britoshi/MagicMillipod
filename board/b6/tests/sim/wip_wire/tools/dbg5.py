"""time-step and stray-capacitance convergence of the gate readings: n drv(0/1) cshunt tmax(ns) mm"""
import sys, time; sys.dont_write_bytecode=True
sys.path.insert(0,"SCRATCH/simwire/new/b6/tests/sim")
import run_sim as rs
nl=rs.load_netlist(); n,d,cs,tm,mm=sys.argv[1:6]; n=int(n); d=int(d); rs.FR_WIRE_MM=float(mm)
name,vdd,ip,sc=rs.GATE_DRIVERS[d]; t0=2e-6; te=t0+n*rs.COUNT; stop=te+1.5e-6; t1=time.time()
lab=f"n{n:<3} drv{d} cs{cs:6} tmax{tm:>4}ns {mm:>6}mm"
try:
    s=rs.simulate(nl,"p",rs.switch_world(nl,"FR",rs.I_FR,rs.pwm(n,per=1.0),vdd,rs.L_LEAD_FR),f".tran 0.5n {stop:.6g} 0 {tm}n",tstop=stop,temp=60.0,para=rs.para_fr(),opts=rs.OPTS_POWER+(f" cshunt={cs} " if float(cs) else " "),iparams=ip,scale=sc,nodeset=rs.op_guess("FR"))
    t,pads,die,outb=rs.fr_gate(s)
    kb=next(k for k in range(len(t)) if t[k]>=te and die[k]<=.05)
    k1=max(range(len(t)),key=lambda k:pads[k]); k2=min(range(len(t)),key=lambda k:pads[k])
    print(lab,f"pads {min(pads):7.3f} @{(t[k2]-t0)*1e9:8.1f} {max(pads):7.3f} @{(t[k1]-t0)*1e9:8.1f} | die {min(die):7.3f} {max(die):7.3f} ring {max(die[kb:]):.4f} | outb {min(outb):7.3f} {max(outb)-vdd:7.3f} {time.time()-t1:.0f}s",flush=True)
except Exception as e: print(lab,"FAILED",str(e)[:100],flush=True)
