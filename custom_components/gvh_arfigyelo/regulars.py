"""Every other regular product: exact same product only, never a substitute."""
from __future__ import annotations
import hashlib
import re
from .prices import folded
from .generic import BABY_FOOD, Words
from .matching import family
from .purchases import pack

# Words that do not tell two variants apart. Sizes and counts are compared separately.
STOP = set("es a az db ml kg dkg liter cl g l retegu mosas meret kortol korig honapos eves ev evtol ho eltol csomag "
           "doboz dobozos uj termek szukseges the and with for kiszereles darab tekercs lap maxi mini pack "
           "mosasra elegendo egy fuggo szeletelt szel vf int ogt qq del".split())
STOP -= {"mini", "maxi"}
SIZES = re.compile(r"(?:\d+\s*[x×*]\s*)?\d+(?:[.,]\d+)?\s*(?:liter|dl|cl|ml|l|kg|dkg|g|db|m|lap|tekercs|mosas|retegu|%)\b"
                   r"|<?\d+(?:[.,]\d+)?\s*(?:kg)?\s*[-–]\s*\d+(?:[.,]\d+)?\s*(?:kg|evig|ev|eves|ho|honap\w*)\b")
CHILD = re.compile(r"meret\W*(\d)|\b(\d)-[ae]s\b")
AGE = re.compile(r"\d+\s*\.?\s*(?:honapos|eves|evtol|ev|ho)\b\s*\+?")
# Never bought ahead: sweets and snacks are where money leaks, not where it is saved.
TREAT = Words(r"csoki|csokolad|keksz|kakao|chips|nugat|bonbon|praline|cukorka|gumicukor|rudi|desszert|"
                   r"flapjack|protein|fagylalt|jegkrem|levesgyongy|kuponf")
CARE = Words(r"kapszula - |etrend|vitamin|csepp|tejserkento|gyogy|ibupro|tabletta - 30")
STORES = Words(r"\bkave|kapsz|nespresso|espresso|konzerv|uht|toalettpapir|papirtorlo|zsebkendo|"
                    r"mososzer|mosokapsz|oblito|mosogat|tisztito|szemeteszsak|pelenka|alatet|betet|tampon|tusfurdo|"
                    r"sampon|dezodor|fogkrem|szappan|testapolo|feher bab|vorosbab|cannellini|csicseribors|kukorica \(|"
                    r"celkakocka|rizs\b|teszta|hamoz|torlokendo|vattakorong|folpack|aluf|tapszer")


def key_for(chain, name):
    return "x_" + hashlib.sha1(f"{chain}|{folded(name)}".encode()).hexdigest()[:12]


SPELLING = {}          # misprints on receipts, from products.json


def tokens(name):
    s = folded(re.sub(r"\(.*?\)", " ", name))
    for wrong, right in SPELLING.items():
        s = s.replace(wrong, right)
    percent = frozenset(re.findall(r"\d+(?:[.,]\d+)?\s*%", s.replace(" %", "%")))
    child = {"size" + (m[1] or m[2]) for m in CHILD.finditer(s)}
    s = AGE.sub(" ", SIZES.sub(" ", CHILD.sub(" ", s)))
    words = {w for w in re.findall(r"[a-z]{2,}", s) if w not in STOP}
    numbers = set(re.findall(r"(?<![\d.,])\d+(?![\d.,])", s))
    return frozenset(words), frozenset(numbers | child), percent


def near(a, b):
    """Same word, or a shortened/compound form of it ('gyumolcs-' / 'gyumolcspure')."""
    return a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)))


def same(a, b):
    """Every word, number and percentage must agree in both directions."""
    wa, na, pa = a
    wb, nb, pb = b
    if not wa or na != nb or (pa and pb and pa != pb):
        return False
    return (all(any(near(x, y) for y in wb) for x in wa) and
            all(any(near(x, y) for y in wa) for x in wb))


class Index:
    """Token index over one day's offers, so a match looks at a few dozen names, not 13,000."""

    def __init__(self, quotes):
        self.quotes = [(q, tokens(q["name"])) for q in quotes]
        self.first = {}
        self.lidl = []
        for n, (q, t) in enumerate(self.quotes):
            for w in t[0]:
                self.first.setdefault(w[:4], set()).add(n)
            if q["chain"] == "Lidl":
                self.lidl.append((q, re.findall(r"[a-z0-9,%]+", folded(q["name"]))))

    def exact(self, name, unit, size):
        t = tokens(name)
        if not t[0]:
            return []
        sets = [self.first.get(w[:4], set()) for w in t[0]]
        near_by = set.intersection(*sets) if sets else set()
        return [q for q, x in (self.quotes[n] for n in near_by)
                if q["unit"] == unit and size / 4 <= q["size"] <= size * 4 and same(t, x)]

    def lidl_pack(self, name, price):
        """Lidl prints short names without a size. Accept a store product only when every printed
        word fits, the last shelf price is within 8%, and all such products have one pack size."""
        words = [w for w in re.findall(r"[a-z]{2,}|\d+(?:,\d+)?%?", folded(re.sub(r"\(\d+\)\s*$", "", name)))
                 if w not in ("db", "kg") and not w.isdigit()]
        if not words or not sum(map(len, words)) >= 5:
            return None
        hits = [q for q, have in self.lidl
                if abs(q["high"] - price) <= price * .08 and
                all(any(h.startswith(w) for h in have) for w in words)]
        if not hits or len({(q["unit"], q["size"]) for q in hits}) != 1:
            return None
        return min(hits, key=lambda q: len(q["name"]))


def storable(key, name, category=""):
    """Days of use that are sensible to keep at home. 0 = fresh, buy only when needed."""
    s = folded(name + " " + category)
    if TREAT.search(s) or CARE.search(s) or re.search("friss|esl", s):
        return 0
    if "pelenka" in s and "alatet" not in s:
        return 30          # the child grows out of the size
    if re.search("tapszer", s) or BABY_FOOD.search(s):
        return 30
    return 60 if STORES.search(s) else 0
