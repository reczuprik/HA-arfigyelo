"""Synthetic data only. Run: python3 -I test_unit.py <integration folder>"""
import sys,types,tempfile
from pathlib import Path
from datetime import date,timedelta
sys.dont_write_bytecode=True
pkg=types.ModuleType('gvh');pkg.__path__=[sys.argv[1]];sys.modules['gvh']=pkg
for m,names in (('aiohttp',('ClientError','ClientTimeout')),):
    if m not in sys.modules:
        try:__import__(m)
        except ImportError:
            t=types.ModuleType(m);t.ClientError=type('ClientError',(Exception,),{});t.ClientTimeout=lambda **k:None;sys.modules[m]=t
from gvh.regulars import *
from gvh.planner import *
from gvh import planner as PL
from gvh.purchases import import_file
from gvh.matching import family,load_own
from gvh.generic import of_offer
T=date(2026,12,30)
load_own({"products":[
 dict(key="babatej5",name="Babatej 5",unit="kg",category="Tápszer",include="babatej(?: plusz)? 5 junior",exclude="vanil|izu"),
 dict(key="puha",name="Puha 3 réteg",unit="roll",category="Toalettpapír",include="puha&3[ -]*ret",instead_of="paper"),
 dict(key="selymes",name="Selymes 3 réteg",unit="roll",category="Toalettpapír",include="selymes&3[ -]*ret",instead_of="paper"),
 dict(key="illat",name="Illat öblítő, 40 mosás/l",unit="l",category="Öblítő",include="illat&oblito",washes_per_l=40),
 dict(key="nasi",name="Nasi püré",unit="kg",category="Pépes bébiétel",include="nasi pure",never_ahead=True)],
 "words":{"store":"puha"},"items":{"g_novenyi_sajt":"zoldsajt"},"good":{"home":"zoldke"},"web":{"g_kavekapszula":"^kapszi "},"spelling":{"mososzre":"mososzer"}})
assert family("Illat öblítő 40 mosás 1 l","l",1,"Öblítő")=="illat" and family("Illat öblítő 60 mosás 1 l","l",1,"Öblítő") is None
from gvh.generic import of_receipt,quality as _q
assert of_receipt("ZÖLDSAJT CHEDDAR")=="g_novenyi_sajt" and _q("Zöldke tisztító","home")[0]==3 and item_key("Lidl","Nasi püré 100 g","kg",.1,{}).startswith("x_")
def day(n):return (T-timedelta(days=n)).isoformat()
def q(chain,name,unit,size,price,shops=90,alls=100,cat='',loose=False):
    return dict(chain=chain,pid=name[:12],name=name,unit=unit,size=size,low=price,high=price,category=cat,
        key=family(name,unit,size,cat),generic=of_offer(name,cat) if cat else None,loose=loose,source='GVH',shops=shops,all_shops=alls)
