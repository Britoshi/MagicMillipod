import sys; sys.dont_write_bytecode=True
sys.path.insert(0,"SCRATCH/simwire/new/b6/tests/sim")
import run_sim as rs, json
nl=rs.load_netlist(); d,cs,tm,mm,ls,meth=sys.argv[1:7]; d=int(d); rs.FR_WIRE_MM=float(mm); ls=float(ls)
name,vdd,ip,sc=rs.GATE_DRIVERS[d]; t0=2e-6; stop=2.4e-6
para={("Q8","S"):ls,("D8","K"):5e-9,("C23","1"):5e-9} if ls>0 else {("D8","K"):5e-9,("C23","1"):5e-9}
o=rs.OPTS_POWER if meth=="gear" else "itl4=100 abstol=1e-5 vntol=1e-5"
lab=f"drv{d} cs{cs} tmax{tm}ns {mm}mm Ls{ls*1e9:g}nH {meth}"
try:
    s=rs.simulate(nl,"p",rs.switch_world(nl,"FR",rs.I_FR,rs.pwm(4,per=1.0),vdd,rs.L_LEAD_FR),f".tran 0.1n {stop:.6g} 0 {tm}n",tstop=stop,temp=60.0,para=para,opts=o+f" cshunt={cs} ",iparams=ip,scale=sc,nodeset=rs.op_guess("FR"),sense=[("Q8","D")])
except Exception as e: print(lab,"FAILED",str(e)[:100]); sys.exit()
t=s.t(); g=s.net("FR_GATE"); pg=s.net("PGND_FR"); sp=s._get("l_q8_s") if ls>0 else pg; gi=s._get("mq8#gate"); dr=s.net("FR_SW"); idr=s.isense("Q8","D"); r24=s.net("FR_24V")
net=[a-b for a,b in zip(g,pg)]; pin=[a-b for a,b in zip(g,sp)]; die=[a-b for a,b in zip(gi,sp)]; vl=[a-b for a,b in zip(sp,pg)]
w=[k for k in range(len(t)) if t[k]>=t0]
f=lambda y:f"{min(y[k] for k in w):7.2f}..{max(y[k] for k in w):6.2f}"
# frequency of the net-level ring 60-150 ns after the edge
m=[k for k in w if 60e-9<t[k]-t0<150e-9]; av=sum(net[k]-die[k] for k in m)/len(m); z=[t[k] for k in m if (net[k]-die[k]-av)*(net[k-1]-die[k-1]-av)<0]
fr=(len(z)-1)/2/(z[-1]-z[0])/1e6 if len(z)>2 else 0
print(lab,"| net",f(net),"| pins",f(pin),"| die",f(die),"| source L",f(vl),"| PGND_FR",f(pg),"| iD",f(idr),f"| ring {fr:.0f} MHz",flush=True)
if len(sys.argv)>7:
    last=-1
    for k in w:
        x=(t[k]-t0)*1e9
        if x-last>=float(sys.argv[7]) and x<150: last=x; print(f"{x:7.2f} net {net[k]:7.2f} pin {pin[k]:6.2f} die {die[k]:6.2f} vL {vl[k]:7.2f} pg {pg[k]:6.2f} VDS {dr[k]-sp[k]:6.2f} iD {idr[k]:6.2f} f24-pg {r24[k]-pg[k]:6.2f}")
