"""0.8.0: family access, "not this one", undo, usual price, Penny and Müller. Made-up data.
Run: python3 -I tests/test_080.py custom_components/gvh_arfigyelo"""
import sys, types, asyncio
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
# The real decorators wrap the function; keep the function so it can be called here.
api = sys.modules["homeassistant.components"].websocket_api
api.websocket_command = lambda schema: (lambda f: f)
api.async_response = lambda f: f


def admin_only(f):
    f.admin_only = True
    return f


api.require_admin = admin_only
from gvh import shopping
from gvh.shopping import Shopping, DEFAULTS, shopping_plan, find_products, search, web_search
from gvh.planner import plan, CHAINS
from gvh.generic import wish
T = date(2026, 12, 31)


def check(label, condition):
    assert condition, label
    print("ok  ", label)


def q(chain, name, price):
    return dict(chain=chain, pid=name, name=name, unit="l", size=1.0, low=price, high=price, category="Tej",
                key=None, generic="g_tej_2_8", loose=False, level=0, why_level="", source="GVH", shops=9, all_shops=9)


# Shops
check("Penny and Müller are shops", {"Penny", "Müller"} <= set(CHAINS))
check("typed shop names are understood", wish("tej penny")[1] == "Penny" and wish("fogkrém müller")[1] == "Müller")

# Usual price and "not this one"
rows = [[d, "Lidl", "Minta tej 2,8% 1 l", "l", 1.0, 1, price, ""] for d, price in
        (("2026-11-01", 399), ("2026-11-20", 449), ("2026-12-10", 429))]
QUOTES = [q("Penny", "Olcsó tej 2,8% 1 l", 299), q("Lidl", "Minta tej 2,8% 1 l", 409)]


def run(**extra):
    prefs = {**DEFAULTS, "shops": ["Lidl", "Penny"], "added": {"g_tej_2_8": {"qty": 1}}, **extra}
    return plan(rows, QUOTES, T, prefs)


def line(report):
    return next(x for s in report["best"]["stops"] for x in s["lines"])


r = run()
x = line(r)
check("Penny offer is planned", x["chain"] == "Penny")
check("usual price and cheapest paid are on the line", x["usual"] == 429 and x["best_paid"] == 399)
r = run(no={"g_tej_2_8": ["Penny|Olcsó tej 2,8% 1 l"]})
check("a rejected product is gone", line(r)["chain"] == "Lidl" and r["groups"][0]["rejected"] == 1)

# Undo and "not this one" as edits
service = Shopping.__new__(Shopping)
service.report = None
service.quotes = QUOTES
own = [{"uid": "own_0123456789ab", "text": "kenyér", "done": False}]
prefs = {**DEFAULTS, "added": {"g_tej_2_8": {"qty": 2}}, "own": list(own), "shops": ["Lidl"]}


def do(action, value, key=""):
    service.change(prefs, dict(action=action, value=value, key=key), T, [])


do("take", "")
check("the cart is emptied", prefs["added"] == {})
do("undo", True)
check("undo brings it back", prefs["added"] == {"g_tej_2_8": {"qty": 2}} and prefs["undo"] is None)
do("own", "", "own_0123456789ab")
check("a typed line is removed", prefs["own"] == [])
do("undo", True)
check("undo brings the typed line back", prefs["own"] == own)
do("not", "Penny|x", "g_tej_2_8")
check("not this one is kept", prefs["no"] == {"g_tej_2_8": ["Penny|x"]})
do("undo", True)
check("not this one can be undone", prefs["no"] == {})
do("family", True)
check("family switch", prefs["family"] is True and DEFAULTS["family"] is False)


# Who may do what
class Service:
    def __init__(self, family):
        self.family, self.edits, self.quotes = family, [], []

    async def load_prefs(self):
        return {**DEFAULTS, "family": self.family}

    async def refresh(self, force=False, edit=None):
        self.edits.append((force, edit))
        return {"audit": {"file": 1}, "coupons": [1], "coupon_state": 1, "errors": ["x"], "settings": {}}

    async def update_coupons(self):
        raise AssertionError("not for a family member")


def call(admin, family, msg):
    service = Service(family)
    hass, connection, out = MagicMock(), MagicMock(), {}
    hass.data = {shopping.STORE: service}
    connection.user.is_admin = admin
    connection.send_result = lambda i, result: out.update(result=result)
    connection.send_error = lambda i, code, text: out.update(error=code)
    asyncio.run(shopping_plan(hass, connection, {"id": 1, **msg}))
    return service, out


check("family off: a non-admin gets nothing", call(False, False, {})[1] == {"error": "unauthorized"})
s, out = call(False, True, {"refresh": True})
check("family on: reading works, never forced", out["result"]["coupons"] == [] and s.edits == [(False, None)])
check("private parts are left out", out["result"]["audit"] == {} and out["result"]["coupon_state"] is None)
for action in ("shop", "family", "travel", "card", "coupons", "size", "web", "hide", "fix", "kifli"):
    s, out = call(False, True, {"edit": {"action": action, "value": True}})
    assert out == {"error": "unauthorized"} and not s.edits, action
check("family on: settings stay with the admin", True)
s, out = call(False, True, {"edit": {"action": "add", "value": "x", "key": "g_tej_2_8", "shop": "Lidl", "level": 3}})
check("a family add cannot set shop or quality rules", s.edits == [(False, {"action": "add", "value": "x", "key": "g_tej_2_8"})])
s, out = call(True, False, {"edit": {"action": "shop", "value": True}})
check("the admin can do everything", "result" in out and out["result"]["coupons"] == [1])
check("price history search stays admin only", search.admin_only and web_search.admin_only)
print("0.8.0 ALL OK")