def ex(n,u,s,*Q):return [x['name'] for x in Index(list(Q)).exact(n,u,s)]
# exact matching: never another variant
P1='Minta Extra pelenka 2-5 kg, méret: 1 - 72 db'
assert ex(P1,'db',72,q('dm','Minta Extra pelenka 4-8 kg, méret: 2 - 88 db','db',88,8899))==[]
assert ex(P1,'db',72,q('dm','Minta Extra pelenka 2-5 kg, méret: 1 - 26 db','db',26,1829))
W='Tisztul Black kímélő mosószre 75 mosás - 3750 ml'
assert ex(W,'l',3.75,q('Auchan','Tisztul Black kímélő mosószer 60 mosás 3000 ml','l',3,6289))
assert not ex(W,'l',3.75,q('Auchan','Tisztul Color kímélő mosószer 60 mosás 3000 ml','l',3,6289))
assert family('Babatej 5 Junior ital 3 éves kortól - 1000 g','kg',1)=='babatej5'
for bad in ('Babatej 4 Junior ital 2 éves kortól 1000 g','Babatej 5 Vaníliaízű Junior ital 1000 g'):assert family(bad,'kg',1,'Tápszer') is None,bad
assert family('Pilos vaj, 250g','kg',.25,'Vaj')=='butter82'
for bad in ('Magic Milk natúr vajkrém 180 g','Félzsíros vaj 40% 250 g','Deluxe Camargue vaj, tengeri sóval 250g'):assert family(bad,'kg',.25,'Vaj') is None,bad
# Lidl pack only with matching price and one size
ix=Index([q('Lidl','Pilos vaj, 250g','kg',.25,459),q('Lidl','Pilos laktózmentes vaj, 250g','kg',.25,845)])
assert ix.lidl_pack('PILOS VAJ',439)['high']==459 and ix.lidl_pack('PILOS VAJ',600) is None
# Lidl import: coupon receipt kept, 2021 dropped, return dropped
head='Dátum;Nyugtaazonosító;Termék;Mennyiség;Egységár;Tételösszeg;Pénznem;Ellenőrzés\n'
f=Path(tempfile.mkdtemp())/'lidl.csv'
f.write_text(head+f'2026-05-01;a;TEJ;0;300;300;Ft;Ellenőrizendő\n2021-05-01;b;TEJ;1;300;300;Ft;Ellenőrizendő\n2026-05-02;c;TEJ;-1;300;300;Ft;OK\n',encoding='utf-8-sig')
timing=[]
c,L,a=import_file(f,timing);assert (c,len(L),a['held'],a['timing_only'])==('Lidl',0,2,1) and timing[0][6]==0,(L,a)
# planner, sums by hand
def buy(name,unit,size,qty,paid,days,shop='Rossmann'):return [[day(d),shop,name,unit,size,qty,paid,''] for d in days]
TP='Puha 3 rétegű toalettpapír 16 tekercs'
R=buy('Pilos vaj 82% 250 g','kg',.25,2,1000,(5,12,19,26,33),'Lidl')+buy(TP,'roll',16,1,3200,(40,80,120))
B=q('Aldi','Vaj 250g','kg',.25,400,cat='Vaj');Z=q('Aldi',TP,'roll',16,2000,cat='Toalettpapír')
p=plan(R,[B,Z],T,{});I={g['key']:g for g in p['groups']}
assert I['g_vaj']['state']=='need' and I['g_vaj']['rate']==2000 and I['g_vaj']['quantity']==.5
assert p['best'] is None and not p['picked']            # nothing picked: no cart, only advice
pick=lambda *k,**s:dict(added={x:{} for x in k},**s)
p=plan(R,[B,Z],T,pick('g_vaj','puha'));b=p['best'];assert b['shops']==['Aldi'] and p['picked']==['g_vaj','puha'],b
l={x['item']:x for x in b['stops'][0]['lines']}
assert (l['g_vaj']['count'],l['g_vaj']['cost'],l['g_vaj']['saving'])==(2,800,200)
assert (l['puha']['cost'],l['puha']['saving'])==(2000,1200)
assert b['subtotal']==sum(x['cost'] for x in l.values()) and b['net']==b['saving'] and not b['extras']
# you are there anyway: storable goods in a sensible amount, fresh goods the usual amount, only against a good price
b=plan(R,[B,Z],T,pick('g_vaj'))['best'];x,=b['extras'];assert x['item']=='puha' and (x['cost'],x['saving'])==(2000*x['count'],1200*x['count']) and x['pct']==38,x
x,=plan(R,[B,Z],T,pick('puha'))['best']['extras'];assert (x['item'],x['cost'],x['saving'],x['fresh'])==('g_vaj',800,200,False)
assert plan(R,[dict(B,high=460),Z],T,pick('puha'))['best']['extras']==[]                      # 8% is no bargain
assert plan(R,[dict(B,high=290),Z],T,pick('puha'))['best']['extras']==[]                      # far below: another kind
y=plan(R,[dict(B,high=290)],T,pick('g_vaj'))['best']['stops'][0]['lines'][0];assert y['simpler'] and y['saving']==0 and y['cost']==580
assert plan(R,[B,Z],T,pick('puha',stock={'g_vaj':day(-7)}))['best']['extras']==[]              # you said: we have it
F=buy('Natúr joghurt 1 kg','kg',1,1,1000,(1,),'Lidl')+buy('Natúr joghurt 1 kg','kg',1,1,2000,(30,),'Lidl')
J=q('Aldi','Natúr joghurt 1 kg','kg',1,850,cat='Natúr joghurt');J['generic']='g_natur_joghurt'
x,=plan(R+F,[Z,J],T,pick('puha'))['best']['extras'];assert (x['saving'],x['fresh'])==(150,True),x      # against 1000, not the mean; fresh is allowed
# trips: one big discount or several together, your own numbers
assert not plan(R,[B,Z],T,{})['alert']
assert not plan(R,[B,Z],T,{'single':True})['alert']  # bulk and uncertain extras excluded
confirmed=pick('puha','g_vaj')
def rule(**k):
    p=plan(R,[B,Z],T,{**confirmed,'single':True,'deal':{**DEAL,**k}})
    return p['deals'][0]['why'] if p['alert'] else ''
