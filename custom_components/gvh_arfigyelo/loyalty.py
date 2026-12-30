"""Clubcard and other loyalty-card prices from the public GVH site.

The daily GVH workbook has the price everyone pays, sales included. The price for card holders is only
on the site, by category. We read the categories of your own products, once a day. Nothing is sent
except the category number. By the GVH rules, coupons and "buy more" offers are not in these prices.
"""
from __future__ import annotations
import asyncio
import json
import logging
from aiohttp import ClientError, ClientTimeout

URL = "https://arfigyelo.gvh.hu/api/products-by-category/{}?limit={}&offset={}"
PAGE = 500
MAX_BYTES = 8 * 1024 * 1024
LOWEST = .4          # below 40% of the shelf price it is almost surely a typing mistake in the source
CARDS = {"Tesco": "Clubcard", "Auchan": "Auchan-kártya"}
_LOGGER = logging.getLogger(__name__)


def read(body):
    """({"chain|product": card price} of one page, how many products it had, the total)."""
    data = json.loads(body)
    found = {}
    for product in data["products"]:
        for shop in product["pricesOfChainStores"]:
            if shop["name"] not in CARDS:
                continue
            usual = [p["amount"] for p in shop["prices"] if p["type"] != "LOYALTY"]
            card = [p["amount"] for p in shop["prices"] if p["type"] == "LOYALTY" and p["sameAmountEverywhere"]]
            if usual and card and min(usual) * LOWEST <= card[0] < min(usual):
                found[f"{shop['name']}|{product['id']}"] = float(card[0])
    return found, len(data["products"]), int(data.get("count") or 0)


async def fetch(session, wanted, pause=.3):
    """Card prices of these categories, and the categories that answered. A failed one is tried later."""
    prices, done, failures = {}, [], 0
    for category in wanted:
        try:
            found, offset = {}, 0
            for _ in range(20):
                url = URL.format(int(category), PAGE, offset)
                async with session.get(url, timeout=ClientTimeout(total=40)) as response:
                    response.raise_for_status()
                    body = bytearray()
                    async for chunk in response.content.iter_chunked(65536):
                        body.extend(chunk)
                        if len(body) > MAX_BYTES:
                            raise ValueError("Too large")
                part, count, total = read(body)
                found |= part
                offset += count
                if not count or offset >= total:
                    break
                await asyncio.sleep(pause)
            prices |= found
            done.append(str(category))
            failures = 0
        except (ClientError, TimeoutError, ValueError, KeyError, TypeError) as exc:
            _LOGGER.debug("No card prices for category %s: %s", category, exc)
            failures += 1
            if failures == 3:
                break                    # the site has a problem: leave it alone until the next round
        await asyncio.sleep(pause)
    return prices, done


def with_cards(quotes, prices, cards):
    """The same offers with the card price where you have that card. The shelf price stays visible."""
    result = []
    for q in quotes:
        price = prices.get(f"{q['chain']}|{q['pid']}") if q["chain"] in cards else None
        result.append(dict(q, low=price, high=price, shelf=q["high"], card=CARDS[q["chain"]])
                      if price and price < q["high"] else q)
    return result


def categories(catalog, report, quotes, cards):
    """The GVH categories where your products could have a card price."""
    keys = {g["key"] for g in report["groups"]}
    wanted = {(q["chain"], q["pid"]) for q in quotes if q["chain"] in cards and
              (q["key"] in keys or q["generic"] in keys)}
    wanted |= {(o["chain"], o["pid"]) for g in report["groups"] for o in g["offers"] if o["chain"] in cards}
    return sorted({o.category_id for o in catalog.offers.values() if (o.chain, o.pid) in wanted}, key=int)
