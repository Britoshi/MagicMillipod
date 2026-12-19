"""dbg3.py <case> <variant>: does this start get through? The circuit is the same in every variant."""
import sys, time; sys.dont_write_bytecode=True
sys.path.insert(0,"SCRATCH/simwire/new/b6/tests/sim")
import run_sim as rs
nl=rs.load_netlist(); case,var=sys.argv[1:3]
P=rs.OPTS_POWER
V={"power":(P+" ","0.5n"),"tstep2n":(P+" ","2n"),"tstep0.1n":(P+" ","0.1n"),"tstep10n":(P+" ","10n"),
   "signal":(rs.OPTS_SIGNAL+" ","0.5n"),"trap":("itl4=100 abstol=1e-5 vntol=1e-5 ","0.5n"),"abs1e-4":("method=gear itl4=100 abstol=1e-4 vntol=1e-5 ","0.5n"),
   "chgtol":(P+" chgtol=1e-12 ","0.5n"),"gear2n4":("method=gear itl4=100 abstol=1e-4 vntol=1e-4 ","2n"),"noguess":(P+" ","0.5n")}
o,st=V[var]; t=time.time()
try:
    if case.startswith("p"):
        n=int(case[1:]); name,vdd,ip,sc=rs.GATE_DRIVERS[1]; stop=2e-6+n*rs.COUNT+3e-6
        s=rs.simulate(nl,"p",rs.switch_world(nl,"FR",rs.I_FR,rs.pwm(n,per=1.0),vdd,rs.L_LEAD_FR),f".tran {st} {stop:.6g} 0 2n",tstop=stop,temp=60.0,para=rs.para_fr(),opts=o,iparams=ip,scale=sc,nodeset=None if var=="noguess" else rs.op_guess("FR"))
    else:
        k=int(case[1:]); name,vdd,ip,sc=rs.GATE_DRIVERS[k]
        para={**rs.para_uv(),**rs.para_fr(),("U7","GND"):5e-9}
        s=rs.simulate(nl,"u",rs.both_world(nl,rs.pwm(320),vdd),f".tran {st} 24u 0 2n",tstop=24e-6,temp=60.0,para=para,opts=o,scale=sc,iparams={**(ip or {}),"NT1":"l=1n"},nodeset=None if var=="noguess" else {**rs.op_guess("UV"),**rs.op_guess("FR")},sense=[("Q5","D")])
    tt,pads,die,outb=rs.fr_gate(s)
    g=min(a-b for a,b in zip(s.net("GATE_FR"),s.net("SRC_FR")))
    print(case,var,"OK",f"{time.time()-t:.0f}s pads {min(pads):.4f}..{max(pads):.4f} die {min(die):.4f}..{max(die):.4f} outb {min(outb):.4f}..{max(outb):.4f} U10 gate {g:.2f}",flush=True)
except rs.SimError as e: print(case,var,"FAILED",str(e)[:120],flush=True)
