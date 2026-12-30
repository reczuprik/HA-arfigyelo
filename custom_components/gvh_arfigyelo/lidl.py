"""Lidl Plus coupons: read them once a day, switch on the free ones, use the clear prices in the cart.

Unofficial: the same requests as the Lidl Plus app. The login file is made once on a PC (lidl_login.py)
and stays in /config/gvh_arfigyelo/. Only accounts.lidl.com,
segments.lidlplus.com and coupons.lidlplus.com are called.
Never spends points: a coupon with any sign of a points price is only shown.
"""
from __future__ import annotations
import asyncio
import base64
from datetime import datetime, timezone
import json
import logging
import re
from aiohttp import ClientError, ClientTimeout
from .prices import folded
from .regulars import tokens

AUTH = "https://accounts.lidl.com/connect/token"
API = "https://coupons.lidlplus.com"
SEGMENTS = "https://segments.lidlplus.com/api/v1/usersegments/HU"
# The app uses the first one. The others are older addresses, asked only if the ones before do not answer.
LISTS = {"v4": "/app/api/v4/promotionslist", "v2": "/api/v2/HU", "v1": "/app/api/v1/promotionslist"}
SWITCH = {"v4": "/app/api/v2/promotions/{}/activation", "v2": "/api/v1/HU/{}/activation",
          "v1": "/app/api/v1/promotions/{}/activation"}
PROTOCOL = "2"          # raise it when the addresses change: then a failed day is tried again after the update
MAX_BYTES = 4 * 1024 * 1024
MOST = 80               # activations in one day
CARD = "Lidl Plus kupon"
POINTS = re.compile(r"point|pont(?!os)", re.I)
CONDITION = re.compile(r"\+|\bdb\b|darab|felett|vasarlas|legalabb|minimum|min\.|ingyen|ajandek|akar|pont|kedvezmeny.*\bft\b|\bft\b.*kedvezmeny")
_LOGGER = logging.getLogger(__name__)


class LoginNeeded(Exception):
    """Lidl does not accept the saved login any more."""


async def _json(session, method, url, headers, data=None):
    async with session.request(method, url, headers=headers, data=data, timeout=ClientTimeout(total=20),
                               allow_redirects=False) as r:
        body = bytearray()
        async for chunk in r.content.iter_chunked(65536):
            body.extend(chunk)
            if len(body) > MAX_BYTES:
                raise ValueError("Too large")
        if not 200 <= r.status < 300:
            return r.status, None
        try:
            return r.status, json.loads(body) if body.strip() else {}
        except ValueError:
            return r.status, {} if method == "POST" else None


async def login(session, saved, keep):
    """A short-lived access token. Lidl may replace the saved login: the new one is stored at once."""
    basic = base64.b64encode(b"LidlPlusNativeClient:secret").decode()
    try:
        status, answer = await _json(session, "POST", AUTH, {
            "Authorization": "Basic " + basic, "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded"},
            {"grant_type": "refresh_token", "refresh_token": saved["refresh_token"]})
    except (ClientError, TimeoutError) as exc:
        raise ValueError(f"login: {type(exc).__name__}") from None
    if status in (400, 401, 403):
        raise LoginNeeded
    if not answer or not answer.get("access_token"):
        raise ValueError(f"Lidl login answered {status}")
    if answer.get("refresh_token") and answer["refresh_token"] != saved["refresh_token"]:
        await keep({"refresh_token": answer["refresh_token"]})
    return answer["access_token"]


def _headers(token, segments=""):
    head = {"Authorization": "Bearer " + token, "App-Version": "17.9.3", "Operating-System": "Android",
            "App": "com.lidl.eci.lidlplus", "Accept-Language": "hu-HU", "Country": "HU", "Accept": "application/json",
            "User-Agent": "ha-arfigyelo"}
    return {**head, "Segment-Ids": segments} if segments else head


async def _segments(session, token):
    """Without these ids Lidl leaves out the personal coupons. Not having them is no error."""
    try:
        _, answer = await _json(session, "GET", SEGMENTS, _headers(token))
    except (ClientError, TimeoutError, ValueError):
        return ""
    if isinstance(answer, dict):
        answer = next((answer[k] for k in ("segmentIds", "segments", "ids", "data") if isinstance(answer.get(k), list)), [])
    ids = [(x.get("id") or x.get("segmentId")) if isinstance(x, dict) else x for x in answer or []]
    return ",".join(str(x) for x in ids if x and re.fullmatch(r"[\w.-]{1,80}", str(x)))


