import math, cmath
# Square-wave load 0/8 A at duty D through UV OUT; supply via cable (R,L) in parallel with local bulk (C, ESR, ESL)
def run(f, D=0.5, Ipk=8.0, Lc=1.0e-6, Rc=0.042, C=2000e-6, esr=0.0075, esl=5e-9, N=400):
    Icap2=0; Isup2=0
    for n in range(1,N+1):
        a = 2*Ipk/(n*math.pi)*math.sin(n*math.pi*D)   # amplitude of nth harmonic
        if a==0: continue
        w=2*math.pi*n*f
        Zc=esr+1j*w*esl+1/(1j*w*C); Zs=Rc+1j*w*Lc
        ic=a*abs(Zs/(Zs+Zc)); is_=a*abs(Zc/(Zs+Zc))
        Icap2+=ic*ic/2; Isup2+=is_*is_/2
    return math.sqrt(Icap2), math.sqrt(Isup2), Ipk*math.sqrt(D*(1-D))
for f in (1e3,2e3,4e3,25e3):
    ic,is_,tot=run(f)
    print(f"f={f/1e3:5.1f} kHz D=0.5: total AC {tot:.2f} A rms -> bulk caps {ic:.2f} A rms, supply cable {is_:.2f} A rms")
print("f0 cable-L/bulk =", 1/(2*math.pi*math.sqrt(1e-6*2000e-6)), "Hz")
# fridge: 1 A square, bulk 220uF esr 0.1
for f in (25e3,):
    ic,is_,tot=run(f,Ipk=1.0,C=220e-6,esr=0.1,Lc=1e-6,Rc=0.1)
    print(f"fridge f={f/1e3} kHz: AC {tot:.2f} A rms -> cap {ic:.2f} A rms, cable {is_:.2f}")
