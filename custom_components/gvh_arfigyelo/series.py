"""Combine dated snapshots and HA observations without writing to Recorder."""
import csv
import gzip
import json
from datetime import date
from pathlib import Path

from .prices import amount


def _csv(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        head = src.readline()
        src.seek(0)
        yield from csv.DictReader(src, delimiter=";" if ";" in head else ",")


def read_dashboard(folder, watches):
    series = {}
    warnings = []
    skipped = 0
    for entry_id, pid, chain, title, active in watches:
        series[chain, pid] = dict(id=entry_id, pid=pid, chain=chain, name=title.removeprefix(chain + " · "),
                                  active=active, kind="gvh", points={})

    def add_price(row, source):
        item = series.get((row["chain"], row["product_id"]))
        if item is None:
            return
        day = date.fromisoformat(row["date"]).isoformat()
        lo, hi = amount(row["min_huf"]), amount(row["max_huf"])
        if not 0 <= lo <= hi:
            raise ValueError("Invalid price range")
        item["points"][day] = [day, float(lo), float(hi), source]
        if source == "HA":
            item["name"] = row["product"]

    with gzip.open(Path(__file__).with_name("snapshots.json.gz"), "rt", encoding="utf-8") as f:
        baseline = json.load(f)
    for (chain, pid), item in series.items():
        for point in baseline.get(chain, {}).get(pid, []):
            item["points"][point[0]] = point
    sources = [(p, "CSV") for p in sorted((folder / "prices").glob("????-??-??.csv"))]
    sources += [(folder / (item["id"] + ".csv"), "HA") for item in series.values()]
    for path, source in sources:
        if not path.is_file():
            continue
        try:
            for row in _csv(path):
                add_price(row, source)
        except (OSError, ValueError, KeyError, TypeError, csv.Error):
            warnings.append(path.name)

    purchases = {}
    for filename in ("purchase_history.csv", "kifli.csv"):
        path = folder / filename
        if not path.is_file():
            continue
        try:
            for row in _csv(path):
                try:
                    if filename == "kifli.csv":
                        chain, pid = "Kifli", row["product_id"].strip()
                        unit = row["unit"].strip()
                        if not pid or not unit:
                            raise ValueError("Missing ID or unit")
                    else:
                        chain, pid, unit = row["chain"], "", ""
                        if chain not in ("Rossmann", "Lidl") or row["check"] != "OK":
                            raise ValueError("Review receipt")
                    if row["currency"].upper().strip() not in ("HUF", "FT"):
                        raise ValueError("Unsupported currency")
                    name = row["item"].strip()
                    day = date.fromisoformat(row["date"][:10]).isoformat()
                    qty, total = amount(row["qty"]), amount(row["line_amount"])
                    if not name or qty <= 0 or total <= 0:
                        raise ValueError("Incomplete or reversed line")
                    unit_price = float(round(total / qty, 4))
                    key = (chain, pid or name.casefold(), unit)
                    item = purchases.setdefault(key, dict(
                        id=f"p{len(purchases)}", name=name, chain=chain, pid=pid,
                        kind="paid", unit=unit, points={}, active=True))
                    p = item["points"].setdefault(day, [day, unit_price, unit_price, "CSV"])
                    p[1], p[2] = min(p[1], unit_price), max(p[2], unit_price)
                except (KeyError, ValueError, TypeError, AttributeError):
                    skipped += 1
        except (OSError, ValueError, csv.Error):
            warnings.append(filename)
    result = list(series.values()) + list(purchases.values())
    for item in result:
        item["points"] = sorted(item["points"].values())
    return {"items": result, "warnings": warnings, "skipped": skipped}
