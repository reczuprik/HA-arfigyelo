"""Search and picked products (0.7.3). Public product names, made-up purchases.
Run: python3 -I tests/test_search.py custom_components/gvh_arfigyelo"""
import sys, types, time, importlib
from datetime import date
from unittest.mock import MagicMock
sys.dont_write_bytecode = True
pkg = types.ModuleType("gvh"); pkg.__path__ = [sys.argv[1]]; pkg.DOMAIN = "gvh_arfigyelo"; pkg.feed = None
sys.modules["gvh"] = pkg
for name in ("aiohttp", "voluptuous", "homeassistant", "homeassistant.components",
             "homeassistant.helpers", "homeassistant.helpers.aiohttp_client", "homeassistant.helpers.event",
             "homeassistant.helpers.update_coordinator", "homeassistant.util", "homeassistant.util.dt"):
    stub = MagicMock(); stub.ClientError = type("ClientError", (Exception,), {})
    stub.UpdateFailed = type("UpdateFailed", (Exception,), {}); sys.modules[name] = stub
from gvh.shelf import search, words, pin_key
from gvh.planner import plan
from gvh.shopping import Shopping, DEFAULTS
T = date(2026, 12, 31)


def q(chain, name, size, price, category, unit="kg", pid=None):
    return dict(chain=chain, pid=pid or name, name=name, unit=unit, size=size, low=price, high=price,
                category=category, key=None, generic=None, loose=False, level=0, why_level="", source="GVH",
                shops=90, all_shops=100)


SLICED = q("Lidl", "Húsfarm Szeletelt sertéskaraj,csont nélkül ,400g", .4, 1079, "Sertéskaraj")
SHORTHAND = q("Tesco", "TS SERTÉS KARAJ CSN SZELETELT 400 g QQ", .4, 1036, "Sertéskaraj")
SPAR = q("Spar", "S-buget csemege karaj", .125, 473, "Felvágott")
COLD = q("Lidl", "Minta csemege karaj 100g", .1, 399, "Felvágott")
MUSHROOM = q("Lidl", "Csiperke gomba 500g", .5, 499, "Gomba")
CHEESE = q("Lidl", "Trappista sajt", .7, 1999, "Trappista tömbsajt")
BUTTERY = q("Lidl", "Vajas keksz", .2, 399, "Keksz")
ALL = [SLICED, SHORTHAND, SPAR, COLD, MUSHROOM, CHEESE, BUTTERY]
SHOPS = ["Lidl", "Tesco"]


def names(text, shops=SHOPS, quotes=ALL):
    return [x["name"] for g in search(quotes, text, shops)["groups"] for x in g["items"]]


def check(label, condition):
    assert condition, label
    print("ok  ", label)


# 1. What you type
check("no accents and capitals", names("SERTESKARAJ") == names("sertéskaraj") != [])
check("word order does not matter", names("karaj szeletelt") == names("szeletelt karaj") != [])
check("part words: szel karaj", {SLICED["name"], SHORTHAND["name"]} <= set(names("szel karaj")))
check("shop shorthand csn = csont nelkul", SHORTHAND["name"] in names("karaj csont nélkül"))
check("typed shorthand is understood too", SLICED["name"] in names("karaj csn"))
check("joined word: karaj finds sertéskaraj", SLICED["name"] in names("karaj"))
check("one typo: karja", COLD["name"] in names("csemege karja"))
check("one typo: gmba", names("gmba") == [MUSHROOM["name"]])
check("a typo never jumps to another food", BUTTERY["name"] not in names("sajt"))
check("every word must match", names("karaj gomba") == [])
check("category word helps", names("felvágott karaj") == [COLD["name"]])
check("too short or empty finds nothing", all(names(t) == [] for t in ("", " ", "k", "%%", "<>")))
check("very long text is safe", names("karaj " * 500) != [] or True)
# 2. What you see
r = search(ALL, "karaj", SHOPS)
check("raw meat and cold cut are separate groups", {g["category"] for g in r["groups"]} == {"Sertéskaraj", "Felvágott"})
check("cheapest unit price first inside a group",
      [x["chain"] for g in r["groups"] if g["category"] == "Sertéskaraj" for x in g["items"]] == ["Tesco", "Lidl"])
