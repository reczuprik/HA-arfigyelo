"""One planner per HA instance. Private data stay outside www and custom_components."""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
import csv
import hashlib
import json
import logging
from pathlib import Path
import os
import re
import tempfile
from uuid import uuid4

import voluptuous as vol
from aiohttp import ClientError
from homeassistant.components import persistent_notification, websocket_api
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util.dt import async_get_time_zone
from . import DOMAIN,feed
from .prices import folded
from .planner import plan, offers, sized_rows, CHAINS, DEAL, LABELS, PREFERRED
from .matching import load_own
from .generic import GROUPS, HUNGARIAN, ITEMS, LEVELS, find, wish
from .loyalty import CARDS, categories, fetch as fetch_cards, with_cards
from . import lidl, shelf, webshop
from .regulars import Index
from .prices import FIELDS, csv_output
from .purchases import load_receipts, normalized_history, pack
from .kifli import targets,fetch

_LOGGER=logging.getLogger(__name__)
STORE=DOMAIN+"_planner"
DEFAULTS={"diet":{},"shops":list(PREFERRED),"single":False,"stock":{},"qty":{},"sizes":{},"travel":{},"kifli":False,"alerts":True,
          "hidden":[],"bought":{},"paid":{},"own":[],"pins":{},"stop":1000,"watch":[],"level":{},"added":{},"cards":["Tesco","Auchan","Rossmann+"],"coupons":True,
          "webshop":True,"web":{},"fix":{},"deal":DEAL,"no":{},"undo":None,"family":False}
# What a household member without admin rights may do, once you switched family access on.
FAMILY={"add","drop","bought","own","say","pin","take","suggest","diet","not","undo"}
ALL_CARDS={**CARDS,**{c:c for c in webshop.CARDS}}
CATALOG={"items":[[k,i["group"],i["hu"],i["en"],i["unit"],i["amount"]] for k,i in ITEMS.items()],
         "groups":GROUPS,"levels":LEVELS}
KEY=re.compile(r"[xp]_[0-9a-f]{12}")
REPEAT_DAYS=7
NOTICE="gvh_arfigyelo_trip"


def save_json(path, obj):
    path.parent.mkdir(exist_ok=True,parents=True)
    file=tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False)
    try:
        with file:
            json.dump(obj,file,ensure_ascii=False,allow_nan=False)
        os.replace(file.name,path)
    finally:
        Path(file.name).unlink(missing_ok=True)


def read_json(path):
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def lookup(quotes, query, unit, chain):
    words=folded(query).split()
    if not words:
        return []
    found=[]
    for q in quotes:
        if unit and q["unit"]!=unit or chain and q["chain"]!=chain:
            continue
        label=folded(" ".join((q["name"],q["pid"],q.get("category",""),q["chain"])))
        if all(word in label for word in words):
            found.append(q)
    return sorted(found,key=lambda x:(x["unit"],x["high"]/x["size"],x["name"]))[:100]


def tracked(report, watch):
    """Offers whose price is saved every day: what your regulars match, plus what you chose to watch."""
    found={(w["chain"],w["pid"]):w["name"] for w in watch}
    for group in report["groups"]:
        for o in group["offers"][:6]:
            if o["source"]=="GVH":
                found.setdefault((o["chain"],o["pid"]),o["name"])
    return found


def save_prices(folder, catalog, wanted):
    """Merge newly watched items into today's history without replacing earlier observations."""
    path=folder/"prices"/f"{catalog.day}.csv"
    old=[]
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as src:
            reader=csv.reader(src, delimiter=";")
            if tuple(next(reader, ())) != FIELDS:
                return
            old=list(reader)
    missing=set(wanted)-{(r[5],r[1]) for r in old if len(r)==len(FIELDS)}
    if not missing:
        return
    with csv_output(path,FIELDS) as write:
        for row in old:
            write(row)
        for key in sorted(missing):
            if key[::-1] in catalog.offers:
                write(catalog.offers[key[::-1]].row(catalog.day))


def own_products(folder):
    path=folder/"products.json"
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


