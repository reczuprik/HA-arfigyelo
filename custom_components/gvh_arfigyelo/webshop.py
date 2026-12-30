"""Prices from the Rossmann and Auchan web shops, for products that are not in the GVH data.

Product names come from the public site maps, once a week. Prices come from the public product pages,
once a day, only for the products you follow, one page at a time. No login, no cart, no order.
"""
from __future__ import annotations
import asyncio
import json
import logging
import re
from aiohttp import ClientError, ClientTimeout
from .generic import ITEMS, Words, quality
from .prices import folded
from .purchases import pack

MAPS = {"R": ("https://shop.rossmann.hu/sitemaps/sitemap-products.xml",),
        "A": ("https://auchan.hu/sitemaps/product-sitemap-0.xml", "https://auchan.hu/sitemaps/product-sitemap-1.xml")}
PAGE = {"R": "https://shop.rossmann.hu/termek/", "A": "https://auchan.hu/shop/"}
CHAIN = {"R": "Rossmann", "A": "Auchan"}
CARDS = {"Rossmann+": "rplus", "Rossmanó": "rossmano"}
FOUND = {"R": re.compile(r"<loc>https://shop\.rossmann\.hu/termek/([a-z0-9-]{3,200})</loc>"),
         "A": re.compile(r"<loc>https://auchan\.hu/shop/([a-z0-9-]{3,200}\.p-\d{1,9})</loc>")}
ID = re.compile(r"R\|[a-z0-9-]{3,200}|A\|[a-z0-9-]{3,200}\.p-\d{1,9}")
MAX_MAP, MAX_PAGE = 40 * 1024 * 1024, 4 * 1024 * 1024
MOST = 60               # pages read in one day
PER_ITEM = 4
# Which Auchan products count as "the same thing". Each rule was checked against the real product list,
# because the shop's own search words would also bring banana mochi and tomato lipstick.
RULES = {k: Words(v) for k, v in {
    "g_afonya": r"^(auchan kedvenc )?afonya \d+ g$",
    "g_malna": r"^(auchan kedvenc )?malna \d+ g$",
    "g_szolo": r"^szolo\b.*(ledig|\d g)$",
    "g_mango": r"^mango\b.*(ledig|db)$",
    "g_alma": r"alma\b.* ledig$",
    "g_banan": r"^(bio )?banan( bio)?( ledig| \d+ ?k?g)$",
    "g_citrom": r"^bio citrom \d|^citrom ledig",
    "g_avokado": r"^(szajerett |bio )?avokado\b.*(db|g)$",
    "g_kiwi": r"^(bio )?kiwi\b.*(db|g|ledig)$",
    "g_kaliforniai_paprika": r"^(bio |trikolor |piros )?kaliforniai paprika",
    "g_kapia_paprika": r"^kapia paprika",
    "g_edesburgonya": r"^(bio )?edesburgonya( bio)?( ledig| \d)",
    "g_lilahagyma": r"^(bio )?lilahagyma",
    "g_zeller": r"^zellergumo",
    "g_cekla": r"^(bio )?cekla (ledig|\d)",
    "g_cukkini": r"^(bio )?cukkini",
    "g_padlizsan": r"^(bio )?padlizsan( ledig| \d|$)",
    "g_sutotok": r"sutotok\b.* ledig",
    "g_cottage_cheese": r"cottage cheese \d",
    "g_tilsiti": r"tilsiter sajt \d",
    "g_kemeny_sajt_parmezan": r"^(grana padano|parmigiano reggiano)\b(?!.*reszelt).* \d+ ?g$",
    "g_kecskesajt": r"kecskesajt \d+ g$|lagy natur kecske",
    "g_mascarpone": r"^(?!vegan).*mascarpone\b.* \d+ g$",
    "g_novenyi_sajt": r"vegan.*(sajt|tomb|szelet).* \d+ ?g$",
    "g_csirkemellsonka": r"csirkemell ?sonka \d+ ?g$",
    "g_erlelt_sonka": r"serrano|prosciutto crudo|parmai sonka|fekete erdei sonka",
    "g_szalami": r"^(?!.*(pizza|pastetom|ajandek)).*szalami( szeletelt)? \d+ ?g$",
    "g_majas": r"^(?!.*(hurka|kocka)).*(sertes|borju |klasszikus |csemege |keno)majas \d+ g$",
    "g_kovaszos_kenyer": r"kovaszos (kenyer|cipo) \d",
    "g_tortilla_wrap": r"^(?!.*(ontet|sut|chips|fuszer)).*(buzatortilla|tortilla( lapok| tekercs)?\b).* g$",
    "g_gnocchi": r"^(?!tortellino).*gnocchi\b.* \d+ ?g$",
    "g_feher_bab_vorosbab": r"^(kertike|bonduelle|auchan \w+) (vorosbab|feher bab|vajbab) \d",
    "g_csicseriborso": r"^(happy frucht |bonduelle |auchan \w+ )?csicseriborso \d",
    "g_paradicsomkonzerv": r"(passzirozott|hamozott)\b.* paradicsom\b.* \d+ g$",
    "g_hummusz": r"hummus\b.*natur",
    "g_majonez": r"^(univer|globus|hellmann s|koch s|auchan \w+) majonez \d",
    "g_ecet": r"etelecet 10pct",
    "g_kavekapszula": r"nespresso.*kapszula",
    "g_csokolade": r"^(auchan )?\w+ (et|tej)csokolade \d+ ?g$",
}.items()}
_LOGGER = logging.getLogger(__name__)


