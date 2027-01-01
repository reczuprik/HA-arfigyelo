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
from .generic import BIO, FOOD, GROUPS, ITEMS, group_of, habit_level, keep_days, of_offer, of_receipt, quality
from .regulars import CARE, Index, key_for, storable

CHAINS = ("Lidl", "Auchan", "Tesco", "Spar", "Aldi", "Penny", "Rossmann", "dm", "Müller", "Kifli")
PREFERRED = ("Lidl", "Auchan", "Aldi", "Rossmann", "dm", "Kifli")
STOP_COST = 1000      # what one more shop is worth to you, Ft; editable
MISSING = 1500         # a picked item that this set of shops does not have, Ft: worth one more stop
MISS_COST = 300       # never move an item to a shop that is this much dearer, Ft
KIFLI_MIN = 12000
AHEAD_RATE = .88      # buy ahead only at 12% or more under your usual price
AHEAD_SAVE = 300      # and only when it saves at least this much, Ft
KIND = .6             # cheaper than this share of your own good price: probably a simpler kind
CHEAP_SAVE = 100      # fresh things: at least this much, Ft
DEAL = {"one": 1000, "pct": 25, "items": 5, "sum": 2000, "net_pct": 10}   # when a trip is worth a message; editable
FADE = 60             # days; how fast old purchases lose weight
NEED, MAYBE = .30, .15
ORDER = list(GROUPS)


def meat_percent(name):
    """Require a numeric claim about meat, not a marketing adjective or fat percentage."""
    text = folded(name)
    hit = re.search(r"(?<![\d.,])(\d{2,3}(?:[.,]\d+)?)\s*%[- ]*(?:(?:os|es|as)\s+)?(?:[a-z]*hus)", text)
    if not hit:
        hit = re.search(r"hustartalom\w*[\s:]+(\d{2,3}(?:[.,]\d+)?)\s*%", text)
    value = float(hit[1].replace(",", ".")) if hit else 0
    return value if value <= 100 else 0


def dietary(name):
    text = folded(name)
    return tuple(word for word in ("laktoz", "gluten", "cukor", "tej", "tojas")
                 if re.search(r"\b" + word + r"[ -]*mentes", text)) + (("vegan",) if "vegan" in text else ())


def compatible(item, quote):
    if item.get("mixed") or item["unit"] != quote["unit"]:
        return False
    bio = item["level"] == 4 if item["key"] in ITEMS else bool(BIO.search(folded(item["bought"])))
    if bool(BIO.search(folded(quote["name"]))) != bio:
        return False
    if dietary(quote["name"]) != item.get("diet", ()):
        return False
    if item.get("min_meat") and meat_percent(quote["name"]) < item["min_meat"]:
        return False
    return True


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