class Shopping:
    def __init__(self,hass):
        self.hass=hass
        self.folder=Path(hass.config.path(DOMAIN))
        self.config=self.folder/"basket.json"
        self.lock=asyncio.Lock()
        self.market=[]
        self.gvh_day=None
        self.cards={}                    # {"day", "done": categories, "prices"}
        self.coupon_lock=asyncio.Lock()  # the login may change at every use: never two at once
        self.coupons={}                  # {"day", "tries", "state", "list"}
        self.web={}                      # {"day", "tries", "auto", "prices"}
        self.web_lock=asyncio.Lock()
        self.names=(None,[])             # (day, every product address of the web shops)
        self.own_rules=False
        self.report=None
        self.history=[]
        self.kday=None
        self.online=[]
        self.entries=set()
        self.listeners=set()
        self.index=(None,None)
        self.cancel=None

    async def attach(self,entry):
        self.entries.add(entry.entry_id)
        if not self.cancel:
            self.cancel=async_track_time_interval(self.hass,self.tick,timedelta(minutes=30))
            self.hass.async_create_background_task(self.tick(), "GVH daily shopping plan")

    def detach(self,entry):
        self.entries.discard(entry.entry_id)
        if not self.entries and self.cancel:
            self.cancel()
            self.cancel=None
            self.report=None
            persistent_notification.async_dismiss(self.hass,NOTICE)

    async def load_prefs(self,upgrade=False):
        job=self.hass.async_add_executor_job
        saved=await job(read_json,self.config)
        prefs={**DEFAULTS,**saved}
        prefs["deal"]={**DEAL,**prefs["deal"]}
        if "shops" not in saved:
            # An update keeps every shop you had. Only a new install starts with the short list.
            old=upgrade or await job(lambda:self.config.is_file() or (self.folder/"prices").is_dir())
            prefs["shops"]=list(CHAINS if old else PREFERRED)
            await job(save_json,self.config,prefs)
        return prefs

    async def adopt(self,entry):
        """Take over a version 1 price sensor. Its saved CSV stays where it is."""
        async with self.lock:
            job=self.hass.async_add_executor_job
            prefs=await self.load_prefs(upgrade=True)
            item={"chain":entry.data["chain"],"pid":entry.data["product_id"],"file":entry.entry_id,
                  "name":entry.title.removeprefix(entry.data["chain"]+" · ")}
            prefs["watch"]=[w for w in prefs["watch"] if (w["chain"],w["pid"])!=(item["chain"],item["pid"])]+[item]
            await job(save_json,self.config,prefs)

    def line(self,key,shop=None):
        report=self.report or {}
        for option in ([report["best"]] if report.get("best") else [])+report.get("options",[])+report.get("singles",[]):
            for stop in option["stops"]:
                if not shop or stop["chain"]==shop:
                    for x in stop["lines"]:
                        if x["item"]==key:
                            return x
        return None

    async def tick(self,now=None):
        try:
            if self.entries:
                await self.refresh(force=True)
                if await self.update_coupons() | await self.update_cards():
                    await self.refresh(force=True)
                if await self.update_web():
                    await self.refresh(force=True)
        except Exception:
            _LOGGER.exception("Shopping plan update failed")

    async def update_coupons(self):
        async with self.coupon_lock:
            return await self._update_coupons()

    async def _update_coupons(self):
        """Lidl Plus coupons, once a day in the background. Does nothing without the login file."""
        job=self.hass.async_add_executor_job
        path,store=self.folder/"lidl_login.json",self.folder/"coupons.json"
        day=self.report["day"] if self.report else None
        saved=await job(read_json,path)
        if not day or not saved.get("refresh_token"):
            changed=bool(self.coupons)
            self.coupons={}
            return changed
        if not self.coupons:
            self.coupons=await job(read_json,store)
        old=self.coupons
        same=old.get("day")==day
        # A new login file, or switching the activation on, tries again. Otherwise at most three tries a day.
        activate=self.report["settings"]["coupons"]
        mark=hashlib.sha256(saved["refresh_token"].encode()).hexdigest()[:12]+lidl.PROTOCOL
        fresh=old.get("login")!=mark
        if same and not fresh and old.get("activate")==activate and (old["state"]!="error" or old["tries"]>=3):
            return False
        if old.get("state")=="login" and not fresh:
            return False
        async def keep(token):
            nonlocal mark
            await job(save_json,path,token)
            mark=hashlib.sha256(token["refresh_token"].encode()).hexdigest()[:12]+lidl.PROTOCOL
        state,found="ok",old.get("list",[]) if same else []
        try:
            found=await lidl.update(async_get_clientsession(self.hass),saved,keep,activate)
        except lidl.LoginNeeded:
            state,found="login",[]
        except (ClientError,TimeoutError,ValueError,KeyError,TypeError,AttributeError,OSError) as exc:
            state="error"
            # Our own ValueErrors name the step and the status, never the login.
            _LOGGER.warning("Lidl coupons could not be read: %s",str(exc)[:200] if type(exc) is ValueError else type(exc).__name__)
        self.coupons={"day":day,"tries":(old["tries"] if same and not fresh else 0)+1,"state":state,"login":mark,"activate":activate,"list":found}
        await job(save_json,store,self.coupons)
        if state=="login":
            persistent_notification.async_create(self.hass,"A Lidl Plus bejelentkezés lejárt. Futtasd újra a gépeden: "
                "Lidl-belepes.cmd","Árfigyelő · Lidl kuponok",NOTICE+"_lidl")
        elif state=="ok":
            persistent_notification.async_dismiss(self.hass,NOTICE+"_lidl")
        return True

    async def update_cards(self):
        """Card prices come after the plan, in the background: the list never waits for them."""
        report=self.report
        if not (report and report["live"] and report["settings"]["cards"]):
            return False
        job=self.hass.async_add_executor_job
        path=self.folder/"cards.json"
        catalog=feed(self.hass).catalog
        day=str(catalog.day)
        loaded=False
        if self.cards.get("day")!=day:
            saved=await job(read_json,path)
            self.cards=saved if saved.get("day")==day else {"day":day,"done":[],"prices":{}}
            loaded=bool(self.cards["prices"])
        need=await job(categories,catalog,report,self.market,report["settings"]["cards"])
        need=[c for c in need if c not in self.cards["done"]]
        if not need:
            return loaded
        prices,done=await fetch_cards(async_get_clientsession(self.hass),need)
        self.cards={"day":day,"done":self.cards["done"]+done,"prices":self.cards["prices"]|prices}
        await job(save_json,path,self.cards)
        return loaded or bool(prices)

    async def web_names(self,day):
        """The product lists of the two web shops, read once a week. An old list is better than none."""
        job=self.hass.async_add_executor_job
        path=self.folder/"web_names.json"
        if not self.names[0]:
            saved=await job(read_json,path)
            self.names=(saved.get("day"),saved.get("names",[]))
        if not self.names[0] or self.names[0]<=str(day-timedelta(days=7)):
            try:
                self.names=(str(day),await webshop.names(async_get_clientsession(self.hass)))
                await job(save_json,path,{"day":self.names[0],"names":self.names[1]})
            except (ClientError,TimeoutError,ValueError) as exc:
                _LOGGER.warning("The web shop product lists cannot be read now: %s",type(exc).__name__)
        return self.names[1]

    async def update_web(self,again=False):
        """Web shop prices for your products without a GVH price. In the background, like the card prices."""
        async with self.web_lock:
            report=self.report
            if not (report and report["settings"]["webshop"]):
                return False
            job=self.hass.async_add_executor_job
            path=self.folder/"web_prices.json"
            day,stamp=date.fromisoformat(report["day"]),report["day"]
            loaded=False
            if self.web.get("day")!=stamp:
                saved=await job(read_json,path)
                self.web=saved if saved.get("day")==stamp else {"day":stamp,"tries":0,"auto":{},"prices":{}}
                loaded=bool(self.web["prices"])
            if self.web["tries"]>=3 and not again:
                return loaded
            known=await self.web_names(day)
            choices=report["settings"]["web"]
            # Offers that come from the web shops do not count as "has a price already".
            auto=await job(webshop.automatic,known,report["groups"])
            wanted=webshop.follow(auto,choices,report["groups"])
            ids=webshop.in_turn(wanted)
            left=webshop.MOST-len(self.web["prices"])
            need=[x for x in ids if x not in self.web["prices"]][:max(left,10 if again else 0)]
            if not need and auto==self.web["auto"]:
                return loaded
            found=await webshop.fetch(async_get_clientsession(self.hass),need) if need else {}
            missed=len(found)<len(need) or not known
            self.web={"day":stamp,"tries":self.web["tries"]+missed,"auto":auto,"prices":self.web["prices"]|found}
            await job(save_json,path,self.web)
            return True

    async def refresh(self, force=False, edit=None):
        async with self.lock:
            if not self.own_rules:
                self.own_rules=True
                try:
                    load_own(await self.hass.async_add_executor_job(own_products,self.folder))
                except (ValueError,KeyError,TypeError,OSError,re.error) as exc:
                    _LOGGER.warning("products.json is not usable: %s",type(exc).__name__)
            tz=await async_get_time_zone("Europe/Budapest")
            day=datetime.now(tz).date()
            stamp=day.isoformat()
            if self.report and not force and not edit and self.report["day"]==stamp:
                return self.report
            job=self.hass.async_add_executor_job
            prefs=await self.load_prefs()
            habits=[]
            rows,audit,errors=await job(load_receipts,self.folder,habits)
            if edit:
                self.change(prefs,edit,day,rows)
                await job(save_json,self.config,prefs)
            try:
                cat=await feed(self.hass).get()
                if cat.day==day and self.gvh_day!=day:
                    self.market=await job(offers,cat)
                    self.gvh_day=cat.day
            except UpdateFailed:
                pass
            current=self.gvh_day==day
            wanted=await job(targets,rows,day)
            use_kifli=prefs["kifli"] and "Kifli" in prefs["shops"]
            if use_kifli and self.kday!=day:
                self.online=await fetch(async_get_clientsession(self.hass),wanted,day,tz)
                self.kday=day
            if not use_kifli:
                self.online=[]
                self.kday=None
            card_prices=self.cards.get("prices",{}) if self.cards.get("day")==stamp else {}
            coupons=self.coupons.get("list",[]) if self.coupons.get("day")==stamp else []
            self.quotes=(await job(lambda:lidl.with_coupons(with_cards(self.market,card_prices,prefs["cards"]),coupons))
                         if current else [])+self.online
            stamp_now=(self.gvh_day if current else None,self.kday,len(self.quotes),len(card_prices),tuple(prefs["cards"]),
                       tuple((c["id"],c["active"]) for c in coupons))
            if self.index[0]!=stamp_now:
                self.index=(stamp_now,await job(Index,self.quotes))
            index=self.index[1]
            self.history=await job(lambda:normalized_history(sized_rows(rows,prefs,index)[0]))
            web=self.web if prefs["webshop"] and self.web.get("day")==stamp else {}
            online=lambda groups:webshop.quotes(webshop.follow(web.get("auto",{}),prefs["web"],groups),prefs["web"],
                                                web.get("prices",{}),groups,prefs["cards"])
            report=await job(plan,rows,self.quotes,day,prefs,index,online,habits)
            report.update(catalog=CATALOG,audit=audit,errors=errors,settings=prefs,live=current,cards=ALL_CARDS,
                          web_count=sum("error" not in x for x in web.get("prices",{}).values()),
                          card_count=len(card_prices),coupons=coupons,
                          coupon_state=self.coupons.get("state") if self.coupons.get("day")==stamp or
                          self.coupons.get("state")=="login" else None,
                          price_count=len(self.online),wanted=len(wanted))
            if errors or not current:
                report["alert"]=False
                report["suggestions"]=[]
                for trip in report["deals"]:
                    trip["why"]=""
            self.report=report
            if current:
                try:
                    await job(save_prices,self.folder,feed(self.hass).catalog,tracked(report,prefs["watch"]))
                except OSError:
                    _LOGGER.exception("Cannot save today's prices")
            if self.entries:
                await self.notify(report,day)
            for update in list(self.listeners):
                update()
            return report

    @staticmethod
    def fix(prefs, key, shop, words):
        """Always this shop, only this brand. Both empty: anywhere again."""
        words=" ".join(words.split())
        if shop and shop not in CHAINS or len(words)>60:
            raise ValueError("Bad shop or brand")
        prefs["fix"]={a:b for a,b in prefs["fix"].items() if a!=key}|({key:{"shop":shop,"words":words}} if shop or words else {})

    def change(self, prefs, edit, day, rows):
        k,v,action=edit.get("key",""),edit["value"],edit["action"]
        known=k in LABELS or k in ITEMS or bool(KEY.fullmatch(k))
        if action in ("kifli","alerts","coupons","webshop","single","family") and type(v) is bool:
            prefs[action]=v
        elif action=="shop" and k in CHAINS and type(v) is bool:
            shops=[x for x in CHAINS if (v if x==k else x in prefs["shops"])]
            if not shops:
                raise ValueError("Select a shop")
            prefs["shops"]=shops
        elif action=="reset_fee" and k in CHAINS:
            prefs["travel"]={a:b for a,b in prefs["travel"].items() if a!=k}
        elif action=="suggest" and k in CHAINS:
            offer=next((x for x in (self.report or {}).get("suggestions",[]) if x["chain"]==k),None)
            if not offer:
                raise ValueError("Refresh the list")
            prefs["added"]={**prefs["added"],**{x["item"]:{"qty":x["requested"]} for x in offer["lines"]}}
        elif action=="travel" and k in CHAINS and type(v) is int and 0<=v<=100000:
            prefs["travel"]={**prefs["travel"],k:v}
        elif action=="stop" and type(v) is int and 0<=v<=100000:
            prefs["stop"]=v
        elif action=="hide" and known and type(v) is bool:
            prefs["hidden"]=[x for x in prefs["hidden"] if x!=k]+([k] if v else [])
        elif action=="add" and known and type(v) in (int,float) and 0<=v<=1000:
            # Any catalogue item, also one you never bought before, and any regular product. 0 = the usual amount.
            prefs["added"]={**prefs["added"],k:{"qty":v or None}}
            prefs["hidden"]=[x for x in prefs["hidden"] if x!=k]
            prefs["stock"]={a:b for a,b in prefs["stock"].items() if a!=k}
            if edit.get("level") in (1,2,3,4):
                prefs["level"]={**prefs["level"],k:edit["level"]}
            if edit.get("shop") or edit.get("words"):
                self.fix(prefs,k,edit.get("shop",""),edit.get("words",""))
        elif action=="pin" and isinstance(v,str):
            # One exact product from the search. The server looks it up: the page sends only which one.
            chain,_,pid=v.partition("|")
            offer=next((q for q in self.quotes if q["chain"]==chain and q["pid"]==pid),None)
            if not offer or chain not in prefs["shops"]:
                raise ValueError("Unknown product")
            key=shelf.pin_key(chain,pid)
            pins={a:b for a,b in prefs["pins"].items() if a!=key}
            if len(pins)>=200:
                raise ValueError("Too many products")
            prefs["pins"]={**pins,key:{n:offer[n] for n in ("chain","pid","name","unit","size")}|{"price":offer["high"]}}
            self.change(prefs,{"action":"add","key":key,"value":0},day,rows)
        elif action=="drop" and known:
            prefs["added"]={a:b for a,b in prefs["added"].items() if a!=k}
        elif action=="not" and known and isinstance(v,str) and v.partition("|")[0] in CHAINS and 0<len(v.partition("|")[2])<=120:
            prefs["undo"]={"day":str(day),"no":prefs["no"]}
            prefs["no"]={**prefs["no"],k:([x for x in prefs["no"].get(k,[]) if x!=v]+[v])[-40:]}
        elif action=="unnot" and known:
            prefs["no"]={a:b for a,b in prefs["no"].items() if a!=k}
        elif action=="undo":
            old=prefs["undo"] or {}
            if "added" in old:
                prefs["added"]={**old["added"],**prefs["added"]}
            if "own" in old:
                have={x["uid"] for x in prefs["own"]}
                prefs["own"]=prefs["own"]+[x for x in old["own"] if x["uid"] not in have]
            if "no" in old:
                prefs["no"]=old["no"]
            prefs["undo"]=None
        elif action=="take" and (k in CHAINS or k in ("need","")):
            if not k and prefs["added"]:
                prefs["undo"]={"day":str(day),"added":prefs["added"]}
            # One tap: all bargains of one shop, or everything that you probably need. Nothing: an empty cart.
            report=self.report or {}
            if k in CHAINS:
                more={x["item"]:x.get("requested",x["actual"]) for t in report.get("deals",[]) if t["chain"]==k for x in t["lines"]}
            else:
                more={g["key"]:None for g in report.get("groups",[]) if k and g["state"]=="need" and g["count"]>=3}
            prefs["added"]={**({} if not k else prefs["added"]),**{a:{"qty":b} for a,b in more.items()}}
            prefs["stock"]={a:b for a,b in prefs["stock"].items() if a not in more}
        elif action=="deal" and k in DEAL and type(v) is int and (0 if k!="items" else 1)<=v<=(100 if k in ("pct","net_pct","items") else 1000000):
            prefs["deal"]={**prefs["deal"],k:v}
        elif action=="fix" and known and isinstance(v,str):
            self.fix(prefs,k,edit.get("shop",""),v)
        elif action=="say" and isinstance(v,str) and v.strip():
            # Free text from the page: a known item gets a price, anything else stays a plain line.
            clean,shop,words=wish(v[:200])
            if hit:=find(clean):
                more={a:b for a,b in (("level",hit[2]),("shop",shop),("words",words)) if b}
                self.change(prefs,{"action":"add","key":hit[0],"value":hit[1] or edit.get("qty") or 0,**more},day,rows)
            else:
                self.change(prefs,{"action":"own","key":"own_"+uuid4().hex[:12],"value":(f"{edit['qty']:g} × " if edit.get("qty") else "")+v},day,rows)
        elif action=="diet" and known and isinstance(v,str):
            group=next((x for x in (self.report or {}).get("groups",[]) if x["key"]==k),{})
            if v!="auto" and v not in group.get("variants",[]):
                raise ValueError("Invalid dietary variant")
            prefs["diet"]={a:b for a,b in prefs["diet"].items() if a!=k}|({k:v} if v!="auto" else {})
        elif action=="level" and k in ITEMS and type(v) is int and v in (0,1,2,3,4):
            prefs["level"]={a:b for a,b in prefs["level"].items() if a!=k}|({k:v} if v else {})
        elif action=="web" and known and type(v) is bool and webshop.ID.fullmatch(edit.get("id","")):
            # True: this web shop product is what you mean. False: never offer it for this item again.
            mine=prefs["web"].get(k,{})
            lists={n:[x for x in mine.get(n,[]) if x!=edit["id"]] for n in ("yes","no")}
            lists["yes" if v else "no"].append(edit["id"])
            prefs["web"]={**prefs["web"],k:{"yes":lists["yes"][-8:],"no":lists["no"][-40:]}}
        elif action=="card" and k in ALL_CARDS and isinstance(v,bool):
            prefs["cards"]=[c for c in ALL_CARDS if (v if c==k else c in prefs["cards"])]
        elif action=="watch" and isinstance(v,bool):
            chain,_,pid=k.partition("|")
            rest=[w for w in prefs["watch"] if (w["chain"],w["pid"])!=(chain,pid)]
            offer=next((q for q in self.market if q["chain"]==chain and q["pid"]==pid),None)
            if v and (not offer or len(rest)>=200):
                raise ValueError("Unknown product")
            prefs["watch"]=rest+([{"chain":chain,"pid":pid,"name":offer["name"],"file":""}] if v else [])
        elif action=="bought" and known and type(v) is bool:
            ticks=[x for x in prefs["bought"].get(k,[]) if x!=str(day)]+([str(day)] if v else [])
            prefs["bought"]={**prefs["bought"],k:ticks[-20:]}
            # Remember what it was and what it cost, so that a new product can become a regular one.
            paid={a:b for a,b in prefs["paid"].get(k,{}).items() if a!=str(day)}
            line=self.line(k,edit.get("shop"))
            if v and line and not line["estimate"]:
                paid[str(day)]=[line["chain"],line["name"],line["unit"],line["size"],line["actual"],line["cost"]]
            prefs["paid"]={**prefs["paid"],k:dict(sorted(paid.items())[-20:])}
            if v:
                prefs["stock"]={a:b for a,b in prefs["stock"].items() if a!=k}
            if k in prefs["added"]:
                # Kept until the next change, so that a wrong tick can be undone.
                prefs["added"]={**prefs["added"],k:{"qty":prefs["added"][k].get("qty"),**({"done":str(day)} if v else {})}}
        elif action=="own" and isinstance(v,str):
            # Free text lines the family adds to the list. An empty text removes the line.
            rest=[x for x in prefs["own"] if x["uid"]!=k]
            text=v.strip()[:200]
            if not re.fullmatch(r"own_[0-9a-f]{12}",k) or (text and len(rest)>=200):
                raise ValueError("Bad item")
            gone=[x for x in prefs["own"] if x["uid"]==k]
            if gone and not text:
                prefs["undo"]={"day":str(day),"own":gone}
            prefs["own"]=rest+([{"uid":k,"text":text,"done":bool(edit.get("done"))}] if text else [])
        elif action=="stock" and known and type(v) is int and v in (0,7,30,90,-1):
            values=dict(prefs["stock"])
            prefs["added"]={a:b for a,b in prefs["added"].items() if a!=k}
            if v==-1:
                values.pop(k,None)
            else:
                values[k]=(day+timedelta(days=v)).isoformat()
            prefs["stock"]=values
        elif action=="qty" and known and type(v) in (float,int) and 0<=v<=1000:
            unit=next((g["unit"] for g in (self.report or {}).get("groups",[]) if g["key"]==k),LABELS.get(k,(0,0))[1])
            if unit in ("roll","db","pack") and v!=int(v):
                raise ValueError("Whole items only")
            prefs["qty"]={**prefs["qty"],k:v}
        elif action=="size" and isinstance(v,str) and len(v)<=30 and any(
                r[2]==k and r[1]=="Lidl" and r[3]=="pack" for r in rows):
            if v and not (re.fullmatch(r"\d+(?:[.,]\d+)?\s*(?:l|ml|g|kg|db)",v) and pack(v)):
                raise ValueError("Bad size")
            prefs["sizes"]={**prefs["sizes"],k:v}
        else:
            raise ValueError("Bad setting")

    async def notify(self,report,day):
        if not (report["alert"] and report["settings"]["alerts"]):
            persistent_notification.async_dismiss(self.hass,NOTICE)
            return
        trip=report["deals"][0]
        chain=trip["chain"]
        path=self.folder/"last_alert.json"
        last=await self.hass.async_add_executor_job(read_json,path)
        # The same shop again within a week is not news.
        if last.get("day","")>str(day-timedelta(days=REPEAT_DAYS if last.get("chain")==chain else 1)):
            return
        info={"day":str(day),"chain":chain,"net_huf":trip["net"],"percent":trip["pct"],"items":len(trip["lines"]),
              "cost_huf":trip["cost"]+trip["fee"],"fee_huf":trip["fee"],"products":[x["name"] for x in trip["lines"][:5]]}
        names=", ".join(info["products"][:3])
        if HUNGARIAN:
            title=f"Megéri most: {chain}"
            text=(f"{names}. {info['items']} termék, {info['cost_huf']} Ft. "
                  f"Ennyit spórolsz: {trip['net']} Ft. [Megnézem](/gvh-history)")
        else:
            title=f"Worth a trip: {chain}"
            text=(f"{names}. {info['items']} products, {info['cost_huf']} Ft. "
                  f"You save {trip['net']} Ft. [Open](/gvh-history)")
        persistent_notification.async_create(self.hass,text,title,NOTICE)
        self.hass.bus.async_fire("gvh_arfigyelo_big_shop",info)
        await self.hass.async_add_executor_job(save_json,path,info)