def _walk(value, key=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _walk(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from _walk(v, key)
    else:
        yield key, value


def costs_points(raw):
    for key, value in _walk(raw):
        if POINTS.search(key) and value not in (None, False, 0, "", "0"):
            return True
        if isinstance(value, str) and not value.startswith("http") and re.search(r"\bpont(?!os)", folded(value)):
            return True
    return False


def coupon(raw, source):
    """One coupon in our own form, or None if it has no title or id."""
    number = raw.get("promotionId") or raw.get("id") if source == "v1" else raw.get("id") or raw.get("promotionId")
    title = str(raw.get("title") or "").strip()
    if not number or not title or not re.fullmatch(r"[\w.-]{1,80}", str(number)):
        return None
    period = raw.get("validity") if isinstance(raw.get("validity"), dict) else {}
    offer = []
    for key, value in _walk({k: v for k, v in raw.items() if re.search(r"offer|discount", k, re.I)}):
        text = str(value).strip()
        if isinstance(value, str) and text and not re.search(r"color|image|url|id$|type", key, re.I) and text not in offer:
            offer.append(text[:120])
    return {"id": str(number), "source": source, "title": title[:160], "offer": " · ".join(offer)[:240],
            "start": str(raw.get("startValidityDate") or period.get("start") or ""),
            "end": str(raw.get("endValidityDate") or period.get("end") or ""),
            "active": raw.get("isActivated") is True, "known": isinstance(raw.get("isActivated"), bool),
            "points": costs_points(raw)}


def running(c, now):
    try:
        when = [datetime.fromisoformat(c[k]) for k in ("start", "end")]
    except ValueError:
        return False
    when = [w if w.tzinfo else w.replace(tzinfo=timezone.utc) for w in when]
    return when[0] <= now < when[1]


async def _lists(session, headers):
    trouble = []
    for source, path in LISTS.items():
        try:
            status, answer = await _json(session, "GET", API + path, headers)
        except (ClientError, TimeoutError, ValueError) as exc:
            trouble.append(f"{source} {type(exc).__name__}")
            continue
        if not isinstance(answer, dict) or not isinstance(answer.get("sections"), list):
            trouble.append(f"{source} {status}")
            continue
        found = {}
        for section in answer["sections"]:
            for raw in (section.get("coupons") or []) + (section.get("promotions") or []):
                if (c := coupon(raw, source)):
                    found.setdefault((folded(c["title"]), c["offer"], c["end"][:10]), c)
        return list(found.values())
    raise ValueError("lists: " + ", ".join(trouble))


async def update(session, saved, keep, activate, pause=.5):
    """All running coupons, after switching on the free ones."""
    token = await login(session, saved, keep)
    headers = _headers(token, await _segments(session, token))
    now = datetime.now(timezone.utc)
    coupons = [c for c in await _lists(session, headers) if running(c, now)]
    todo = [c for c in coupons if activate and c["known"] and not c["active"] and not c["points"]][:MOST]
    tried = failed = 0
    for c in todo:
        new = c["source"] == "v4"
        try:
            status, _ = await _json(session, "POST", API + SWITCH[c["source"]].format(c["id"]),
                                    {**headers, "Content-Type": "application/json", "Action-Location": "COUPON_LIST"}
                                    if new else headers, '{"articleSelection":[]}' if new else None)
        except (ClientError, TimeoutError):
            status = 0
        tried += 1
        failed = 0 if 200 <= status < 300 else failed + 1
        if failed == 3:
            _LOGGER.warning("Lidl did not switch on 3 coupons in a row, last answer %s", status)
            break
        await asyncio.sleep(pause)
    if tried:
        # Believe the list, not our own click.
        try:
            coupons = [c for c in await _lists(session, headers) if running(c, now)]
        except ValueError:
            pass
    return sorted(({k: v for k, v in c.items() if k != "known"} for c in coupons),
                  key=lambda c: (not c["active"], c["points"], c["title"]))


def new_price(c, shelf):
    """The price with this coupon, only if the coupon is plain: one percentage or one price."""
    text = folded(c["offer"])
    if not text or CONDITION.search(text):
        return None
    percent = set(re.findall(r"(\d{1,2})\s*%", text))
    price = {re.sub(r"\D", "", x) for x in re.findall(r"(\d[\d .\xa0]*)\s*ft\b", text)}
    if len(percent) == 1 and not price:
        result = shelf * (100 - int(percent.pop())) / 100
    elif len(price) == 1 and not percent:
        result = float(price.pop())
    else:
        return None
    return round(result) if shelf * .3 <= result < shelf else None


def fits(c, name):
    """All words of the coupon must be in the product name, at least two. One word ("vaj") says too little."""
    want, has = tokens(c["title"]), tokens(name)
    return len(want[0]) >= 2 and want[0] <= has[0] and want[2] <= has[2]


def with_coupons(quotes, coupons):
    """Lidl offers with the coupon price for one pack. Marks the coupons that were used."""
    usable = [c for c in coupons if c["active"] and not c["points"]]
    result = []
    for q in quotes:
        prices = [p for c in usable if q["chain"] == "Lidl" and fits(c, q["name"]) and (p := new_price(c, q["high"]))]
        result.append(dict(q, low=min(prices), high=min(prices), shelf=q["high"], card=CARD, once=True) if prices else q)
    return result
