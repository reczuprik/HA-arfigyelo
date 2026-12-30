"""Shared parser for GVH's daily XLSX. No third-party imports."""
from __future__ import annotations

import csv
import os
import re
import tempfile
import unicodedata
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

BASE = "https://cdnarfigyeloprodweu.azureedge.net/excel/"
URL = BASE + "arfigyelo_napi_termekadatok.xlsx"
ARCHIVE = BASE + "arfigyelo_20250313_napi_termekadatok.xlsx"
MAX_BYTES = 16 * 1024 * 1024
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
HEAD = ("Termék azonosító", "Termék név", "Kategória azonosító", "Kategória név",
        "Üzletlánc név", "Egység", "Kiszerelés", "Minimum ár", "Maximum ár",
        "Minimum egységár", "Maximum egységár", "Hány üzletláncban elérhető",
        "Hány boltban elérhető", "Üzletlánc összes boltja")
FIELDS = ("date", "product_id", "product", "category_id", "category", "chain",
          "unit", "size", "min_huf", "max_huf", "min_unit_huf", "max_unit_huf",
          "chains", "shops", "chain_shops")


def folded(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.casefold())
                   if not unicodedata.combining(c))


def amount(value):
    s = str(value).strip().replace(",", ".")
    if len(s) > 32 or not re.fullmatch(r"-?\d+(?:\.\d+)?", s):
        raise ValueError(f"Invalid amount {value!r}")
    return Decimal(s)


def cell(v):
    if isinstance(v, Decimal):
        return format(v.normalize(), "f").replace(".", ",")
    if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + v
    return v


@contextmanager
def csv_output(path, header):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    file = tempfile.NamedTemporaryFile(mode="w", newline="", encoding="utf-8-sig",
                                       dir=path.parent, delete=False)
    try:
        with file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(header)
            yield lambda row: writer.writerow([cell(x) for x in row])
        os.replace(file.name, path)
    finally:
        Path(file.name).unlink(missing_ok=True)


@dataclass(frozen=True, slots=True)
class Offer:
    pid: str
    name: str
    category_id: str
    category: str
    chain: str
    unit: str
    size: Decimal
    low: Decimal
    high: Decimal
    unit_low: Decimal
    unit_high: Decimal
    chains: int
    shops: int
    chain_shops: int

    def matches(self, words):
        label = folded(f"{self.pid} {self.name} {self.category} {self.chain}")
        return all(w in label for w in words)

    def row(self, day):
        return (day, self.pid, self.name, self.category_id, self.category,
                self.chain, self.unit, self.size, self.low, self.high,
                self.unit_low, self.unit_high, self.chains, self.shops, self.chain_shops)


@dataclass(slots=True)
class Catalog:
    day: date
    offers: dict[tuple[str, str], Offer]

    def search(self, query, limit=50):
        words = folded(query).split()
        result = []
        for offer in self.offers.values():
            if offer.matches(words):
                result.append(offer)
                if len(result) >= limit:
                    break
        return result

    def export(self, path):
        with csv_output(path, FIELDS) as write:
            for offer in self.offers.values():
                write(offer.row(self.day))


def _rows(z):
    strings = ["".join(el.itertext()).strip()
               for el in ET.fromstring(z.read("xl/sharedStrings.xml"))]
    with z.open("xl/worksheets/sheet1.xml") as sheet:
        for _, row in ET.iterparse(sheet):
            if row.tag != NS + "row":
                continue
            values = {}
            for c in row.iterfind(NS + "c"):
                col = c.attrib["r"].rstrip("0123456789")
                value = c.findtext(NS + "v", "")
                if c.get("t") == "s":
                    value = strings[int(value)]
                elif c.get("t") == "inlineStr":
                    value = "".join(c.itertext()).strip()
                values[col] = value.strip()
            row.clear()
            yield [values.get(col, "") for col in "ABCDEFGHIJKLMN"]


def parse(data: bytes) -> Catalog:
    if len(data) > MAX_BYTES or not zipfile.is_zipfile(BytesIO(data)):
        raise ValueError("Expected a GVH Excel workbook, at most 16 MiB")
    try:
        with zipfile.ZipFile(BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > 128 * 1024 * 1024:
                raise ValueError("Workbook too large")
            sheet = ET.fromstring(z.read("xl/workbook.xml")).find(".//" + NS + "sheet")
            title = sheet.get("name", "") if sheet is not None else ""
            match = re.search(r"\d{4}-\d{2}-\d{2}$", title)
            if not match:
                raise ValueError("Missing GVH sheet date")
            catalog = Catalog(date.fromisoformat(match[0]), {})
            rows = _rows(z)
            if next(rows, []) != list(HEAD):
                raise ValueError("Unrecognized GVH price columns")
            for n, values in enumerate(rows, 2):
                if not any(values):
                    continue
                try:
                    offer = Offer(*values[:6], *map(amount, values[6:11]), *map(int, values[11:]))
                    key = (offer.pid, offer.chain)
                    if (not all(values[:6]) or not 0 <= offer.low <= offer.high
                            or not 0 <= offer.unit_low <= offer.unit_high
                            or key in catalog.offers):
                        raise ValueError("Invalid or duplicate offer")
                    catalog.offers[key] = offer
                except ValueError as exc:
                    raise ValueError(f"GVH row {n}: {exc}") from exc
            if not catalog.offers:
                raise ValueError("Empty GVH workbook")
            return catalog
    except (KeyError, IndexError, ET.ParseError, zipfile.BadZipFile) as exc:
        raise ValueError("Damaged or unsupported GVH workbook") from exc
