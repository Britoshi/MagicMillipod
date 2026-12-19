# usage: python3 lcsc.py C123 C456 ...  -> LCSC detail endpoint: model, package, stock, price at 10
import json, sys, subprocess
for c in sys.argv[1:]:
    out = subprocess.run(["curl","-s","-m","40","-A","Mozilla/5.0",f"https://wmsc.lcsc.com/ftps/wm/product/detail?productCode={c}"],capture_output=True,text=True).stdout
    try:
        r = (json.loads(out).get("result") or {})
    except Exception as e:
        print(c, "ERR", out[:100]); continue
    if not r: print(c, "no result"); continue
    pl = r.get("productPriceList") or []
    p10 = None
    for p in pl:
        if p.get("ladder",0) <= 10: p10 = p.get("usdPrice") or p.get("productPrice")
    if p10 is None and pl: p10 = f"{pl[0].get('usdPrice') or pl[0].get('productPrice')} (from {pl[0].get('ladder')})"
    print(f"{c:10s} {str(r.get('productModel'))[:30]:30s} {str(r.get('brandNameEn'))[:14]:14s} {str(r.get('encapStandard'))[:14]:14s} stock {r.get('stockNumber')!s:>7s}  $@10 {p10}  min {r.get('minBuyNumber')}  | {str(r.get('productDescEn') or r.get('productIntroEn'))[:70]}")