@websocket_api.websocket_command({"type":"gvh_arfigyelo/plan",vol.Optional("refresh"):bool,
    vol.Optional("edit"):{vol.Required("action"):str,vol.Required("value"):vol.Any(str,int,float,bool),
    vol.Optional("key"):str,vol.Optional("level"):int,vol.Optional("id"):str,vol.Optional("shop"):str,vol.Optional("qty"):vol.Any(int,float),
    vol.Optional("words"):str,vol.Optional("done"):bool}})
@websocket_api.async_response
async def shopping_plan(hass,connection,msg):
    admin,edit,force=connection.user.is_admin,msg.get("edit"),msg.get("refresh",False)
    if not admin:
        if not (await hass.data[STORE].load_prefs())["family"] or edit and edit["action"] not in FAMILY:
            return connection.send_error(msg["id"],"unauthorized","Ehhez nincs jogod.")
        force=False
        # Quality, brand and shop rules of a product stay with the admin.
        if edit and edit["action"]=="add":
            edit={a:b for a,b in edit.items() if a not in ("level","shop","words")}
    try:
        result=await hass.data[STORE].refresh(force,edit)
        if (force or (msg.get("edit") or {}).get("action")=="coupons") and await hass.data[STORE].update_coupons():
            result=await hass.data[STORE].refresh(True)
        if (msg.get("edit") or {}).get("action") in ("web","webshop") and await hass.data[STORE].update_web(True):
            result=await hass.data[STORE].refresh(True)
        if not admin:
            result=dict(result,audit={},coupons=[],coupon_state=None)
        connection.send_result(msg["id"],result)
    except (ValueError,OSError,TypeError):
        connection.send_error(msg["id"],"invalid_settings","Ellenőrizd a mennyiséget, a kiszerelést vagy a helyi fájlokat.")


