#!/usr/bin/env python3
"""Query the JLCPCB parts library.

Usage:
  jlc_stock.py search <keyword> [...]   list matching parts (code, MPN, package, stock, library type)
  jlc_stock.py check                    check every LCSC number in parts.py, exit 1 if stock is too low
  jlc_stock.py pcba                     read "PCBA Type" from jlcpcb.com/partdetail/... for every assembled
                                        LCSC number (both module variants); marks "Standard Only" parts
                                        (Standard PCBA needed), exit 1 if a part cannot be assembled
"""

import json
import re
import sys
import urllib.request
from pathlib import Path

API = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"
MIN_STOCK = 10  # 5 boards plus spare


def query(keyword: str, size: int = 15) -> list[dict]:
    """Search the JLCPCB parts library."""
    body = json.dumps({"keyword": keyword, "currentPage": 1, "pageSize": size}).encode()
    req = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    return (data.get("data") or {}).get("componentPageInfo", {}).get("list") or []


def fmt(item: dict) -> str:
    """One tab-separated result line."""
    return "\t".join(str(x) for x in (
        item.get("componentCode"), item.get("componentModelEn"), item.get("componentSpecificationEn"),
        item.get("stockCount"), item.get("componentLibraryType"), item.get("describe", "")[:70]))


def check() -> int:
    """Stock check for every LCSC number of parts.py (both module variants)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from scripts.parts import MODULE_VARIANTS, PARTS

    failed = 0
    codes = {p.lcsc for p in PARTS if p.lcsc}
    codes |= {v[1] for v in MODULE_VARIANTS.values()}
    for code in sorted(codes):
        hits = [i for i in query(code, 5) if i.get("componentCode") == code]
        if not hits:
            print(f"{code}\tNOT FOUND")
            failed += 1
            continue
        print(fmt(hits[0]))
        if (hits[0].get("stockCount") or 0) < MIN_STOCK:
            failed += 1
    print(f"{failed} problem(s)")
    return 1 if failed else 0


def pcba_type(item: dict) -> tuple[str, str]:
    """PCBA type as shown on the part detail page, plus the page URL.

    The page states "Economic and Standard" or "Standard Only" (then also "X-ray Inspection: Required"), and
    embeds componentProductType (0 = Economic and Standard, 2 = Standard Only, checked on 02.12.2026 with
    C5366877 / C5736265 / C6553337). The page text wins; the number is only a cross-check.
    """
    url = "https://jlcpcb.com/partdetail/" + item["urlSuffix"]
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        page = resp.read().decode("utf-8", "ignore")
    texts = sorted(set(re.findall(r"Economic and Standard|Standard Only|Economic Only", page)))
    code = re.search(r'componentProductType\\?"\s*:\s*(\d+)', page)
    label = " / ".join(texts) or "?"
    if code:
        label += f" (componentProductType {code.group(1)})"
    return label, url


def pcba() -> int:
    """PCBA type (Economic / Standard) of every assembled part."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from scripts.parts import ASSEMBLED, MODULE_VARIANTS, parts_variant

    # both module variants: the MINI-1U is only in the -ext-antenna BOM
    ext = [p for v in MODULE_VARIANTS for p in parts_variant(v) if p.ref == "U1"]
    ASSEMBLED = ASSEMBLED + [p for p in ext if p.lcsc not in {a.lcsc for a in ASSEMBLED}]
    failed = 0
    for code in sorted({p.lcsc for p in ASSEMBLED}):
        refs = ",".join(p.ref for p in ASSEMBLED if p.lcsc == code)
        hits = [i for i in query(code, 5) if i.get("componentCode") == code]
        if not hits:
            print(f"{code}\t{refs}\tNOT FOUND")
            failed += 1
            continue
        label, url = pcba_type(hits[0])
        ok = label.startswith(("Economic and Standard", "Standard Only"))
        failed += 0 if ok else 1
        econ = label.startswith("Economic and Standard")
        print(f"{code}\t{refs}\t{hits[0].get('componentModelEn')}\t{hits[0].get('componentLibraryType')}"
              f"\t{label}\t{'ok' if econ else 'STANDARD PCBA ONLY' if ok else 'NOT ASSEMBLABLE'}\t{url}")
    print(f"{failed} part(s) not assemblable at JLCPCB")
    return 1 if failed else 0


def main() -> int:
    """Command line entry point."""
    if len(sys.argv) >= 2 and sys.argv[1] == "check":
        return check()
    if len(sys.argv) >= 2 and sys.argv[1] == "pcba":
        return pcba()
    if len(sys.argv) >= 3 and sys.argv[1] == "search":
        for kw in sys.argv[2:]:
            print(f"## {kw}")
            for item in query(kw):
                print(fmt(item))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
