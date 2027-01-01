# Árfigyelő: bevásárlókosár a Home Assistantban

Te összerakod a kosarat, az Árfigyelő megmondja, melyik boltba menj, és mennyit spórolsz.

*Shopping cart optimiser for Hungarian shops. The page is in Hungarian. See [English](#english) below.*

> Korai kiadás (0.x). Független, egyéni projekt. Nem tartozik a GVH-hoz és egyik bolthoz sem.
> **Soha nem rendel, nem fizet, és nem tölt webáruházi kosarat.**

## Mit tud?

- **Kosár:** koppints arra, ami kell, vagy írd be („2 kg sertéscomb magas”, „bio banán”, „zabital dm”). Megmutatja a legjobb boltot vagy boltokat.
- **Ha már ott vagy:** szól, ha a kiválasztott boltban olcsó valami, amit rendszeresen veszel.
- **Akciók:** megmutatja, ha megéri külön elmenni egy boltba. Üzenet csak a listádon lévő és a fogyóban lévő termékekről jön; a határt te állítod.
- **Minőség:** Bármilyen, Közepes, Magas vagy BIO. Az egyszerűbb fajtát nem nevezi spórolásnak.
- **Tanul:** amit két külön napon kipipálsz, az rendszeres termék lesz.
- Egy teendőlista és egy érzékelő. Nincs külön eszköz minden termékhez.

Boltok: Lidl, Auchan, Tesco, Spar, Aldi, Penny, Rossmann, dm, Müller, Kifli. A Pennyt és a Müllert a Beállítás, Haladó alatt kapcsold be.

## Telepítés (HACS)

1. HACS > három pont (jobbra fent) > **Custom repositories**.
2. Repository: `https://github.com/reczuprik/HA-arfigyelo`, Type: **Integration**, majd **Add**.
3. Keresd meg a HACS-ban: **Árfigyelő**, majd **Download**.
4. Indítsd újra a Home Assistantot.
5. Beállítások > Eszközök és szolgáltatások > Integráció hozzáadása > **GVH Árfigyelő**.

Kell hozzá: Home Assistant 2026.3 vagy újabb.

**Eltávolítás:** töröld az integrációt az Eszközök és szolgáltatások oldalon, majd a HACS-ban is (Remove), és indítsd újra a Home Assistantot. Az adataid a `/config/gvh_arfigyelo` mappában megmaradnak.

## Az adataid

Minden a saját Home Assistantodon marad, a `/config/gvh_arfigyelo` mappában. Ezt a frissítés nem törli.

| Fájl | Mire jó? |
|---|---|
| `imports/lidl.csv`, `imports/rossmann.csv`, `imports/kifli.csv` | Nem kötelező. A nyugtáid, hogy már az elején ismerje a szokásaidat. |
| `products.json` | Nem kötelező. A saját márkáid, ha pontosan azt a terméket akarod követni. |

A nyugták fájlja pontosvesszővel tagolt, UTF-8 kódolású, és ezek az oszlopok kellenek:

- Lidl: `Dátum;Nyugtaazonosító;Termék;Mennyiség;Egységár;Tételösszeg;Pénznem;Ellenőrzés`
- Rossmann: `receipt_id;date;item;qty;paid_ft;check`
- Kifli: `Dátum;Rendelésazonosító;Termék;Kiszerelés;Mennyiség;Tételösszeg;Pénznem;Ellenőrzés`

Példa a `products.json` fájlra (a szavak ékezet nélküli kisbetűs minták):

```json
{"products": [
  {"key": "puha", "name": "Puha · 3 réteg", "unit": "roll", "category": "Toalettpapír",
   "include": "puha&3[ -]*ret", "exclude": "illat"}
]}
```

## Honnan vannak az árak?

- **[GVH Árfigyelő](https://arfigyelo.gvh.hu/):** naponta egyszer, a boltok nyilvános árai, a Clubcard- és az Auchan-kártyás árak is.
- **Rossmann és Auchan webáruház:** csak azokhoz a termékeidhez, amiknek nincs GVH ára, naponta legfeljebb 60 nyilvános oldal. Kikapcsolható.
- **Kifli:** alapból ki van kapcsolva.
- **Lidl Plus kuponok:** kísérleti, nem hivatalos, és csak saját bejelentkezéssel működik. Enélkül nem csinál semmit.

A bolti ár eltérhet. A minőség csak a termék nevéből jön, ezért tévedhet.

## Üzenet és automatizmus

Ha megéri elmenni egy boltba, üzenetet kapsz a Home Assistantban, és ez az esemény is megtörténik: `gvh_arfigyelo_big_shop` (`chain`, `net_huf`, `items`, `products`).

Üzenet, amikor a bolthoz érsz: másold a `custom_components/gvh_arfigyelo/blueprints/shop_arrival.yaml` fájlt ide: `/config/blueprints/automation/gvh_arfigyelo/`, töltsd újra a tervrajzokat, és készíts belőle automatizmust.

## English

Pick what you need. The integration reads the public daily price data of the Hungarian Competition Authority (GVH) and tells you which one to three shops give the cheapest cart, what else you buy regularly is cheap there, and when a trip is worth it by your own rule. It learns from what you tick, and optionally from receipt CSV files that never leave your Home Assistant. It adds one to-do list, one sensor and one admin page. It never orders, pays or fills a web shop cart.

Install it with HACS as a custom repository of type *Integration*, restart, then add **GVH Árfigyelő** under Devices & services.

Tests: `python3 -I tests/test_unit.py custom_components/gvh_arfigyelo`
