"""The page in a real browser with a made-up Home Assistant. Needs playwright; not run by CI.
Run: python3 -I tests/test_page.py custom_components/gvh_arfigyelo [folder for screenshots]"""
import sys, types, json
from datetime import date
from playwright.sync_api import sync_playwright
sys.dont_write_bytecode = True
base = sys.argv[1]; shots = sys.argv[2] if len(sys.argv) > 2 else None
pkg = types.ModuleType("gvh"); pkg.__path__ = [base]; sys.modules["gvh"] = pkg
from gvh.planner import plan, DEAL
from gvh.shelf import search, pin_key
from gvh.generic import GROUPS, ITEMS, LEVELS
T = date(2026, 12, 31)


def q(chain, name, size, price, category):
    return dict(chain=chain, pid=name, name=name, unit="kg", size=size, low=price, high=price, category=category,
                key=None, generic=None, loose=False, level=0, why_level="", source="GVH", shops=9, all_shops=9)


RAW = q("Lidl", "Húsfarm Szeletelt sertéskaraj,csont nélkül ,400g", .4, 1079, "Sertéskaraj")
EVIL = q("Lidl", 'Karaj <img src=x onerror="window.hacked=1">', .1, 100, "Felvágott")
QUOTES = [RAW, q("Tesco", "TS SERTÉS KARAJ CSN SZELETELT 400 g QQ", .4, 1036, "Sertéskaraj"),
          q("Lidl", "Minta csemege karaj 100g", .1, 399, "Felvágott"), EVIL]
SHOPS = ["Lidl", "Tesco"]


def report(picked):
    prefs = {"shops": SHOPS, "added": {}, "pins": {}, "watch": [], "own": [], "diet": {}, "travel": {},
             "deal": DEAL, "cards": [], "stock": {}, "qty": {}, "sizes": {}, "hidden": [], "level": {}, "fix": {}, "web": {},
             "kifli": False, "alerts": True, "coupons": True, "webshop": True, "single": False, "stop": 1000}
    for x in picked:
        key = pin_key(x["chain"], x["pid"])
        prefs["added"][key] = {"qty": None}
        prefs["pins"][key] = {n: x[n] for n in ("chain", "pid", "name", "unit", "size")} | {"price": x["high"]}
    r = plan([], QUOTES, T, prefs)
    r.update(live=True, errors=[], settings=prefs, audit={}, cards={}, web_count=0, card_count=0, coupons=[],
             coupon_state=None, price_count=0, wanted=0, catalog={"groups": GROUPS, "levels": LEVELS,
             "items": [[k, i["group"], i["hu"], i["en"], i["unit"], i["amount"]] for k, i in ITEMS.items()]})
    return json.loads(json.dumps(r, default=str))


DATA = {"empty": report([]), "picked": report([RAW]),
        "found": {t: search(QUOTES, t, SHOPS) for t in ("karaj", "szel karaj", "sajt")}}
HOME = """<meta charset=utf-8><meta name=viewport content="width=device-width"><style>
body{margin:0;height:780px}
.dark{--primary-background-color:#111b2a;--primary-text-color:#eeeeee;--card-background-color:#1c2640;--divider-color:#33405a;--secondary-text-color:#9aa8c0;--primary-color:#d8824a}
.light{--primary-background-color:#ffffff;--primary-text-color:#212121;--card-background-color:#ffffff;--divider-color:#e0e0e0;--secondary-text-color:#727272;--primary-color:#d8824a}
</style>"""
MOCK = """d=>{window.calls=[];window.fail=false;window.slow={};const e=document.createElement('gvh-history-panel');document.body.append(e);window.page_=e;
e.hass={language:'hu',callWS:async m=>{window.calls.push(m);
 if(m.type==='gvh_arfigyelo/find'){await new Promise(r=>setTimeout(r,window.slow[m.query]||20));if(window.fail)throw 1;return d.found[m.query]||{groups:[],more:0,elsewhere:0}}
 return m.edit&&m.edit.action==='pin'?d.picked:d.empty}}}"""


