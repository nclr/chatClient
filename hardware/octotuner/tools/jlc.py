#!/usr/bin/env python3
"""Query JLCPCB's official SMT assembly parts catalogue (live stock, price, library type).

usage:
  jlc.py KEYWORD [KEYWORD...]      # human-readable table, 15 hits per keyword
  jlc.py -n 40 KEYWORD             # more hits
  jlc.py --json KEYWORD            # raw JSON records (one list per keyword)
  jlc.py --instock KEYWORD         # hide zero-stock rows

Columns: C-number | MPN | manufacturer | package | library (base = Basic, expand = Extended;
pref=True means "Preferred Extended", no feeder fee) | stock | unit price (USD, qty 1) |
not-buyable reason | description | datasheet URL.
C99xxxxxxx codes with manufacturer "JLCPCB Assembly" are private consigned-part placeholders,
NOT orderable catalogue parts.
"""
import sys, json, urllib.request
URL = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"

def search(kw, n=15):
    body = json.dumps({"keyword": kw, "currentPage": 1, "pageSize": n}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    info = (d.get("data") or {}).get("componentPageInfo") or {}
    return info.get("total", 0), info.get("list") or []

def main(argv):
    n, as_json, instock, kws = 15, False, False, []
    it = iter(argv)
    for a in it:
        if a == "-n": n = int(next(it))
        elif a == "--json": as_json = True
        elif a == "--instock": instock = True
        else: kws.append(a)
    if not kws:
        print(__doc__); return 1
    for kw in kws:
        try:
            total, lst = search(kw, n)
        except Exception as e:
            print(f"== {kw}: ERROR {e}"); continue
        if instock: lst = [c for c in lst if (c.get("stockCount") or 0) > 0]
        if as_json:
            print(json.dumps(lst)); continue
        print(f"== {kw}: total={total}")
        for c in lst:
            p = c.get("componentPrices") or []
            price = p[0]["productPrice"] if p else None
            print(" | ".join(str(x) for x in [
                c.get("componentCode"), c.get("componentModelEn"), c.get("componentBrandEn"),
                c.get("componentSpecificationEn"),
                f"{c.get('componentLibraryType')} pref={c.get('preferredComponentFlag')}",
                f"stock={c.get('stockCount')}", f"${price}", c.get("noBuyReason") or "-",
                (c.get("describe") or "")[:110], c.get("dataManualUrl") or "-"]))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
