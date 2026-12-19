import sys; sys.dont_write_bytecode=True
sys.path.insert(0,"SCRATCH/simwire/work/b6/tests/sim")
import run_sim as rs, math
for mm in (155,232.5,400):
    w=rs.fr_wire(mm); g,r=w[("U7","OUTB")],w[("NT2","1")]
    L=g[0]+r[0]; print(mm, f"L {L*1e9:.1f} nH (go {g[0]*1e9:.1f} ret {r[0]*1e9:.1f}), R go {g[1]*1e3:.1f} ret {r[1]*1e3:.1f} sum {(g[1]+r[1])*1e3:.1f} mOhm, Z {math.sqrt(L/3.57e-9):.2f} ohm, f {1/(2*math.pi*math.sqrt(L*3.57e-9))/1e6:.2f} MHz")
# cross-check L by filament integration (strips cut in 60 filaments each, uniform current): L' = mu0/2pi * [2 ln GMD12 - ln g1 - ln g2]
def xs(w,c,n=200): return [c+w*((k+.5)/n-.5) for k in range(n)]
a,b=xs(.4,0),xs(1.0,2.2)
gm=sum(math.log(abs(x-y)) for x in a for y in b)/len(a)/len(b)
def self_(w): return math.log(w)-1.5   # exact ln GMD of a zero-thickness strip
for nm,g1,g2 in (("zero-thickness",self_(.4),self_(1.0)),("with t",math.log(.2235*.435),math.log(.2235*1.035))):
    print(nm, f"L' {0.2*(2*gm-g1-g2):.4f} nH/mm -> 155 mm {0.2*155*(2*gm-g1-g2):.1f} nH")
# end effect of a finite pair: Neumann, rectangular loop l x d
l,d=155.,2.2; g1,g2=.2235*.435,.2235*1.035
self_l=lambda g: 0.2*l*(math.log(2*l/g)-1); M=0.2*l*(math.log(l/d+math.sqrt(1+(l/d)**2))-math.sqrt(1+(d/l)**2)+d/l)
print("finite-length pair (partial inductances) 155 mm:", round(self_l(g1)+self_l(g2)-2*M,1),"nH; link alone (self partial)", round(self_l(g2),1),"nH")