assert rule(one=1200)=='one' and rule(one=1201)==''
assert rule(pct=37)=='one' and rule(pct=38)==''  # 37.5% is below 38%
assert rule(one=1201,items=2,sum=1400)=='many' and rule(one=1201,items=2,sum=1401)==''
assert not plan(R,[B,Z],T,{**confirmed,'travel':{'Aldi':1200},'single':True})['alert']
assert plan(R,[B,Z],T,pick('puha'))['deals'][0]['lines'][0]['item']=='g_vaj'                  # what you picked is not a deal any more
# rare stores, dearer shop, stock, hidden, tick
assert plan(R,[dict(B,shops=10)],T,pick('g_vaj'))['best']['stops'][0]['lines'][0]['estimate']
assert plan(R,[dict(B,high=900)],T,pick('g_vaj'))['best']['shops']==['Lidl']
assert plan(R,[B],T,{'stock':{'g_vaj':day(-7)}})['need']==0
assert 'g_vaj' not in {g['key'] for g in plan(R,[B],T,{'hidden':['g_vaj']})['groups']}
assert {g['key']:g for g in plan(R,[B],T,{'bought':{'g_vaj':[day(0)]}})['groups']}['g_vaj']['state']=='home'
x={g['key']:g for g in plan(R,[B],T,{'stock':{'puha':day(0)}})['groups']}['puha'];assert x['state']=='need' and x['asked']
# two brands for one need: both may be picked, only one is advised
TS=TP.replace('Puha','Selymes');R2=R+buy(TS,'roll',16,1,3200,(41,81,121));ZS=q('Aldi',TS,'roll',16,2000,cat='Toalettpapír')
assert sum(x['item'] in('puha','selymes') for x in plan(R2,[Z,ZS],T,{})['deals'][0]['lines'])==1 and plan(R2,[Z,ZS],T,pick('puha','selymes'))['best']['count']==2
# ticks teach a new product: two days are enough, and the receipt of the same purchase replaces the tick
G=lambda n,c=500:[ 'Aldi','Hummusz natúr 200 g','kg',.2,.2,c]
paid=lambda *d:{'paid':{'g_hummusz':{day(x):G(x) for x in d}}}
g={g['key']:g for g in plan([],[],T,paid(3,10))['groups']};assert g['g_hummusz']['count']==2 and g['g_hummusz']['rate']==2500 and g['g_hummusz']['shop']=='Aldi'
assert not plan([],[],T,paid(3))['groups']
H=buy('Hummusz natúr 200 g','kg',.2,1,450,(4,),'Lidl');g={g['key']:g for g in plan(H,[],T,paid(3,10))['groups']}['g_hummusz'];assert g['count']==2 and g['history'][-1]['rate']==2250
# Kifli below 12,000 is never a cart; delivery included above it
K=buy('Házi vaj 82% 250 g','kg',.25,2,1000,(5,12,19,26,33),'Kifli')
assert plan(K,[],T,pick('g_vaj'))['best'] is None
K2=buy('Házi vaj 82% 250 g','kg',.25,2,13000,(5,12,19,26,33),'Kifli');b=plan(K2,[],T,pick('g_vaj'))['best'];assert (b['fee'],b['total'],b['net'])==(1799,14799,0)
# health product: never advised, however cheap
V='Vitamin csepp 10 ml';assert not plan(buy(V,'l',.01,1,3000,(5,12,19,26)),[dict(q('dm',V,'l',.01,1500))],T,{})['deals']
assert plan([],[],T,{})['best'] is None
print('UNIT OK')
# 2.2: generic items, quality words, free text
from gvh.generic import *
for bad in ('Babatej 3 Junior tejalapú anyatej-kiegészítő tápszer 12 hó+ 3 x 500 g (1,5 kg)','Babatej 4 Junior tejalapú italpor 2+ 3 x 500 g (1,5 kg)'):assert family(bad,'kg',1.5,'Tápszer') is None,bad
assert family('Babatej Plusz 5 Junior tejalapú italpor 3 év+ 2 x 500 g (1000 g)','kg',1,'Tápszer')=='babatej5'
for n,g,k,l in (('Natúr pulykamellsonka, 97% hústartalommal','cold','g_pulykamellsonka',3),('Sonka 72% hús','cold','g_sonka',2),('Gépsonka 55% hústartalom','cold','g_sonka',1),('Pulykamellsonka 100g','cold','g_pulykamellsonka',2),
  ('Tanyasi friss csirkecomb','meat','g_csirkecomb',3),('Pácolt sertéstarja','meat','g_sertestarja',1),('Sertés darálthús 30% 500g','meat','g_daralt_serteshus',1),('Darált sertéshús 7% 500g','meat','g_daralt_serteshus',3),
  ('BIO tojás M','dairy','g_tojas',4),('Szabadtartásos tojás 10 db','dairy','g_tojas',3),('Mélyalmos tojás 10M','dairy','g_tojas',2),('Friss tojás 10 db','dairy','g_tojas',1),('HAJDÚ LAPKA CHEDDAR','dairy','g_cheddar',1)):
    assert quality(n,g,k)[0]==l,(n,quality(n,g,k))