def standards(rows, today, settings, hits, habits=()):
    # Zero-cost lines record purchase dates only. They never enter a price sample.
    seen, other = defaultdict(lambda: defaultdict(list)), []
    for d, shop, name, unit, size, q, total, pid in [*rows, *habits]:
        if 0 <= (today - date.fromisoformat(d)).days < 365:
            key = item_key(shop, name, unit, size, hits)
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
        # A row without a price only tells when you bought it: never take name, unit or size from it.
        priced = [x for x in lines if x[1] > 0] or lines
        shop, name, unit, size = priced[-1][2:]
        idle = (today - date.fromisoformat(dates[-1])).days
        if len(dates) < (3 if exact else 2) or idle > (120 if exact else 180) or key in settings.get("hidden", []):
            if len(dates) >= 2 and idle <= 180:
                other.append(dict(key=key, name=name, chain=shop, days=len(dates), unit=unit, last=dates[-1],
                                  hidden=key in settings.get("hidden", [])))
            continue
        if generic:
            group, label = generic["group"], generic["hu"]
            days = [d for d in dates if any(x in priced for x in by_day[d])][-6:]
            units = Counter(x[4] for d in days for x in by_day[d] if x in priced)
            unit = generic["unit"] if units[generic["unit"]] else units.most_common(1)[0][0]
            usable = [x for x in priced if x[4] == unit]
            recent = [x[3] for d in [d for d in dates if any(x[4] == unit for x in by_day[d])][-6:]
                      for x in by_day[d] if x[4] == unit]
            level = settings.get("level", {}).get(key) or habit_level(recent, group, key)
            shop, name, unit, size = usable[-1][2:]
            # Compare with what you paid for this quality, not with a cheaper kind.
            def good(x):
                grade = quality(x[3], group, key)[0]
                return (grade == 4) == (level == 4) and grade >= level
            # The remembered product must have this quality too. If you never bought that, there is no last price.
            shop, name, unit, size = next((x[2:] for x in reversed(usable) if good(x)), ("", *usable[-1][3:]))
        else:
            label, unit = LABELS[key] if not exact else (name, unit)
            group, level, good = group_of(name + " " + label), 0, lambda x: True
        # A single unusual purchase cannot silently replace a household restriction.
        variants = sorted({dietary(x[3]) for x in lines if x[4] == unit and good(x)})
        selected = settings.get("diet", {}).get(key)
        diet = tuple(selected.split("+")) if selected else (() if selected == "" else
                variants[0] if len(variants) == 1 else dietary(name))
        mixed = selected is None and len(variants) > 1
        min_meat = 0
        if group == "cold":
            declared = [meat_percent(x[3]) for x in lines if x[4] == unit and good(x)]
            min_meat = max(90 if level == 3 else 70, median([v for v in declared if v][-6:] or [0]))
        samples = []
        for d in dates:
            day = [x for x in by_day[d] if x[4] == unit]
            day = [x for x in day if x[1] > 0 and not mixed and dietary(x[3]) == diet and good(x)
                   and (not min_meat or not meat_percent(x[3]) or meat_percent(x[3]) >= min_meat)]
            quantity = sum(x[0] for x in day)
            if quantity:
                shop, name, unit, size = day[-1][2:]
                samples.append(dict(day=d, rate=round(sum(x[1] for x in day) / quantity, 4),
                                    quantity=round(quantity, 6),
                                    store=", ".join(sorted({x[2] for x in day}))))
        samples = samples[-6:]
        if not samples:
            shop = ""
        usual = median(s["quantity"] for s in samples) if samples else median(
            sum(x[0] for x in by_day[d] if x[4] == unit) for d in dates if any(x[4] == unit for x in by_day[d]))
        usual = ceil(usual) if unit in ("db", "roll", "pack") else round(usual, 6)
        rates = [s["rate"] for s in samples] or [0]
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
            en=generic["en"] if generic else label, group=group, level=level, diet=diet, min_meat=min_meat, new=not samples,
            variants=["+".join(v) for v in variants], mixed=mixed, priced_days=len(samples),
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
                diet=dietary(g["hu"]), min_meat=(90 if settings.get("level", {}).get(key) == 3 else 70) if g["group"] == "cold" else 0,
                key=key, label=g["hu"], en=g["en"], group=g["group"], unit=g["unit"], exact=False, new=True, good=None,
                level=settings.get("level", {}).get(key) or (2 if g["group"] in FOOD else 1), bought=g["hu"], shop="",
                size=g["amount"], quantity=g["amount"], usual=g["amount"], rate=0, last_rate=0, count=0, latest="",
                history=[], gap=0, chance=1, until=None, care=False, daily=0, keep=0, offers=[], checks=[])
        elif key not in result and key in settings.get("pins", {}):
            pin = settings["pins"][key]
            result[key] = dict(
                diet=dietary(pin["name"]), min_meat=0, key=key, label=pin["name"], en=pin["name"], unit=pin["unit"],
                group=group_of(pin["name"]), exact=True, new=True, good=None, level=0, bought=pin["name"],
                shop=pin["chain"], size=pin["size"], quantity=pin["size"], usual=pin["size"],
                rate=pin["price"] / pin["size"], last_rate=pin["price"] / pin["size"], count=0, latest="",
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
    """Buy enough whole packs to cover the request."""
    count = round(amount / quote["size"], 6) if quote["loose"] else max(1, ceil(amount / quote["size"] - 1e-8))
    return count, round(count * quote["size"], 6)


def choice(quote, item):
    target = item["quantity"]
    count, actual = packs(quote, target)
    cost = ceil(count * quote["high"] - 1e-8)
    if quote.get("once") and count > 1:
        cost = ceil(quote["high"] + (count - 1) * quote["shelf"] - 1e-8)      # a coupon is for one pack
    # Compare per unit. A somewhat bigger pack gets used up; beyond that the extra counts as cost.
    base = floor(round(min(actual, target) * item["rate"], 2))
    return dict(**quote, count=count, actual=actual, cost=cost, reference=base,
                price=round((cost / actual) if quote.get("once") else quote["high"] / quote["size"], 4), saving=base - cost, estimate=False,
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
    if shop != "Kifli":
        return 0
    # The highest standard fee. Zone and bag extras are not guessed: set your own number for those.
    small = 400 if total < 16000 else 200 if total < 20000 else 0
    return (1399 if total <= 24000 else 0) + small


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
            # A picked product remembers its price, so it is an old price and not a guess.
            table.setdefault(fix["shop"], dict(unpriced(item), unknown=not item.get("pinned")))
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
        if not item["new"]:
            gain = line["saving"]
        if item["new"]:
            line["saving"] = 0           # no habit to compare with, so no claimed saving
        # What the same amount cost you before: your usual price and the cheapest you paid.
        if item.get("history") and not (item["new"] or item.get("mixed") or line["simpler"] or line["estimate"]):
            line["usual"] = ceil(item["rate"] * line["actual"] - 1e-6)
            line["best_paid"] = ceil(min(h["rate"] for h in item["history"]) * line["actual"] - 1e-6)
        lines.append(dict(line, label=item["label"], item=item["key"], gain=gain, group=item["group"], en=item["en"],
                          want=item["level"], new=item["new"]))
    stops, fee_all, fee_extra = [], 0, 0
    usual = {item["key"]: item["shop"] for item, _ in items}
    for shop in shops:
        own = sorted((x for x in lines if x["chain"] == shop), key=lambda x: (ORDER.index(x["group"]), x["label"]))
        if not own:
            return None                      # the same as a smaller set of shops
        subtotal = sum(x["cost"] for x in own)
        if shop == "Kifli" and subtotal < KIFLI_MIN:
            return None
        fee = visit_fee(shop, subtotal, settings)
        fee_all += fee
        # Going to your usual shop is not an extra cost of this plan, so it does not eat the saving.
        if any(usual[x["item"]] != shop for x in own):
            fee_extra += fee
        stops.append(dict(chain=shop, subtotal=subtotal, fee=fee, lines=own))
    subtotal = sum(s["subtotal"] for s in stops)
    saving = sum(x["saving"] for x in lines)
    taken = {x["item"] for x in lines}
    net = saving - fee_extra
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
    if item.get("mixed"):
        return 0, False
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
        if len(item["history"]) < 2 or item["care"] or not o or o["estimate"] or o["over"] or o["rare"] or item["new"] or item["until"]:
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


def worth(lines, fee, rule, single=False):
    """Your own rule: one product with a big discount, or several products together."""
    net = sum(x["saving"] for x in lines) - fee
    rule = {**DEAL, **rule}
    one = single and any(x["saving"] - fee >= rule["one"] and
                         (x["saving"] - fee) * 100 >= (x["cost"] + x["saving"]) * rule["pct"] for x in lines)
    base = sum(x["cost"] + x["saving"] for x in lines)
    many = len(lines) >= rule["items"] and net >= rule["sum"] and net > 0 and net * 100 >= base * rule["net_pct"]
    return "one" if one else "many" if many else ""


def suggestions(items, settings, *, confirmed=False):
    """Single-stop, current-price subsets. Never count stock-up, guessed prices or leftovers as savings."""
    due = [(i, t) for i, t in items if i["state"] in ("need", "maybe") and not i["care"]
           and not i["new"] and len(i["history"]) >= 2 and not i["until"]
           and (not confirmed or i["state"] == "need" or i.get("added"))]
    result = []
    for shop in settings.get("shops", CHAINS):
        lines = []
        for i, _ in due:
            candidates = []
            for o in i["offers"]:
                if o["chain"] != shop or o["over"] or o["rare"] or o["estimate"] or o["source"] == "web":
                    continue
                if claim(i, o)[1]:
                    continue
                base = floor(round(min(i["good"], i["rate"]) * i["quantity"], 2))
                saving = base - o["cost"]
                if saving > 0:
                    candidates.append(dict(o, item=i["key"], label=i["label"], en=i["en"],
                                           state=i["state"], want=i["level"], group=i["group"], requested=i["quantity"], reference=base,
                                           saving=saving, pct=round(100 * saving / base, 1)))
            if candidates:
                lines.append(min(candidates, key=lambda x: (x["cost"], x["actual"])))
        cost = sum(x["cost"] for x in lines)
        if not lines or shop == "Kifli" and cost < KIFLI_MIN:
            continue
        fee = visit_fee(shop, cost, settings)
        saving = sum(x["saving"] for x in lines)
        if saving <= fee:
            continue
        result.append(dict(chain=shop, lines=lines, cost=cost, fee=fee, total=cost + fee,
                           net=saving-fee, coverage=len(due), pct=round(100*(saving-fee)/(cost+saving), 1)))
    return sorted(result, key=lambda t: -t["net"])


def trips(items, settings):
    """Every shop with bargains, the ones that are worth a trip of their own first."""
    result = []
    for shop in settings.get("shops", CHAINS):
        if lines := bargains(shop, items):
            cost = sum(x["cost"] for x in lines)
            fee = visit_fee(shop, cost, settings)
            saving = sum(x["saving"] for x in lines)
            why = "" if shop == "Kifli" and cost < KIFLI_MIN else worth(lines, fee, settings.get("deal") or DEAL, settings.get("single", False))
            result.append(dict(chain=shop, lines=lines, cost=cost, fee=fee, saving=saving, net=saving - fee,
                               pct=round((saving - fee) * 100 / (cost + saving), 1), why=why))
    return sorted(result, key=lambda t: (not t["why"], -t["net"]))


def plan(rows, quotes, today, settings, index=None, web=None, habits=()):
    shops_enabled = tuple(c for c in CHAINS if c in settings.get("shops", CHAINS))
    index = index or Index(quotes)
    rows, hits = sized_rows(rows, settings, index)
    # Only use a known size or an explicit user correction on uncertain receipts.
    habits, _ = sized_rows(habits, settings)
    items, other = standards(rows, today, settings, hits, habits)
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
        pin = settings.get("pins", {}).get(item["key"])
        if pin:
            # You chose this very product: no other one, and no label rule may hide it.
            found = [q for q in quotes if (q["chain"], q["pid"]) == (pin["chain"], pin["pid"])]
            item["unit"] = found[0]["unit"] if found else pin["unit"]
        elif item["key"] in ITEMS:
            offered = [q for q in by_generic[item["key"]] if q["unit"] == item["unit"]]
            found = [q for q in offered if q["level"] >= item["level"]]
            below = [q for q in offered if q["level"] < item["level"]]
        elif item["exact"]:
            hit = hits.get(item["bought"]) if item["shop"] == "Lidl" else None
            found = [hit] if hit else index.exact(item["bought"], item["unit"], item["size"]) + by_key[item["key"]]
        else:
            found = [q for q in by_key[item["key"]] if q["unit"] == item["unit"]]
        for quote in [] if pin else online[item["key"]]:
            if not any((q["chain"], q["pid"]) == (quote["chain"], quote["pid"]) for q in found):
                # Far cheaper than what you usually pay is another class of product (plain or fine chocolate),
                # not a saving. The name does not tell, so you decide.
                cheap = item["key"] in ITEMS and quote["high"] / quote["size"] < item["rate"] * .6
                (found if quote["chosen"] or quote["level"] >= item["level"] and not cheap else below).append(quote)
        item["pinned"] = bool(pin)
        item["fix"] = fix = {"shop": pin["chain"], "words": ""} if pin else settings.get("fix", {}).get(item["key"])
        if fix:
            # Brand and store constraints never override dietary or composition restrictions.
            found, below = ([q for q in l if suits(fix, q["chain"], q["name"])] for l in (found, below))
        # "Not this one": never offer that product for this line again. A product you picked yourself stays.
        no = set() if pin else set(settings.get("no", {}).get(item["key"], ()))
        item["rejected"] = len(no)
        found, below = ([q for q in l if f"{q['chain']}|{q['pid']}" not in no] for l in (found, below))
        found = [q for q in found if q["chain"] in shops_enabled]
        below.extend(q for q in found if not compatible(item, q))
        below = [q for q in below if q["chain"] in shops_enabled and q["unit"] == item["unit"]]
        found = [q for q in found if pin or compatible(item, q)]
        if item["new"] and not pin:
            # Nothing to compare with yet: use the middle of today's cheapest price per shop.
            cheapest = {}
            for q in found:
                if not (q["all_shops"] and q["shops"] / q["all_shops"] < .5):
                    cheapest[q["chain"]] = min(cheapest.get(q["chain"], 1e9), q["high"] / q["size"])
            item["rate"] = round(median(cheapest.values()), 4) if cheapest else 0
        rank = lambda x: (x["over"], x["rare"], x["cost"], x["price"], x["name"])
        item["offers"] = sorted((choice(q, item) for q in found), key=rank)
        item["total_offers"] = len(item["offers"])
        # Enough to compare: the best few of every shop. The rest only makes the page slow.
        per_shop = Counter()
        item["offers"] = [o for o in item["offers"] if (per_shop.update([o["chain"]]) or per_shop[o["chain"]] <= 3)]
        item["checks"] = [c for c in sorted((choice(q, item) for q in below), key=rank)
                          if not c["rare"]][:3]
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
        for shops in combinations(shops_enabled, n) if picked else ():
            if (result := cart(shops, picked, settings)):
                options.append(result)
    options.sort(key=lambda c: (len(c["missing"]), c["score"], c["total"]))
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
    daily = suggestions(groups, settings)
    deals = trips(rest, settings)
    # Rebuild totals before checking the delivery minimum, fee tiers and thresholds.
    confirmed = suggestions(groups, settings, confirmed=True)
    qualified = [dict(t, why="many", saving=t["net"]+t["fee"], suggested=True)
                 for t in confirmed if worth(t["lines"], t["fee"], settings.get("deal") or DEAL)]
    for t in deals:
        # Legacy single-item alerts are opt-in. Extras and bulk amounts never trigger a trip.
        t["why"] = ""
    if settings.get("single"):
        qualified = [dict(t, why=why, saving=t["net"]+t["fee"], suggested=True)
                     for t in confirmed if (why := worth(t["lines"], t["fee"], settings.get("deal") or DEAL, True))]
    if qualified:
        deals = qualified + [d for d in deals if not any(t["chain"] == d["chain"] for t in qualified)]
    order = {"need": 0, "maybe": 1, "home": 2}
    return dict(day=str(today), suggestions=daily,
                groups=sorted(items.values(), key=lambda i: (order[i["state"]], -i["chance"], i["label"])),
                other=other, best=best, options=options, singles=singles,
                picked=[i["key"] for i, _ in picked], deals=deals, alert=bool(deals and deals[0]["why"]), market=len(quotes),
                need=sum(i["state"] == "need" for i in items.values()),
                priced=sum(any(not o["over"] and not o["rare"] for o in i["offers"]) for i in items.values()),
                sizes={k: f"{v['size']:g} {v['unit']}" for k, v in hits.items()})
