// GVH Shopping · all price and history queries go through Home Assistant.
const esc = value => String(value ?? "").replace(/[&<>"']/g, c =>
  ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[c]));
const day = d => Date.parse(d + "T00:00:00Z") / 86400000;
const fmt = new Intl.NumberFormat("hu-HU", {maximumFractionDigits:4});
const ft = v => fmt.format(v) + " Ft";
const css = `
:host{display:block;height:100%;overflow:auto;background:var(--primary-background-color,#fafafa);color:var(--primary-text-color,#212121);font:14px/1.48 var(--ha-font-family-body,var(--paper-font-body1_-_font-family,system-ui,sans-serif));--line:var(--divider-color,#e0e0e0);--muted:var(--secondary-text-color,#727272);--paper:var(--ha-card-background,var(--card-background-color,#fff));--teal:var(--primary-color,#03a9f4);--on:var(--text-primary-color,#fff);--blue:var(--accent-color,#ff9800);--alert:var(--warning-color,#ffa600);--tint:color-mix(in srgb,var(--teal) 12%,var(--paper));--round:var(--ha-card-border-radius,16px);font-variant-numeric:tabular-nums}
*{box-sizing:border-box}
header,nav,.row,.tabs,.stats,.legend{display:flex;align-items:center;gap:12px}
header{height:var(--header-height,56px);padding:0 20px;background:var(--app-header-background-color,var(--paper));color:var(--app-header-text-color,inherit);border-bottom:1px solid var(--line);font-size:18px;font-weight:650}
main{width:min(1150px,96%);margin:24px auto 60px}nav{justify-content:space-between;margin-bottom:18px;flex-wrap:wrap}
button,input,select{font:inherit;color:inherit;padding:9px 13px;border:1px solid var(--line);border-radius:9px;background:var(--paper);max-width:100%}button,select{cursor:pointer}button:hover{background:var(--tint)}button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--teal)}
button[aria-pressed=true]{background:var(--teal);color:var(--on);border-color:transparent}.tabs{gap:4px;padding:4px;background:var(--paper);border:1px solid var(--line);border-radius:999px}.tabs button{border:0;border-radius:999px;font-weight:600}.step{font-weight:650;margin:16px 0 4px}.help{margin:10px 0 0;padding-left:22px}.help li{margin:8px 0;font-size:16px}details.more{border:0;margin-top:12px}.fold>summary{padding:14px 0;cursor:pointer}
#menu{font-size:20px;padding:4px 9px;border:0}#refresh{margin-left:auto;font-size:13px;font-weight:500}
section,aside{border-radius:var(--round);border:1px solid var(--line);background:var(--paper);min-width:0}section{padding:22px;margin-bottom:16px}aside{padding:14px;align-self:start}aside input{width:100%;margin-bottom:10px}
.grid{display:grid;grid-template-columns: minmax(210px,27%) minmax(0,1fr);gap:18px}.list{max-height:66vh;overflow:auto}.list button{display:block;text-align:left;width:100%;font-size:14px;padding:12px;border:0;overflow-wrap:anywhere;border-bottom:1px solid var(--line);border-radius:0}
.list button[aria-pressed=true]{background:var(--tint);color:inherit;border-left:3px solid var(--teal);border-radius:7px}.list small{color:var(--teal);font-size:12px;font-weight:bold;display:block;margin-bottom:3px}
h1,h2,p{margin:0}h1{font-size:clamp(20px,2.4vw,27px);line-height:1.25;letter-spacing:-.4px;margin:6px 0;overflow-wrap:anywhere}h2{font-size:17px;font-weight:650}.sub,small,th{color:var(--muted);font-size:13px}.brand{font-weight:700;color:var(--teal);letter-spacing:.7px;font-size:12px;text-transform:uppercase}
.row{justify-content:space-between;flex-wrap:wrap}.stats{padding:18px 0;margin:20px 0;border-block:1px solid var(--line);flex-wrap:wrap}.stats div{flex:1;min-width:90px}.stats b{font-size:clamp(17px,2vw,24px);display:block;letter-spacing:-.4px}.down{color:var(--teal)}.up{color:var(--alert)}
.legend{gap:16px;font-size:12px;color:var(--muted);flex-wrap:wrap;margin:15px 0 0}.dot{display:inline-block;width:10px;height:10px;background:var(--teal);border-radius:50%;margin-right:6px}.dot.hi{background:var(--blue)}.plot{width:100%;margin-top:8px;display:block}.note{font-size:13px;background:var(--tint);padding:11px 14px;border-radius:9px;margin:10px 0 0}.empty{padding:28px 10px;text-align:center;color:var(--muted)}table{border-collapse:collapse;width:100%;font-size:13px}td,th{text-align:right;padding:10px 5px;border-bottom:1px solid var(--line);white-space:nowrap}td:first-child,th:first-child{text-align:left}th{font-weight:500}#table{margin-top:12px;max-height:365px;overflow:auto}thead{position:sticky;top:0;background:var(--paper)}#range{font-size:13px}.warn{color:var(--muted);padding:0 0 14px}
@media(max-width:740px){main{width:94%;margin-top:14px}.grid{grid-template-columns:1fr;gap:12px}.list{max-height:130px}section{padding:15px}aside{padding:10px}.tabs button{font-size:13px;padding:9px}header{padding:0 10px}.stats{gap:8px}.stats div{min-width:78px}table,th{font-size:12px}.row{gap:8px}.stats b{font-size:16px}}
[hidden]{display:none!important}.dept{margin:16px 0 0;font-size:12px;font-weight:700;color:var(--teal);text-transform:uppercase;letter-spacing:.5px}.tag{display:inline-block;font-size:12px;padding:1px 8px;border-radius:9px;background:var(--tint);margin-right:6px}.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}.chips button{padding:5px 11px;border-radius:16px;font-size:13px}.adder{display:flex;flex-wrap:wrap;gap:8px}.adder input[name=item]{flex:1 1 190px}.adder input[name=qty]{width:96px}.shopline .quiet{padding:5px 10px;font-size:12px}.tabs{flex-wrap:wrap}.tabs button{padding:9px 11px}.tabs button[aria-pressed=true]{background:var(--teal)} #shopping{min-width:0}#shopping small{display:block}.shopgrid{display:grid;grid-template-columns:minmax(0,1.9fr) minmax(240px,1fr);gap:16px;align-items:start}.ticket{border-top:4px solid var(--teal)}.shopline{display:flex;align-items:center;gap:14px;padding:14px 0;border-top:1px solid var(--line);overflow-wrap:anywhere}.flex{flex:1;min-width:0}.amount{text-align:right;white-space:nowrap}.shopline input[type=checkbox]{width:20px;height:20px;accent-color:var(--teal)}.shopline:has(input:checked) .flex{text-decoration:line-through;opacity:.5}.shopline b{font-size:15px}.choose{width:100%;margin-top:9px;display:flex;align-items:center;justify-content:space-between;text-align:left;gap:8px}.choose[aria-pressed=true]{color:inherit;background:var(--tint);box-shadow:inset 0 0 0 2px var(--teal)}.choose b{font-size:15px}.choose small{margin-top:2px}.wrap{overflow:auto}#shopping td:nth-child(2){white-space:normal;min-width:135px;text-align:left;max-width:320px}#shopping th:nth-child(2){text-align:left}#shopping details{border-top:1px solid var(--line);padding:11px 0;margin-top:8px}#shopping summary{cursor:pointer;line-height:1.55}#shopping input[type=number]{width:95px}#shopping button{font-weight:550}.minor{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:12px 0}#shopping h2{margin-bottom:8px}a{color:var(--teal)}.filters{margin:12px 0;display:flex;gap:8px;flex-wrap:wrap}.filters input{flex:1;min-width:160px}.accent{background:var(--teal);color:var(--on);border:0}.accent:hover{background:var(--teal)}#shopping .hint{padding:12px 0;color:var(--muted);max-width:86ch;font-size:13px}#shopping summary b{margin-right:8px}.badge{display:inline-block;font-size:12px;color:var(--teal);background:var(--tint);padding:3px 8px;border-radius:5px}.sidelist{display:grid;gap:6px}.chips button[data-pick]{padding:9px 14px;border-radius:20px;font-size:14px;max-width:min(100%,290px);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.chips button[data-pick][aria-pressed=true]{background:var(--teal)}.chips .likely{border-color:var(--teal);border-width:2px}.shopline:last-child{padding-bottom:0}#shopping .shopgrid section{margin-bottom:12px}.flex>small{margin-top:4px}.sale{color:var(--teal);font-weight:600}.tripinfo{margin:15px 0 10px}.care{color:var(--muted);font-size:13px}
@media(max-width:850px){.shopgrid{grid-template-columns:1fr;gap:0}.tabs{width:100%;gap:2px}.tabs button{flex-grow:1}.shopline{gap:9px}.choose{padding:9px}.shopline b{font-size:14px}#shopping .stats small{font-size:12px}.sidelist{grid-template-columns:repeat(2,minmax(0,1fr))}.choose .amount{white-space:normal}}@media(max-width:460px){.sidelist{grid-template-columns:1fr}.shopline{gap:7px}.stats div{min-width:84px}}
.kosar{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:16px;align-items:start;margin-bottom:16px}
#find{width:100%;font-size:17px;padding:13px 16px;border-radius:12px;margin-bottom:14px}
.boxes{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px}
.box{background:var(--paper);border:1px solid var(--line);border-radius:var(--round);padding:10px 8px;min-width:0}
#shopping h3,.box h3,.mycart h3{margin:0 0 4px 6px;font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.6px}
#shopping .tile{display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;min-height:46px;padding:5px 6px 5px 10px;border:0;border-radius:9px;background:none;color:inherit;text-align:left;font-weight:500}
.tile span{min-width:0;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow-wrap:anywhere}
.tile em{display:block;font-style:normal;font-size:12px;color:var(--alert)}
.tile i{flex:none;width:30px;height:30px;border-radius:50%;background:var(--tint);display:grid;place-items:center;font-style:normal;font-size:19px}.tile i::before{content:"+"}
#shopping .tile:hover{background:var(--tint)}#shopping .tile[aria-pressed=true]{background:color-mix(in srgb,var(--teal) 22%,var(--paper))}
.tile[aria-pressed=true] i{background:var(--teal);color:var(--on)}.tile[aria-pressed=true] i::before{content:"✓"}
#found{display:grid;gap:12px}#allmine{margin-top:12px}#allmine>summary{padding:12px;border:1px solid var(--line);border-radius:10px;text-align:center}#allmine .boxes{margin-top:12px}
.mycart{position:sticky;top:10px;max-height:calc(100vh - 90px);overflow:auto}
.cartline label{display:flex;align-items:center;gap:10px;flex:1;min-width:0;min-height:34px;cursor:pointer}.cartline input{flex:none;width:22px;height:22px;margin:0;accent-color:var(--teal)}.cartline input:checked~span,.cartline:has(input:checked) label{text-decoration:line-through;opacity:.55}.cartline{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 0 8px 6px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}
.cartline .price{display:block;font-size:12px;color:var(--muted)}
.qty{display:flex;align-items:center;gap:6px;white-space:nowrap}.qty button{width:34px;height:34px;padding:0}.qty b{min-width:58px;text-align:center;font-weight:500}
#shopping .go{display:block;width:100%;text-align:left;margin-top:12px;background:var(--tint);border:0;padding:12px}.go strong{display:block;font-size:21px}
.wide{width:100%;margin-top:10px}.picker>.wide{margin:0 0 12px}#shopping .wide.quiet{font-size:13px;border:0;color:var(--muted)}.mycart .empty{padding:14px 6px;text-align:left}
.phonebar{display:none}
@media(max-width:850px){.kosar{grid-template-columns:1fr}.mycart{position:static;max-height:none;order:-1}
#shopping .phonebar{display:flex;position:sticky;bottom:8px;z-index:2;width:100%;justify-content:space-between;gap:10px;margin:0 0 16px;padding:13px 16px;background:var(--teal);color:var(--on);border:0}}
#menu,#refresh{background:none;color:inherit}
#find{border-radius:999px}
#shopping .tile.offer{justify-content:flex-start}.offer span{flex:1;display:block}
.tabs{flex-wrap:nowrap;justify-content:space-between}.tabs button{white-space:nowrap;min-width:0;min-height:40px}
@media(max-width:460px){.tabs button{font-size:12.5px;padding:8px 4px}}@media(max-width:340px){.tabs button{font-size:11px;padding:8px 2px}}
.pick{display:inline-flex;flex-wrap:wrap;gap:4px}.pick label{position:relative;cursor:pointer}.pick input{position:absolute;opacity:0;width:1px;height:1px}.pick span{display:block;padding:7px 12px;border:1px solid var(--line);border-radius:999px;background:var(--paper);font-size:13px}.pick input:checked+span{background:var(--teal);color:var(--on);border-color:transparent}.pick input:focus-visible+span{outline:2px solid var(--teal)}.lineacts{display:flex;gap:6px;justify-content:flex-end;flex-wrap:wrap}.lineacts button{padding:5px 10px;font-size:12px}
.offer small{font-weight:400}.offer>b{white-space:nowrap}#shelf{display:grid;gap:12px}#shelf .note{margin:0}
`;
const unit = u => esc(LANGUAGE==="hu"?({roll:"tekercs",pack:"csomag"}[u]||u):u);
const CHAINS = ["Aldi","Auchan","dm","Kifli","Lidl","Müller","Penny","Rossmann","Spar","Tesco"];
// One tap instead of a drop-down list.
const pick = (name, options, value, extra="") => `<span class="pick">${options.map(([v,t])=>`<label><input type="radio" name="${esc(name)}" value="${esc(v)}" ${extra} ${String(v)===String(value)?'checked':''}><span>${esc(t)}</span></label>`).join("")}</span>`;
const LANGUAGE = "hu";   // always Hungarian, whatever language Home Assistant uses; "en" also works
const labels = {
  en:["Price history","Purchases","Refresh","Find a product or chain","All dates","Last 7 days","Last 30 days","Last 90 days","Latest minimum","Period low","Change","Minimum","Maximum","Daily observations","Date","Source","Export CSV","No matching products.","No purchases yet. Add purchase_history.csv or kifli.csv in /config/gvh_arfigyelo/ and refresh.","Search under Compare and choose Save price daily.","No observations in this period.","Only one date is available. Changes need a second observation.","Some dates have no price data. The timing of changes across these gaps is unknown.","Chain-wide package prices","Receipt unit price","Unavailable · saved history only","rows excluded","Open sidebar","observations","Could not load history. Check your admin access and retry.","Files to check","Product","No change","Showing saved dates only","across this period"],
  hu:["Ártörténet","Vásárlások","Frissítés","Termék vagy üzletlánc keresése","Összes dátum","Utolsó 7 nap","Utolsó 30 nap","Utolsó 90 nap","Legutóbbi minimum","Időszaki minimum","Változás","Minimum","Maximum","Napi adatok","Dátum","Forrás","CSV letöltése","Nincs találat.","Nincs vásárlás. Másold a purchase_history.csv vagy kifli.csv fájlt a /config/gvh_arfigyelo/ mappába, majd frissíts.","Beállítás, majd Árkereső. Keress rá egy termékre, és válaszd: Ár mentése naponta.","Ebben az időszakban nincs adat.","Egyetlen nap adata érhető el. A változáshoz még egy nap szükséges.","Egyes napokról nincs áradat. Az árváltozás ideje ezekben az időszakokban nem ismert.","Az üzletlánc csomagonkénti árai","Nyugta szerinti egységár","Nem érhető el · csak mentett adatok","kihagyott sor","Oldalsáv megnyitása","megfigyelés","Az adatok nem tölthetők be. Ellenőrizd az adminjogot, majd próbáld újra.","Ellenőrizendő fájlok","Termék","Nincs változás","Csak mentett dátumok","a kiválasztott időszakban"]
};
function graph(points, width, t) {
  const w=Math.max(270,Math.round(width)), h=224, l=w<380?62:78, r=w-20;
  const first=points[0], last=points.at(-1), a=day(first[0]), b=day(last[0]);
  const low=Math.min(...points.map(p=>p[1])), high=Math.max(...points.map(p=>p[2]));
  const pad=Math.max((high-low)*.15, high*.025,.5), min=Math.max(0,low-pad), max=high+pad;
  const x=p=>a===b?(l+r)/2:l+(day(p[0])-a)/(b-a)*(r-l);
  const y=v=>16+(max-v)/(max-min)*168;
  let svg=`<svg class="plot" role="img" aria-label="${t[0]}" viewBox="0 0 ${w} ${h}" style="font:12px system-ui;fill:var(--muted)">`;
  for(let i=0;i<5;i++){
    const v=min+(max-min)*i/4;
    svg+=`<path d="M${l} ${y(v)}H${r}" stroke="var(--line)" stroke-dasharray="4 4"/><text x="${l-10}" y="${y(v)+4}" text-anchor="end">${fmt.format(+v.toFixed(high<10?2:1))}</text>`;
  }
  for(const p of (a===b?[first]:[first,last])){
    svg+=`<text x="${x(p)}" y="211" text-anchor="${a===b?'middle':p===first?'start':'end'}">${esc(p[0])}</text>`;
  }
  for(const k of [2,1]){
    let path="", dots="";
    points.forEach((p,i)=>{
      const prev=points[i-1];
      path+=(prev&&day(p[0])-day(prev[0])===1?"L":"M")+x(p)+" "+y(p[k]);
      dots+=`<circle cx="${x(p)}" cy="${y(p[k])}" r="${points.length>120?1.7:k===1?4:6}"><title>${esc(p[0])} · ${ft(p[1])} – ${ft(p[2])}</title></circle>`;
    });
    const color=k===1?"var(--teal)":"var(--blue)";
    svg+=`<path d="${path}" fill="none" stroke="${color}" stroke-width="${k===1?2:3}"/><g fill="${color}">${dots}</g>`;
  }
  return svg+"</svg>";
}
class GVHHistory extends HTMLElement {
  constructor(){
    super();this.attachShadow({mode:'open'}); this.kind='cart';this.days=0;this.items=[];
    this.resize=new ResizeObserver(()=>this.draw());
  }
  $(id){return this.shadowRoot.getElementById(id)}
  get admin(){return this._hass?.user?.is_admin!==false}
  set hass(v){
    this._hass=v;
    if(this.isConnected && !this.ready)this.init();
  }
  connectedCallback(){if(this._hass)this.init()}
  disconnectedCallback(){this.resize.disconnect();clearInterval(this.timer);this.ready=false}
  init(){
    if(this.ready)return;
    this.ready=true;
    const t=this.t=labels[LANGUAGE];
    const a=this.a=(en,hu)=>t===labels.hu?hu:en;
    this.shadowRoot.innerHTML=`<style>${css}</style>
    <header><button id="menu" aria-label="${t[27]}">☰</button>Árfigyelő<button id="refresh">↻ &nbsp;${t[2]}</button></header>
    <main><nav><div class="tabs"><button id="cart">${a("Cart","Kosár")}</button><button id="deals">${a("Deals","Akciók")}</button><button id="regular">${a("Products","Termékek")}</button><button id="prefs">${a("Settings","Beállítás")}</button><button id="help">${a("Help","Segítség")}</button></div>
    <div id="range" role="group" aria-label="${t[4]}">${pick("range",[0,7,30,90].map((n,i)=>[n,t[i+4]]),this.days)}</div></nav>
    <div id="warning" class="warn" role="status"></div><div id="shopping"></div><div class="grid" id="grid" hidden><aside>
    <input type="search" id="search" placeholder="${t[3]}" aria-label="${t[3]}"><div id="list" class="list"></div></aside>
    <div id="detail" style="min-width:0"></div></div></main>`;
    this.$('menu').onclick=()=>this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:true,composed:true}));
    this.$('refresh').onclick=()=>this.$('grid').hidden?this.reloadPlan(null,true):this.load();
    this.$('search').oninput=()=>this.filter();
    this.$('range').onchange=e=>{this.days=Number(e.target.value);this.detail()};
    for(const k of ['cart','deals','regular','prefs','help'])this.$(k).onclick=()=>this.nav(k);
    if(!this.admin)for(const k of ['regular','prefs'])this.$(k).hidden=true;
    this.resize.observe(this.$('detail')); this.nav(this.kind);
    this.timer=setInterval(()=>{if(!document.hidden&&this.kind==='cart')this.reloadPlan()},900000);
  }
  async load(){
    if(this.busy)return;this.busy=true;
    this.$("refresh").disabled=true;
    this.$('warning').textContent="…";
    try{
      const data=await this._hass.callWS({type:"gvh_arfigyelo/history"});
      this.items=data.items;if(this.$('grid').hidden)return;
      this.$('warning').textContent=[data.warnings.length?this.t[30]+" · "+data.warnings.join(", "):"",data.skipped?data.skipped+" "+this.t[26]:""].filter(Boolean).join(" · ");
      this.filter();
    }catch(error){this.$('warning').textContent=this.t[29];console.error(error)}
    finally{this.busy=false;this.$("refresh").disabled=false}
  }
  nav(kind){
    this.kind=kind;
    for(const k of ['cart','deals','regular','prefs','help'])this.$(k).setAttribute("aria-pressed",k===(['compare','gvh','paid'].includes(kind)?'prefs':kind));
    const history=kind==='gvh'||kind==='paid';
    this.$("grid").hidden=!history;
    this.$("range").hidden=!history;
    this.$("shopping").hidden=history;
    this.$("search").value="";
    this.$("warning").textContent="";
    if(history)this.load();
    else if(this.plan)this.showPlan();
    else this.reloadPlan();
  }
  async reloadPlan(edit,refresh=false){
    if(this.waiting){if(edit)(this.queue||=[]).push(edit);return}
    this.waiting=true;
    const a=this.a;
    this.$("warning").textContent=a('Checking prices…','Árak ellenőrzése…');
    this.$('refresh').disabled=true;
    try{
      this.plan=await this._hass.callWS({type:"gvh_arfigyelo/plan",refresh,...(edit?{edit}:{})});
      if(!edit || this.kind==='cart')this.shop=this.plan.best?.shops.join(' + ');
      this.$("warning").textContent="";
      this.showPlan();
    }catch(error){this.$("warning").textContent=error?.code==="unauthorized"?a("Ask the owner to switch on family access.","Kérd meg a gazdát: Beállítás, Család, és pipálja be."):a("Could not update. Check your entries and refresh.","Nem frissíthető. Ellenőrizd az adatokat, és frissíts.")}
    finally{this.waiting=false;this.$('refresh').disabled=false;const next=this.queue?.shift();if(next)this.reloadPlan(next)}
  }
  showPlan(){
    if(!this.plan||this.$("shopping").hidden)return;
    const s=this.$('shopping'),a=this.a,p=this.plan;
    const typing=this.shadowRoot.activeElement?.id==="find";
    const expanded=Array.from(s.querySelectorAll("details[open]")).map(d=>d.id).filter(Boolean);
    let warning=[];
    if(!p.live)warning.push(a('No current GVH prices. Trip alerts are paused.','Nincs mai GVH ár. Az értesítések szünetelnek.'));
    if(p.errors.length)warning.push(this.t[30]+" · "+p.errors.join(", "));
    if(!p.groups.length)warning.push(a('No receipts yet. You can still type what you need.','Még nincs nyugta. Azért beírhatod, ami kell.'));
    this.$("warning").textContent=warning.join(" · ");
    const tall=this.$("mycart")?.offsetHeight;
    s.innerHTML=this.kind==='cart'?this.basket():this.kind==='deals'?this.deals():this.kind==='regular'?this.regulars():this.kind==='compare'?this.market():this.kind==='help'?this.help():this.preferences();
    // On a phone the cart is above the products: keep the products where your finger was when it grows.
    const cart=this.$("mycart");
    if(tall&&cart&&matchMedia("(max-width:850px)").matches&&this.scrollTop>cart.offsetTop+tall)this.scrollTop+=cart.offsetHeight-tall;
    for(const el of s.querySelectorAll('details'))if(el.id&&expanded.includes(el.id))el.open=true;
    s.querySelectorAll("[data-chain]").forEach(b=>b.onclick=()=>{this.shop=b.dataset.chain;this.showPlan();this.$("ticket").scrollIntoView({block:"start"})});
    s.querySelectorAll("[data-jump]").forEach(b=>b.onclick=()=>{this.nav("regular");const el=this.$("g-"+b.dataset.jump);if(el){el.open=true;el.scrollIntoView({block:"start"})}});
    s.querySelectorAll("[data-stock]").forEach(b=>b.onclick=()=>this.reloadPlan({key:b.dataset.stock,action:"stock",value:Number(b.dataset.days)}));
    s.querySelectorAll("[data-nav]").forEach(b=>b.onclick=()=>{this.nav(b.dataset.nav);this.scrollTop=0});
    s.querySelectorAll("[data-toggle]").forEach(b=>b.onchange=()=>this.reloadPlan({action:b.dataset.toggle,value:b.checked}));
    s.querySelectorAll("[data-save]").forEach(b=>b.onsubmit=e=>{
      e.preventDefault();const inp=b.querySelector('input');const value=b.dataset.save==='size'?inp.value.trim():Number(inp.value);
      this.reloadPlan({action:b.dataset.save,key:b.dataset.key,value});
    });
    s.querySelectorAll("[data-bought]").forEach(b=>b.onchange=()=>this.reloadPlan({action:"bought",key:b.dataset.bought,shop:b.dataset.shop,value:b.checked}));
    s.querySelectorAll("[data-suggest]").forEach(b=>b.onclick=()=>this.reloadPlan({action:"suggest",key:b.dataset.suggest,value:true}));
    s.querySelectorAll("[data-store]").forEach(b=>b.onchange=()=>this.reloadPlan({action:"shop",key:b.dataset.store,value:b.checked}));
    s.querySelectorAll("[data-resetfee]").forEach(b=>b.onclick=()=>this.reloadPlan({action:"reset_fee",key:b.dataset.resetfee,value:true}));
    s.querySelectorAll("[data-diet]").forEach(b=>b.onclick=()=>this.reloadPlan({action:"diet",key:b.dataset.diet,value:b.dataset.value}));
    s.querySelectorAll("[data-card]").forEach(b=>b.onchange=()=>this.reloadPlan({action:"card",key:b.dataset.card,value:b.checked}));
    s.querySelectorAll("[data-add]").forEach(b=>b.onclick=()=>this.reloadPlan({action:"add",key:b.dataset.add,value:0}));
    this.picks(s);
    s.querySelectorAll("[data-not]").forEach(b=>b.onclick=()=>{b.disabled=true;this.reloadPlan({action:"not",key:b.dataset.not,value:b.dataset.id})});
    s.querySelectorAll("[data-unnot]").forEach(b=>b.onclick=()=>this.reloadPlan({action:"unnot",key:b.dataset.unnot,value:true}));
    s.querySelectorAll("[data-undo]").forEach(b=>b.onclick=()=>{b.disabled=true;this.reloadPlan({action:"undo",value:true})});
    s.querySelectorAll("[data-take]").forEach(b=>b.onclick=()=>{b.disabled=true;this.reloadPlan({action:"take",key:b.dataset.take,value:true})});
    s.querySelectorAll("[data-level]").forEach(b=>b.onchange=()=>this.reloadPlan({action:"level",key:b.dataset.level,value:Number(b.value)}));
    s.querySelectorAll("[data-qtyset]").forEach(b=>b.onclick=()=>{const v=Number(b.dataset.to);
      this.reloadPlan(v>0?{action:"add",key:b.dataset.qtyset,value:v}:{action:"drop",key:b.dataset.qtyset,value:true})});
    s.querySelectorAll("[data-go]").forEach(b=>b.onclick=()=>this.$(b.dataset.go)?.scrollIntoView({block:"start"}));
    const find=this.$("find");
    if(find){
      find.value=this.query||"";this.find();
      find.oninput=()=>{this.query=find.value;this.find()};
      find.onkeydown=e=>{if(e.key!=="Enter")return;e.preventDefault();this.$("found").querySelector("button")?.click()};
      if(typing){find.focus();find.setSelectionRange(find.value.length,find.value.length)}
    }
    s.querySelectorAll("[data-fix]").forEach(b=>b.onsubmit=e=>{e.preventDefault();const f=new FormData(e.target);this.reloadPlan({action:"fix",key:b.dataset.fix,shop:f.get("shop"),value:f.get("words").trim()})});
    s.querySelectorAll("[data-own]").forEach(b=>b.onchange=()=>this.reloadPlan({action:"own",key:b.dataset.own,value:b.dataset.text,done:b.checked}));
    s.querySelectorAll("[data-unown]").forEach(b=>b.onclick=()=>this.reloadPlan({action:"own",key:b.dataset.unown,value:""}));
    s.querySelectorAll("[data-hide]").forEach(b=>b.onclick=()=>this.reloadPlan({action:"hide",key:b.dataset.hide,value:b.dataset.on==="1"}));
    if(this.$("regularSearch"))this.$("regularSearch").oninput=e=>{
      const fold=x=>x.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"");
      const words=fold(e.target.value).split(/\s+/);
      s.querySelectorAll("[data-filter]").forEach(d=>d.hidden=!words.every(w=>fold(d.dataset.filter).includes(w)));
    };
    if(this.$("catalogForm"))this.$("catalogForm").onsubmit=async e=>{
      e.preventDefault();const form=new FormData(e.target);
      const el=this.$("results");el.textContent="…";
      try{
        const res=await this._hass.callWS({type:"gvh_arfigyelo/search",...Object.fromEntries(form)});
        el.innerHTML=res.length?this.offersTable(res,true):this.t[17];
      }catch{el.textContent=this.t[29]}
    };
    s.querySelectorAll("[data-webfind]").forEach(f=>f.onsubmit=async e=>{
      e.preventDefault();const el=f.nextElementSibling,key=f.dataset.webfind;el.textContent="…";
      try{
        const res=await this._hass.callWS({type:"gvh_arfigyelo/webshop",query:new FormData(f).get("query")});
        el.innerHTML=res.length?res.map(r=>`<div class="shopline"><div class="flex"><a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.name)}</a><small>${esc(r.chain)}</small></div><button data-web="${esc(key)}" data-id="${esc(r.id)}" data-on="1">${a("Use this one","Ez az")}</button></div>`).join(""):`<p class="note">${a("Nothing found. Try fewer words.","Nincs találat. Próbáld kevesebb szóval.")}</p>`;
      }catch{el.textContent=this.t[29]}
    });
    s.onclick=e=>{const w=e.target.closest?.("[data-web]");if(w){w.disabled=true;return this.reloadPlan({action:"web",key:w.dataset.web,id:w.dataset.id,value:w.dataset.on==="1"})}
      const b=e.target.closest?.("[data-watch]");if(b){const on=!this.watched(b.dataset.watch);b.disabled=true;
      this.reloadPlan({action:"watch",key:b.dataset.watch,value:on})}};
    if(this.$("cartCsv"))this.$("cartCsv").onclick=()=>this.cartCsv();
  }
  amount(x){return x.loose||x.unit==='kg'&&x.size===1?fmt.format(x.actual)+' kg':fmt.format(x.count)+' × '+(x.unit==='pack'?this.a('pack','csomag'):fmt.format(x.size)+' '+unit(x.unit))}
  offer(x,shop){
    const a=this.a;
    return `<div class="shopline"><div class="flex"><b>${esc(this.label(x))}</b><small>${shop?`<b>${esc(x.chain)}</b> · `:''}${x.name!==x.label?esc(x.name)+' · ':''}${this.amount(x)} · ${ft(+x.price.toFixed(2))}/${unit(x.unit)}</small>
      ${x.fresh?`<small>${a("Fresh","Friss")}${["meat","bakery","cold"].includes(x.group)?a(", can be frozen",", lefagyasztható"):""}</small>`:''}${x.source==='web'?`<small>${a("Web shop price","Webáruházi ár. A boltban más lehet.")}</small>`:''}${x.card?`<small>${esc(x.card)}</small>`:''}</div>
      <div class="amount"><b>${ft(x.cost)}</b><small class="sale">−${ft(x.saving)} (${x.pct}%)</small><button class="quiet" data-pick="${x.item}" data-qty="${x.requested??x.actual}" aria-pressed="false">+ ${a("Cart","Kosárba")}</button></div></div>`;
  }
  picks(root){
    root.querySelectorAll("[data-pick]").forEach(b=>b.onclick=()=>{const on=b.getAttribute("aria-pressed")!=="true";
      root.querySelectorAll(`[data-pick="${b.dataset.pick}"]`).forEach(x=>x.setAttribute("aria-pressed",on));
      if(b.closest("#found"))this.query="";
      this.reloadPlan(on?{action:"add",key:b.dataset.pick,value:Number(b.dataset.qty)||0}:{action:"drop",key:b.dataset.pick,value:true})});
  }
  // A hint only, and not from two purchases.
  due(g){return g.state==='need'&&g.count>=3&&!this.plan.picked.includes(g.key)}
  dietpick(g){
    const a=this.a,now=this.plan.settings.diet?.[g.key],set=now!==undefined;
    if(!g.mixed&&!set)return '';
    const names={laktoz:'Laktózmentes',gluten:'Gluténmentes',tej:'Tejmentes',tojas:'Tojásmentes',cukor:'Cukormentes',vegan:'Vegán'};
    const text=v=>v?v.split('+').map(k=>names[k]||k).join(' + '):a('No label','Sima');
    const chip=(v,label)=>`<button data-diet="${esc(g.key)}" data-value="${esc(v)}" aria-pressed="${now===v}">${esc(label)}</button>`;
    return `<div class="dietpick">${set?'':`<p class="note">${a('You bought more than one kind. Choose one to see prices.','Többfélét vettél. Válassz egyet, hogy legyen ár.')}</p>`}<div class="chips">${[...new Set([...(g.variants||[]),...(set?[now]:[])])].map(v=>chip(v,text(v))).join('')}${set?chip('auto',a('Clear','Törlés')):''}</div></div>`;
  }
  tile(key,name,due){
    const on=this.plan.picked.includes(key);
    return `<button class="tile" data-pick="${key}" aria-pressed="${on}" title="${esc(name)}"><span>${esc(name)}${due?`<em>${this.a('running out','fogyóban')}</em>`:''}</span><i aria-hidden="true"></i></button>`;
  }
  // The list under the search box: your own products first, then the catalogue, then the typed words.
  find(){
    const a=this.a,p=this.plan,box=this.$("found"),text=(this.query||"").trim();
    const fold=x=>x.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,""),words=fold(text).split(/\s+/);
    box.hidden=!text;this.$("boxes").hidden=!!text;
    clearTimeout(this.seek);
    if(!text){box.innerHTML="";this.shelf=null;return}
    const match=n=>words.every(w=>fold(n).includes(w)),have=new Set(p.groups.map(g=>g.key));
    const mine=p.groups.filter(g=>match(this.label(g))).sort((x,y)=>y.count-x.count).slice(0,8);
    const other=p.catalog.items.filter(i=>!have.has(i[0])&&match(a(i[3],i[2]))).slice(0,8);
    box.innerHTML=(mine.length?`<div class="box"><h3>${a('You bought these','Amit már vettél')}</h3>${mine.map(g=>this.tile(g.key,this.label(g),this.due(g))).join('')}</div>`:'')
      +(other.length?`<div class="box"><h3>${a('Others','Más termékek')}</h3>${other.map(i=>this.tile(i[0],a(i[3],i[2]))).join('')}</div>`:'')
      +`<div id="shelf" aria-live="polite"></div>`
      +`<button class="wide" id="typed">„${esc(text)}” ${a('add without a price','hozzáadása ár nélkül')}</button>`;
    this.picks(box);
    // Today's shop prices arrive a moment later. A slow old answer must never replace a newer one.
    if(this.shelf?.text===text)this.showShelf();
    else if(text.length>1)this.seek=setTimeout(async()=>{
      let found=null;
      try{found=await this._hass.callWS({type:"gvh_arfigyelo/find",query:text})}catch(e){console.error(e)}
      if((this.query||"").trim()!==text)return;
      this.shelf={text,found};this.showShelf();
    },300);
    // Words like "zabital dm" are understood by Home Assistant.
    this.$("typed").onclick=()=>{this.query="";this.reloadPlan({action:"say",value:text})};
  }
  showShelf(){
    const a=this.a,box=this.$("shelf"),found=this.shelf?.found;
    if(!box)return;
    if(!found){box.innerHTML=`<p class="note">${a('The shop prices cannot be searched now.','A bolti árak most nem kereshetők.')}</p>`;return}
    const pack=x=>x.unit==='kg'&&x.size<1?fmt.format(+(x.size*1000).toFixed(1))+' g':fmt.format(x.size)+' '+unit(x.unit);
    const row=x=>`<button class="tile offer" data-pin="${esc(x.chain+'|'+x.pid)}" aria-pressed="${this.plan.picked.includes(x.key)}"><span>${esc(x.name)}<small>${esc(x.chain)} · ${pack(x)} · ${ft(x.unit_price)}/${unit(x.unit)}</small></span><b>${ft(x.price)}</b><i aria-hidden="true"></i></button>`;
    box.innerHTML=found.groups.map(g=>`<div class="box"><h3>${esc(g.category)}</h3>${g.items.map(row).join('')}</div>`).join('')
      +(found.groups.length?'':`<p class="note">${a('No shop price for these words.','Erre a szóra nincs bolti ár.')}</p>`)
      +(found.more?`<p class="note">${a('More results: type one more word.','Van még találat. Írj be még egy szót.')}</p>`:'')
      +(found.elsewhere?`<p class="note">${a('Also in shops you switched off','Kikapcsolt boltban is van')}: ${found.elsewhere}</p>`:'');
    box.querySelectorAll("[data-pin]").forEach(b=>b.onclick=()=>{b.disabled=true;this.query="";this.shelf=null;this.reloadPlan({action:"pin",value:b.dataset.pin})});
  }
  // One step on the − and + buttons: a piece, or 100 g below a kilo and half a kilo above it.
  step(g,up){
    // A product picked from the search moves in whole packs.
    if(g.key.startsWith('p_'))return +Math.max(0,g.quantity+(up?g.size:-g.size)).toFixed(3);
    const q=g.quantity,d=g.unit==='kg'||g.unit==='l'?(up?q<1:q<=1)?.1:.5:1;
    return +Math.max(0,q+(up?d:-d)).toFixed(3);
  }
  basket(){
    const a=this.a,p=this.plan,c=this.cart(),picked=new Set(p.picked);
    // What you buy most comes first, also when you bought it yesterday. A tap never moves a tile.
    const often=(x,y)=>y.count-x.count||this.label(x).localeCompare(this.label(y),"hu");
    const depts=Object.keys(p.catalog.groups).map(g=>[g,p.groups.filter(i=>i.group===g).sort(often)]).filter(([,l])=>l.length);
    const box=([g,l])=>`<div class="box"><h3>${this.dept(g)}</h3>${l.map(x=>this.tile(x.key,this.label(x),this.due(x))).join('')}</div>`;
    const weight=([,l])=>l.slice(0,5).reduce((n,x)=>n+x.count,0);
    const top=depts.filter(d=>weight(d)).sort((x,y)=>weight(y)-weight(x)).slice(0,6).map(([g,l])=>[g,l.slice(0,5)]);
    const mine=p.picked.map(k=>p.groups.find(g=>g.key===k)).filter(Boolean),need=p.groups.filter(g=>this.due(g)),own=p.settings.own||[];
    const title=x=>x.shops.join(' + ');
    // Every line has its tick box here, also when no shop has a price for it.
    const found=k=>c?.stops.flatMap(s=>s.lines).find(x=>x.item===k);
    const at=k=>found(k)?.chain||'';
    // The price under the name. The shop is named only when the plan has more than one.
    const tag=k=>{const x=found(k);
      return `<small class="price">${!x||x.unknown?a('No price','Nincs ár'):(x.estimate?a('Last time ','Legutóbb '):'')+ft(x.cost)+(c.stops.length>1?' · '+esc(x.chain):'')}</small>`};
    const tick=(g,done)=>`<label><input type="checkbox" data-bought="${g.key}" data-shop="${done?'':esc(at(g.key))}" aria-label="${esc(a('Bought: ','Megvettem: ')+this.label(g))}" ${done?'checked':''}> <span>${esc(this.label(g))}${done?'':tag(g.key)}</span></label>`;
    const got=Object.entries(p.settings.added||{}).filter(([,v])=>v.done===p.day).map(([k])=>{const i=p.catalog.items.find(i=>i[0]===k);
      // Something you never bought before has no card of its own once ticked: take its name from the catalogue.
      const pin=p.settings.pins?.[k];
      return p.groups.find(g=>g.key===k)||i&&{key:k,label:i[2],en:i[3]}||pin&&{key:k,label:pin.name,en:pin.name}}).filter(Boolean);
    const open=own.filter(o=>!o.done).length;
    const row=g=>`<div class="cartline">${tick(g)}<div class="qty">
      <button data-qtyset="${g.key}" data-to="${this.step(g,false)}" aria-label="${esc(a('Less: ','Kevesebb: ')+this.label(g))}">−</button><b>${g.key.startsWith('p_')?fmt.format(Math.ceil(g.quantity/g.size-1e-6))+' ×':fmt.format(g.quantity)+' '+unit(g.unit)}</b>
      <button data-qtyset="${g.key}" data-to="${this.step(g,true)}" aria-label="${esc(a('More: ','Több: ')+this.label(g))}">+</button></div></div>${this.dietpick(g)}`;
    const hint=p.suggestions?.[0];
    const side=`<aside class="mycart" id="mycart"><h3>${a('In the cart','A kosárban')} · ${mine.length+open}</h3>
      ${mine.length||own.length||got.length?'':`<p class="empty">${a('Tap what you need.','Koppints arra, ami kell.')}</p>`}${mine.map(row).join('')}
      ${own.map(o=>`<div class="cartline"><label><input type="checkbox" data-own="${esc(o.uid)}" data-text="${esc(o.text)}" ${o.done?'checked':''}> ${esc(o.text)}</label><button class="quiet" data-unown="${esc(o.uid)}" aria-label="${esc(a('Delete: ','Törlés: ')+o.text)}">✕</button></div>`).join('')}
      ${got.map(g=>`<div class="cartline got">${tick(g,true)}</div>`).join('')}
      ${c?`<button class="go" data-go="ticket"><small>${a('Go here','Ide menj')}</small><strong>${esc(title(c))}</strong><small>${ft(c.total)}${c.net>0?' · '+a('you save','spórolsz')+' '+ft(c.net):''}</small></button>`
        :mine.length?`<p class="note">${a('None of the shops has a price for these today.','Egyik boltban sincs ma áruk ezeknek.')}</p>`:''}
      ${need.length?`<button class="wide" data-take="need">${a('Add what is running out','A fogyóban lévők is kellenek')} (${need.length})</button>`:''}
      ${p.settings.undo?.day===p.day?`<button class="wide" data-undo="1">↶ ${a('Undo','Visszavonás')}</button>`:''}
      ${mine.length||got.length?`<button class="wide quiet" data-take="">${a('Empty the cart','Kosár ürítése')}</button>`:''}</aside>`;
    const pick=`<div class="kosar"><div class="picker">
      <input id="find" type="search" autocomplete="off" maxlength="80" placeholder="🔍 ${a('Search or new item…','Keresés vagy új tétel…')}" aria-label="${a('Search or new item','Keresés vagy új tétel')}">
      ${hint&&!p.alert?`<button class="wide" data-nav="deals">${a("If passing by","Ha útba esik")} · ${esc(hint.chain)} · ${hint.lines.length} ${a("items","termék")} · −${ft(hint.net)} →</button>`:''}
      <div id="found" hidden></div><div id="boxes"><div class="boxes">${top.map(box).join('')}</div>
      <details id="allmine"><summary><b>${a("All my products","Minden termékem")}</b> (${p.groups.length})</summary><div class="boxes">${depts.map(box).join('')}</div></details></div></div>${side}</div>
      ${mine.length?`<button class="phonebar" data-go="mycart"><b>${a('Cart','Kosár')}: ${mine.length}</b><span>${c?esc(title(c))+' · '+ft(c.total):''} ↑</span></button>`:''}`;
    const trip=p.alert?p.deals[0]:null;
    const news=trip?`<section><div class="row"><div><b>${a("Worth a trip now","Most megéri")}: ${esc(trip.chain)}</b><small>${trip.lines.length} ${a("of your products, you save","terméked olcsó, ennyit spórolsz")}: ${ft(trip.net)}</small></div><button data-nav="deals">${a("Show","Megnézem")} →</button></div></section>`:'';
    if(!c)return news+pick;
    const line=x=>`<div class="shopline">
      <input type="checkbox" data-bought="${x.item}" data-shop="${esc(x.chain)}" aria-label="${esc(a('Bought: ','Megvettem: ')+x.name)}">
      <div class="flex"><b>${esc(x.want?this.label(x):x.name)}</b> ${x.want?`<span class="tag">${this.level(x.want)}</span>`:''}<small>${x.want&&x.name!==x.label?esc(x.name)+' · ':''}${this.amount(x)}${x.unknown?"":" · "+ft(+x.price.toFixed(2))+"/"+unit(x.unit)}${x.want>1&&x.why_level?' · '+esc(x.why_level):''}</small>
      ${x.card?`<small><b>${esc(x.card)}</b> · ${a('without it','nélküle')} ${ft(Math.ceil(x.count*x.shelf))}${x.once&&x.count>1?' · '+a('counted for one pack','egy csomagra számolva'):''}</small>`:''}
      <small>${x.unknown?a("No price. This is a guess.","Nincs ára. Ez csak becslés."):x.estimate?a("Your last price","Legutóbbi árad"):x.source==='web'?a("Web shop price of today, the store can differ","Mai webáruházi ár. A boltban más lehet."):a("Price of today","Mai ár")}${x.simpler?' · '+a("Probably simpler than what you usually buy","Talán egyszerűbb, mint amit venni szoktál"):''}${x.source==='GVH'&&x.all_shops?' · '+x.shops+'/'+x.all_shops+' '+a('stores','üzletben'):''}</small>${x.usual?`<small>${a('You usually pay','Te általában')}: ${ft(x.usual)} · ${a('your cheapest','legolcsóbban')}: ${ft(x.best_paid)}</small>`:''}</div>
      <div class="amount"><b>${ft(x.cost)}</b>${x.saving?`<small class="${x.saving>0?'sale':''}">${x.saving>0?'−':'+'}${ft(Math.abs(x.saving))}</small>`:''}<div class="lineacts">${x.pid&&!x.item.startsWith('p_')?`<button class="quiet" data-not="${x.item}" data-id="${esc(x.chain+'|'+x.pid)}" aria-label="${esc(a('Not this one: ','Nem ez az: ')+x.name)}">${a("Not this one","Nem ez az")}</button>`:''}<button class="quiet" ${this.admin?'':'hidden '}data-jump="${x.item}" aria-label="${esc(a('Details: ','Részletek: ')+x.label)}">${a("Change","Módosít")}</button></div></div></div>`;
    const grouped=rows=>Object.keys(p.catalog.groups).map(g=>[g,rows.filter(x=>x.group===g)]).filter(([,l])=>l.length).map(([g,l])=>`<div class="dept">${this.dept(g)}</div>${l.map(line).join('')}`).join('');
    const stop=s=>`<h2 style="margin-top:22px">${esc(s.chain)} · ${ft(s.subtotal)}${s.fee?' + '+ft(s.fee)+' '+(s.chain==='Kifli'?a('delivery','szállítás'):a('trip','út')):''}</h2>${grouped(s.lines)}`;
    const cards=[...p.options,...p.singles.filter(x=>!p.options.some(o=>title(o)===title(x)))];
    const best=title(c)===title(p.best);
    return news+pick+`<div class="shopgrid"><section id="ticket" class="ticket">
       <div class="brand">${best?a('Go here','Ide menj'):a('Other choice','Másik választás')}</div>
       <h1>${esc(title(c))}</h1>
       <div class="stats"><div><small>${a('In your cart','A kosaradban')}</small><b>${c.count} ${a('items','termék')}</b></div><div><small>${a('You pay','Ennyibe kerül')}</small><b>${ft(c.total)}</b></div><div><small>${c.net<0?a("Extra cost","Többletköltség"):a("You save","Ennyit spórolsz")}</small><b class="${c.net>0?'down':''}">${ft(Math.abs(c.net))}</b></div></div>
       <small>${c.count} / ${c.count+c.missing.length} ${a("items covered","tétel elérhető")} · ${c.count-c.estimates} ${a("with current prices","mai árral")} · ${a("Fees","Díjak")} ${ft(c.fee)}</small>
       ${c.estimates?`<p class="note">${c.estimates} ${a('items have no price today. You see your last price.','terméknek nincs mai ára. Ezeknél a legutóbbi árad látszik.')}</p>`:''}
       <div class="row tripinfo"><small>${a("Tick what you bought.","Pipáld ki, amit megvettél.")}</small></div>
       ${c.stops.map(stop).join('')}
       ${c.missing.length?`<h2 style="margin-top:22px">${a("Not in these shops","Itt nem kapható")}</h2>${c.missing.map(m=>`<div class="shopline"><div class="flex"><b>${esc(this.label(m))}</b><small>${m.mixed?a("Choose the kind at the cart","Válaszd ki a fajtát a kosárnál"):m.fixed&&m.shop?a("Always from","Mindig innen:")+' '+esc(m.shop):m.shop?a("Usually from","Általában innen:")+' '+esc(m.shop):a("Not in these shops at this quality","Ezekben a boltokban nincs ilyen minőségben")}</small></div><button class="quiet" data-pick="${m.key}" aria-pressed="true" style="background:none;color:inherit;border-color:var(--line)">${a('Take out','Kiveszem')}</button></div>`).join('')}`:''}
       </section><div>
       ${c.extras.length?`<section><h2>${a('While you are there','Ha már ott vagy')}</h2><small>${a('You buy these too, and they are cheap there today.','Ezeket is szoktad venni, és most ott olcsók.')}</small>${c.extras.map(x=>this.offer(x,c.shops.length>1)).join('')}</section>`:''}
       <section><h2>${a('Where to go?','Hova menj?')}</h2><small>${a('Best first. Tap one to see its list.','Elöl a legjobb. Koppints egyre, és azt a listát látod.')}</small><div class="sidelist">
       ${cards.map(x=>`<button class="choose" aria-pressed="${title(c)===title(x)}" data-chain="${esc(title(x))}"><div><b>${esc(title(x))}</b><small>${x.count} ${a("items","termék")}${x.missing.length?' · '+x.missing.length+' '+a("missing","hiányzik"):''}</small></div>
       <div class="amount"><b>${ft(x.total)}</b><small>${x.net>0?'−'+ft(x.net):title(x)===title(p.best)?a('Best','Legjobb'):''}</small></div></button>`).join("")}</div></section></div></div>`;
  }
  evidence(x){
    const i=this.plan.groups.find(g=>g.key===x.item),a=this.a;
    if(!i?.history?.length)return "";
    const rows=[...i.history].reverse(),max=Math.max(x.price,...rows.map(r=>r.rate),1);
    const bar=(label,price,highlight)=>`<div style="display:grid;grid-template-columns: minmax(0,1.3fr) minmax(32px,1fr) auto;gap:8px;align-items:center;margin-top:8px;font-size:12px">
      <span>${esc(label)}</span><div style="background:var(--tint);border-radius:8px;height:7px"><div style="height:100%;border-radius:8px;width:${100*price/max}%;background:var(${highlight?'--teal':'--muted'})"></div></div>
      <span>${ft(+price.toFixed(2))}/${unit(x.unit)}</span></div>`;
    return `<details><summary>${a("Why this price?","Mihez hasonlítjuk?")} · ${rows.length} ${a("purchase dates","vásárlási nap")}</summary>
      ${bar(x.chain+' · '+a('today','ma'),x.price,true)}
      ${rows.map(h=>bar(h.day+' · '+h.store,h.rate,false)).join('')}
      <small>${a("We use the lower of your recent median and good price. The whole pack is charged.","A közelmúlt mediánára és a kedvező árad közül az alacsonyabbal számolunk. A teljes csomagot kifizeted.")}</small></details>`;
  }
  daily(){
    const a=this.a,p=this.plan,r=p.settings.deal;
    if(!p.live||p.errors?.length)return "";
    const baskets=p.suggestions||[];
    const title=a("Today's shortlist","Mai ajánlat");
    const rule=a("Trip alert","Értesítési határ")+" · "+r.items+" "+a("items","termék")+" · "+ft(r.sum)+" · "+r.net_pct+"%";
    if(!baskets.length)return '';
    const detail=t=>`<div class="stats">
      <div><small>${a("To pay incl. fees","Fizetendő díjakkal")}</small><b>${ft(t.total)}</b></div>
      <div><small>${a("Net saving","Nettó megtakarítás")}</small><b class="down">${ft(t.net)}</b></div>
      <div><small>${a("Likely needs covered","Várható igényből")}</small><b>${t.lines.length} / ${t.coverage}</b></div></div>
      <small>${a("Reference","Viszonyítási ár")} ${ft(t.total+t.net)} · ${a("Trip or delivery","Út vagy szállítás")} ${ft(t.fee)} · ${fmt.format(t.pct)}%</small>
      ${t.lines.map(x=>`<div class="shopline"><div class="flex"><b>${esc(x.name.replace(/[, ]+$/g,""))}</b>
      <small>${this.amount(x)} · ${ft(+x.price.toFixed(2))}/${unit(x.unit)} ${x.card?' · '+esc(x.card):''}</small>
      <small>${x.state==="maybe"?a("Check at home","Ellenőrizd otthon"):a("Likely needed","Valószínűleg kell")} · ${a("Reference","Szokásos")} ${fmt.format(x.requested)} ${unit(x.unit)} · ${ft(x.reference)}</small>${this.evidence(x)}</div>
      <div class="amount"><b>${ft(x.cost)}</b><small class="down">−${ft(x.saving)}</small></div></div>`).join("")}
      <div class="minor"><button class="accent" data-suggest="${esc(t.chain)}">${a("Add items and optimise","Tételek hozzáadása és újratervezés")}</button></div>`;
    const top=baskets[0];
    return `<section class="ticket"><div class="brand">${title} · ${esc(p.day)}</div>
      <h1>${esc(top.chain)} <span class="tag">${p.alert&&p.deals[0].chain===top.chain&&top.net===p.deals[0].net?a("Worth a trip","Megéri elindulni"):a("If passing by","Ha útba esik")}</span></h1>
      ${detail(top)}
      ${baskets.slice(1).map(t=>`<details><summary><b>${esc(t.chain)}</b> · ${t.lines.length} ${a("items","termék")} · −${ft(t.net)}</summary>${detail(t)}</details>`).join("")}
      <p class="hint">${a("Only cheaper items are shown. Shops can cover different needs. Compare against your recent good prices, without giving extra packs a saving.","Az „Ellenőrizd otthon” tételek az értesítésnél nem számítanak. Csak az olcsóbb tételek szerepelnek. A boltok eltérő termékeket fedhetnek le. A korábbi kedvező áraidhoz mérünk, a többletmennyiség nem megtakarítás.")}</p>
      <small>${rule}</small></section>`;
  }
  deals(){
    const a=this.a,p=this.plan,rule=p.settings.deal,yes=p.deals.filter(t=>t.why),no=p.deals.filter(t=>!t.why);
    const scarce=p.groups.flatMap(i=>i.offers.filter(o=>o.rare&&!o.over&&o.saving>0&&i.good&&o.price<=i.good&&o.price>=.6*i.good)).sort((x,y)=>y.saving-x.saving).slice(0,6);
    const list=t=>`${t.fee?`<small>${a("Trip or delivery","Út vagy szállítás")}: ${ft(t.fee)}</small>`:''}${t.lines.map(x=>this.offer(x)).join('')}<div class="minor"><button class="accent" data-take="${esc(t.chain)}">${a("Put all in the cart","Mind a kosárba")}</button></div>`;
    const field=(k,text,u)=>`<form class="minor" data-save="deal" data-key="${k}"><label>${text} <input type="number" required min="${k==='items'?1:0}" max="${k==='pct'||k==='net_pct'||k==='items'?100:1000000}" value="${rule[k]}"> ${u}</label><button>${a("Save","Mentés")}</button></form>`;
    return `${this.daily()}<section><h1>${a("Is a trip worth it today?","Megéri ma elmenni valahova?")}</h1><p class="hint">${a("Only products that you buy regularly, compared with a good price that you already paid.","Csak olyan termékek, amiket rendszeresen veszel. Ahhoz mérve, amikor jó áron vetted.")}</p>
      ${yes.length?'':`<p class="note">${a("Nothing special today. You get a message when there is.","Ma nincs semmi különös. Szólok, ha lesz.")}</p>`}</section>
      ${yes.map(t=>`<section class="ticket"><div class="brand">${t.why==='one'?a("One big discount","Egy nagy akció"):a("Many small discounts","Több kisebb akció")}</div><h1>${esc(t.chain)}</h1><p>${t.lines.length} ${a("products","termék")} · ${ft(t.cost+t.fee)} · <b class="down">${a("you save","ennyit spórolsz")}: ${ft(t.net)}</b></p>${list(t)}</section>`).join('')}
      ${no.length?`<section><h2>${a("Only if you are going there anyway","Csak ha úgyis arra jársz")}</h2>${no.map(t=>`<details id="deal-${esc(t.chain)}"><summary><b>${esc(t.chain)}</b> <span class="badge">${t.lines.length} ${a("products","termék")} · −${ft(t.saving)}</span></summary>${list(t)}</details>`).join('')}</section>`:''}
      ${p.coupons?.length?`<section><h2>${a('Lidl coupons','Lidl kuponok')}</h2><small>${p.coupons.filter(c=>c.active).length} / ${p.coupons.length} ${a('active','aktív')}. ${a('Only a plain discount on a clearly matching product counts.','Csak az egyértelmű kedvezmény számít, ha a termék is biztosan egyezik.')}</small>${p.coupons.map(c=>`<div class="shopline"><div class="flex"><b>${esc(c.title)}</b><small>${esc(c.offer)}${c.end?' · '+a('until','eddig')+' '+esc(c.end.slice(0,10)):''}</small></div><span class="tag">${c.points?a('costs points','pontba kerül'):c.active?a('active','aktív'):a('not active','nem aktív')}</span></div>`).join('')}</section>`:''}
      ${scarce.length?`<section><h2>${a('Only in some stores','Csak néhány üzletben')}</h2><small>${a("Cheap, but in less than half of the stores. Not counted.","Olcsó, de nem minden üzletben van.")}</small>${scarce.map(o=>`<div class="shopline"><div class="flex"><b>${esc(o.chain)} · ${ft(o.high)}</b><small>${esc(o.name)}</small><small>${o.shops}/${o.all_shops} ${a("stores","üzlet")}</small></div></div>`).join("")}</section>`:''}
      <section ${this.admin?'':'hidden'}><h2>${a("When is it worth it?","Mikor éri meg?")}</h2>
      <label><input type="checkbox" data-toggle="single" ${p.settings.single?'checked':''}> ${a("Also alert for a single large discount","Egyetlen nagy kedvezményről is kérek értesítést")}</label>
      <div class="step">${a("Optional single-item threshold","Egytermékes határ")}</div>${field('one',a("you save at least","legalább ennyit spórolsz:"),'Ft')}${field('pct',a("and it is cheaper by at least","és legalább ennyivel olcsóbb:"),'%')}
      <div class="step">${a("Basket after fees","Kosár a költségek levonása után")}</div>${field('items',a("there are at least","legalább ennyi van:"),a('products','termék'))}${field('sum',a("and you save at least","és összesen legalább ennyit spórolsz:"),'Ft')}${field('net_pct',a('Minimum net saving','Minimum nettó megtakarítás'),'%')}</section>`;
  }
  label(x){return this.a(x.en,x.label)||x.label}
  dept(g){return esc(this.a(this.plan.catalog.groups[g][1],this.plan.catalog.groups[g][0]))}
  level(n){const l=this.plan.catalog.levels[n];return esc(this.a(l[1],l[0]))}
  cart(){
    const p=this.plan,all=[...p.options,...p.singles];
    return all.find(c=>c.shops.join(' + ')===this.shop)||p.best;
  }
  watched(key){return this.plan.settings.watch.some(w=>w.chain+'|'+w.pid===key)}
  offersTable(rows,watch=false,key=""){
    const a=this.a;
    return `<div class="wrap"><table><thead><tr>${[a("Shop","Bolt"),a("Product","Termék"),a("Pack","Kiszerelés"),a("Pack price","Csomagár"),a("Unit price","Egységár"),a("Stores","Üzlet")].map(s=>'<th>'+s+'</th>').join('')}</tr></thead>
    <tbody>${rows.map(o=>`<tr><td>${esc(o.chain)}</td><td>${o.source==='Kifli'?`<a href="https://www.kifli.hu/${encodeURIComponent(o.pid)}-" target="_blank" rel="noopener noreferrer">${esc(o.name)}</a>`:o.source==='web'?`<a href="${esc(o.url)}" target="_blank" rel="noopener noreferrer">${esc(o.name)}</a>`:esc(o.name)}
    <small>${o.source==='web'?`<span class="tag">${a("web shop price","webáruházi ár")}</span> `:''}${o.level?`<span class="tag">${this.level(o.level)}</span>${esc(o.why_level||"")} `:''}${o.over?a("· excess pack size","· túl nagy csomag"):""} ${o.rare?a("· limited","· ritka"):""}</small>${key&&o.source==='web'?` <button data-web="${esc(key)}" data-id="${esc(o.chain[0]+'|'+o.pid)}" data-on="0">${a("Not this one","Nem ez az")}</button>${o.chosen?"":` <button data-web="${esc(key)}" data-id="${esc(o.chain[0]+'|'+o.pid)}" data-on="1">${a("Use this one","Ez az")}</button>`}`:''}</td>
    <td>${fmt.format(o.size)} ${unit(o.unit)}</td><td>${o.low!==o.high?ft(o.low)+" – ":""}${ft(o.high)}${o.card?`<small>${esc(o.card)} · ${this.a('without','nélküle')} ${ft(o.shelf)}</small>`:''}</td><td><b>${ft(+(o.high/o.size).toFixed(2))}/${unit(o.unit)}</b></td><td>${o.shops?o.shops+"/"+o.all_shops:"—"}${watch&&o.source==='GVH'?` <button data-watch="${esc(o.chain+'|'+o.pid)}">${this.watched(o.chain+'|'+o.pid)?a("Stop saving price","Ne mentsd az árát"):a("Save price daily","Ár mentése naponta")}</button>`:''}</td></tr>`).join("")}</tbody></table></div>`;
  }
  date(d){return new Intl.DateTimeFormat(this.t===labels.en?"en-GB":"hu-HU",{timeZone:"UTC",month:"long",day:"numeric",weekday:"long"}).format(new Date(d+"T00:00:00Z"))}
  help(){
    const a=this.a,box=(h,l)=>`<section><h2>${h}</h2><ol class="help">${l.map(x=>`<li>${x}</li>`).join('')}</ol></section>`;
    return box(a('How to shop','Így vásárolj'),[
      a('Open <b>Cart</b> and tap what you need.','Nyisd meg: <b>Kosár</b>. Koppints arra, ami kell.'),
      a('Or type a word in the search box, for example "karaj". Tap a shop product to put exactly that one in the cart.','Vagy írj a keresőbe, például: karaj. Koppints egy bolti termékre: pont az kerül a kosárba.'),
      a('On the right (on a phone on top) you see the cart, the shop to go to and what you pay. Change amounts with − and +.','Jobb oldalt (telefonon felül) látod a kosarat, a boltot és az árat. A mennyiséget a − és + gombbal állítod.'),
      a('Look at "While you are there". Tap + if you want something.','Nézd meg: „Ha már ott vagy”. Ha kell valami, koppints a + gombra.'),
      a('If a product says you bought more than one kind, tap the kind you want.','Ha azt látod: „Többfélét vettél”, koppints a kívánt fajtára.'),
      a('Wrong product on the list? Press <b>Not this one</b>. Emptied or deleted by mistake? Press <b>Undo</b>.','Rossz termék a listán? Nyomd meg: <b>Nem ez az</b>. Véletlenül törölted? Nyomd meg: <b>Visszavonás</b>.'),
      a('Family: tick it once under Settings.','Család: a Beállításban egyszer pipáld be: <b>A család is használhatja</b>.'),
      a('In the shop, tick the box next to what you bought. A new product you tick on two days becomes a regular one.','A boltban pipáld ki a kosárban, amit megvettél. Amit két külön napon kipipálsz, azt megjegyzi.')])
    +box(a('Deals','Akciók'),[
      a('<b>Deals</b> shows if a trip is worth it today.','Az <b>Akciók</b> megmutatja, megéri-e ma elmenni valahova.'),
      a('Press <b>Put all in the cart</b> if you want them.','Ha kellenek, nyomd meg: <b>Mind a kosárba</b>.'),
      a('Messages come only for what is on your list or running out. At the bottom you set the limit.','Üzenet csak a listádon lévő és a fogyóban lévő termékekről jön. Legalul te állítod a határt.')])
    +box(a('Something is wrong?','Valami nem jó?'),[
      a('<b>Wrong product:</b> Products, tap it, then "Find another".','<b>Rossz termék:</b> Termékek, koppints rá, majd „Keress másikat”.'),
      a('<b>Too much or too little:</b> Products, tap it, then "How much?".','<b>Túl sok vagy kevés:</b> Termékek, koppints rá, majd „Mennyi kell?”.'),
      a('<b>You never want it:</b> Products, tap it, then "Never".','<b>Többé nem kell:</b> Termékek, koppints rá, majd „Soha”.'),
      a('<b>Always the same shop or brand:</b> Products, tap it, then "Always the same?".','<b>Mindig ugyanaz a bolt vagy márka:</b> Termékek, koppints rá, majd „Mindig ugyanaz kell?”.'),
      a('<b>Old prices:</b> press Refresh on top.','<b>Régi árak:</b> nyomd meg felül: Frissítés.')])
    +`<section><p>${a('It never orders and never pays. You shop, it only helps.','Soha nem rendel és nem fizet. Te vásárolsz, ez csak segít.')}</p></section>`;
  }
  regulars(){
    const a=this.a,p=this.plan;
    return `<section><h1>${a("Your products","A termékeid")}</h1><p class="hint">${a("Tap one to change it.","Koppints egyre, ha változtatnál rajta.")}</p>
    <input id="regularSearch" type="search" placeholder="${this.t[3]}" aria-label="${this.t[3]}">
    ${Object.keys(p.catalog.groups).map(g=>[g,p.groups.filter(i=>i.group===g)]).filter(([,l])=>l.length).map(([g,l])=>`<div class="dept">${this.dept(g)} · ${l.length}</div>`+l.map(i=>{
      const best=i.offers.find(o=>!o.over&&!o.rare);
      return `<details id="g-${i.key}" data-filter="${esc([i.label,i.en,...i.offers.map(o=>o.chain+' '+o.name)].join(' '))}"><summary><b>${esc(this.label(i))}</b> ${i.level?`<span class="tag">${this.level(i.level)}</span>`:''}
      <span class="badge">${i.until?a("At home until ","Van itthon eddig: ")+this.date(i.until):(i.state==='need'?a("needed","kell"):i.state==='maybe'?a("maybe","talán kell"):a("not now","most nem"))} · ${best?esc(best.chain)+" · "+ft(best.cost):a("no price today","nincs mai ár")}</span>
      <small>${i.fix?`<b>${a("Always","Mindig")}: ${esc([i.fix.shop,i.fix.words].filter(Boolean).join(" · "))}</b> · `:''}${fmt.format(i.quantity)} ${unit(i.unit)}${i.latest?" · "+a("last bought","legutóbb")+" "+this.date(i.latest):""}</small></summary>
      <div class="step">${a("When do you need it?","Mikor kell?")}</div><div class="minor">${[[0,a("Now","Most")],[7,a("In a week","1 hét múlva")],[30,a("In a month","1 hónap múlva")],[90,a("In 3 months","3 hónap múlva")],[-1,a("You decide","Döntsd el te")]].map(([v,n])=>`<button data-stock="${i.key}" data-days="${v}">${n}</button>`).join("")}<button data-hide="${i.key}" data-on="1">${a("Never","Soha")}</button></div>
      <small>${i.count} ${a("purchase days","vásárlási nap")} · ${i.history.length} ${a("recent comparable prices","összevethető ár az utóbbi vásárlásokból")}</small>
      ${this.dietpick(i)}
      ${i.level?`<div class="step">${a("How good should it be?","Milyen minőség kell?")}</div><label class="minor">${a("At least","Legalább")} ${pick("level-"+i.key,[1,2,3,4].map(n=>[n,this.a(this.plan.catalog.levels[n][1],this.plan.catalog.levels[n][0])]),i.level,`data-level="${i.key}"`)}</label>`:''}
      <div class="step">${a("How much?","Mennyi kell?")}</div><form class="minor" data-save="qty" data-key="${i.key}"><label><input type="number" step="${['db','roll','pack'].includes(i.unit)?1:'any'}" min="0" max="1000" required value="${i.quantity}"> ${unit(i.unit)}</label><button>${a("Save","Mentés")}</button><small>${a("Usual amount","Szokásos")} · ${fmt.format(i.usual)} ${unit(i.unit)}</small></form>
      <div class="step">${a("Always the same?","Mindig ugyanaz kell?")}</div><form class="minor" data-fix="${esc(i.key)}"><div>${a("Shop","Bolt")} ${pick("shop",[["",a("Any","Bármelyik")],...CHAINS.map(c=>[c,c])],i.fix?.shop||"")}</div><label>${a("Brand","Márka")} <input name="words" maxlength="60" value="${esc(i.fix?.words||'')}" placeholder="${a("any","mindegy")}"></label><button>${a("Save","Mentés")}</button></form>
      <div class="step">${a("Where to buy today?","Hol vedd meg ma?")}</div>
      ${i.offers.length?this.offersTable(i.offers,false,i.key):'<p class="note">'+a('No matching price today.','Ma sehol nincs ára.')+'</p>'}
      <div class="step">${a("Wrong product? Find another","Nem jó termék? Keress másikat")}</div><form class="minor" data-webfind="${esc(i.key)}"><input name="query" type="search" required maxlength="120" value="${esc(i.exact?'':this.label(i))}" placeholder="${a("Product name","Terméknév")}" aria-label="${a("Product name","Terméknév")}"><button>${a("Find at Rossmann and Auchan","Keresés")}</button>
      <small>${a("Compare by hand","Vagy nyisd meg")}: <a href="https://www.arukereso.hu/CategorySearch.php?st=${encodeURIComponent(i.exact?i.bought:i.label)}" target="_blank" rel="noopener noreferrer">Árukereső</a> · <a href="https://bevasarlas.tesco.hu/groceries/hu-HU/search?query=${encodeURIComponent(i.exact?i.bought:i.label)}" target="_blank" rel="noopener noreferrer">Tesco</a></small></form><div data-webresult></div>
      ${i.rejected?`<button data-unnot="${esc(i.key)}">${a('Show hidden products again','Elrejtett termékek vissza')} (${i.rejected})</button>`:''}
      ${i.min_meat?`<p class="hint">${a("Required declared meat content","Elvárt igazolt hústartalom")} · ${fmt.format(i.min_meat)}%</p>`:''}
      ${i.checks.length?`<p class="note">${a("Check the label. Quality, composition or price could not be matched.","Ellenőrizd a címkét. A minőség, az összetétel vagy az ár nem összevethető.")}</p>${this.offersTable(i.checks,false,i.key)}`:''}
      <details class="more" id="m-${i.key}"><summary>${a("Numbers","Számok")}</summary>
      ${i.good?`<small>${a("Good price for you: up to","Neked jó ár: legfeljebb")} <b>${ft(i.good)}/${unit(i.unit)}</b></small>`:''}
      ${i.shop==='Lidl'&&(i.unit==='pack'||p.settings.sizes[i.bought]||p.sizes[i.bought])?`<form class="minor" data-save="size" data-key="${esc(i.bought)}"><label>${a("Pack size","Kiszerelés")} <input style="width:92px" placeholder="${esc(p.sizes[i.bought]||'250 g')}" value="${esc(p.settings.sizes[i.bought]||'')}"></label><button>${a('Save','Mentés')}</button><small>${p.sizes[i.bought]?a("Matched by name and price: ","Név és ár alapján: ")+esc(p.sizes[i.bought]):a("Unknown on the receipt. Read it from the pack.","A nyugtán nincs rajta. Nézd meg a csomagon.")}</small></form>`:''}
      <small>${a("Chance that you buy it within two weeks","Esély, hogy két héten belül megveszed")}: ${Math.round(i.chance*100)}%</small><small>${a("Your usual price","A szokásos árad")}: ${ft(+i.rate.toFixed(2))}/${unit(i.unit)}</small><small>${a("You buy it every","Ennyi naponta veszed")}: ${i.gap} ${a("days","nap")}</small>
      ${i.history.slice().reverse().map(h=>`<small>${h.day} · ${esc(h.store)} · ${fmt.format(h.quantity)} ${unit(i.unit)} · ${ft(+h.rate.toFixed(2))}/${unit(i.unit)}</small>`).join("")}
      </details>
      </details>`}).join("")).join("")}</section>
      <section><h2>${a("Other repeat purchases","Ezeket nem figyeli")} · ${p.other.length}</h2><p class="hint">${a("Bought rarely or not lately, or you stopped tracking them.","Ritkán vetted, vagy te kapcsoltad ki.")}</p>
      ${p.other.map((o,n)=>`<div class="shopline" data-filter="${esc(o.name+' '+o.chain)}"><div class="flex">${esc(o.name)}<small>${esc(o.chain)} · ${o.days}× · ${o.last} · ${o.unit==='pack'?a('Size unknown','Ismeretlen méret'):unit(o.unit)}</small></div>
      ${o.hidden?`<button data-hide="${o.key}" data-on="0">${a('Track again','Figyeld újra')}</button>`:''}</div>`).join("")}</section>`;
  }
  market(){
    const a=this.a;
    return `<section><div class="brand">${this.plan.day} · ${fmt.format(this.plan.market)} ${a('offers','ajánlat')}</div>
    <h1>${a("Compare unit prices","Árkereső")}</h1>
    <p class="hint">${a("Type a product. The cheapest is on top.","Írj be egy terméket. Elöl a legolcsóbb.")}</p>
    <form class="filters" id="catalogForm"><input type="search" required maxlength="120" name="query" placeholder="UHT tej 2,8% · Gouda · banán" aria-label="${this.t[3]}">
    ${pick("unit",[["",a("All units","Minden egység")],...["l","kg","db","roll","m"].map(u=>[u,"Ft/"+u])],"")}
    ${pick("chain",[["",a("All stores","Minden bolt")],...CHAINS.map(c=>[c,c])],"")}
    <button class="accent">${a("Search","Keresés")}</button></form>
    <small>${a("Up to 100 matches. Kifli covers opted-in repeat listings only.","Legfeljebb 100 találat. A Kiflinél csak az engedélyezett, visszatérő termékek.")}</small><div id="results"></div></section>`;
  }
  preferences(){
    const a=this.a,p=this.plan;
    return `<section><h2>${a("Family","Család")}</h2><p class="hint">${a("Others at home can see and use the cart with their own login. They also see what you buy.","A többiek a saját belépésükkel látják és használják a kosarat. Azt is látják, mit szoktatok venni.")}</p>
    <label><input data-toggle="family" type="checkbox" ${p.settings.family?'checked':''}> ${a("The family may use the cart","A család is használhatja")}</label></section>
    <section><h2>${a("Message","Üzenet")}</h2><p class="hint">${a("You get a message when a trip is worth it. You set the rule under Deals.","Üzenetet kapsz, ha megéri elmenni egy boltba. A szabályt az Akciók alján állítod.")}</p>
    <label><input data-toggle="alerts" type="checkbox" ${p.settings.alerts?'checked':''}> ${a("Notify in Home Assistant","Kérek üzenetet")}</label></section>
    <section><h2>${a("Loyalty cards","Kártyáim")}</h2><p class="hint">${a("Tick the cards you have.","Pipáld ki, amelyik megvan.")}</p>
    ${Object.entries(p.cards||{}).map(([c,n])=>`<label style="display:block;margin-top:8px"><input type="checkbox" data-card="${c}" ${p.settings.cards.includes(c)?'checked':''}> ${esc(n)}${n===c?"":" ("+esc(c)+")"}</label>`).join('')}
    <small>${fmt.format(p.card_count||0)} ${a("card prices read today","kártyás ár beolvasva ma")}</small></section>
    <section><h2>${a("Lidl coupons","Lidl kuponok")}</h2><p class="hint">${a("Free coupons switch on by themselves. Points are never spent.","Az ingyenes kuponok maguktól bekapcsolnak. Pontot soha nem költ.")}</p>
    <label><input type="checkbox" data-toggle="coupons" ${p.settings.coupons?'checked':''}> ${a("Switch on free coupons automatically","Kapcsold be a kuponokat helyettem")}</label>
    <p><b>${p.coupon_state==='ok'?a('Read today','Ma beolvasva')+' · '+p.coupons.length+' '+a('coupons','kupon'):p.coupon_state==='login'?a('Login expired. Run Lidl-belepes.cmd again.','A bejelentkezés lejárt. Futtasd újra: Lidl-belepes.cmd'):p.coupon_state==='error'?a('Lidl could not be read today.','Ma nem sikerült beolvasni a Lidl kuponokat.'):a('No login yet. Run Lidl-belepes.cmd once on your PC.','Még nincs bejelentkezés. Futtasd egyszer a gépeden: Lidl-belepes.cmd')}</b></p></section>
    <section><h2>${a("Look up","Nézelődés")}</h2><div class="minor"><button data-nav="compare">${a("Price search","Árkereső")}</button><button data-nav="gvh">${a("Price history","Ártörténet")}</button><button data-nav="paid">${a("What I bought","Mit vettem eddig")}</button>${p.best?`<button id="cartCsv">${a("Save list","Lista mentése (CSV)")}</button>`:''}</div></section>
    <details class="fold" id="advanced"><summary><b>${a("Advanced","Haladó")}</b> <small>${a("You can leave this alone.","Ehhez nem kell nyúlnod.")}</small></summary>
    <section><h2>${a("Shops in the plan","Tervezésbe bevont boltok")}</h2><div class="chips">
    ${CHAINS.map(c=>`<label><input type="checkbox" data-store="${c}" ${p.settings.shops.includes(c)?'checked':''}> ${c}</label>`).join("")}</div></section>
    <section><h2>${a("Extra trip cost","Külön út költsége")}</h2><small>${a("Fuel or delivery, added to the bill. Zero if it is on your way. Kifli is counted with the highest standard fee. Confirm the final checkout fee.","Üzemanyag vagy szállítás, a számlához adva. Nulla, ha útba esik. A Kiflinél a legmagasabb alapdíjjal számolunk. Ellenőrizd a díjat a pénztárnál.")}</small>
    <form class="minor" data-save="stop"><label for="stop">${a("What one more shop is worth to you","Ennyit ér neked, ha nem kell még egy boltba menni")}</label><input id="stop" type="number" min="0" max="100000" required value="${p.settings.stop}"> Ft <button>${a('Save','Mentés')}</button></form>
    ${CHAINS.map(chain=>({chain})).map(c=>`<form class="minor" data-save="travel" data-key="${esc(c.chain)}"><label style="min-width:80px" for="cost-${esc(c.chain)}">${esc(c.chain)}</label><input id="cost-${esc(c.chain)}" type="number" min="0" max="100000" ${c.chain==='Kifli'?'placeholder="Auto"':''} required value="${p.settings.travel[c.chain]??(c.chain==='Kifli'?'':0)}"> Ft <button>${a('Save','Mentés')}</button>${c.chain==='Kifli'?'<button type="button" data-resetfee="Kifli">Auto</button>':''}</form>`).join('')}</section>
    <section><h2>${a("Web shops","Webáruházak")} · Rossmann, Auchan</h2><p class="sub">${a("For your products that have no GVH price. Once a day Home Assistant opens at most 60 public product pages. The shops see which pages are opened and your IP address. No login, no cart, no order. A web shop price can differ from the price in the store.","Azokhoz a termékeidhez, amiknek nincs GVH ára. A Home Assistant naponta egyszer legfeljebb 60 nyilvános termékoldalt nyit meg. A boltok látják, melyik oldalakat nyitja meg, és az IP-címedet. Nincs belépés, kosár vagy rendelés. A webáruházi ár eltérhet a bolti ártól.")}</p>
    <label><input type="checkbox" data-toggle="webshop" ${p.settings.webshop?'checked':''}> ${a("Read web shop prices","Webáruházi árak beolvasása")}</label>
    <p><b>${fmt.format(p.web_count||0)} ${a("prices read today","ár beolvasva ma")}</b></p></section>
    <section><h2>Kifli · ${p.price_count} / ${p.wanted}</h2>
    <p class="hint">${a("Optional. If enabled, HA requests up to 20 public Kifli product pages daily using IDs of your repeat purchases. Kifli can see those IDs and your IP address. No receipt upload, account connection or order.","Opcionális. A HA naponta legfeljebb 20 nyilvános Kifli-oldalt kér le a rendszeres vásárlások termékazonosítóival. A Kifli látja az azonosítókat és az IP-címet. Nincs nyugtafeltöltés, fiókcsatlakozás vagy rendelés.")}</p>
    <label><input type="checkbox" data-toggle="kifli" ${p.settings.kifli?'checked':''}> ${a("Allow daily product-ID lookups at Kifli","Engedélyezem a napi Kifli-lekérdezést")}</label>
    <p class="hint">${a("12,000 Ft minimum. Without this, Kifli items use your last price. If Kifli refuses the request, the count above stays 0.","Minimum 12 000 Ft. Enélkül a Kifli-tételek a legutóbbi áraddal szerepelnek. Ha a Kifli elutasítja a kérést, a fenti szám 0 marad.")}</p></section>
    <section><h2>${a("Receipt checks","Nyugták ellenőrzése")}</h2>${Object.entries(p.audit).map(([shop,r])=>`<div class="shopline"><div><b>${esc(shop)}</b><small>${r.valid||0} / ${r.lines} ${a("lines retained","felhasznált sor")}</small><small>${r.timing_only?`<span>${r.timing_only} ${a("lines for frequency only","sor csak a gyakorisághoz")} · </span>`:""}${r.held} / ${r.receipts} ${a("receipts held for review","kihagyott nyugta")}</small></div></div>`).join("")}
    <p class="hint">${a("Lidl prices are before coupons, because the export has no coupon per item. Quality comes only from words in the product name: meat %, fat %, free range, GMO-free, sourdough, BIO. If the name says nothing, it counts as medium. Coupons are not in the data. Baby milk, baby food and health products are never swapped. Unknown meat percentages are never recommended.","A Lidl-árak kupon előttiek, mert az export nem mutatja tételenként a kupont. A minőség csak a terméknévből jön: hús%, zsír%, tanyasi, GMO-mentes, kovászos, BIO. Ha a név nem árul el semmit, közepesnek számít. A kuponok nincsenek az adatokban. Tápszert, bébiételt és egészségügyi terméket nem cserél másra. Ismeretlen hústartalmú terméket nem ajánl.")}</p>
    ${Object.entries(p.settings.sizes).filter(([k,v])=>v).map(([k,v])=>`<form class="minor" data-save="size" data-key="${esc(k)}">${esc(k)}<input style="width:85px" value="${esc(v)}"><button>${a("Save","Mentés")}</button></form>`).join("")}
    </section></details>`;
  }
  cartCsv(){
    const c=this.cart(),name=c.shops.join('-');
    const quote=s=>{let v=String(s);if(/^[\s]*[=+@-]/.test(v))v="'"+v;return '"'+v.replace(/"/g,'""')+'"'};
    const lines=c.stops.flatMap(s=>s.lines.map(o=>[this.plan.day,s.chain,o.name,o.pid,o.count,o.size,o.unit,o.price,o.cost,o.saving,o.estimate?this.a('last paid','legutóbbi ár'):this.a('today','mai ár')].map(x=>quote(typeof x==='number'?String(x).replace('.',','):x)).join(';')));
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeffdate;chain;item;id;count;pack;unit;huf_per_unit;cost_huf;saving_huf;price_source\r\n'+lines.join('\r\n')],{type:'text/csv;charset=utf-8'}));
    a.download='basket-'+name+'-'+this.plan.day+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  }
  filter(){
    const fold=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,"");
    const q=fold(this.$("search").value).trim().split(/\s+/);
    const all=this.items.filter(i=>i.kind===this.kind);
    const list=all.filter(i=>q.every(w=>fold([i.name,i.chain,i.pid].join(" ")).includes(w)));
    this.selected=list.find(i=>i.id===this.selected?.id)||list[0];
    const parent=this.$('list');
    const scroll=parent.scrollTop;
    parent.innerHTML=list.slice(0,120).map(i=>`<button aria-pressed="${i===this.selected}"><small>${esc(i.chain)} · ${i.points.length} ${i.points.length===1 && this.t===labels.en?'observation':this.t[28]}</small>${esc(i.name)}</button>`).join("");
    Array.from(parent.children).forEach((el,n)=>el.onclick=()=>{
      this.selected=list[n];
      for(const b of parent.children)b.setAttribute('aria-pressed',el===b);
      this.detail();
    });
    parent.scrollTop=scroll;
    this.empty=all.length?17:this.kind==='paid'?18:19;
    this.detail();
  }
  detail(){
    const t=this.t,i=this.selected,area=this.$("detail");
    this.points=[];
    if(!i){area.innerHTML='<section class="empty">'+t[this.empty]+'</section>';return}
    const today=new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/Budapest"}).format(new Date());
    const pts=this.points=i.points.filter(p=>!this.days||day(p[0])>day(today)-this.days);
    let html=`<section><div class="brand">${esc(i.chain)}${i.pid?' &nbsp; / &nbsp; '+esc(i.pid):''}</div><h1>${esc(i.name)}</h1>
    <div class="sub">${t[i.kind==="paid"?24:23]}${i.unit==='pack'?this.a(' · Ft/pack, size unknown',' · Ft/csomag, ismeretlen méret'):i.unit?' · Ft/'+unit(i.unit):''}</div>`;
    if(!i.active)html+='<p class="note">'+t[25]+'</p>';
    if(!pts.length){area.innerHTML=html+'<p class="empty">'+t[20]+'</p></section>';return}
    const first=pts[0],last=pts.at(-1),diff=+(last[1]-first[1]).toFixed(4);
    const lo=Math.min(...pts.map(p=>p[1]));
    html+=`<div class="stats"><div><small>${t[8]}</small><b>${ft(last[1])}</b><small>${esc(last[0])}</small></div>
    <div><small>${t[9]}</small><b>${ft(lo)}</b><small>${esc(pts.find(p=>p[1]===lo)[0])}</small></div>
    <div><small>${pts.length===1?t[10]:t===labels.en?'Change since '+esc(first[0]):'Változás '+esc(first[0])+' óta'}</small><b class="${diff<0?'down':diff>0?'up':''}">${pts.length===1?'—':(diff>0?'+':'')+ft(diff)}</b><small>${pts.length>1&&first[1]>0?((diff/first[1])*100).toFixed(1)+'%':'—'}</small></div></div>
    <div class="row"><h2>${t[0]}</h2><span class="sub">${pts.length} ${pts.length===1 && t===labels.en?'observation':t[28]}</span></div>
    <div class="sub" style="margin-top:5px">${esc(first[0])} · ${ft(first[1])}${pts.length>1?' → '+esc(last[0])+' · '+ft(last[1])+' ('+(day(last[0])-day(first[0]))+(t===labels.en?(day(last[0])-day(first[0])===1?' day apart':' days apart'):' nap különbség')+')':''}</div>
    <div class="legend"><span><i class="dot"></i>${t[11]}</span><span><i class="dot hi"></i>${t[12]}</span></div>
    <div id="plot"></div>`;
    if(pts.length===1)html+='<p class="note">'+t[21]+'</p>';
    else if(day(last[0])-day(first[0])+1>pts.length)html+='<p class="note">'+t[22]+'</p>';
    html+=`</section><section><div class="row"><h2>${t[13]}</h2><button id="download">↓ &nbsp;${t[16]}</button></div>
    <div id="table"><table><thead><tr>${[14,11,12,15].map(k=>'<th>'+t[k]+'</th>').join("")}</tr></thead>
    <tbody>${pts.slice().reverse().map(p=>`<tr><td>${esc(p[0])}</td><td>${ft(p[1])}</td><td>${ft(p[2])}</td><td>${esc(p[3])}</td></tr>`).join('')}</tbody></table></div></section>`;
    area.innerHTML=html;
    this.$("download").onclick=()=>this.download();
    this.draw();
  }
  draw(){
    const plot=this.$("plot");
    if(plot&&this.points?.length)plot.innerHTML=graph(this.points,plot.clientWidth,this.t);
  }
  download(){
    const i=this.selected;
    const quote=s=>{let v=String(s);if(/^[\s]*[=+@-]/.test(v))v="'"+v;return '"'+v.replace(/"/g,'""')+'"'};
    const lines=this.points.map(([d,l,h,s])=>[d,i.chain,i.pid,i.name,i.kind,i.unit||"",String(l).replace(".",","),String(h).replace(".",","),s].map(quote).join(";"));
    const blob=new Blob(["\ufeffdate;chain;product_id;item;kind;unit;min_huf;max_huf;source\r\n"+lines.join("\r\n")],{type:"text/csv;charset=utf-8"});
    const link=document.createElement("a");link.href=URL.createObjectURL(blob);link.download="arfigyelo-"+i.id+".csv";link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  }
}
if(!customElements.get("gvh-history-panel")) customElements.define("gvh-history-panel",GVHHistory);
