import json,csv,math,re
# run from the session folder: python3 -I b6/order/price.py  (rewrites parts_to_buy.csv, prints the sums)
M="b6/order/"
facts=json.load(open("b6/kicad/fab/out/board_facts.json"))
fps={f["ref"]:f for f in facts["footprints"]}
jlc=json.load(open(M+"jlc_parts.json"))
bom=list(csv.DictReader(open("b6/kicad/fab/out/magicmillipod_b6-bom.csv")))
def nat(r):
    m=re.match(r"([A-Z]+)(\d+)",r);return(m.group(1),int(m.group(2)))
rows=[]
def row(group,refs,what,value,pn,per,unit,status,source,notes="",n=6,spare=None,charged=None):
    six=per*n
    buy=spare if spare is not None else (six+max(1,math.ceil(six*0.2)) if unit<0.5 else six+1)
    rows.append(dict(group=group,refs=refs,what=what,value=value,pn=pn,per=per,six=six,buy=buy,unit=unit,cost=(charged if charged is not None else six)*unit,status=status,source=source,notes=notes))

def tier(c,q):
    for p in jlc[c]["componentPrices"]:
        if p["startNumber"]<=q and (p["endNumber"]<0 or q<=p["endNumber"]): return p["productPrice"]
    raise SystemExit("no tier "+c)
def smd(n):
    out=[]
    for b in bom:
        c=b["JLCPCB Part #"];v=jlc[c];q=int(b["Quantity"])*n
        ch=max(q+(v["lossNumber"] or 0),v["leastPatchNumber"] or 0)
        out.append((b,c,v,q,ch,tier(c,ch)))
    return out
ASSEMBLED=10   # safe case: 6 of 10 is not confirmed to be orderable
for b,c,v,q,ch,u in smd(ASSEMBLED):
    q6=q
    row("1 JLCPCB fits (SMD, top side)",b["Designator"],b["Comment"],b["Footprint"],c,int(b["Quantity"]),u,"JLCPCB buys and fits","https://jlcpcb.com/partdetail/%s (parts search 2026-12-21: stock %s, %s)"%(c,v["stockCount"],"Basic" if v["componentLibraryType"]=="base" else "Extended"),
        "for %d assembled boards: charged %d pieces (attrition/minimum rule NOT CONFIRMED)"%(ASSEMBLED,ch),spare=ch,charged=ch)
row("1 JLCPCB fits (SMD, top side)","(bare board)","PCB 150 x 100 mm, 2 layers, 1.6 mm, 1 oz","lead-free HASL","upload magicmillipod_b6-fab.zip",1,3.00,"NOT CONFIRMED price","allowance; no published price for this size","10 boards is the order quantity; $30 allowance for the 10",spare=10,charged=10)

H="2 owner buys and solders"
L="decisions.md 15b (read 2026-12-17)"
def h(refs,what,value,pn,unit,src=L,status="BUY",notes=""):
    rl=[x.strip() for x in refs.split(",")]
    row(H,", ".join(rl),what,value,pn,len(rl),unit,status,src,notes)