def check(label, condition):
    assert condition, label
    print("ok  ", label)


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for theme, width in (("light", 390), ("dark", 390), ("light", 320), ("dark", 1200)):
        g = browser.new_page(viewport={"width": width, "height": 780}); errors = []
        g.on("pageerror", lambda e: errors.append(str(e)))
        g.route("http://ha.test/", lambda r: r.fulfill(body=HOME, content_type="text/html"))
        g.goto("http://ha.test/"); g.evaluate("t=>document.body.className=t", theme)
        g.add_script_tag(path=base + "/panel.js"); g.evaluate(MOCK, DATA)
        find = g.locator("#find"); find.wait_for()
        finds = lambda: g.evaluate("calls.filter(c=>c.type==='gvh_arfigyelo/find').map(c=>c.query)")
        find.press_sequentially("szel karaj", delay=40); g.locator(".offer").first.wait_for()
        check(f"{theme} {width}: one search after typing stops", finds() == ["szel karaj"])
        check("groups have headings", g.locator("#shelf h3").all_inner_texts() == ["SERTÉSKARAJ"])
        find.fill("karaj"); g.locator("#shelf h3").nth(1).wait_for()
        check("shop, pack and price on a line", "400 g" in g.locator(".offer", has_text="Húsfarm").inner_text()
              and "1079 Ft" in g.locator(".offer", has_text="Húsfarm").inner_text())
        check("shop and pack line stays visible under a long name", all(g.evaluate(
            "()=>[...page_.shadowRoot.querySelectorAll('.offer small')].map(e=>{const b=e.closest('button').getBoundingClientRect(),r=e.getBoundingClientRect();return r.height>0&&r.bottom<=b.bottom+1})")))
        check("the five menus are on one row", g.evaluate(
            "()=>new Set([...page_.shadowRoot.querySelectorAll('.tabs button')].map(b=>b.offsetTop)).size") == 1)
        check("a product name cannot run code", g.evaluate("window.hacked") is None and g.locator("#shelf img").count() == 0)
        wide = g.evaluate("page_.scrollWidth>page_.clientWidth")
        check("no sideways scrolling", not wide)
        colours = g.evaluate("""()=>{const r=page_.shadowRoot,s=(q,p)=>getComputedStyle(r.querySelector(q))[p];
          return [getComputedStyle(page_).backgroundColor,s('.offer','color'),s('#cart','backgroundColor'),s('.box','backgroundColor')]}""")
        want = {"light": ["rgb(255, 255, 255)", "rgb(33, 33, 33)", "rgb(216, 130, 74)", "rgb(255, 255, 255)"],
                "dark": ["rgb(17, 27, 42)", "rgb(238, 238, 238)", "rgb(216, 130, 74)", "rgb(28, 38, 64)"]}[theme]
        check(f"colours come from the {theme} theme", colours == want)
        if shots:
            g.screenshot(path=f"{shots}/search-{theme}-{width}.png")
        g.locator(".offer", has_text="Húsfarm").click(); g.locator(".cartline").first.wait_for()
        sent = g.evaluate("calls.filter(c=>c.edit).map(c=>c.edit)")
        check("a tap sends exactly that product", sent == [{"action": "pin", "value": f"Lidl|{RAW['pid']}"}])
        line = g.locator(".cartline").first.inner_text()
        check("the cart shows it with price and pack count", "1079 Ft" in line and "1 ×" in line)
        check("the search box is empty again", find.input_value() == "")
        if shots:
            g.screenshot(path=f"{shots}/cart-{theme}-{width}.png")
        g.locator(".cartline [data-qtyset]").nth(1).click()
        check("plus adds one whole pack", g.evaluate("calls.at(-1).edit.value") == .8)
        g.evaluate("slow.sajt=900"); find.fill("sajt"); g.wait_for_timeout(400); find.fill("karaj")
        g.wait_for_timeout(1100)
        check("a late old answer does not replace the new one", g.locator(".offer").count() > 0)
        find.fill("zzzz"); g.wait_for_timeout(500)
        check("no result says so, and the typed line stays possible",
              "nincs bolti ár" in g.locator("#shelf").inner_text() and g.locator("#typed").is_visible())
        g.evaluate("window.fail=true"); find.fill("alma"); g.wait_for_timeout(500)
        check("a failed search says so", "nem kereshetők" in g.locator("#shelf").inner_text())
        g.evaluate("window.fail=false; page_.plan=" + json.dumps(DATA["picked"]))
        for tab, expect in (("deals", None), ("regular", "Húsfarm"), ("prefs", "Árkereső"), ("help", "karaj"), ("cart", "Húsfarm")):
            g.locator(f"#{tab}").click(); g.wait_for_timeout(150)
            text = g.locator("#shopping").inner_text()
            check(f"{tab} page opens with a picked product", bool(text) and (not expect or expect in text) and errors == []
                  and not g.evaluate("page_.scrollWidth>page_.clientWidth"))
        check("no page errors", errors == [])
        g.close()
