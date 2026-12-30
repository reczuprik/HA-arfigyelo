"""Conservative bilingual product families. One classifier for receipts and stores."""
import re
from .prices import folded

LABELS = {}
RULES = []


def rule(key, name, unit, category, include, exclude="", *, only=None):
    LABELS[key] = (name,unit)
    RULES.append((key,unit,category,[re.compile(s) for s in include.split("&")],
                  re.compile(exclude) if exclude else None, only))


# Apply common exclusions before matching a food family.
# EU law: a product sold as plain "vaj" has at least 80% milk fat, so the name need not say it.
rule("butter82","Vaj · natúr, legalább 80%","kg","Vaj",r"\b(teavaj|vaj)\b",r"s[o]zott|\bsos\b|soval|tengeri|kecske|iz(es|u)|\bir\b|fokhagym|fuszer|truff|light|krem|felzsir|haromnegyed|csokkentett|bio|\b[1-7]\d\s*%")
rule("irish","Ír vaj · natúr","kg","Vaj",r"\bir\b&\bvaj\b",r"sozott|soval|sos\b|light|fuszer")
rule("sour20","Tejföl · 20%","kg","Tejföl 20% zsírtart.",r"tejfol&20\s*%",r"izesitett|kremes sajtos")
rule("mozza","Mozzarella · classic","kg","Mozzarella",r"\bmozzarella\b",r"mini|light|pizza|mix|reszel|szelet|fust|bivaly|bufala|cucina|kemeny|darabolt|cheddar|kocka|stick|rud|gran|tomb|burrata",only=(.08,.25))
rule("gouda","Gouda · szeletelt","kg","Gouda",r"gouda&szelet",r"light|fust|mix|mozarella|mozzarella|toast|kecske|izu|cheddar|edami|jalapen|erlelt|oreg|chili|zold|fuszer|omleszt")
rule("cheddar","Cheddar · szeletelt","kg","Cheddar",r"cheddar&szelet",r"light|fust|mix|toast|kecske|izu|omleszt|chili|erlelt|iz[e]|csipos")
rule("milk35","ESL tej · 3,5–3,6%","l","*",r"\btej\b&\besl\b&3[.,][56]\s*%",r"uht|izesitett|kecske|joghurt|kakao|ital")
rule("milk28","ESL tej · 2,8%","l","Pasztőrözött ESL tej, 2,8% zsírtart.",r"tej&2[.,]8\s*%",r"uht|izesitett|kecske")
rule("uht28","UHT tej · 2,8%","l","UHT tej dobozban, 2,8% zsírtart.",r"tej&uht&2[.,]8\s*%")
rule("uht15","UHT tej · 1,5%","l","UHT tej dobozban, 1,5% zsírtart.",r"tej&uht&1[.,]5\s*%")
rule("cream30","Habtejszín · 30%","l","Habtejszín",r"hab\s*tejszin&30\s*%",r"cukr")
rule("banana","Banán","kg","Banán",r"\bbanan\b",r"fozo|sus|pure|iz[e]|alma|turmix|csoki|gyumolcs|ital|chips")
rule("carrot","Sárgarépa","kg","Sárgarépa",r"sargarepa",r"csomos|vagott|kocka|szelet|mini|beb|leves|pure|salata|ital")
rule("orange","Narancs","kg","Narancs",r"\bnarancs\b",r"ver|ital|lekvar|csok|lime|le\b|pure|banan|ize")
rule("lemon","Citrom","kg","Citrom",r"\bcitrom\b",r"lime|le\b|ital|izes|krem")
rule("onion","Vöröshagyma","kg","Vöröshagyma",r"voros[\s-]*hagyma",r"salata|\buj\b|sult|apritott")
rule("cucumber","Kígyóuborka","db","Uborka",r"kigyou[b]",r"savanyu|kovasz")
rule("broccoli","Brokkoli · friss","kg","Brokkoli",r"bro[kc]+oli",r"fagy|mirelit|keverek|krem|pure|leves")
rule("corn","Szuperédes kukorica · töltőtömeg","kg","Csemegekukorica-konzerv",r"szuperedes&kukorica",r"mix|fuszer|chili|csipos")
rule("eggsM","Tojás · mélyalmos M","db","Tojás",r"tojas&melyalmos&(?:\bm\b|10m\b)",r"\bl\b|\bs\b|xl")
rule("mince","Darált sertéshús · 20%","kg","Darált sertéshús",r"sertes&daralt&20\s*%")
rule("rice","Basmati rizs","kg","Rizs",r"basmati&rizs",r"barna|elofozott|fozo|tasak|izesitett")
rule("hummus","Hummusz · natúr","kg","*",r"hum+m+us&nat",r"fuszer|komeny|paradicsom")
rule("tissue","Papír zsebkendő · 4 rétegű, dobozos","db","Papír zsebkendő",r"4[ -]*ret&doboz|box&zseb|pzs",r"illat|mentol|aloe|balzsam")

