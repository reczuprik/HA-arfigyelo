"""What to buy, where and when. Real repeat purchases in, whole-pack cash prices out."""
from __future__ import annotations
from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import combinations
from math import ceil, exp, floor
import re
from statistics import median
from .prices import folded
from .matching import family, LABELS, NO_AUTO, SLOT
from .purchases import pack
from .generic import FOOD, GROUPS, ITEMS, group_of, habit_level, keep_days, of_offer, of_receipt, quality
from .regulars import CARE, Index, key_for, storable

CHAINS = ("Lidl", "Auchan", "Tesco", "Spar", "Aldi", "Rossmann", "dm", "Kifli")
STOP_COST = 1000      # what one more shop is worth to you, Ft; editable
MISSING = 1500         # a picked item that this set of shops does not have, Ft: worth one more stop
MISS_COST = 300       # never move an item to a shop that is this much dearer, Ft
KIFLI_MIN = 12000
AHEAD_RATE = .88      # buy ahead only at 12% or more under your usual price
AHEAD_SAVE = 300      # and only when it saves at least this much, Ft
KIND = .6             # cheaper than this share of your own good price: probably a simpler kind
CHEAP_SAVE = 100      # fresh things: at least this much, Ft
DEAL = {"one": 1000, "pct": 25, "items": 5, "sum": 2000}   # when a trip is worth a message; editable
FADE = 60             # days; how fast old purchases lose weight
NEED, MAYBE = .30, .15
ORDER = list(GROUPS)


def sized_rows(rows, settings, index=None):
    """Give Lidl lines their pack size: yours first, then a price-checked GVH suggestion."""
    sizes, last, found = settings.get("sizes", {}), {}, {}
    for d, shop, name, unit, size, q, paid, pid in rows:
        if shop == "Lidl" and unit == "pack" and (name not in last or d > last[name][0]):
            last[name] = (d, paid / q)
    for name, (d, price) in last.items():
        if sizes.get(name) and (data := pack(sizes[name])):
            found[name] = (*data, None)
        elif index and (hit := index.lidl_pack(name, price)):
            found[name] = (hit["unit"], hit["size"], hit)
    result = [[*r[:3], *found[r[2]][:2], *r[5:]] if r[1] == "Lidl" and r[3] == "pack" and r[2] in found else r
              for r in rows]
    return result, {k: v[2] for k, v in found.items() if v[2]}


def item_key(shop, name, unit, size, hits):
    hit = hits.get(name) if shop == "Lidl" else None
    # Food is generic with a quality level. Drugstore and baby products stay exact.
    if shop != "Rossmann" and (key := of_receipt(name) or (hit and hit.get("generic"))):
        return key
    key = family(name, unit, size) or (hit and hit.get("key"))
    if key and key.removeprefix("bio_") not in NO_AUTO:
        return key
    return key_for(shop, name)


def chance(days, today):
    """Chance that this is bought in the next two weeks. Recent purchases weigh more.
    Back-tested on one household's receipts: right in 44% of the cases, so it only suggests."""
    rate = sum(exp(-(today - d).days / FADE) for d in days) / FADE
    p = 1 - exp(-14 * rate)
    if len(days) > 1:
        gaps = [(b - a).days for a, b in zip(days, days[1:])]
        if (today - days[-1]).days < .5 * median(gaps):
            p *= .5
    return p


def state_of(days, today, care=False):
    """need = put it on the list, maybe = check at home first, home = leave it out."""
    p = chance(days, today)
    idle = (today - days[-1]).days
    if care or idle < 4 or len(days) < 2:
        return p, "home"
    gap = median((b - a).days for a, b in zip(days, days[1:]))
    if p >= NEED and idle >= .5 * gap:
        return p, "need"
    return p, "maybe" if p >= MAYBE and idle >= .25 * gap else "home"