assert len({i['hu'] for i in ITEMS.values()})==len(ITEMS)
for a,b in (('2 kg sertéscomb magas',('g_sertescomb',2,3)),('Sertés comb',('g_sertescomb',None,None)),('bio banán',('g_banan',None,4)),('50 dkg darált marhahús',('g_daralt_marhahus',.5,None)),('gyertya',None),('pörköltnek való',None)):assert find(a)==b,(a,find(a))
def S(name,chain,price):
    c='Sertéscomb';return dict(q(chain,name,'kg',1,price,cat=c,loose=True),generic=of_offer(name,c))
Q=[S('Sertés comb kg','Spar',1200),S('Tanyasi sertés comb kg','Tesco',2100),S('Pácolt sertés comb kg','Lidl',900)]
def one(**p):return plan([],Q,T,p)['best']
b=one(added={'g_sertescomb':{'qty':2}},level={'g_sertescomb':3});l=b['stops'][0]['lines'][0]
assert (l['chain'],l['cost'],l['saving'],l['group'])==('Tesco',4200,0,'meat'),l
assert one(added={'g_sertescomb':{'qty':1}})['shops']==['Spar'] and one(added={'g_sertescomb':{'qty':1}},level={'g_sertescomb':1})['shops']==['Lidl']
assert one(added={'g_sertescomb':{'qty':1}},level={'g_sertescomb':4}) is None
assert set(CHAINS)=={'Lidl','Auchan','Tesco','Spar','Aldi','Penny','Rossmann','dm','Müller','Kifli'}
print('UNIT 2.2 OK')
assert quality('Mélyalmos tojás 10M','dairy','g_tojas')==(2,'mélyalmos') and find('sertéscomb alap')==('g_sertescomb',None,1)

# 2.3: loyalty card prices
import sys,types,asyncio
from gvh.loyalty import read,fetch,with_cards
import json as J
def prod(pid,shop,same=True,**p):return {'id':pid,'pricesOfChainStores':[{'name':shop,'prices':[{'type':k,'amount':v,'sameAmountEverywhere':same or k!='LOYALTY'} for k,v in p.items()]}]}
page=J.dumps({'count':7,'products':[prod('1','Tesco',NORMAL=1000,LOYALTY=800),prod('2','Auchan',NORMAL=1000,DISCOUNTED=700,LOYALTY=600),prod('3','Tesco',NORMAL=1000),
  prod('4','Auchan',NORMAL=199,LOYALTY=19),prod('5','Lidl',NORMAL=500,LOYALTY=400),prod('6','Tesco',same=False,NORMAL=1000,LOYALTY=800),prod('7','Tesco',NORMAL=700,LOYALTY=900)]})
assert read(page)==({'Tesco|1':800.0,'Auchan|2':600.0},7,7)
class R:
    def __init__(s,b):s.b=b;s.content=s
    async def __aenter__(s):return s
    async def __aexit__(s,*a):pass
    def raise_for_status(s):
        if s.b is None:raise ValueError('503')
    async def iter_chunked(s,n):yield s.b.encode()
class W:
    def __init__(s,bad=()):s.bad=bad;s.urls=[]
    def get(s,u,timeout=None):
        s.urls.append(u);c=int(u.split('/')[-1].split('?')[0]);return R(None if c in s.bad else page)
w=W(bad=(2,));assert asyncio.run(fetch(w,['1','2','3'],0))==({'Tesco|1':800.0,'Auchan|2':600.0},['1','3'])
w=W(bad=(1,2,3,4));assert asyncio.run(fetch(w,['1','2','3','4'],0))==({},[]) and len(w.urls)==3
o=[dict(chain='Tesco',pid='1',high=1000.0,low=900.0),dict(chain='Auchan',pid='2',high=700.0,low=700.0)]
c=with_cards(o,{'Tesco|1':800.0,'Auchan|2':600.0},['Tesco'])
assert (c[0]['high'],c[0]['low'],c[0]['shelf'],c[0]['card'])==(800.0,800.0,1000.0,'Clubcard') and c[1]==o[1] and o[0]['high']==1000.0
print('UNIT 2.3 OK')

