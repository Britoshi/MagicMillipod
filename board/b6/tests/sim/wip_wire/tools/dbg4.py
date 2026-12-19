"""diagnosis only: which element or option decides whether the stiff-driver run starts"""
import sys, time; sys.dont_write_bytecode=True
sys.path.insert(0,"SCRATCH/simwire/new/b6/tests/sim")
import run_sim as rs
nl=rs.load_netlist(); case,var=sys.argv[1:3]; P=rs.OPTS_POWER; o=P+" "; st="0.5n"
para=rs.para_fr(); ip={"U7":"roh=0.225 rol=0.15"}; sc={"R14":0.8}; vdd=8.4; pre=""
base=rs.fr_wire()
if var=="cshunt0.1p": o+="cshunt=1e-13 "
if var=="cshunt1p": o+="cshunt=1e-12 "
if var=="cshunt10p": o+="cshunt=1e-11 "
if var=="itl500": o=o.replace("itl4=100","itl4=500")
if var=="reltol3": o+="reltol=3e-3 "
if var=="gmin": o+="gmin=1e-10 "
if var=="maxord2trapstep": o+="maxord=2 trtol=1 "
if var=="opts_tnom": o+="noopiter "
if var=="nopara": para={}
if var=="noD8": para={k:v for k,v in para.items() if k[0]!="D8"}
if var=="noC23": para={k:v for k,v in para.items() if k[0]!="C23"}
if var=="noret": w0=dict(base); w0.pop(("NT2","1")); rs.fr_wire=lambda mm=None: w0
if var=="nogo": w0=dict(base); w0.pop(("U7","OUTB")); rs.fr_wire=lambda mm=None: w0
if var=="nowire": rs.FR_WIRE_MM=0
if var=="roh5": ip={"U7":"rol=0.15"}
if var=="rol.5": ip={"U7":"roh=0.225"}
if var=="vdd7.6": vdd=7.6
if var=="r14full": sc={}
t=time.time()
try:
    s=rs.simulate(nl,"p",rs.switch_world(nl,"FR",rs.I_FR,rs.pwm(4,per=1.0),vdd,rs.L_LEAD_FR),f".tran {st} 5u 0 2n",tstop=5e-6,temp=60.0,para=para,opts=o,iparams=ip,scale=sc,nodeset=rs.op_guess("FR"))
    tt,pads,die,outb=rs.fr_gate(s)
    print(var,"OK",f"{time.time()-t:.0f}s pads {min(pads):.4f}..{max(pads):.4f} die {min(die):.4f}..{max(die):.4f} outb {min(outb):.4f}..{max(outb):.4f}",flush=True)
except Exception as e: print(var,"FAILED",str(e)[:130],flush=True)
