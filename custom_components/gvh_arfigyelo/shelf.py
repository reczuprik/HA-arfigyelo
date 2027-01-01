"""One forgiving search over today's shop prices: part words, no accents, small typos, label shorthand."""
from __future__ import annotations
from difflib import SequenceMatcher
import hashlib
import re
from .prices import folded

# Shorthand on shop labels and receipts.
SHORT = {"csn": "csont nelkul", "szel": "szeletelt", "karajszel": "karaj szeletelt", "vf": "vakuumcsomagolt",
         "vg": "vedogazas", "ftkg": "kg"}
PER_GROUP, GROUP_LIMIT = 5, 8


def words(text):
    s = re.sub(r"\bft\s*/\s*kg\b", " ", folded(text))
    return [w for part in re.findall(r"[a-z0-9]+", s) for w in SHORT.get(part, part).split()]


def pin_key(chain, pid):
    return "p_" + hashlib.sha256(f"{chain}|{pid}".encode()).hexdigest()[:12]


def _word(want, have, joined):
    """4 whole word, 3 start of a word, 2 inside a word, 1 one small typo, 0 not there."""
    if want in have:
        return 4
    if any(w.startswith(want) for w in have):
        return 3
    if len(want) < 4:
        return 0
    if want in joined:
        return 2
    for w in have:
        # The same first letter and about the same length: "karja" finds "karaj", "sajt" never finds "vajas".
        if w[0] == want[0] and any(SequenceMatcher(None, want, w[:n]).ratio() >= .8
                                   for n in (len(want) - 1, len(want), len(want) + 1)):
            return 1
    return 0


def score(query, quote):
    name = words(quote["name"])
    category = words(quote.get("category", ""))
    joined = "".join(name)
    total, typo = 0, False
    for want in query:
        hit = _word(want, name, joined) * 2 or _word(want, category, "".join(category))
        if not hit:
            return 0, False
        total += hit
        typo = typo or _word(want, name, joined) == 1
    return total, typo


def search(quotes, text, shops):
    """Grouped by the price database's own category, the best group first. Only your shops are listed."""
    query = words(text[:80])
    if not query or len("".join(query)) < 2:
        return {"groups": [], "elsewhere": 0, "more": 0}
    scored = [(*score(query, q), q) for q in quotes]
    # A typo match is only worth showing when nothing matches properly.
    sure = [(s, q) for s, typo, q in scored if s and not typo]
    hits = sure or [(s, q) for s, _, q in scored if s]
    elsewhere = sum(q["chain"] not in shops for _, q in hits)
    groups = {}
    for s, q in sorted((h for h in hits if h[1]["chain"] in shops),
                       key=lambda h: (-h[0], h[1]["high"] / h[1]["size"], h[1]["name"])):
        groups.setdefault(q.get("category") or "Egyéb", []).append((s, q))
    ordered = sorted(groups.items(), key=lambda g: (-g[1][0][0], -len(g[1]), g[0]))
    result, shown = [], 0
    for category, found in ordered[:GROUP_LIMIT]:
        items = [dict(key=pin_key(q["chain"], q["pid"]), chain=q["chain"], pid=q["pid"], name=q["name"],
                      unit=q["unit"], size=q["size"], price=q["high"], unit_price=round(q["high"] / q["size"], 2))
                 for _, q in found[:PER_GROUP]]
        shown += len(items)
        result.append({"category": category, "items": items})
    return {"groups": result, "elsewhere": elsewhere, "more": sum(map(len, groups.values())) - shown}