# 2.4: Lidl coupons
from gvh import lidl
from datetime import datetime,timezone,timedelta
NOW=datetime.now(timezone.utc);z=lambda d:(NOW+timedelta(days=d)).isoformat().replace('+00:00','Z')
def cp(i,title,offer,a=False,s=-1,e=5,**k):return {'id':i,'title':title,'offerTitle':offer,'startValidityDate':z(s),'endValidityDate':z(e),'isActivated':a,'promotionId':'P'+i,'image':'https://x/point.png',**k}
STATE={'v4':False,'seg':True,'on':set(),'login':200,'v1':False,'rotate':True,'fail':False};LOG=[]
OLD=[cp('a','Pilos vaj','-20%'),cp('b','Pilos tejföl','399 Ft'),cp('c','Jutalom kávé','ingyen',pointsCost=500),cp('d','Régi','-10%',e=-.5),cp('e','Jövő heti','-10%',s=2),cp('f','Kávé 50 pontért','-50%'),cp('g','Már aktív','1+1',a=True)]
class A:
    def __init__(s,st,b):s.status=st;s.b=b;s.content=s
    async def __aenter__(s):return s
    async def __aexit__(s,*a):pass
    async def iter_chunked(s,n):yield s.b
class Lidl:
    def request(s,m,u,headers=None,data=None,timeout=None,allow_redirects=None):
        LOG.append((m,u,headers.get('Authorization'),data))
        if u==lidl.AUTH:return A(STATE['login'],J.dumps({'access_token':'AT','refresh_token':'new' if STATE['rotate'] else data['refresh_token']}).encode())
        assert headers['Authorization']=='Bearer AT'
        if u==lidl.SEGMENTS:
            if not STATE['seg']:raise TimeoutError
            return A(200,b'["s1",{"id":"s2"}]')
        if '/v4/' in u:
            if not STATE['v4']:raise TimeoutError                      # one silent address must not stop the rest
            assert headers.get('Segment-Ids')==('s1,s2' if STATE['seg'] else None)
            P=lambda i,**k:dict({'id':i,'title':'Kupon '+i,'discount':{'title':'-30%'},'isActivated':i in STATE['on'],'validity':{'start':z(-1),'end':z(3)}},**k)
            return A(200,J.dumps({'sections':[{'name':'x','promotions':[P('N1'),P('N2',pointsCost=300),P('N3',isActivated=True)]}]}).encode())
        if m=='POST':
            if STATE['fail']:return A(500,b'')
            if '/app/api/v2/' in u:assert data=='{"articleSelection":[]}' and headers['Content-Type']=='application/json'
            STATE['on'].add(u.split('/')[-2]);return A(204,b'')
        if 'promotionslist' in u:
            return A(200,J.dumps({'sections':[{'promotions':[{'promotionId':'V1','title':'Új rendszer','discount':{'title':'-30%'},'isActivated':'V1' in STATE['on'],'validity':{'start':z(-1),'end':z(3)}}]}]}).encode()) if STATE['v1'] else A(404,b'')
        return A(200,J.dumps({'sections':[{'name':'AllStores','coupons':[dict(c,isActivated=c['isActivated'] or c['id'] in STATE['on']) for c in OLD]}]}).encode())