h("U3,U5","5 V regulator module","5 V 1.5 A","Murata OKI-78SR-5/1.5-W36-C, LCSC C6134431",10.8787)
h("U4,U6","Level buffer, DIP-14","74AHCT125","TI SN74AHCT125N, LCSC C354152",0.6303)
h("D4,D8","Schottky diode","5 A 60 V","Vishay SB560, LCSC C506560",0.4274)
h("D7","Schottky diode","1 A 40 V","1N5819, LCSC C145202",0.1434)
h("D9,D10,D11,D12,D13,D14,D15","Signal diode","DO-35","1N4148, LCSC C917479 (sold in 20s)",0.0321)
h("D5,D6","Small Schottky","BAT85","LCSC C5334431",0.3117)
h("LED1,LED2,LED3","3 mm LED","green / violet or blue / warm white","LCSC C99771 (one listing; colours NOT CONFIRMED)",0.0326)
h("F1","Resettable fuse","3 A hold","Bourns MF-R300, LCSC C208487",0.2848)
h("F3,F4","Resettable fuse","1.85 A hold","Bourns MF-R185, LCSC C208484",0.1424)
h("XF2","ATO fuse holder","PCB","Keystone 3557-2, Digi-Key MX 36-3557-2-ND",0.989)
row(H,"F2 (in XF2)","Blade fuse","ATOF 10 A","Littelfuse 0287010.PXCN, LCSC C142683",1,0.1432,"BUY (rating confirm on the bench)",L)
h("C15,C16,C17","Electrolytic","1000 uF 35 V","Panasonic EEU-FR1V102, LCSC C128518",0.6516)
h("C22","Electrolytic low-ESR","220 uF 50 V","Nichicon UHE1H221MPD, Digi-Key MX 493-1609-ND",0.46)
h("C4","Electrolytic","100 uF 35 V","LCSC C88754",0.0626)
h("C5,C7,C34","Electrolytic","22 uF 50 V","LCSC C432364",0.0509)
h("C6","Electrolytic (not low-ESR)","470 uF 16 V","LCSC C432444",0.0885)
h("C8","Electrolytic (not low-ESR)","220 uF 16 V","LCSC C88757",0.074)
for refs,val in (("R11,R32,R34","4.7k"),("R24,R25,R26","330 ohm"),("R31,R33","10k"),("R42","1k")):
    h(refs,"Axial resistor 1 % 0.25 W",val,"LCSC C172967 price used for every value",0.0171)
h("J1","DC jack SETUP","5.5 x 2.1 mm","Same Sky PJ-063AH, Digi-Key MX 2161208",1.466)
h("J2,J3","DC jack, 10 A","pin size OPEN","GlobTek JACK-C-PC-10A-RA(R) or JACK-L, Digi-Key MX",3.186,status="CHECK plug, then BUY")
h("J7","DC jack UV OUT","2.5 mm pin","GlobTek JACK-L-PC-10A-RA(R), Digi-Key MX",3.186)
h("J12","DC jack FRIDGE OUT","3.5 x 1.35 mm","Same Sky PJ-031DH, Digi-Key MX",0.678)
h("J10","Screw terminal 2-way","5.08 mm","Phoenix 1715721",0.955)
h("J8","JST XH 2-pin","","B2B-XH-A, LCSC C158012",0.0376)
h("J4","Pluggable header 4-pin","3.81 mm","Wurth 691322310004, Digi-Key MX",0.631)
h("J5,J6","Pluggable header 3-pin","3.81 mm","Wurth 691322310003, Digi-Key MX",0.513)
h("J11","Pluggable header 2-pin","3.81 mm","Wurth 691322310002, Digi-Key MX",0.316)
h("J13","Male header 1x10 (underside)","2.54 mm","LCSC C57369",0.0735)
h("J14,J15,J16,J17,J18","Male header 1x8 (underside)","2.54 mm","LCSC C5156616",0.0445)
h("J19","Male header 2x18 (underside)","2.54 mm","LCSC C168945",0.212)
h("SW1,SW3,SW4","Tactile button","6 mm","Omron B3F-1000, LCSC C93157",0.0997)
h("SW2","DIP switch 4","","Wurth 418117270904, Digi-Key MX",1.127)
h("U2","Sound board with amplifier","16 MB","Adafruit 2217",29.95,"https://www.adafruit.com/product/2217 (2026-12-21: 22 in stock; $26.96 at 10)")
tht={r for r,f in fps.items() if f["through_hole"] and not f["exclude_from_pos"] and not f["dnp"]}
got={x.strip() for r in rows if r["group"]==H for x in r["refs"].split(",") if not x.strip().startswith("F2")}
assert got==tht,(sorted(tht-got),sorted(got-tht))
def extra(refs,what,value,pn,per,unit,src,status="BUY",notes="",group="3 sockets and plugs (owner)"):
    row(group,refs,what,value,pn,per,unit,status,src,notes)