rule("wholebio","Teljes tej · 3,6%","l","*",r"bio&teljes tej&3[.,]6\s*%",r"uht|ital|esl")
rule("redham","Prágai sonka · ≥95%","kg","Sonka, sertéscombból",r"pragai&sonka")
rule("turkey97","Natúr pulykamellsonka · ≥97%","kg","Pulykamell sonka",r"pulyka\s*mell\s*sonka&natur",r"fust|paprika")
rule("chicken92","Csirkemellsonka · ≥92%","kg","*",r"csirke\s*mell\s*sonka&szelet",r"fust|paprika")
rule("minignocchi","Mini burgonya gnocchi","kg","*",r"mini&burgonya&gnocchi")
rule("parm24","Parmigiano Reggiano · DOP, 24 hó","kg","*",r"parmigiano&reggiano&dop&24")
rule("bioegg","Tojás · A, M","db","Tojás",r"bio&tojas&\ba\b&\bm\b",r"\bl\b|\bs\b")
MEAT = {"redham":95, "turkey97":97, "chicken92":92}
BIO = re.compile(r"\bbio\b|\boko\b|organic")
for k, v in list(LABELS.items()):
    LABELS["bio_"+k] = ("BIO "+v[0],v[1])
CATS = {}
for r in RULES:
    CATS.setdefault(r[2],[]).append(r)


# Your own brands come from products.json in your data folder, never from the program.
SLOT, NO_AUTO, WASHES = {}, set(), {}


def load_own(data):
    """{"products": [key, name, unit, category, include; optional exclude, instead_of, never_ahead, washes_per_l],
        "words": {kind: extra pattern}, "items": {item key: pattern}, "spelling": {wrong: right},
        "good": {group: pattern}, "web": {item key: pattern}}"""
    from . import generic, regulars, webshop
    kinds = {"not_food":generic.NOT_FOOD, "home":generic.HOME, "baby":generic.BABY, "care":generic.CARE,
             "baby_food":generic.BABY_FOOD, "health":regulars.CARE, "treat":regulars.TREAT, "store":regulars.STORES}
    regulars.SPELLING.update(data.get("spelling",{}))
    # Your own brand names decide before the general words.
    excluded = {k:no for k,_,no in generic.WORDS}
    generic.WORDS[:0] = [(k,generic.Words(p),excluded[k]) for k,p in data.get("items",{}).items()]
    for table,extra in ((kinds,data.get("words",{})), (generic.GOOD,data.get("good",{})), (webshop.RULES,data.get("web",{}))):
        for k,pattern in extra.items():
            table[k].add(pattern)
    generic.of_receipt.cache_clear()
    generic.quality.cache_clear()
    for e in data.get("products",[]):
        key = str(e["key"])
        if not re.fullmatch(r"\w{1,30}", key) or key in LABELS:
            continue
        rule(key,str(e["name"]),str(e["unit"]),str(e["category"]),e["include"],e.get("exclude",""))
        LABELS["bio_"+key] = ("BIO "+LABELS[key][0],LABELS[key][1])
        CATS.setdefault(RULES[-1][2],[]).append(RULES[-1])
        if e.get("instead_of"):
            SLOT[key] = str(e["instead_of"])
        if e.get("never_ahead"):
            NO_AUTO.add(key)
        if e.get("washes_per_l"):
            WASHES[key] = float(e["washes_per_l"])


def family(name, unit, size, category=None):
    s = folded(name)
    if re.search(r"laktoz|lakt\.|glutenment|vegan|nov[ée]nyi|\ba2\b|cukorment|tejment|hozzaadott cukor nelkul",s):
        return None
    rules = RULES if category is None else CATS.get(category,[]) + CATS["*"]
    for key,expected,cat,checks,exclude,limits in rules:
        if unit != expected or (limits and not limits[0] <= size <= limits[1]):
            continue
        if not all(c.search(s) for c in checks) or (exclude and exclude.search(s)):
            continue
        if key in MEAT:
            match = re.search(r"(\d{2,3}(?:[.,]\d+)?)\s*%[- ]*(?:os |es )?hus(?:tartalom)?", s)
            if not match or not MEAT[key] <= float(match[1].replace(",",".")) <= 100:
                continue
        if key in ("mozza","cheddar","gouda") and re.search("bazsalikom|borssal|fuszer|monterey|oliva",s):
            continue
        if key == "banana" and re.search(r"\d+\s*db",s):
            continue
        if key in WASHES:
            washes = re.search(r"(\d+)\s*mos",s)
            if not washes or abs(int(washes[1])/size-WASHES[key])>.1:
                continue
        if key == "milk35" and category and "tej" not in folded(category):
            continue
        return ("bio_" if BIO.search(s) else "") + key
    return None
