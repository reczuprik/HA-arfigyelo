"""Local-only import of receipt lines. Do not retain receipt IDs, addresses or payments."""
from __future__ import annotations

import csv
import gzip
import json
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import median

from .prices import amount, folded

UNIT = {"liter": ("l", 1), "l": ("l", 1), "dl": ("l", .1), "cl": ("l", .01),
        "ml": ("l", .001), "kg": ("kg", 1), "dkg": ("kg", .01), "g": ("kg", .001),
        "db": ("db", 1), "m": ("m", 1), "lap": ("lap", 1), "tekercs": ("roll", 1)}
SIZE = re.compile(r"(?<![\d.,])(?:(\d+)\s*[x×*]\s*)?(\d+(?:[.,]\d+)?)\s*(liter|dl|cl|ml|l|kg|dkg|g|db|m|lap|tekercs)\b")


def pack(text):
    """Last declared net content wins, e.g. '2x75 ml - 150 ml'."""
    matches = list(SIZE.finditer(folded(text)))
    if not matches:
        return None
    n, size, label = matches[-1].groups()
    unit, factor = UNIT[label]
    v = int(n or 1) * float(amount(size)) * factor
    if 0 < v <= 100000:
        return unit, round(v, 6)
    return None


def measure(chain, name, size, qty):
    s = folded(name)
    if chain == "Kifli":
        result = pack(size)
    elif chain == "Rossmann":
        result = pack(name.rsplit(" - ", 1)[-1])
    else:
        result = pack(name)
        if not result and (re.search(r"\bkg\b|ledig", s) or (qty % 1 and qty > 0)):
            result = ("kg", 1)
        if not result and re.search(r"\bdb\b", s):
            result = ("db", 1)
        if re.fullmatch("melyalmos tojas 10", s):
            result = ("db", 10)
    if result and result[0] == "db" and "toalettpapir" in s:
        result = ("roll", result[1])
    if result and result[0] == "db" and ("pelenka" in s or "pelenkacsomag" in s):
        # A weight band on a diaper is not its contents.
        return result
    if "pelenka" in s and result and result[0] == "kg":
        return None
    return result


def import_file(path, habits=None):
    report = Counter()
    seen, rejects = set(), set()
    lines = []
    with path.open(encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src, delimiter=";")
        keys = set(reader.fieldnames or [])
        if {"receipt_id", "item", "qty", "paid_ft", "check", "date"} <= keys:
            chain, field = "Rossmann", "receipt_id"
        elif {"Termék", "Dátum", "Tételösszeg", "Mennyiség", "Pénznem", "Ellenőrzés"} <= keys:
            if {"Rendelésazonosító", "Kiszerelés"} <= keys:
                chain, field = "Kifli", "Rendelésazonosító"
            elif {"Nyugtaazonosító", "Egységár"} <= keys:
                chain, field = "Lidl", "Nyugtaazonosító"
            else:
                raise ValueError("unrecognized retailer")
        else:
            raise ValueError("unrecognized receipt columns")
        for r in reader:
            report["lines"] += 1
            rid = r[field]
            seen.add(rid)
            uncertain = False
            try:
                if chain == "Rossmann":
                    day, item, count, value = r["date"], r["item"], r["qty"], r["paid_ft"]
                    ok = r["check"].strip() == "OK"
                else:
                    day, item, count, value = r["Dátum"], r["Termék"], r["Mennyiség"], r["Tételösszeg"]
                    ok = r["Ellenőrzés"].strip() in (("", "OK") if chain == "Lidl" else ("OK",))
                    if r["Pénznem"].strip().upper() not in ("FT", "HUF"):
                        raise ValueError("Not HUF")
                if chain == "Lidl" and not ok:
                    # A receipt-level difference cannot be attributed to individual products.
                    # Retain quantities for cadence only, never shelf prices as paid history.
                    ok = day >= "2022"
                    uncertain = ok
                if not rid or not ok:
                    rejects.add(rid)
                    report["flagged"] += 1
                    continue
                d = date.fromisoformat(day[:10]).isoformat()
                name = item.strip()
                q, paid = amount(count), amount(value)
                if chain == "Lidl" and q == 0 and paid > 0 and paid == amount(r["Egységár"]):
                    q = amount("1")
                    report["recovered"] += 1
                if (q <= 0 or paid <= 0 or not name or
                    re.search(r"visszav\.?dij|szatyor|papirtaska|betetdij|non food|kuponfuzet|katalogus", folded(name))):
                    report["excluded"] += 1
                    continue
                measure_info = measure(chain, name, r.get("Kiszerelés",""),float(q))
                unit, size = measure_info or ("pack", 1)
                pid = r.get("Termékazonosító", "") if chain == "Kifli" else ""
                if uncertain:
                    if habits is not None:
                        habits.append([d,chain,name,unit,size,float(q),0,""])
                    rejects.add(rid)
                    report["timing_only"] += 1
                    continue
                lines.append([d,chain,name,unit,size,float(q),float(paid),pid])
                report["valid"] += 1
                if not measure_info:
                    report["unknown"] += 1
            except (TypeError, AttributeError, ValueError, KeyError):
                report["invalid"] += 1
    report["receipts"], report["held"] = len(seen), len(rejects)
    return chain, lines, dict(report)


def load_receipts(folder, habits=None):
    seed = folder / "personal.json.gz"
    data = {}
    if seed.is_file():
        with gzip.open(seed, "rt", encoding="utf-8") as f:
            data = json.load(f)
    errors = []
    # Each file is a complete export for one retailer. Never append repeated exports.
    for chain in ("Rossmann", "Lidl", "Kifli"):
        path = folder / "imports" / (chain.lower() + ".csv")
        if not path.is_file():
            continue
        try:
            timing = []
            actual, rows, audit = import_file(path, timing)
            if actual != chain or not rows or audit.get("invalid"):
                raise ValueError("Check file")
            data[chain] = {"rows": rows, "audit": audit, "habits": timing}
        except (ValueError, OSError, csv.Error):
            errors.append(path.name)
    if habits is not None:
        habits.extend(r for source in data.values() for r in source.get("habits", []))
    return [r for source in data.values() for r in source["rows"]], {
        k:v["audit"] for k,v in data.items()}, errors


def normalized_history(rows):
    by_key = {}
    for d,chain,name,unit,size,q,paid,_pid in rows:
        key = (chain,name,unit)
        daily = by_key.setdefault(key, {})
        cost = round(paid / (q * size), 4)
        prices = daily.setdefault(d, [d,cost,cost,"CSV"])
        prices[1] = min(prices[1], cost)
        prices[2] = max(prices[2], cost)
    return [dict(id="r"+str(i), name=name, chain=chain, pid="", unit=unit,
                 kind="paid", active=True, points=sorted(values.values()))
            for i,((chain,name,unit),values) in enumerate(
                sorted(by_key.items(),key=lambda x:(-len(x[1]),x[0])))]