extra("for U4, U6","DIP-14 socket","","Assmann A 14-LC-TT",2,0.471,L)
extra("for U2","Female header 1x14","2.54 mm","Wurth 61301411821",2,0.80,L,"CHECK price","price from an aggregator listing, NOT CONFIRMED")
extra("plug J4","Screw plug 4-pin","3.81 mm","Wurth 691361300004",1,1.996,L)
extra("plugs J5, J6","Screw plug 3-pin","3.81 mm","Wurth 691361300003",2,1.573,L)
extra("plug J11","Screw plug 2-pin","3.81 mm","Wurth 691361300002",1,1.160,L)
HW="4 hardware"
extra("H5-H8","Standoff M2.5 x 11 mm female-female, NYLON","4 per board","Wurth 970110155",4,1.854,"https://www.digikey.com.mx/en/products/detail/w%C3%BCrth-elektronik/970110155/9488700 (2026-12-21, price at 10; 2010 in stock)","BUY","",group=HW)
extra("H5-H8","Screw M2.5 pan head, nylon suggested","5 mm","any",8,0.10,"allowance","BUY","price NOT CONFIRMED",group=HW)
extra("H9, H10, H12","Standoff M3 x 11 mm (3 per board; H11 stays bare)","steel","Wurth 970110321",3,0.320,L,group=HW)
extra("H9, H10, H12","Screw M3 pan head","","LCSC C357395 / C357543 (MOQ 100)",6,0.0025,L,notes="MOQ 100: a few cents more in practice",group=HW)
cols=["item","group","references","what it is","value / rating","part number","per board","for 6","to buy (with spares; JLCPCB rows: pieces charged)","unit USD","USD for 6","status","source of the price","notes"]
rows.sort(key=lambda r:r["group"])
with open("b6/order/parts_to_buy.csv","w",newline="") as f:
    w=csv.writer(f);w.writerow(cols)
    for i,r in enumerate(rows,1):
        w.writerow([i,r["group"],r["refs"],r["what"],r["value"],r["pn"],r["per"],r["six"],r["buy"],"%.4f"%r["unit"],"%.2f"%r["cost"],r["status"],r["source"],r["notes"]])
tot=lambda f:sum(r["cost"] for r in rows if f(r))
parts=tot(lambda r:r["group"].startswith("1") and r["refs"]!="(bare board)")
pcb=30.0
ext=sum(1 for b in bom if jlc[b["JLCPCB Part #"]]["componentLibraryType"]!="base")
joints=204
def asm(n):
    s=smd(n)
    return dict(parts=sum(ch*u for *_,ch,u in s),setup=8.18,stencil=1.53,ext=ext*3.07,joints=joints*n*(0.016+0.0016))
a=asm(6); a10=asm(10)
hand=tot(lambda r:r["group"]==H and r["refs"]!="U2"); u2=tot(lambda r:r["refs"]=="U2")
sock=tot(lambda r:r["group"].startswith("3")); hw=tot(lambda r:r["group"]==HW)
total=pcb+sum(a10.values())+hand+u2+sock+hw
spare=sum((r["buy"]-r["six"])*r["unit"] for r in rows if not r["group"].startswith("1"))
print("ext",ext,"basic",len(bom)-ext)
for k,v in (("pcb",pcb),*a10.items(),("hand",hand),("u2",u2),("sock",sock),("hw",hw),("total",total),("per",total/6),("no_u2",total-u2),("spare",spare),("alt6",total-sum(a10.values())+sum(a.values())),("asm10",sum(a10.values())),("asm6",sum(a.values())),("delta10",sum(a10.values())-sum(a.values()))): print(k,round(v,2))
