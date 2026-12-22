# Price of the small test order. Run from the session folder: python3 -I b6/order/price_test.py
# Writes b6/order/PRICE_TEST.md only. Does not import price.py (running it rewrites parts_to_buy.csv).
import json,csv,re

# Bare boards, JLCPCB's on-line calculator (cart.jlcpcb.com/quote), read 2026-12-22 by the main agent: 150 x 100 mm, 2 layers,
# 1.6 mm, 1 oz, green, lead-free HASL, 2-day build. 5 pcs: engineering $4.00 + finish $1.40 + board $7.30. 10 pcs: $4.00 + $1.80 + $14.50.
PCB5=12.70   # USD for 5 bare boards; None = NOT CONFIRMED
PCB10=20.30  # USD for 10 bare boards (PRICE_6 had allowed $30)

M="b6/order/"
jlc=json.load(open(M+"jlc_parts.json"))
bom=list(csv.DictReader(open("b6/kicad/fab/out/magicmillipod_b6-bom.csv")))
buy=list(csv.DictReader(open(M+"parts_to_buy.csv")))
# fees and rates, same values as price.py
SETUP,STENCIL,EXTFEE,JOINTS,RATE=8.18,1.53,3.07,204,0.016+0.0016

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
EXT=sum(1 for b in bom if jlc[b["JLCPCB Part #"]]["componentLibraryType"]!="base")
def asm(n):   # n = boards assembled
    return dict(setup=SETUP,stencil=STENCIL,ext=EXT*EXTFEE,joints=JOINTS*n*RATE,smd=sum(ch*u for *_,ch,u in smd(n)))

def pack(r):
    m=re.search(r"(?:sold in |MOQ )(\d+)"," ".join((r["part number"],r["notes"],r["source of the price"])))
    return int(m.group(1)) if m else 1