async def _get(session, url, limit):
    async with session.get(url, timeout=ClientTimeout(total=90), allow_redirects=False) as r:
        r.raise_for_status()
        if r.status != 200:
            raise ValueError(f"Answer {r.status}")
        body = bytearray()
        async for chunk in r.content.iter_chunked(65536):
            body.extend(chunk)
            if len(body) > limit:
                raise ValueError("Too large")
        return body.decode("utf-8", "replace")


async def names(session):
    """Every product address of both shops, such as 'A|kapia-paprika-ledig.p-123'."""
    result = []
    for shop, urls in MAPS.items():
        for url in urls:
            result += [f"{shop}|{x}" for x in FOUND[shop].findall(await _get(session, url, MAX_MAP))]
    if len(result) < 1000:
        raise ValueError("The site maps look empty")
    return sorted(set(result))


def in_turn(wanted):
    """The first choice of every item, then the second of every item, so a full day leaves nobody out."""
    longest = max(map(len, wanted.values()), default=0)
    return list(dict.fromkeys(ids[n] for n in range(longest) for ids in wanted.values() if n < len(ids)))


def label(web_id):
    return re.sub(r"\.p-\d+$", "", web_id[2:]).replace("-", " ")


def url(web_id):
    return PAGE[web_id[0]] + web_id[2:]


def search(known, text, limit=30):
    words = re.findall(r"[a-z0-9]+", folded(text))
    if not words:
        return []
    hits = [x for x in known if all(w in x[2:] for w in words)]
    # Products that start with your word first: "banan" before "zabszelet banan izu".
    return sorted(hits, key=lambda x: (not x[2:].startswith(words[0]), len(x), x))[:limit]


def automatic(known, groups):
    """Your own Rossmann products that have the very same name in the web shop and no GVH price there."""
    squeezed = {}
    for x in known:
        if x[0] == "R":
            squeezed.setdefault(x[2:].replace("-", ""), x)
    result = {}
    for g in groups:
        if g["shop"] != "Rossmann" or any(o["chain"] == "Rossmann" and o["source"] == "GVH" for o in g["offers"]):
            continue
        name = re.sub(r"[^a-z0-9]", "", folded(g["bought"]))
        if (hit := squeezed.get(name) or next((squeezed[f"{name}{n}"] for n in range(1, 4) if f"{name}{n}" in squeezed), None)):
            result[g["key"]] = [hit]
    for g in groups:
        rule = RULES.get(g["key"])
        if not rule or any(o["source"] == "GVH" for o in g["offers"]):
            continue
        mine = set(re.findall(r"[a-z]{4,}", folded(g["bought"])))
        fits = [x for x in known if x[0] == "A" and rule.search(label(x)) and
                quality(label(x), g["group"], g["key"])[0] >= g["level"]]
        # The kinds closest to what you buy first.
        fits.sort(key=lambda x: (-len(mine & set(label(x).split())), len(x), x))
        if fits:
            result[g["key"]] = fits[:PER_ITEM]
    return result


def follow(auto, choices, groups):
    """What to read today: your own choices first, never what you rejected, the most needed items first."""
    order = {"need": 0, "maybe": 1, "home": 2}
    result = {}
    for g in sorted(groups, key=lambda g: (order[g["state"]], -g["chance"])):
        mine = choices.get(g["key"], {})
        ids = list(dict.fromkeys(mine.get("yes", []) + [x for x in auto.get(g["key"], []) if x not in mine.get("no", [])]))
        if ids:
            result[g["key"]] = ids
    return result


