"""Read public product listings only. No account login, checkout or cart changes."""
import asyncio
import html
import json
import re
from collections import defaultdict
from datetime import date
from email.utils import parsedate_to_datetime
from pathlib import Path

from aiohttp import ClientTimeout, ClientError
from .prices import amount, folded
from .purchases import pack
from .matching import family
from .regulars import key_for, same, tokens

MAX_LISTINGS = 20


def targets(rows, today):
    groups = defaultdict(list)
    for d,shop,name,u,size,q,total,pid in rows:
        if shop != "Kifli" or not re.fullmatch(r"[1-9]\d{1,8}",pid):
            continue
        if not 0 <= (today-date.fromisoformat(d)).days < 365:
            continue
        if u == "pack" or "ledig" in folded(name):
            continue
        groups[pid].append((d,name,u,size))
    selected = []
    for pid,g in groups.items():
        n = len(set(x[0] for x in g))
        latest,name,u,size = max(g)
        if n<2 or (today-date.fromisoformat(latest)).days>180 or len({x[2:] for x in g})!=1:
            continue
        group = family(name,u,size) or key_for(shop,name)
        selected.append((n,latest,pid,group,name))
    return [x[2:] for x in sorted(selected,reverse=True)[:MAX_LISTINGS]]


def parse_listing(body, pid, expected, bought):
    def section(tag, length):
        sep = 'data-test="product-detail-' + tag + '"'
        if sep not in body:
            raise ValueError("Missing listing data")
        return body.split(sep,1)[1][:length]

    records = re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', body, re.S)
    products = [x for x in map(json.loads,records) if isinstance(x,dict)
                and x.get("@type")=="Product" and str(x.get("sku")) == pid]
    if len(products) != 1:
        raise ValueError("Product identity not confirmed")
    product = products[0]
    offer = product["offers"]
    if offer["priceCurrency"] != "HUF" or not offer["availability"].endswith("/InStock"):
        raise ValueError("Unavailable")
    weight = html.unescape(section("weight-info",1100).split("</span>",1)[0].split(">")[-1]).strip()
    if not (data := pack(weight)):
        raise ValueError("Unknown pack size")
    u,size = data
    name = product["name"]
    if (not same(tokens(name),tokens(bought)) if expected.startswith("x_") else family(name,u,size)!=expected):
        raise ValueError("Product variant changed")
    price = float(amount(offer["price"]))
    snippet = section("price-section",5500).split('data-test="product-detail-add-to-cart-row"')[0]
    # Do not assume a targeted promotion applies to this account.
    original = re.search(r'data-test="product-detail-price-section-sale"[^>]*>([^<]+)',snippet)
    if original:
        old = re.sub(r"\s|Ft","",html.unescape(original[1]))
        price = max(price,float(amount(old)))
    elif re.search("neked|xtra|premium tag",folded(snippet)):
        raise ValueError("Conditional price")
    if not 0 < price < 1000000:
        raise ValueError("Invalid price")
    return dict(chain="Kifli",pid=pid,name=name,unit=u,size=size,low=price,high=price,
                key=expected,loose=False,source="Kifli",shops=None,all_shops=None)


async def fetch(session, wanted, today, tz):
    results = []
    for index,(pid,key,bought) in enumerate(wanted):
        if index:
            await asyncio.sleep(1.2)
        try:
            async with session.get("https://www.kifli.hu/"+pid+"-",timeout=ClientTimeout(total=15)) as r:
                if r.status in (403,429,503):
                    break
                r.raise_for_status()
                if r.url.host not in ("www.kifli.hu","kifli.hu"):
                    continue
                stamp = parsedate_to_datetime(r.headers["Date"]).astimezone(tz)
                if stamp.date()!=today:
                    continue
                raw = bytearray()
                async for part in r.content.iter_chunked(65536):
                    raw.extend(part)
                    if len(raw)>2500000:
                        raise ValueError("Oversized listing")
            item = await asyncio.to_thread(parse_listing,raw.decode("utf-8"),pid,key,bought)
            results.append(item)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError):
            continue
        except (ClientError,TimeoutError,OSError):
            if index>=2 and not results:
                break
    return results
