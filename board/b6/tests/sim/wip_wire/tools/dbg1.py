import sys; sys.dont_write_bytecode=True
sys.path.insert(0,"SCRATCH/simwire/new/b6/tests/sim")
import run_sim as rs
nl=rs.load_netlist()
which=sys.argv[1]
if which=="ov":
    for mm in (0.0,232.5):
        rs.FR_WIRE_MM=mm
        for ll in (2e-6,5e-6):
            r=rs.pwm_run(nl,"FR",rs.I_FR,0.5,60.0,{"q":70.,"qin":62.,"d":62.},n_per=4,n_avg=2,fine=True,lead_l=ll)
            s=r["s"]; t=r["t"]; o=s._get("xu10.o"); k=max(range(len(t)),key=lambda k:o[k])
            ov=[a-b for a,b in zip(s.net("OV_FR"),s.net("PGND_FR"))]
            kk=max(range(len(t)),key=lambda k:ov[k])
            g=[a-b for a,b in zip(s.net("GATE_FR"),s.net("SRC_FR"))]
            print(mm,ll,"o max",o[k],"at",t[k],"o start",o[0],"ov max",ov[kk],"at",t[kk],"ov0",ov[0],"| GATE-SRC min",min(g),"PGND_FR range",min(s.net("PGND_FR")),max(s.net("PGND_FR")))
            print("   around:",[(f"{t[j]*1e9:.1f}ns",round(o[j],4),round(ov[j],5)) for j in range(max(0,k-4),k+5)])
if which=="uv":
    rs.FR_WIRE_MM=232.5
    para={**rs.para_uv(),**rs.para_fr(),("U7","GND"):5e-9}
    s=rs.simulate(nl,"uv",rs.both_world(nl,rs.pwm(320),7.6),".tran 1n 45u 0 2n",tstop=45e-6,temp=60.0,para=para,opts=rs.OPTS_POWER,nodeset={**rs.op_guess("UV"),**rs.op_guess("FR")},sense=[("Q5","D"),("U7","OUTA"),("U7","GND")])
    t,pads,die,outb=rs.fr_gate(s); gnd=s._get("l_u7_gnd"); ia=s.isense("U7","OUTA"); q5=s.net("UV_GATE")
    for nm,y in (("pads",pads),("die",die),("outb",outb),("u7gnd",gnd),("iOUTA",ia),("UV_GATE",q5),("PGND_UV",s.net("PGND_UV")),("PGND_FR",s.net("PGND_FR")),("FR_24V",s.net("FR_24V")),("FR_SW",s.net("FR_SW")),("UV_12V",s.net("UV_12V"))):
        print(f"{nm:8} min {min(y):.5g} max {max(y):.5g} first {y[0]:.5g} last {y[-1]:.5g}", "argmax t", t[max(range(len(t)),key=lambda k:y[k])])
