# LM74502 OV window, SNOSDE5A table 6.5: VOVR 1.165/1.25/1.333, VOVF 1.063/1.143/1.222, I(OV) <=110 nA
tol=0.001+25e-6*35   # 0.1% + 25 ppm/K over 35 K
def win(name,Rt,Rb):
    kmin=1+Rt*(1-tol)/(Rb*(1+tol)); knom=1+Rt/Rb; kmax=1+Rt*(1+tol)/(Rb*(1-tol))
    leak=110e-9*Rt  # leakage raises the input voltage needed? OV pin sinks leakage -> pin lower -> trip needs higher Vin
    print(f"{name}: Rt={Rt/1e3:.1f}k Rb={Rb/1e3:.2f}k k={knom:.3f} ({kmin:.3f}..{kmax:.3f}) I_div@12V={12/(Rt+Rb)*1e6:.0f}uA leak err<={leak*1000:.1f}mV")
    print(f"   trip rising  min {1.165*kmin:.2f}  typ {1.25*knom:.2f}  max {1.333*kmax+leak:.2f} V")
    print(f"   release fall min {1.063*kmin:.2f}  typ {1.143*knom:.2f}  max {1.222*kmax+leak:.2f} V")
    print(f"   Rth={Rt*Rb/(Rt+Rb)/1e3:.2f}k  tau with 10nF = {Rt*Rb/(Rt+Rb)*10e-9*1e6:.0f} us")
win("SETUP",100e3,10e3)
win("UV",110e3,10e3)
win("UV alt 113k",113e3,10e3)
win("FRIDGE",243e3,10e3)