def parts(n,packs=True):   # everything the owner buys, for n boards
    s=dict(hand=0.0,u2=0.0,sock=0.0,hw=0.0);packed=[]
    for r in buy:
        g=r["group"][0]
        if g=="1": continue
        need=int(r["per board"])*n
        p=pack(r) if packs else 1
        got=-(-need//p)*p
        if p>1: packed.append((r,need,got))
        k="u2" if r["references"]=="U2" else {"2":"hand","3":"sock","4":"hw"}[g]
        s[k]+=got*float(r["unit USD"])
    return s,packed

# cross-check against PRICE_6.md
a10,a6=asm(10),asm(6);p6=parts(6,packs=False)[0]
checks=[("setup",a10["setup"],8.18),("stencil",a10["stencil"],1.53),("extended fees",a10["ext"],39.91),("joints, 10 assembled",a10["joints"],35.90),
        ("SMD parts, 10 assembled",a10["smd"],104.84),("assembly + SMD, 10 assembled",sum(a10.values()),190.37),("assembly + SMD, 6 assembled",sum(a6.values()),139.73),
        ("hand parts for 6",p6["hand"],277.27),("sound boards for 6",p6["u2"],179.70),("sockets and plugs for 6",p6["sock"],53.06),("standoffs and screws for 6",p6["hw"],55.15)]
bad=[(k,round(v,2),w) for k,v,w in checks if round(v,2)!=w]
OK="all %d match"%len(checks) if not bad else "MISMATCH %s"%bad

a,(p,packed)=asm(2),parts(2)
nob=sum(a.values())+sum(p.values())          # without bare boards
total=nob+(PCB5 or 0)
nou2=total-p["u2"]
money=lambda x:"$%.2f"%x
pcb_txt=money(PCB5) if PCB5 is not None else "NOT CONFIRMED"
plus="" if PCB5 is not None else " plus the bare boards"

# later order for 4 more boards, against all 6 at once (bare boards shown apart)
a4,p4=asm(4),parts(4)[0]
later=sum(a4.values())+sum(p4.values())
s6=sum(parts(6)[0].values())
once6,once10=sum(a6.values())+s6,sum(a10.values())+s6
again=SETUP+STENCIL+EXT*EXTFEE
later5=sum(asm(5).values())+sum(p4.values())   # safe case: 5 assembled, parts for 4

L=[]
w=L.append
w("# Price of the test order: 2 complete boards (USD, prices as read for the 6-board order)\n")
w("Shipping, import duty and sales tax are **not included** (none guessed). Made by `price_test.py`.\n")
w("## Total: %s%s, %s per board%s\n"%(money(total),plus,money(total/2),"" if PCB5 is not None else " before bare boards"))
w("Without the sound boards: %s%s (%s per board).\n"%(money(nou2),plus,money(nou2/2)))
w("The order: 5 bare boards, 2 of them assembled by JLCPCB (Economic, its minimum is 2), and the owner-soldered parts for 2.\n")
w("| What | USD | How sure |\n|---|---|---|")
for row in (
 ("Bare PCB: 5 boards",pcb_txt,"JLCPCB's on-line calculator, 2026-12-22 (2-day build)" if PCB5 is not None else "**NOT CONFIRMED**: to be read from JLCPCB's calculator"),
 ("Assembly setup",money(a["setup"]),"as PRICE_6"),
 ("Stencil",money(a["stencil"]),"as PRICE_6"),
 ("Extended-part fee, %d x $%.2f"%(EXT,EXTFEE),money(a["ext"]),"as PRICE_6"),
 ("Joints, %d per board x 2 x $%.4f"%(JOINTS,RATE),money(a["joints"]),"as PRICE_6; JLCPCB's joint count NOT CONFIRMED"),
 ("SMD parts for 2 (%d lines), with attrition / minimum pieces"%len(bom),money(a["smd"]),"price tier at the pieces charged; how JLCPCB charges attrition NOT CONFIRMED"),
 ("Hand-soldered parts for 2",money(p["hand"]),"unit prices, see below"),
 ("Sound board (U2), 2 pieces",money(p["u2"]),"unit price"),
 ("Sockets and screw plugs",money(p["sock"]),"1x14 header price NOT CONFIRMED"),
 ("Standoffs and screws",money(p["hw"]),"M2.5 screw price NOT CONFIRMED; nylon standoff is the price at 10, 8 needed"),
 ("**Total**","**%s%s**"%(money(total),plus),"**%s without the sound boards%s**"%(money(nou2),plus))):
    w("| %s | %s | %s |"%row)
w("\nCharged as a pack or minimum order:\n")
for r,need,got in packed:
    w("- %s (%s): %d needed, %d charged, %s"%(r["what it is"],r["references"],need,got,money(got*float(r["unit USD"]))))
w("\nThe other unit prices are the ones read for the 6-board order; 1 or 2 pieces can cost somewhat more. No spares are included.")
w("\n**Not in the total:** the Mega, speaker, power supplies, leads, case and tools; full list in PRICE_6.md, \"Not in the total\".")
w("\n## NOT CONFIRMED\n")
w("- %s the attrition / minimum rule; the joint count; whether the two per-joint rates stack."%("The price of 5 bare boards;" if PCB5 is None else "Also:"))
w("- Prices of the 1x14 header and M2.5 screws; the standoff price below 10 pieces; small-quantity prices of the other parts.")
w("- LED colours (one listing) and the J2 / J3 plug size (check before buying).")
w("- Stock is as read on 2026-12-21 and was not read again.")
w("\n## Test now and 4 more later, or all 6 at once\n")
w("Assumed (not read from any file): the later order is again 5 bare boards with **4 assembled**. Whether JLCPCB lets you assemble 4 of 5 (or 6 of 10) is NOT CONFIRMED. Packs are rounded up in each order separately; leftovers from the first are ignored.\n")
w("All figures below are **without bare boards**.\n")
w("| Plan | USD |\n|---|---|")
w("| Test order now (2 boards) | %s |"%money(nob))
w("| Later order (4 boards) | %s |"%money(later))
w("| **Both together** | **%s** |"%money(nob+later))
w("| Safe case: later order with 5 assembled (parts for 4), if 4 is not offered | %s |"%money(later5))
w("| Both together, safe case | %s |"%money(nob+later5))
w("| All 6 at once, 6 assembled | %s |"%money(once6))
w("| All 6 at once, 10 assembled (PRICE_6's safe case) | %s |"%money(once10))
w("\n- Splitting costs %s more than 6 assembled at once (%s if the later order must assemble 5). Setup, stencil and extended-part fees are paid twice (%s again); the rest is attrition, price tiers and packs."%(money(nob+later-once6),money(nob+later5-once6),money(again)))
w("- Against PRICE_6's safe case (10 assembled) splitting is %s %s, only because 6 boards are assembled and not 10."%(money(abs(nob+later-once10)),"less" if nob+later<once10 else "more"))
both=("2 x "+money(PCB5)) if PCB5 is not None else "two 5-board prices, NOT CONFIRMED"
w("- Bare boards on top: split = %s = %s; all at once = one 10-board price, %s (JLCPCB's calculator, 2026-12-22; PRICE_6 had allowed $30). Shipping is likely paid twice when split (assumed; not priced)."%(both,money(2*PCB5),money(PCB10)))
w("- **With bare boards, if JLCPCB lets you assemble only some of the boards (4 of 5, 6 of 10):** split %s, all 6 at once %s: the split costs %s more."%(money(nob+later+2*PCB5),money(once6+PCB10),money(nob+later+2*PCB5-once6-PCB10)))
w("- **With bare boards, if every board must be assembled (5 of 5, 10 of 10):** split %s, all 6 at once %s: the split costs %s more."%(money(nob+later5+2*PCB5),money(once10+PCB10),money(nob+later5+2*PCB5-once10-PCB10)))
w("- Which case applies shows only after the board files are uploaded to JLCPCB (checked 2026-12-22: the assembly options say to upload the Gerber files first). Shipping is extra each time: the calculator showed about $26 for bare boards alone, to its default address; the hand-soldered parts come from other sellers with their own shipping.")
w("- If the test finds a fault in the board, the split saves most of a full 6-board order; if it finds none, it costs the amount above plus a second shipping.")
w("- The all-at-once figures include the pack rounding, so they differ by under $1 from PRICE_6 (about $735 and $785.55, both with its $30 bare-board allowance).")
w("\n## Check\n")
w("The same code, run for 6 boards (10 or 6 assembled, pack rounding off), against PRICE_6.md: %s (SMD parts for 10 assembled: %s)."%(OK,money(a10["smd"])))
open(M+"PRICE_TEST.md","w").write("\n".join(L)+"\n")
print("total",round(total,2),"no_u2",round(nou2,2),"per",round(total/2,2),{k:round(v,2) for k,v in {**a,**p}.items()})
print("later",round(later,2),"both",round(nob+later,2),"once6",round(once6,2),"once10",round(once10,2))
print("check:",OK)