kept=[]
async def keep(t):kept.append((t,len(LOG)))
go=lambda act=True:asyncio.run(lidl.update(Lidl(),{'refresh_token':'old'},keep,act,0))
r={c['title']:c for c in go()}
assert STATE['on']=={'a','b'},STATE                       # free and running only: no points, not old, not future
assert kept==[({'refresh_token':'new'},1)],kept          # the new login is stored before anything else
assert set(r)=={'Pilos vaj','Pilos tejföl','Jutalom kávé','Kávé 50 pontért','Már aktív'} and r['Pilos vaj']['active'] and r['Jutalom kávé']['points'] and not r['Jutalom kávé']['active']
assert not any(x in J.dumps(list(r.values())) for x in ('AT','old','new'))
STATE.update(on=set(),v1=True);LOG.clear();go(False);assert not STATE['on'] and [m for m,*_ in LOG].count('POST')==1       # switched off: login only
go();assert STATE['on']=={'a','b'}                          # the first list that answers is enough
STATE.update(on=set(),fail=True);LOG.clear();r=go();assert [m for m,*_ in LOG].count('POST')==3 and not [c for c in r if c['title']=='Pilos vaj'][0]['active']
STATE.update(on=set(),fail=False,v4=True);LOG.clear();r={c['title']:c for c in go()}
assert STATE['on']=={'N1'} and r['Kupon N1']['active'] and r['Kupon N2']['points'] and not any('/api/v2/HU' in u for _,u,*_ in LOG),(STATE,r)
STATE.update(on=set(),seg=False);go();assert STATE['on']=={'N1'}
_o,lidl.LISTS=lidl.LISTS,{'v4':lidl.LISTS['v4']};STATE.update(v4=False)
try:go();assert 0
except ValueError as x:assert str(x)=='lists: v4 TimeoutError'
lidl.LISTS=_o;STATE.update(login=400)
try:go();assert 0
except lidl.LoginNeeded:pass
P=lambda offer,shelf=1000:lidl.new_price({'offer':offer},shelf)
assert [P('-20%'),P('799 Ft'),P('1 299 Ft',2000),P('1+1'),P('-50% 2 db esetén'),P('500 Ft kedvezmény'),P('5000 Ft felett -10%'),P('-20% · 799 Ft'),P(''),P('-90%'),P('1200 Ft')]==[800,799,1299]+[None]*8
on=dict(active=True,points=False);Lq=[dict(chain='Lidl',pid='1',name='Pilos vaj, 250g',high=500.0,low=500.0),dict(chain='Lidl',pid='2',name='Pilos Tejföl 20%,  450g',high=449.0,low=449.0),dict(chain='Tesco',pid='3',name='Pilos vaj',high=500.0,low=500.0)]
C=[dict(on,title='Pilos vaj',offer='-20%'),dict(on,title='Vaj',offer='-50%'),dict(on,title='Pilos tejföl 12%',offer='-30%'),dict(title='Pilos tejföl',offer='-40%',active=False,points=False)]
w=lidl.with_coupons(Lq,C);assert (w[0]['high'],w[0]['shelf'],w[0]['card'])==(400,500.0,'Lidl Plus kupon') and w[1:]==Lq[1:]
from gvh.planner import choice
x=dict(w[0],size=.25,unit='kg',loose=False,shops=10,all_shops=10);i=dict(quantity=.5,keep=0,rate=2000)
assert (choice(x,i)['count'],choice(x,i)['cost'],choice(x,i)['saving'])==(2,900,100)      # the coupon counts for one pack
print('UNIT 2.4 OK')
# 3.0: web shop prices
from gvh import webshop as W
R=lambda **k:'<script id="__NEXT_DATA__" type="application/json">'+J.dumps({'props':{'pageProps':{'product':k}}})+'</script>'
Au=lambda name,price,text,stock='InStock':'<script type="application/ld+json">'+J.dumps({'@type':'BreadcrumbList'})+'</script><script type="application/ld+json">'+J.dumps({'@type':'Product','name':name,'offers':{'price':price,'priceCurrency':'HUF','availability':'https://schema.org/'+stock}})+'</script><p>Eredeti egységár 399 Ft/kg</p><p>Egységár <b>(</b><!-- -->'+text+')</p>'
p=W.read('A|kapia-paprika-ledig.p-1',Au('Kápia paprika lédig',716,'1 790 Ft/kg'));assert W.priced(p,'kg',False)==(1790,1.0)   # the page price is for one piece
assert W.priced(dict(p,per=None),'kg',False) is None and W.priced(p,'db',False) is None
p=W.read('A|x.p-1',Au('Csicseriborsó 500g',679,'1358 Ft/kg'));assert W.priced(p,'kg',False)==(679,.5)
assert W.priced(dict(p,per=[2246,'kg']),'kg',False) is None                      # misread pack: no price
p=W.read('A|x.p-1',Au('Kapszi kávé 20 db',2569,'128 Ft/db'));assert W.priced(p,'db',False)==(2569,20)
assert W.read('A|x.p-1',Au('X 1 kg',10,'10 Ft/kg','OutOfStock'))['out']
p=W.read('R|x',R(name='Mintababa vattakorong  - 30 db',price=859,price_rplus=700,price_rossmano=100));assert (p['rplus'],p['rossmano'])==(700,None)
for bad in ('',R(name='x',price=0),Au('x',5,'1 Ft/kg').replace('HUF','EUR')):
    try:W.read('R|x' if 'NEXT' in bad else 'A|x.p-1',bad);assert 0,bad
    except (ValueError,TypeError,KeyError):pass