@websocket_api.websocket_command({"type":"gvh_arfigyelo/search",vol.Required("query"):str,
                                  vol.Optional("unit"):str,vol.Optional("chain"):str})
@websocket_api.require_admin
@websocket_api.async_response
async def search(hass,connection,msg):
    service=hass.data[STORE]
    await service.refresh()
    found=await hass.async_add_executor_job(lookup,service.quotes,msg["query"][:120],
                                           msg.get("unit"),msg.get("chain"))
    connection.send_result(msg["id"],found)


@websocket_api.websocket_command({"type":"gvh_arfigyelo/find",vol.Required("query"):str})
@websocket_api.async_response
async def find_products(hass,connection,msg):
    service=hass.data[STORE]
    if not connection.user.is_admin and not (await service.load_prefs())["family"]:
        return connection.send_error(msg["id"],"unauthorized","Ehhez nincs jogod.")
    report=service.report or await service.refresh()
    connection.send_result(msg["id"],await hass.async_add_executor_job(
        shelf.search,service.quotes,msg["query"],report["settings"]["shops"]))


@websocket_api.websocket_command({"type":"gvh_arfigyelo/webshop",vol.Required("query"):str})
@websocket_api.require_admin
@websocket_api.async_response
async def web_search(hass,connection,msg):
    """Product names only. The price comes when you choose one."""
    service=hass.data[STORE]
    report=await service.refresh()
    known=await service.web_names(date.fromisoformat(report["day"]))
    found=await hass.async_add_executor_job(webshop.search,known,msg["query"][:120])
    connection.send_result(msg["id"],[{"id":x,"chain":webshop.CHAIN[x[0]],"name":webshop.label(x),"url":webshop.url(x)}
                                     for x in found])