print("PAGE ALL OK")

# 0.8.0: the new buttons, the ticket, and what a family member sees.
MILK = [q("Lidl", "Minta tej 2,8% 1 l", 1.0, 409, "Tej") | {"unit": "l", "generic": "g_tej_2_8"},
        q("Penny", "Olcsó tej 2,8% 1 l", 1.0, 299, "Tej") | {"unit": "l", "generic": "g_tej_2_8"}]
ROWS = [[d, "Lidl", "Minta tej 2,8% 1 l", "l", 1.0, 1, p, ""] for d, p in
        (("2026-11-01", 399), ("2026-11-20", 449), ("2026-12-10", 429))]
full = report([])
prefs = full["settings"] | {"shops": ["Lidl", "Penny"], "added": {"g_tej_2_8": {"qty": 1}}, "family": True,
                            "undo": {"day": str(T), "added": {}}}
r = plan(ROWS, MILK, T, prefs)
full.update({k: r[k] for k in r}); full["settings"] = prefs
MORE = json.loads(json.dumps(full, default=str))
HASS = """([d,admin])=>{window.calls=[];const e=document.createElement('gvh-history-panel');document.body.append(e);window.page_=e;
e.hass={language:'hu',user:{is_admin:admin},callWS:async m=>{window.calls.push(m);return d}}}"""

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for admin, width in ((True, 390), (False, 390), (True, 1200)):
        g = browser.new_page(viewport={"width": width, "height": 900}); errors = []
        g.on("pageerror", lambda e: errors.append(str(e)))
        g.route("http://ha.test/", lambda r: r.fulfill(body=HOME, content_type="text/html"))
        g.goto("http://ha.test/"); g.evaluate("document.body.className='light'")
        g.add_script_tag(path=base + "/panel.js"); g.evaluate(HASS, [MORE, admin])
        g.locator(".cartline").first.wait_for()
        who = "admin" if admin else "family"
        check(f"{who} {width}: no drop-down lists", g.locator("select").count() == 0)
        check("settings and products tabs only for the admin", g.locator("#prefs").is_visible() == admin
              and g.locator("#regular").is_visible() == admin)
        g.locator("[data-undo]").click()
        check("undo sends undo", g.evaluate("calls.at(-1).edit.action") == "undo")
        g.locator('[data-go="ticket"]').click(); g.locator("[data-not]").first.wait_for()
        text = g.locator("#shopping").inner_text()
        check("the ticket shows what you usually pay and the shop coverage", "Te általában: 429 Ft" in text and "9/9 üzletben" in text)
        check("details button only for the admin", g.locator("[data-jump]").first.is_visible() == admin)
        if shots:
            g.screenshot(path=f"{shots}/ticket-{who}-{width}.png")
        g.locator("[data-not]").first.click()
        check("not this one names the product", g.evaluate("calls.at(-1).edit") == {"action": "not", "key": "g_tej_2_8", "value": "Penny|Olcsó tej 2,8% 1 l"})
        check("only the cart command is used", set(g.evaluate("calls.map(c=>c.type)")) == {"gvh_arfigyelo/plan"})
        if admin:
            for tab in ("regular", "prefs"):
                g.locator(f"#{tab}").click(); g.wait_for_timeout(200)
                g.evaluate("page_.shadowRoot.querySelectorAll('#shopping details').forEach(d=>d.open=true)")
                check(f"{tab} has no drop-downs and no sideways scrolling", g.locator("select").count() == 0
                      and not g.evaluate("page_.scrollWidth>page_.clientWidth"))
                if shots:
                    g.screenshot(path=f"{shots}/{tab}-{width}.png", full_page=True)
            g.locator('[data-nav="compare"]').click(); g.wait_for_timeout(200)
            check("price search uses tap choices", g.locator("select").count() == 0 and g.locator('input[type=radio][name=chain]').count() == 11)
        check("no page errors", errors == [])
        g.close()
print("PAGE 0.8.0 OK")