names=['A|banan-ledig.p-1','A|bamboo-house-mochi-banan-tej-180-g.p-2','A|bio-banan-1-kg.p-3','A|grana-padano-200-g.p-4','A|granatalma.p-5','R|mintababa-vattakorong-30-db-1','R|mintababa-premium-vattakorong-30-db','R|babatej-5-junior-1000-g']
g=lambda key,name,shop='Kifli',level=0,unit='kg',**k:dict(key=key,bought=name,shop=shop,level=level,unit=unit,group='fruit' if 'banan' in key else 'dairy' if 'sajt' in key else 'care',offers=[],state='need',chance=.5,**k)
G=[g('g_banan','Banán',level=4),g('g_kemeny_sajt_parmezan','Olasz kemény sajt',level=2),g('E1','Mintababa vattakorong - 30 db','Rossmann',unit='db'),g('E2','Babatej 4 Junior - 1000 g','Rossmann')]
auto=W.automatic(names,G);assert auto=={'g_banan':['A|bio-banan-1-kg.p-3'],'g_kemeny_sajt_parmezan':['A|grana-padano-200-g.p-4'],'E1':['R|mintababa-vattakorong-30-db-1']},auto   # never another baby milk stage
assert not W.automatic(names,[dict(G[1],offers=[dict(source='GVH',chain='Lidl')])])
F=W.follow(auto,{'E1':{'no':['R|mintababa-vattakorong-30-db-1'],'yes':['R|mintababa-premium-vattakorong-30-db']}},G);assert F['E1']==['R|mintababa-premium-vattakorong-30-db']
assert W.in_turn({'a':['1','2'],'b':['3'],'c':['1','4']})==['1','3','2','4']
Q=W.quotes({'E1':['R|b']},{},{'R|b':p},G,['Rossmann+']);assert (Q[0]['high'],Q[0]['shelf'],Q[0]['card'],Q[0]['size'])==(700,859,'Rossmann+',30)
assert W.quotes({'E1':['R|b']},{},{'R|b':p},G,[])[0]['high']==859 and not W.quotes({'E1':['R|b']},{},{'R|b':{'error':True}},G,[])
assert W.search(names,'banán')[0]=='A|banan-ledig.p-1' and not W.search(names,'  ')
assert all(W.ID.fullmatch(x) for x in names) and not W.ID.fullmatch('A|../x') and not W.ID.fullmatch('R|x?y=1')
# a suspiciously cheap product is shown, but only your own choice puts it in the cart
from datetime import date as D8
rows3=[(f'2026-12-{d:02}','Kifli','Finom étcsokoládé','kg',.1,1,1500,'9') for d in (1,10,20,28)]
def three(yes):
    q=dict(chain='Auchan',pid='t.p-1',name='Olcsó étcsokoládé 90 g',unit='kg',size=.09,low=499,high=499,category='',key=None,generic=None,follow='g_csokolade',chosen=yes,loose=False,level=2,why_level='',source='web',url='',shops=None,all_shops=None)
    from gvh.planner import plan as pl
    i=next(x for x in pl(rows3,[],D8(2026,12,30),{},None,lambda items:[q])['groups'] if x['key']=='g_csokolade');return len(i['offers']),len(i['checks'])
assert three(False)==(0,1) and three(True)==(1,0),(three(False),three(True))
print('UNIT 3.0 OK')

# 0.4: always the same shop or brand
from gvh.generic import wish,find
W4=lambda t:(lambda c,s,w:(find(c),s,w))(*wish(t))
assert W4('zabital dm')==(('g_novenyi_ital',None,None),'dm','zab') and W4('2 l zabtej dm-ből bio')==(('g_novenyi_ital',2.0,4),'dm','zab')
assert W4('Tej 2,8% Lidl')==(('g_tej_2_8',None,None),'Lidl','') and W4('vaj')[1:]==('','') and wish('dm')==('dm','','') and W4('gyertya aldi')[0] is None
def fixed(words,shop,quotes,rows4=()):
    from gvh.planner import plan as pl
    p=pl(list(rows4),quotes,D8(2026,12,30),{'added':{'g_novenyi_ital':{'qty':2}},'fix':{'g_novenyi_ital':{'shop':shop,'words':words}} if words or shop else {}})
    return [(x['chain'],x['name'],x['cost'],bool(x.get('unknown'))) for s in (p['best'] or {'stops':[]})['stops'] for x in s['lines'] if x['item']=='g_novenyi_ital']
Q4=lambda chain,name,price:dict(chain=chain,pid=chain+name,name=name,unit='l',size=1.0,low=price,high=price,category='Növényi italok',key=None,generic='g_novenyi_ital',loose=False,level=2,why_level='',source='GVH',shops=90,all_shops=100)
L4=[Q4('Lidl','Zabital olcsó 1 l',300),Q4('dm','Bio natúr zabital, 1 l',449),Q4('dm','Bio natúr rizsital, 1 l',400),Q4('Tesco','Zabos! zabital 1 l',999)]
assert fixed('','',L4)==[('Lidl','Zabital olcsó 1 l',600,False)]
assert fixed('zab','dm',L4)[0][-1]  # no BIO substitution when a shop and brand are pinned
assert fixed('ZABOS zab','',L4)==[('Tesco','Zabos! zabital 1 l',1998,False)]
assert [x[0::3] for x in fixed('zabos','dm',L4)]==[('dm',True)]                       # no price: stays on the list, never another brand
print('UNIT 0.4 OK')
print('UNIT 0.5 OK')

