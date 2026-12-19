import math
# CSD18536KCS, SLPS532C: Rds max 1.6 mOhm @10V 25C; Fig 4-7 ~ +2-3% at 8 V gate -> 1.65 mOhm; Fig 4-8 normalized (10 V)
curve=[(25,1.0),(50,1.1),(75,1.22),(100,1.38),(125,1.55),(150,1.73),(175,1.9)]
def k(T):
    for (t0,k0),(t1,k1) in zip(curve,curve[1:]):
        if t0<=T<=t1: return k0+(k1-k0)*(T-t0)/(t1-t0)
    return curve[-1][1]
R25=1.65e-3; Rja=62.0
def tj(I,Psw,Ta,Rth=Rja):
    T=Ta+10
    for _ in range(100):
        Pc=I*I*R25*k(T); T=Ta+Rth*(Pc+Psw)
    return T,Pc
# gate drive: VDD 8.4 V; UCC27524A ROH max 7.5, ROL max 1.0; RG ext 10; RG int max 1.4; plateau ~2.6 V at 8 A
Vdd=8.4; Vpl=2.6; Qsw=15e-9
Ion=(Vdd-Vpl)/(7.5+10+1.4); Ioff=Vpl/(1.0+10+1.4)
ton=Qsw/Ion; toff=Qsw/Ioff
print(f"gate: Ion={Ion:.2f} A Ioff={Ioff:.2f} A  t_on={ton*1e9:.0f} ns t_off={toff*1e9:.0f} ns")
V=12.24+0.6
for f in (1e3,2e3,4e3,25e3):
    Esw=0.5*V*8*(ton+toff); Psw=Esw*f + 0.5*2.5e-9*V*V*f
    Pg=92e-9*Vdd*f
    for Ta in (50,60):
        T,Pc=tj(8,Psw,Ta)
        print(f"f={f/1e3:5.1f} kHz Ta={Ta}: Esw={Esw*1e6:.2f} uJ Psw={Psw*1e3:6.1f} mW Pcond={Pc*1e3:5.1f} mW Tj={T:5.1f} C | gate-drive power {Pg*1e3:.1f} mW")
for I in (8,13.5):
    for Ta in (50,60):
        T,Pc=tj(I,0,Ta); print(f"DC {I} A Ta={Ta}: P={Pc:.3f} W Tj={T:.1f} C")
# CSD18532KCS at SETUP/FRIDGE currents for comparison
# fridge 1 A, setup 1.73 A
for I in (1.0,1.73,2.04):
    P=I*I*R25*1.1; print(f"{I} A: P={P*1e3:.1f} mW")
# switch with 25 kHz at 13.5 A near 100% duty with switching
T,Pc=tj(13.5,0.5*V*13.5*(ton+toff)*25e3,60); print("13.5 A, 25 kHz, Ta 60:",round(T,1))
# OKI/budget
Vin_min=8.55-3.0*0.05-1.73*2*1.65e-3*1.1-0.05
print("VIN_PROT min at 1.73 A (MF-R300 Rmax 0.05):",round(Vin_min,2))