def standards(rows, today, settings, hits):
    seen, other = defaultdict(lambda: defaultdict(list)), []
    for d, shop, name, unit, size, q, total, pid in rows:
        if 0 <= (today - date.fromisoformat(d)).days < 365:
            key = item_key(shop, name, unit, size, hits)
            if key in ITEMS and {unit, ITEMS[key]["unit"]} == {"kg", "l"}:
                unit = ITEMS[key]["unit"]        # yoghurt, cream: 1 l counts as 1 kg
            seen[key][d].append((size * q, total, shop, name, unit, size))
    for key, days in settings.get("paid", {}).items():
        # A tick teaches a new product too. The receipt of the same purchase, when it arrives, replaces it.
        receipts = [date.fromisoformat(d) for d in seen[key]] if key in seen else []
        for d, (shop, name, unit, size, amount, cost) in days.items():
            when = date.fromisoformat(d)
            if 0 <= (today - when).days < 365 and all(abs((when - r).days) > 3 for r in receipts):
                seen[key][d].append((amount, cost, shop, name, unit, size))
    result = {}
    for key, by_day in seen.items():
        generic = ITEMS.get(key)
        exact = not generic and key not in LABELS
        dates = sorted(by_day)
        lines = [x for d in dates for x in by_day[d]]
        shop, name, unit, size = lines[-1][2:]
        idle = (today - date.fromisoformat(dates[-1])).days
        if len(dates) < (3 if exact else 2) or idle > (120 if exact else 180) or key in settings.get("hidden", []):
            if len(dates) >= 2 and idle <= 180:
                other.append(dict(key=key, name=name, chain=shop, days=len(dates), unit=unit, last=dates[-1],
                                  hidden=key in settings.get("hidden", [])))
            continue
        if generic:
            group, label = generic["group"], generic["hu"]
            units = Counter(x[4] for d in dates[-6:] for x in by_day[d])
            unit = generic["unit"] if units[generic["unit"]] else units.most_common(1)[0][0]
            usable = [x for x in lines if x[4] == unit]
            recent = [x[3] for d in [d for d in dates if any(x[4] == unit for x in by_day[d])][-6:]
                      for x in by_day[d] if x[4] == unit]
            level = settings.get("level", {}).get(key) or habit_level(recent, group, key)
            shop, name, unit, size = usable[-1][2:]
            # Compare with what you paid for this quality, not with a cheaper kind.
            good = lambda x: quality(x[3], group, key)[0] >= level
            # The remembered product must have this quality too. If you never bought that, there is no last price.
            shop, name, unit, size = next((x[2:] for x in reversed(usable) if good(x)), ("", *usable[-1][3:]))
        else:
            label, unit = LABELS[key] if not exact else (name, unit)
            group, level, good = group_of(name + " " + label), 0, lambda x: True
        samples = []
        for d in [d for d in dates if any(x[4] == unit for x in by_day[d])][-6:]:
            day = [x for x in by_day[d] if x[4] == unit]
            day = [x for x in day if good(x)] or day
            quantity = sum(x[0] for x in day)
            if quantity:
                samples.append(dict(day=d, rate=round(sum(x[1] for x in day) / quantity, 4),
                                    quantity=round(quantity, 6),
                                    store=", ".join(sorted({x[2] for x in day}))))
        if not samples:
            continue
        usual = median(s["quantity"] for s in samples)
        usual = ceil(usual) if unit in ("db", "roll", "pack") else round(usual, 6)
        rates = [s["rate"] for s in samples]
        # A tick on the shopping list counts as a purchase until the receipt is imported.
        ticks = [d for d in settings.get("bought", {}).get(key, []) if d <= today.isoformat()]
        when = [date.fromisoformat(d) for d in dates]
        when = sorted(set(when) | {t for d in ticks if all(abs(((t := date.fromisoformat(d)) - w).days) > 3 for w in when)})
        latest = when[-1].isoformat()
        gap = max(1, round(median((b - a).days for a, b in zip(when, when[1:]))))
        stock = settings.get("stock", {}).get(key)
        care = bool(CARE.search(folded(name)))
        p, state = state_of(when, today, care)
        if stock and stock > latest:
            state = "home" if stock > today.isoformat() else "need"
        used = sum(x[0] for d in dates if (today - date.fromisoformat(d)).days <= 180
                   for x in by_day[d] if x[4] == unit)
        result[key] = dict(
            en=generic["en"] if generic else label, group=group, level=level, new=False,
            good=round(sorted(rates)[(len(rates) - 1) // 4], 2),
            key=key, label=label, unit=unit, exact=exact, bought=name, shop=shop, size=size,
            quantity=settings.get("qty", {}).get(key) or usual, usual=usual,
            # A lower recent price matters if regular prices have fallen.
            rate=round(min(median(rates), median(rates[-3:])), 4),
            last_rate=rates[-1], count=len(dates), latest=latest, history=samples, gap=gap,
            chance=round(p, 2), state=state, until=stock if state == "home" and stock and stock > today.isoformat() else None,
            care=care, asked=bool(stock and latest < stock <= today.isoformat()),
            daily=used / 180, keep=keep_days(key) if generic else storable(key, " ".join((label, name))), offers=[], checks=[])
    for key, want in settings.get("added", {}).items():
        if want.get("done"):
            continue
        if key not in result and key in ITEMS:
            g = ITEMS[key]
            result[key] = dict(
                key=key, label=g["hu"], en=g["en"], group=g["group"], unit=g["unit"], exact=False, new=True, good=None,
                level=settings.get("level", {}).get(key) or (2 if g["group"] in FOOD else 1), bought=g["hu"], shop="",
                size=g["amount"], quantity=g["amount"], usual=g["amount"], rate=0, last_rate=0, count=0, latest="",
                history=[], gap=0, chance=1, until=None, care=False, daily=0, keep=0, offers=[], checks=[])
        if key in result:
            result[key].update(state="need", asked=True, until=None, added=True)
            if want.get("qty"):
                result[key]["quantity"] = want["qty"]
    return result, sorted(other, key=lambda x: (-x["days"], x["name"]))


def offers(catalog):
    listings = []
    for o in catalog.offers.values():
        if o.chain not in CHAINS or o.size <= 0 or o.low <= 0 or o.shops < 1:
            continue
        unit = "roll" if o.category == "Toalettpapír" and o.unit == "db" else o.unit
        size = float(o.size)
        if unit in ("ml", "g"):
            unit = "l" if unit == "ml" else "kg"
            size /= 1000
        if unit not in ("l", "kg", "db", "roll", "m"):
            continue
        high, lo = float(o.high), float(o.low)
        if abs(high / float(o.size) - float(o.unit_high)) > max(.1, float(o.unit_high) * .02):
            continue
        s = folded(o.name)
        generic = of_offer(o.name, o.category)
        level, why = quality(o.name, ITEMS[generic]["group"], generic) if generic else (0, "")
        loose = (unit == "kg" and size == 1 and bool(re.search(r"ledig|ft/kg|(?<!\d) kg$", s))
                 and not re.search(r"\d\s*kg|halos|csomag", s))
        listings.append(dict(chain=o.chain, pid=o.pid, name=o.name, unit=unit, size=size, low=lo, high=high,
                             category=o.category, key=family(o.name, unit, size, o.category), loose=loose,
                             generic=generic, level=level, why_level=why, source="GVH", shops=o.shops, all_shops=o.chain_shops))
    return listings


def packs(quote, amount):
    """Whole packs. Being short by up to a quarter of a pack is fine; a second pack would be waste."""
    count = round(amount / quote["size"], 6) if quote["loose"] else max(1, ceil(amount / quote["size"] - .25))
    return count, round(count * quote["size"], 6)


def choice(quote, item):
    target = item["quantity"]
    count, actual = packs(quote, target)
    cost = ceil(count * quote["high"] - 1e-8)
    if quote.get("once") and count > 1:
        cost = ceil(quote["high"] + (count - 1) * quote["shelf"] - 1e-8)      # a coupon is for one pack
    # Compare per unit. A somewhat bigger pack gets used up; beyond that the extra counts as cost.
    base = floor(min(actual, target * (3 if item["keep"] else 1.35)) * item["rate"] + 1e-6)
    return dict(**quote, count=count, actual=actual, cost=cost, reference=base,
                price=round(quote["high"] / quote["size"], 4), saving=base - cost, estimate=False,
                over=actual > target * (3 if item["keep"] else 1.5) + 1e-6,
                rare=bool(quote["all_shops"] and quote["shops"] / quote["all_shops"] < .5))


def remembered(item):
    """No price today: the last price you paid in the shop where you bought it. Never counts as a saving."""
    level, why = quality(item["bought"], item["group"], item["key"]) if item["key"] in ITEMS else (0, "")
    size = item["size"] or 1
    count = round(item["quantity"] / size, 3)
    count = count if item["unit"] == "kg" and size == 1 else max(1, ceil(count - 1e-8))
    actual = round(count * size, 6)
    cost = ceil(actual * item["last_rate"] - 1e-6)
    return dict(chain=item["shop"], pid="", name=item["bought"], unit=item["unit"], size=size, low=None, high=None,
                key=item["key"], loose=False, source="receipt", shops=None, all_shops=None, count=count,
                actual=actual, cost=cost, reference=cost, price=item["last_rate"], saving=0, estimate=True,
                level=level, why_level=why, over=False, rare=False)


def ahead(item, option):
    """Storable product well under your usual price: how much to buy, and what that saves."""
    if not item["keep"] or option["estimate"] or option.get("once") or option["price"] > item["rate"] * AHEAD_RATE:
        return None
    if item["state"] == "home" and item["until"]:
        return None
    amount = max(item["quantity"], item["daily"] * item["keep"])
    quote = {k: option[k] for k in ("size", "loose")}
    count, actual = packs(quote, amount)
    if actual > amount * 1.5 and actual > item["quantity"] * 1.5:
        count = max(1, floor(amount / option["size"]))
        actual = round(count * option["size"], 6)
    if actual > max(item["quantity"], item["daily"] * item["keep"] * 1.5) * 1.5:
        return None
    cost = ceil(count * option["high"] - 1e-8)
    saving = floor(actual * item["rate"]) - cost
    if saving < AHEAD_SAVE:
        return None
    return dict(option, count=count, actual=actual, cost=cost, reference=cost + saving, saving=saving)


def visit_fee(shop, total, settings):
    """Your own number if you set one. Otherwise Kifli's standard one-hour delivery, free above 24,000 Ft."""
    own = settings.get("travel", {}).get(shop)
    if own is not None:
        return own
    return 1399 if shop == "Kifli" and total <= 24000 else 0


def suits(fix, chain, name):
    s = folded(name)
    return (not fix["shop"] or chain == fix["shop"]) and all(w in s for w in folded(fix["words"]).split())


def unpriced(item):
    """You fixed the shop, but there is no price for it: still on the list, with your usual price as a guess."""
    fix = item["fix"]
    cost = ceil(item["quantity"] * item["rate"] - 1e-6)
    return dict(remembered(dict(item, shop=fix["shop"], bought=f"{item['label']} {fix['words']}".strip(),
                                size=item["quantity"], last_rate=item["rate"])), cost=cost, reference=cost, unknown=True)


def best_offers(item):
    """Cheapest acceptable offer per shop, plus the remembered price in the shop you use."""
    table = {}
    if fix := item["fix"]:
        for o in sorted(item["offers"], key=lambda o: (o["over"], o["rare"])):
            table.setdefault(o["chain"], o)
        if item["shop"] in CHAINS and not item["new"] and suits(fix, item["shop"], item["bought"]):
            table.setdefault(item["shop"], remembered(item))
        if fix["shop"]:
            table.setdefault(fix["shop"], unpriced(item))
        return table
    for o in item["offers"]:
        if not o["over"] and not o["rare"]:
            table.setdefault(o["chain"], o)
    if item["shop"] in CHAINS and not item["new"]:
        table.setdefault(item["shop"], remembered(item))
    return table


def cart(shops, items, settings):
    """Give every picked item to its cheapest shop within this set, then add the cost of going there."""
    lines, missing = [], []
    for item, table in items:
        # Never move a product to a much dearer shop: then it is better to leave it for your usual one.
        options = [table[shop] for shop in shops if shop in table and
                   (shop == item["shop"] or item["new"] or item["fix"] or table[shop]["saving"] > -MISS_COST)]
        if not options:
            missing.append(item)
            continue
        line = dict(min(options, key=lambda o: (o["cost"], o["estimate"])))
        gain = line["saving"]
        line["saving"], line["simpler"] = claim(item, line)
        if line["chain"] == item["shop"] or item["fix"]:
            # Same shop, higher price: inflation, not a loss caused by this plan.
            gain, line["saving"] = max(0, gain), max(0, line["saving"])
        if item["new"]:
            line["saving"] = 0           # no habit to compare with, so no claimed saving
        lines.append(dict(line, label=item["label"], item=item["key"], gain=gain, group=item["group"], en=item["en"],
                          want=item["level"], new=item["new"]))
    stops, fee_all = [], 0
    for shop in shops:
        own = sorted((x for x in lines if x["chain"] == shop), key=lambda x: (ORDER.index(x["group"]), x["label"]))
        if not own:
            return None                      # the same as a smaller set of shops
        subtotal = sum(x["cost"] for x in own)
        if shop == "Kifli" and subtotal < KIFLI_MIN:
            return None
        fee = visit_fee(shop, subtotal, settings)
        fee_all += fee
        stops.append(dict(chain=shop, subtotal=subtotal, fee=fee, lines=own))
    subtotal = sum(s["subtotal"] for s in stops)
    saving = sum(x["saving"] for x in lines)
    taken = {x["item"] for x in lines}
    usual = {i["shop"] for i, _ in items if i["key"] in taken}
    # Delivery from the shop you use anyway is part of the bill, not a loss caused by this plan.
    net = saving - sum(s["fee"] for s in stops if s["chain"] not in usual)
    base = subtotal + saving
    stop = settings.get("stop", STOP_COST) * sum(s != "Kifli" for s in shops)
    return dict(shops=list(shops), stops=stops, count=len(lines),
                missing=[dict(key=m["key"], label=m["label"], en=m["en"], shop=(m["fix"] or m)["shop"], fixed=bool(m["fix"]))
                         for m in missing],
                subtotal=subtotal, fee=fee_all, total=subtotal + fee_all, saving=saving, net=net,
                pct=round(net * 100 / base, 1) if base else 0, estimates=sum(x["estimate"] for x in lines),
                # Lower is better. Savings, delivery, the extra stop, and what you still have to fetch.
                score=round(stop + fee_all + MISSING * len(missing) - sum(x["gain"] for x in lines), 1))


def claim(item, option):
    """What you may honestly call a saving: against a good price that you really paid for this kind of product.

    A family such as yoghurt has plain and fine ones, and the name does not tell. Far below anything
    you paid is another kind, not a saving."""
    if item["key"] not in ITEMS or not item["good"] or option["saving"] <= 0:
        return option["saving"], False
    if option["price"] < item["good"] * KIND:
        return 0, True
    good = min(item["good"], item["rate"])
    return max(0, floor(option["reference"] / item["rate"] * good + 1e-6) - option["cost"]), False


def bargains(shop, items):
    """Your regular products that are clearly under your usual price in this shop today."""
    result = []
    for item, table in items:
        o = table.get(shop)
        if not o or o["estimate"] or o["over"] or o["rare"] or item["new"] or item["until"]:
            continue
        fair = item
        if item["key"] in ITEMS:
            if claim(item, o)[1]:
                continue
            fair = {**item, "rate": min(item["good"], item["rate"])}
        deal = ahead(fair, o)
        # Fresh food too: one usual amount, to eat now or to freeze. Never health products.
        if not deal and not item["care"]:
            saving = claim(item, o)[0]
            if saving >= max(CHEAP_SAVE, (o["cost"] + saving) * (1 - AHEAD_RATE)):
                deal = dict(o, saving=saving, reference=o["cost"] + saving)
        if deal:
            result.append(dict(deal, label=item["label"], en=item["en"], item=item["key"], group=item["group"],
                               want=item["level"], pct=round(deal["saving"] * 100 / deal["reference"]),
                               fresh=not item["keep"] and item["state"] == "home"))
    return sorted(result, key=lambda x: -x["saving"])


def worth(lines, fee, rule):
    """Your own rule: one product with a big discount, or several products together."""
    net = sum(x["saving"] for x in lines) - fee
    one = any(x["saving"] - fee >= rule["one"] and x["pct"] >= rule["pct"] for x in lines)
    many = len(lines) >= rule["items"] and net >= rule["sum"]
    return "one" if one else "many" if many else ""


def trips(items, settings):
    """Every shop with bargains, the ones that are worth a trip of their own first."""
    result = []
    for shop in CHAINS:
        if lines := bargains(shop, items):
            cost = sum(x["cost"] for x in lines)
            fee = visit_fee(shop, cost, settings)
            saving = sum(x["saving"] for x in lines)
            why = "" if shop == "Kifli" and cost < KIFLI_MIN else worth(lines, fee, settings.get("deal") or DEAL)
            result.append(dict(chain=shop, lines=lines, cost=cost, fee=fee, saving=saving, net=saving - fee,
                               pct=round((saving - fee) * 100 / (cost + saving), 1), why=why))
    return sorted(result, key=lambda t: (not t["why"], -t["net"]))


def plan(rows, quotes, today, settings, index=None, web=None):
    index = index or Index(quotes)
    rows, hits = sized_rows(rows, settings, index)
    items, other = standards(rows, today, settings, hits)
    by_key = defaultdict(list)
    by_generic = defaultdict(list)
    for quote in quotes:
        generic = quote.get("generic") or (quote["source"] == "Kifli" and of_receipt(quote["name"]))
        if generic:
            level, why = quality(quote["name"], ITEMS[generic]["group"], generic)
            by_generic[generic].append(dict(quote, generic=generic, level=level, why_level=why))
    for quote in quotes:
        if quote["key"]:
            by_key[quote["key"]].append(quote)
    online = defaultdict(list)
    for quote in web(items.values()) if web else []:
        online[quote["follow"]].append(quote)
    for item in items.values():
        below = []
        if item["key"] in ITEMS:
            offered = [q for q in by_generic[item["key"]] if q["unit"] == item["unit"] or
                       {q["unit"], item["unit"]} == {"kg", "l"}]
            found = [q for q in offered if q["level"] >= item["level"]]
            below = [q for q in offered if q["level"] < item["level"]]
        elif item["exact"]:
            hit = hits.get(item["bought"]) if item["shop"] == "Lidl" else None
            found = [hit] if hit else index.exact(item["bought"], item["unit"], item["size"]) + by_key[item["key"]]
        else:
            found = [q for q in by_key[item["key"]] if q["unit"] == item["unit"]]
        for quote in online[item["key"]]:
            if not any((q["chain"], q["pid"]) == (quote["chain"], quote["pid"]) for q in found):
                # Far cheaper than what you usually pay is another class of product (plain or fine chocolate),
                # not a saving. The name does not tell, so you decide.
                cheap = item["key"] in ITEMS and quote["high"] / quote["size"] < item["rate"] * .6
                (found if quote["chosen"] or quote["level"] >= item["level"] and not cheap else below).append(quote)
        item["fix"] = fix = settings.get("fix", {}).get(item["key"])
        if fix:
            # Your own rule: always this shop, or only this brand. Naming the product also overrules the quality level.
            if fix["words"]:
                found, below = found + below, []
            found, below = ([q for q in l if suits(fix, q["chain"], q["name"])] for l in (found, below))
        if item["new"]:
            # Nothing to compare with yet: use the middle of today's cheapest price per shop.
            cheapest = {}
            for q in found:
                if not (q["all_shops"] and q["shops"] / q["all_shops"] < .5):
                    cheapest[q["chain"]] = min(cheapest.get(q["chain"], 1e9), q["high"] / q["size"])
            item["rate"] = round(median(cheapest.values()), 4) if cheapest else 0
        rank = lambda x: (x["over"], x["rare"], x["cost"] / x["actual"] if item["keep"] else x["cost"], x["price"], x["name"])
        item["offers"] = sorted((choice(q, item) for q in found), key=rank)
        item["total_offers"] = len(item["offers"])
        # Enough to compare: the best few of every shop. The rest only makes the page slow.
        per_shop = Counter()
        item["offers"] = [o for o in item["offers"] if (per_shop.update([o["chain"]]) or per_shop[o["chain"]] <= 3)]
        item["checks"] = [c for c in sorted((choice(q, item) for q in below), key=rank)
                          if not c["over"] and not c["rare"]][:3]
    # Two brands for one household need never count twice.
    groups, taken = [], {}
    for item in sorted(items.values(), key=lambda i: (not i.get("added"), -i["chance"], i["label"])):
        slot = SLOT.get(item["key"], item["key"])
        if item.get("added") or slot not in taken:
            taken.setdefault(slot, item["key"])
            groups.append((item, best_offers(item)))
    picked = [(i, t) for i, t in groups if i.get("added")]
    rest = [(i, t) for i, t in groups if not i.get("added")]
    options = []
    for n in (1, 2, 3):
        for shops in combinations(CHAINS, n) if picked else ():
            if (result := cart(shops, picked, settings)):
                options.append(result)
    options.sort(key=lambda c: (c["score"], c["total"]))
    singles = [c for c in options if len(c["shops"]) == 1]
    options = options[:4]
    for option in options + singles:
        # You are there anyway: every product once, in the shop where it saves the most.
        extra = {}
        for shop in option["shops"]:
            for x in bargains(shop, rest):
                if x["saving"] > extra.get(x["item"], {"saving": 0})["saving"]:
                    extra[x["item"]] = x
        option["extras"] = sorted(extra.values(), key=lambda x: -x["saving"])[:8]
    best = options[0] if options else None
    deals = trips(rest, settings)
    order = {"need": 0, "maybe": 1, "home": 2}
    return dict(day=str(today),
                groups=sorted(items.values(), key=lambda i: (order[i["state"]], -i["chance"], i["label"])),
                other=other, best=best, options=options, singles=singles,
                picked=[i["key"] for i, _ in picked], deals=deals, alert=bool(deals and deals[0]["why"]), market=len(quotes),
                need=sum(i["state"] == "need" for i in items.values()),
                priced=sum(any(not o["over"] and not o["rare"] for o in i["offers"]) for i in items.values()),
                sizes={k: f"{v['size']:g} {v['unit']}" for k, v in hits.items()})