# 0.6: receipt evidence, unit discipline, whole packs and net-of-fee trips
from gvh.planner import compatible, dietary, meat_percent, worth, packs, visit_fee, suggestions, plan, DEAL
assert packs(dict(size=1,loose=False),1.01)==(2,2)
assert packs(dict(size=3,loose=False),3)==(1,3)
assert packs(dict(size=1,loose=True),.478)==(.478,.478)
assert [visit_fee("Kifli",x,{}) for x in (12000,16000,20000,24000,24001)]==[1799,1599,1399,1399,0]
assert visit_fee("Kifli",12000,{"travel":{"Kifli":0}})==0
five=[dict(cost=3600,saving=400,pct=10) for _ in range(5)]
assert worth(five,0,DEAL)=="many" and not worth(five,1,DEAL)
assert not worth([dict(cost=3601,saving=400,pct=10)]*5,0,DEAL)
assert not worth([dict(cost=100,saving=900,pct=90)]*4,0,DEAL)
ham=dict(key="g_pulykamellsonka",level=3,unit="kg",min_meat=97)
assert meat_percent("Hústartalom: 97%")==97
for label in ("Pure adalékmentes","96,9% hústartalom","97% zsír","bio 99% hús"):
    assert not compatible(ham,dict(name=label,unit="kg"))
assert compatible(ham,dict(name="97% pulykahús",unit="kg"))
assert not compatible(dict(ham,diet=dietary("gluténmentes")),dict(name="97% hús",unit="kg"))
assert not compatible(ham,dict(name="97% hús",unit="l"))
normal=dict(key="g_novenyi_ital",level=2,unit="l")
assert not compatible(normal, L4[1]) and compatible(dict(normal,level=4),L4[1])
rows6=[(f'2026-12-{d:02}','Lidl','Zabital 1 l','l',1,3,1500,'') for d in (1,8,15,22)]
def check6(**settings):
    return plan(rows6,[dict(Q4('Aldi','Zabital 3 l',1200),size=3),Q4('Tesco','Zabital 1 l',350)],
                D8(2026,12,30),{'shops':['Aldi'],**settings})
a6,=check6()['suggestions']
assert a6['net']==300 and a6['total']==1200 and a6['lines'][0]['price']==400
assert not check6(travel={'Aldi':300})['suggestions']
assert not check6(stock={'g_novenyi_ital':'2027-01-03'})['suggestions']
assert not check6()['alert'] and check6(deal={'items':1,'sum':300,'net_pct':20})['alert']
assert not check6(deal={'items':1,'sum':300,'net_pct':21})['alert']
print('UNIT 0.7 pricing OK')
# A coupon day counts once, including when there are no clean samples.
flagged=[list(r[:6])+[0,''] for r in rows6]
def group7(rows,timing,**settings):
    return plan(rows,[Q4('Aldi','Zabital 1 l',400)],D8(2026,12,30),settings,habits=timing)['groups'][0]
g7=group7([],flagged*2)
assert g7['count']==4 and not g7['history'] and g7['new']
g7=group7(rows6[:2],flagged)
assert g7['count']==4 and len(g7['history'])==2 and g7['rate']==500
mixed7=rows6[:-1]+[(*rows6[-1][:2],'Gluténmentes zabital 1 l',*rows6[-1][3:])]
assert group7(mixed7,[])['mixed'] and not group7(mixed7,[])['offers']
assert len(group7(mixed7,[],diet={'g_novenyi_ital':''})['history'])==3
assert not group7(mixed7,[],diet={'g_novenyi_ital':'gluten'})['offers']
print('UNIT 0.7 frequency and diet OK')
# 0.7: a purchase without a price must not take over unit or name; the usual shop's fee is not a loss
from gvh.planner import standards, cart
plain=[(f'2026-12-{d:02}','Lidl','Zzqx holmi','kg',.2,1,500,'') for d in (1,8,15)]
only,=standards(plain,D8(2026,12,30),{},{},[('2026-12-22','Lidl','Zzqx holmi','pack',1,1,0,'')])[0].values()
assert only['unit']=='kg' and len(only['history'])==3 and only['rate']==2500 and only['count']==4
line=dict(chain='Kifli',cost=13000,saving=0,estimate=False,name='x')
item=dict(key='k',shop='Kifli',new=False,fix=None,label='x',group='cold',en='x',level=0,rate=1,good=0)
assert cart(('Kifli',),[(item,{'Kifli':line})],{})['net']==0
assert cart(('Kifli',),[(dict(item,shop='Lidl'),{'Kifli':line})],{})['net']<0
print('UNIT 0.7 review fixes OK')
# 0.7.3: a cold cut whose receipt name states no meat percent keeps its last price.
rows=[[day(n),'Lidl','Szel. karaj','pack',1,1,399,''] for n in (60,40,20)]
r=plan(rows,[],T,{'added':{'g_szeletelt_karaj':{}},'shops':['Lidl']})
assert r['best']['total']==399 and r['best']['stops'][0]['lines'][0]['estimate']
print('UNIT 0.7.3 cold cut price OK')