def read(web_id, text):
    """{"name", "price", and the Rossmann card prices} of one product page."""
    if web_id[0] == "R":
        found = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', text, re.S)
        p = json.loads(found[1])["props"]["pageProps"]["product"]
        result = {"name": p["name"], "price": p["price"], "rplus": p.get("price_rplus"),
                  "rossmano": p.get("price_rossmano")}
    else:
        for block in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', text, re.S):
            p = json.loads(block)
            if isinstance(p, dict) and p.get("@type") == "Product":
                break
        else:
            raise ValueError("No product data")
        if p["offers"].get("priceCurrency") != "HUF":
            raise ValueError("Not HUF")
        result = {"name": p["name"], "price": p["offers"]["price"],
                  "out": not str(p["offers"].get("availability", "")).endswith("InStock")}
        plain = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S)))
        # "Egységár (1 790 Ft/kg)". Loose goods show the price of one piece, so this is the only price per kilo.
        if found := re.search(r"Egységár \(\s*([\d\s.\u00a0]+?) ?Ft ?/ ?(\w+)", plain):
            result["per"] = [float(re.sub(r"\D", "", found[1])), found[2].lower()]
    result["name"] = str(result["name"])[:200]
    result["price"] = float(result["price"])
    if not 0 < result["price"] < 1_000_000:
        raise ValueError("Bad price")
    for k in ("rplus", "rossmano"):
        value = result.get(k)
        result[k] = float(value) if value and result["price"] * .3 <= float(value) < result["price"] else None
    return result


async def fetch(session, ids, pause=1.0):
    result, failures = {}, 0
    for web_id in ids[:MOST]:
        try:
            result[web_id] = read(web_id, await _get(session, url(web_id), MAX_PAGE))
            failures = 0
        except (ClientError, TimeoutError, ValueError, KeyError, TypeError) as exc:
            _LOGGER.debug("No web shop price for %s: %s", web_id, type(exc).__name__)
            result[web_id] = {"error": True}
            failures += 1
            if failures == 4:
                break
        await asyncio.sleep(pause)
    return result


def size_for(name, unit):
    """The content of the pack in the unit you count in, or None if the name does not tell."""
    s = folded(name)
    if unit in ("db", "roll"):
        hit = re.findall(r"(\d{1,4})\s*(?:x\s*)?(?:db|kapszula|tabletta|filter|tekercs|darab)\b", s)
        return float(hit[-1]) if hit and int(hit[-1]) else 1.0 if re.search(r"\bdb\b", s) else None
    found = pack(name)
    if found and (found[0] == unit or {found[0], unit} == {"kg", "l"}):
        return found[1]
    return 1.0 if unit == "kg" and re.search(r"ledig|ft/kg|\bkg$", s) else None


def priced(p, unit, yours):
    """(price, pack size) in your unit, or None when the page does not say it clearly."""
    per = p.get("per")
    if re.search(r"ledig|ft/kg|\bkg$", folded(p["name"])) and not re.search(r"\d ?kg", folded(p["name"])):
        return (per[0], 1.0) if unit == "kg" and per and per[1] == "kg" else None
    if unit == "pack":
        return (p["price"], 1.0) if yours else None
    size = size_for(p["name"], unit)
    if not size:
        return None
    if per and per[1] in ("kg", "l", "db") and (per[1] == unit or {per[1], unit} == {"kg", "l"}):
        if abs(p["price"] / size / per[0] - 1) > .05:
            return None                  # the pack size was misread: better no price than a wrong one
    return p["price"], size


def quotes(followed, choices, prices, groups, cards):
    """Offers in the form of the planner. "follow" ties each one to exactly one of your items."""
    result = []
    items = {g["key"]: g for g in groups}
    for key, ids in followed.items():
        if key not in items:
            continue
        item = items[key]
        for web_id in ids:
            p = prices.get(web_id)
            if not p or p.get("error") or p.get("out"):
                continue
            yes = web_id in choices.get(key, {}).get("yes", [])
            found = priced(p, item["unit"], yes or web_id[0] == "R" or key == "g_tortilla_wrap")
            if not found:
                continue
            price, size = found
            level, why = quality(p["name"], item["group"], key) if key in ITEMS else (0, "")
            q = dict(chain=CHAIN[web_id[0]], pid=web_id[2:], name=p["name"], unit=item["unit"], size=size,
                     low=price, high=price, category="", key=None, generic=None, follow=key, chosen=yes,
                     loose=item["unit"] == "kg" and size == 1 and "ledig" in folded(p["name"]),
                     level=level, why_level=why, source="web", url=url(web_id), shops=None, all_shops=None)
            best = min(((p[field], card) for card, field in CARDS.items() if card in cards and p.get(field)),
                       default=None)
            if best:
                q.update(low=best[0], high=best[0], shelf=price, card=best[1])
            result.append(q)
    return result