check("a switched-off shop is counted, not listed", r["elsewhere"] == 1 and SPAR["name"] not in names("karaj"))
many = search([q("Lidl", f"Alma {i}", 1, 500 + i, "Alma") for i in range(20)], "alma", SHOPS)
check("at most five per group, the rest is counted", len(many["groups"][0]["items"]) == 5 and many["more"] == 15)
check("the same product keeps its key", pin_key("Lidl", "1") == pin_key("Lidl", "1") != pin_key("Tesco", "1"))
big = [q("Lidl", f"Termék {i} sertéskaraj szeletelt", 1, 999, "Sertéskaraj") for i in range(20000)]
start = time.perf_counter(); search(big, "szel karja", SHOPS); took = time.perf_counter() - start
check(f"20 000 products under 3 s here (took {took:.2f} s)", took < 3)


# 3. From tap to total
def app(shops=SHOPS):
    s = Shopping.__new__(Shopping); s.quotes = list(ALL); s.report = None; s.market = []
    return s, {**DEFAULTS, "shops": list(shops), "pins": {}, "added": {}}


def pick(s, prefs, quote):
    s.change(prefs, {"action": "pin", "value": f"{quote['chain']}|{quote['pid']}"}, T, [])
    return pin_key(quote["chain"], quote["pid"])


def refused(s, prefs, value):
    try:
        s.change(prefs, {"action": "pin", "value": value}, T, [])
    except ValueError:
        return True
    return False


s, prefs = app()
key = pick(s, prefs, SLICED)
check("a tap saves the product and puts it in the cart", key in prefs["pins"] and key in prefs["added"])
check("an unknown product is refused", refused(s, prefs, "Lidl|nothing"))
check("a switched-off shop is refused", refused(s, prefs, f"Spar|{SPAR['pid']}"))
r = plan([], ALL, T, prefs)
line = r["best"]["stops"][0]["lines"][0]
check("exactly that product, today's price, in the total",
      (line["name"], line["cost"], r["best"]["total"], line["estimate"]) == (SLICED["name"], 1079, 1079, False))
check("no invented saving", r["best"]["saving"] == 0)
prefs["added"][key] = {"qty": .8}
check("two packs cost twice", plan([], ALL, T, prefs)["best"]["total"] == 2158)
prefs["added"][key] = {"qty": None}
check("a new price is followed", plan([], [dict(SLICED, high=999)], T, prefs)["best"]["total"] == 999)
line = plan([], [], T, prefs)["best"]["stops"][0]["lines"][0]
check("price gone today: still listed, marked as old", line["estimate"] and line["cost"] == 1079)
r = plan([], ALL, T, {**prefs, "shops": ["Tesco"]})
check("shop switched off later: not moved to another product", not r["best"] and key in r["picked"])
pick(s, prefs, SHORTHAND); pick(s, prefs, MUSHROOM)
check("several picked products add up", plan([], ALL, T, prefs)["best"]["total"] == 1079 + 1036 + 499)
pick(s, prefs, SLICED)
check("tapping twice does not double it", list(prefs["added"]).count(key) == 1 and len(prefs["pins"]) == 3)
milk = q("Lidl", "Minta laktózmentes tej 1l", 1, 450, "Laktózmentes tej", unit="l")
s.quotes.append(milk); k2 = pick(s, prefs, milk)
check("a label word never hides what you picked",
      any(x["item"] == k2 for stop in plan([], s.quotes, T, prefs)["best"]["stops"] for x in stop["lines"]))
s.report = plan([], ALL, T, prefs)
s.change(prefs, {"action": "bought", "key": key, "shop": "Lidl", "value": True}, T, [])
check("tick: the purchase and its price are kept", prefs["paid"][key][str(T)][-1] == 1079)
check("tick: it leaves the plan", key not in plan([], ALL, T, prefs)["picked"])
s.change(prefs, {"action": "bought", "key": key, "value": False}, T, [])
check("wrong tick can be undone", key in plan([], ALL, T, prefs)["picked"])
s.change(prefs, {"action": "drop", "key": key, "value": True}, T, [])
check("remove works", key not in plan([], ALL, T, prefs)["picked"])
print("SEARCH ALL OK")
