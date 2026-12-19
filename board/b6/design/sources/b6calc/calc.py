import math
# IPC-2221 external layer: I = 0.048 * dT^0.44 * A^0.725, A in mil^2
def width_mm(I,dT,oz):
    A=(I/(0.048*dT**0.44))**(1/0.725)
    t=1.378*oz  # mil
    return A/t*0.0254
for I in (2.5,4,8,13.5):
    print(f"I={I:5.1f} A  dT=20C: 1oz {width_mm(I,20,1):5.2f} mm  2oz {width_mm(I,20,2):5.2f} mm | dT=10C: 1oz {width_mm(I,10,1):5.2f} 2oz {width_mm(I,10,2):5.2f}")

# MOSFET CSD18532KCS: Rds max 4.2 mOhm @10V 25C; x1.03 for 8.3 V drive; normalized curve (Fig 3-8, 10 V)
curve=[(25,1.0),(50,1.15),(75,1.33),(100,1.5),(125,1.72),(150,1.95),(175,2.2)]
def k(T):
    for (t0,k0),(t1,k1) in zip(curve,curve[1:]):
        if t0<=T<=t1: return k0+(k1-k0)*(T-t0)/(t1-t0)
    return curve[-1][1]
R25=4.2e-3*1.03
def tj(I,Psw,Ta,Rth):
    T=Ta+20
    for _ in range(50):
        P=I*I*R25*k(T)+Psw; T=Ta+Rth*P
    return T,P,I*I*R25*k(T)
# switching: t_on 35 ns + t_off 55 ns, V = 12.24 + 0.6
V=12.84; tsw=90e-9
print()
for f in (1e3,2e3,4e3,25e3):
    Psw=0.5*V*8*tsw*f
    for Ta in (50,60):
        T0,P0,Pc=tj(8,Psw,Ta,65)
        T1,P1,_=tj(8,Psw,Ta,0.6+0.5+20)
        print(f"f={f/1e3:5.1f} kHz Ta={Ta}: Psw={Psw*1e3:6.1f} mW Pcond={Pc*1e3:4.0f} mW  no HS: Tj={T0:5.1f} C (P={P0:.3f} W) | 20C/W clip HS: Tj={T1:5.1f} C")
# protection FETs (DC, no switching)
for Ta in (50,60):
    T,P,_=tj(8,0,Ta,65); print(f"protection FET at 8 A DC, Ta={Ta}: Tj={T:.1f} C P={P:.3f} W")
    T,P,_=tj(13.5,0,Ta,65); print(f"protection/switch FET at 13.5 A DC (supply OCP), Ta={Ta}: Tj={T:.1f} C P={P:.3f} W")
# freewheel (lead L 5 uH, V loop 12.6 V)
L=5e-6; tdec=L*8/12.6
for f in (1e3,2e3,4e3,25e3):
    Iavg=0.5*8*tdec*f; Irms=8*math.sqrt(tdec*f/3)
    print(f"f={f/1e3:5.1f} kHz freewheel tdecay={tdec*1e6:.2f} us Iavg={Iavg*1e3:.0f} mA Irms={Irms:.2f} A P_D4~{Iavg*0.6*1e3:.0f} mW")
# duty step
for f in (1e3,2e3,4e3,25e3):
    top=round(16e6/f)-1; print(f"f={f/1e3} kHz TOP={top} steps={top+1} step={1/16e6*1e9:.1f} ns  first step={100/(top+1):.3f} %")
