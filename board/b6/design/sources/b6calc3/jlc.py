# usage: python3 jlc.py "keyword" [n]   -> JLCPCB/LCSC parts search (C number, model, package, stock, price, library type)
import json, sys, subprocess
kw = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
body = json.dumps({"keyword": kw, "currentPage": 1, "pageSize": n})
out = subprocess.run(["curl","-s","-m","40","-A","Mozilla/5.0","-H","Content-Type: application/json","-X","POST",
    "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList","-d",body],capture_output=True,text=True).stdout
d = json.loads(out)
lst = ((d.get("data") or {}).get("componentPageInfo") or {}).get("list") or []
print(f"[{kw}] {len(lst)} hits")
for c in lst:
    code = c.get("componentCode"); model = c.get("componentModelEn"); pk = c.get("componentSpecificationEn")
    pr = c.get("componentPrices") or []
    p10 = next((p["productPrice"] for p in pr if p["startNumber"] <= 10 <= (p["endNumber"] if p["endNumber"]>0 else 1e9)), None)
    print(f"  {code:10s} {str(model)[:34]:34s} {str(pk)[:16]:16s} stock {c.get('stockCount')!s:>7s} lib {c.get('componentLibraryType')!s:8s} $@10 {p10}  | {str(c.get('erpComponentName') or c.get('describe'))[:60]}")
