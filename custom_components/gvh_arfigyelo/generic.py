"""Generic shopping items ("Sertéscomb", "Vaj") in groups, with a quality level read from the label.

Quality comes only from words in the product name. The reason is always shown. A name that says
nothing about quality stays at medium and is marked so; it never reaches high."""
from __future__ import annotations
from functools import lru_cache
import re
from statistics import median_low
from .prices import folded

GROUPS = {"dairy": ("Tejtermék és tojás", "Dairy and eggs"), "cold": ("Felvágott, sonka", "Cold cuts, ham"),
          "meat": ("Hús és hal", "Meat and fish"), "produce": ("Zöldség, gyümölcs", "Fruit and vegetables"),
          "bakery": ("Pékáru", "Bakery"), "pantry": ("Kamra", "Pantry"), "frozen": ("Fagyasztott", "Frozen"),
          "drinks": ("Ital, kávé", "Drinks, coffee"), "sweet": ("Édesség, nasi", "Sweets, snacks"),
          "baby": ("Baba", "Baby"), "home": ("Háztartás", "Household"), "care": ("Testápolás", "Personal care"),
          "other": ("Egyéb", "Other")}
HUNGARIAN = True        # lists and messages are Hungarian, whatever language Home Assistant uses
LEVELS = {1: ("Bármilyen", "Any"), 2: ("Közepes", "Medium"), 3: ("Magas", "High"), 4: ("BIO", "BIO")}
FOOD = {"dairy", "cold", "meat", "produce", "bakery", "pantry", "frozen", "drinks", "sweet"}

# group ~ HU name ~ EN name ~ GVH categories (;) ~ unit ~ usual amount ~ receipt words ~ not these words
TABLE = r"""
dairy ~ Vaj ~ Butter ~ Vaj ~ kg ~ .25 ~ \bvaj\b ~ krem|\bir\b|leveles|fokhagym|kakao|foldimog
dairy ~ Ír vaj ~ Irish butter ~ Vaj ~ kg ~ .25 ~ \bir\b.*\bvaj\b ~ 
dairy ~ Vajkrém ~ Butter spread ~ Vajkrém ~ kg ~ .25 ~ vajkrem ~ 
dairy ~ Margarin ~ Margarine ~ Margarin ~ kg ~ .4 ~ margarin ~ sut
dairy ~ Tej 3,5% ~ Milk 3.5% ~  ~ l ~ 1 ~ \btej\b.*3[.,][56]|ostej|jersey tej ~ uht|joghurt|kakao|zab
dairy ~ Tej 2,8% ~ Milk 2.8% ~ Pasztőrözött ESL tej, 2,8% zsírtart. ~ l ~ 1 ~ \btej\b.*2[.,]8 ~ uht|laktoz|zab
dairy ~ Tej 1,5% ~ Milk 1.5% ~ Pasztőrözött ESL tej, 1,5% zsírtart. ~ l ~ 1 ~ \btej\b.*1[.,]5 ~ uht|laktoz|zab
dairy ~ UHT tej 2,8% ~ UHT milk 2.8% ~ UHT tej dobozban, 2,8% zsírtart. ~ l ~ 1 ~ uht.*2[.,]8 ~ 
dairy ~ UHT tej 1,5% ~ UHT milk 1.5% ~ UHT tej dobozban, 1,5% zsírtart. ~ l ~ 1 ~ uht.*1[.,]5 ~ 
dairy ~ Laktózmentes tej ~ Lactose-free milk ~ Laktózmentes tej ~ l ~ 1 ~ laktoz.*\btej\b ~ 
dairy ~ Tejföl 20% ~ Sour cream 20% ~ Tejföl 20% zsírtart. ~ kg ~ .175 ~ tejfol ~ 12 ?%|vegan|noveny|laktoz
dairy ~ Tejföl 12% ~ Sour cream 12% ~ Tejföl 12% zsírtart. ~ kg ~ .175 ~ tejfol.*12 ?% ~ 
dairy ~ Natúr joghurt ~ Plain yoghurt ~ Natúr joghurt ~ kg ~ .4 ~ natur ?joghurt|gorog joghurt|natur reteges joghurt|kremjoghurt ~ laktoz|vegan
dairy ~ Gyümölcsjoghurt ~ Fruit yoghurt ~ Gyümölcsjoghurt ~ kg ~ .25 ~ joghurt ~ \bnatur|gorog|krem|vegan
dairy ~ Kefir ~ Kefir ~ Kefir és kaukázusi kefir ~ kg ~ .4 ~ \bkefir ~ 
dairy ~ Túró ~ Curd cheese ~ Tehéntúró ~ kg ~ .25 ~ tehenturo|rogos turo|\bturo\b ~ rudi|krem|laktoz
dairy ~ Cottage cheese ~ Cottage cheese ~  ~ kg ~ .2 ~ cottage ~ 
dairy ~ Habtejszín ~ Whipping cream ~ Habtejszín ~ l ~ .2 ~ habtejszin ~ zab|noveny
dairy ~ Főzőtejszín ~ Cooking cream ~ Főzőtejszín ~ l ~ .2 ~ fozotejszin ~ zab|noveny|laktoz
dairy ~ Növényi tejszín ~ Plant cream ~ Tejszín helyettesítésére szolgáló növényi krém ~ l ~ .25 ~ zab tejszin|noveny.*(tejszin|krem) ~ 
dairy ~ Mozzarella ~ Mozzarella ~ Mozzarella ~ kg ~ .125 ~ mozzarella|burrata ~ reszelt|light|vegan
dairy ~ Gouda szeletelt ~ Gouda, sliced ~ Gouda ~ kg ~ .15 ~ gouda ~ reszelt|tomb|vegan
dairy ~ Cheddar ~ Cheddar ~ Cheddar ~ kg ~ .15 ~ cheddar ~ 
dairy ~ Trappista sajt ~ Trappista cheese ~ Trappista tömbsajt;Trappista darabolt sajt;Trappista szeletelt sajt ~ kg ~ .5 ~ \btrap(p|\.) ~ 
dairy ~ Edami ~ Edam ~ Edami ~ kg ~ .15 ~ \bedam ~ 
dairy ~ Ementáli ~ Emmental ~ Ementáli ~ kg ~ .15 ~ e(m)?mental ~ 
dairy ~ Tilsiti ~ Tilsit cheese ~  ~ kg ~ .15 ~ tilsit ~ 
dairy ~ Kemény sajt, parmezán ~ Hard cheese, parmesan ~  ~ kg ~ .2 ~ parmig|grana|\bkemeny sajt ~ felkemeny
dairy ~ Kecskesajt ~ Goat cheese ~  ~ kg ~ .1 ~ kecskesajt ~ 
dairy ~ Camembert, brie ~ Camembert, brie ~ Camambert;Brie ~ kg ~ .12 ~ camembert|\bbrie\b ~ 
dairy ~ Feta, krémfehér sajt ~ Feta ~ Feta ~ kg ~ .2 ~ \bfeta\b|kremfeher ~ 
dairy ~ Ömlesztett sajt ~ Processed cheese ~ Ömlesztett sajtok ~ kg ~ .14 ~ omlesztett sajt ~ 
dairy ~ Mascarpone ~ Mascarpone ~  ~ kg ~ .25 ~ mascarpone ~ 
dairy ~ Növényi sajt ~ Plant cheese ~  ~ kg ~ .2 ~ vegan.*sajt ~ 
dairy ~ Tojás ~ Eggs ~ Tojás ~ db ~ 10 ~ tojas ~ tojasos|spag|teszta|csoki|kinder
cold ~ Pulykamellsonka ~ Turkey ham ~ Pulykamell sonka ~ kg ~ .1 ~ pulyka\s*mell\s*sonka|pmellsonka|pulykarud ~ 
cold ~ Csirkemellsonka ~ Chicken ham ~  ~ kg ~ .1 ~ csirke\s*mell\s*sonka|cs\.mell fust ~ 
cold ~ Sonka ~ Ham ~ Sonka, sertéscombból ~ kg ~ .1 ~ pragai sonka|combsonk|sult so|sult sonka|cotto|farmer sonka ~ pulyka|csirke
cold ~ Érlelt sonka ~ Cured ham ~  ~ kg ~ .1 ~ crudo|erdei sonka|serrano|parmai ~ 
cold ~ Szalámi ~ Salami ~  ~ kg ~ .1 ~ szalami ~ teli
cold ~ Téliszalámi ~ Winter salami ~ Téliszalámi ~ kg ~ .1 ~ teliszalami ~ 
cold ~ Szeletelt karaj ~ Sliced loin ~  ~ kg ~ .1 ~ szel\. karaj ~ 
cold ~ Párizsi ~ Bologna sausage ~ Párizsi ~ kg ~ .2 ~ parizsi ~ 
cold ~ Virsli ~ Frankfurters ~ Virsli ~ kg ~ .3 ~ virsli ~ 
cold ~ Kolbász ~ Sausage ~ Szárazkolbász ~ kg ~ .2 ~ kolbasz|sertesrud ~ 
cold ~ Májas ~ Liver paste ~  ~ kg ~ .15 ~ majas\b ~ 
cold ~ Bacon, császárszalonna ~ Bacon ~ Császárszalonna ~ kg ~ .15 ~ \bbac(on\b|\.)|csaszarszal ~ 
cold ~ Kolozsvári szalonna ~ Kolozsvári bacon ~ Kolozsvári szalonna ~ kg ~ .2 ~ kolozsvari ~ 
meat ~ Csirkemellfilé ~ Chicken breast fillet ~ Csirkemellfilé ~ kg ~ .65 ~ csirke\s*mell\s*file|gmo mentes csirke\b|felezett csirkemel ~ rantott|sonka|bebi
meat ~ Csirkecomb ~ Chicken leg ~ Csirkecomb ~ kg ~ 1 ~ csirke\s*comb ~ 
meat ~ Csirkeszárny ~ Chicken wing ~ Csirkeszárny ~ kg ~ .8 ~ csirke\s*szarny ~ 
meat ~ Egész csirke ~ Whole chicken ~ Egész csirke és tyúk ~ kg ~ 1.5 ~ egesz csirke|csirke szine|\btyuk\b ~ 
meat ~ Pulykamellfilé ~ Turkey breast fillet ~ Pulykamellfilé ~ kg ~ .6 ~ pulyka\s*mell\s*file ~ 
meat ~ Sertéscomb ~ Pork leg ~ Sertéscomb ~ kg ~ 1 ~ sertes\s*comb\b ~ 
meat ~ Sertéskaraj ~ Pork loin ~ Sertéskaraj ~ kg ~ 1 ~ sertes\s*kara ~ 
meat ~ Sertéstarja ~ Pork neck ~ Sertéstarja ~ kg ~ 1 ~ sertes\s*tarja ~ 
meat ~ Sertésoldalas ~ Pork ribs ~ Sertésoldalas ~ kg ~ 1 ~ sertes\s*oldalas ~ 
meat ~ Darált sertéshús ~ Minced pork ~ Darált sertéshús ~ kg ~ .5 ~ sertes.*daralt|daralt sertes ~ 
meat ~ Darált marhahús ~ Minced beef ~ Darált marhahús ~ kg ~ .5 ~ marha.*daralt|daralt marha ~ 
meat ~ Vegyes darálthús ~ Mixed mince ~  ~ kg ~ .5 ~ vegyes daralt ~ 
meat ~ Marhalábszár ~ Beef shank ~ Marhalábszár ~ kg ~ 1 ~ marha\s*labszar ~ 
meat ~ Fehérpecsenye ~ Beef round ~ Fehérpecsenye ~ kg ~ 1 ~ feherpecsenye ~ 
meat ~ Halfilé, tengeri ~ Sea fish fillet ~ Tengeri halfilé ~ kg ~ .4 ~ halfile|lazac|tokehal(?!maj) ~ 
meat ~ Harcsafilé ~ Catfish fillet ~ Harcsafilé ~ kg ~ .5 ~ harcsa ~ 
meat ~ Pontyszelet ~ Carp slices ~ Pontyszelet ~ kg ~ .5 ~ ponty ~ 
meat ~ Sertészsír ~ Lard ~ Sertészsír ~ kg ~ .5 ~ sertes ?zsir ~ 
produce ~ Banán ~ Bananas ~ Banán ~ kg ~ 1 ~ \bbanan\b ~ pure|beb|honapos|ital|malna
produce ~ Alma ~ Apples ~ Alma ~ kg ~ 1 ~ \balma\b|pirosalma ~ chips|szelet|pure|malna|ital|honapos
produce ~ Körte ~ Pears ~ Körte ~ kg ~ 1 ~ \bkorte\b ~ pure|honapos
produce ~ Narancs ~ Oranges ~ Narancs ~ kg ~ 1 ~ \bnarancs\b ~ 
produce ~ Citrom ~ Lemons ~ Citrom ~ kg ~ .5 ~ \bcitrom\b ~ 
produce ~ Szőlő ~ Grapes ~  ~ kg ~ .5 ~ \bszolo\b ~ 
produce ~ Eper ~ Strawberries ~ Földieper ~ kg ~ .5 ~ foldieper|^eper \d ~ 
produce ~ Málna ~ Raspberries ~  ~ kg ~ .125 ~ \bmalna\b ~ pure|szelet|alma
produce ~ Áfonya ~ Blueberries ~  ~ kg ~ .125 ~ \bafonya\b ~ pure
produce ~ Avokádó ~ Avocado ~  ~ db ~ 1 ~ avokado ~ 
produce ~ Mangó ~ Mango ~  ~ db ~ 1 ~ mango db ~ 
produce ~ Kiwi ~ Kiwi ~  ~ db ~ 1 ~ \bkiwi\b ~ 
produce ~ Paradicsom ~ Tomatoes ~ Paradicsom ~ kg ~ .5 ~ koktelparad|koktel furt|furtos parad ~ 
produce ~ Kaliforniai paprika ~ Bell pepper ~  ~ kg ~ .4 ~ kalifor|paprika mix ~ 
produce ~ Kápia paprika ~ Kapia pepper ~  ~ kg ~ .4 ~ kapia ~ 
produce ~ Zöldpaprika ~ Green pepper ~ Zöldpaprika ~ kg ~ .5 ~ tv paprika|zoldpaprika|lecso paprika ~ 
produce ~ Uborka ~ Cucumber ~ Uborka ~ db ~ 1 ~ kigyouborka|^bio uborka ~ 
produce ~ Sárgarépa ~ Carrots ~ Sárgarépa ~ kg ~ 1 ~ sargarepa ~ 
produce ~ Burgonya ~ Potatoes ~ Étkezési burgonya ~ kg ~ 2 ~ \bburgonya\b.*(\bkg|\d)|burg uj pir ~ gnocchi|edes|sutni
produce ~ Édesburgonya ~ Sweet potatoes ~  ~ kg ~ .5 ~ edesburgonya ~ 
produce ~ Vöröshagyma ~ Onions ~ Vöröshagyma ~ kg ~ 1 ~ voros-? ?hagyma ~ 
produce ~ Lilahagyma ~ Red onions ~  ~ kg ~ .3 ~ lilahagyma ~ 
produce ~ Fokhagyma ~ Garlic ~ Fokhagyma ~ kg ~ .1 ~ \bfokhagyma\b ~ 
produce ~ Petrezselyemgyökér ~ Parsley root ~ Petrezselyemgyökér ~ kg ~ .5 ~ petrezselyem ?gy ~ 
produce ~ Zeller ~ Celeriac ~  ~ kg ~ .5 ~ zeller ~ 
produce ~ Cékla ~ Beetroot ~  ~ kg ~ .5 ~ \bcekla\b ~ wrap|chips|desszert|vakum|elofozott
produce ~ Cékla, előfőzött ~ Beetroot, cooked ~  ~ kg ~ .4 ~ ceklakock|vakumcs. cekla|elofozott cekla ~ wrap|chips
produce ~ Brokkoli ~ Broccoli ~ Brokkoli ~ kg ~ .5 ~ brokkoli ~ fagy
produce ~ Karfiol ~ Cauliflower ~ Karfiol ~ kg ~ 1 ~ karfiol ~ fagy
produce ~ Fejes káposzta ~ Cabbage ~ Fejes káposzta ~ kg ~ 1 ~ fejes kaposzta ~ 
produce ~ Kelkáposzta ~ Savoy cabbage ~ Kelkáposzta ~ kg ~ 1 ~ kelkaposzta ~ 
produce ~ Cukkini ~ Courgette ~  ~ kg ~ .5 ~ cukkini ~ 
produce ~ Padlizsán ~ Aubergine ~  ~ kg ~ .4 ~ padlizsan ~ 
produce ~ Sütőtök ~ Pumpkin ~  ~ kg ~ 1 ~ sutotok ~ 
produce ~ Saláta, rukkola, spenót ~ Salad, rocket, spinach ~  ~ pack ~ 1 ~ rukkola|salatakev|spenot ~ 
produce ~ Bazsalikom ~ Basil ~  ~ pack ~ 1 ~ bazsalikom ~ 
bakery ~ Fehér kenyér ~ White bread ~ Fehér kenyér, cipó és vekni ~ kg ~ .5 ~ feher vekni|feher kenyer ~ 
bakery ~ Félbarna kenyér ~ Half-brown bread ~ Félbarna kenyér, cipó és vekni ~ kg ~ .5 ~ felbarna ~ 
bakery ~ Teljes kiőrlésű kenyér ~ Wholemeal bread ~ Teljes kiőrlésű kenyér, cipó és vekni ~ kg ~ .5 ~ teljes kiorl.*keny ~ 
bakery ~ Rozsos kenyér ~ Rye bread ~ Rozsos kenyér, cipó és vekni ~ kg ~ .5 ~ rozs.*keny ~ 
bakery ~ Kovászos kenyér ~ Sourdough bread ~  ~ kg ~ .5 ~ kovaszos.*(kenyer|cipo) ~ feher vekni
bakery ~ Zsemle, buci ~ Rolls ~ Zsemle ~ db ~ 4 ~ zsemle|csaszarbuci ~ 
bakery ~ Tortilla, wrap ~ Tortilla, wrap ~  ~ pack ~ 1 ~ \bwrap\b|tortilla ~ chips
pantry ~ Száraztészta ~ Dry pasta ~ Száraztészta ~ kg ~ .5 ~ spagetti|szarazteszta|\bpenne\b|tagliol ~ 
pantry ~ Gnocchi ~ Gnocchi ~  ~ kg ~ .5 ~ gnocchi ~ 
pantry ~ Rizs ~ Rice ~ Rizs ~ kg ~ 1 ~ \brizs\b ~ tej|pure|alma
pantry ~ Finomliszt ~ Flour ~ Finomliszt ~ kg ~ 1 ~ finomliszt ~ 
pantry ~ Rétesliszt ~ Strudel flour ~ Rétesliszt ~ kg ~ 1 ~ retesliszt ~ 
pantry ~ Kristálycukor ~ Sugar ~ Kristálycukor ~ kg ~ 1 ~ kristalycukor ~ 
pantry ~ Porcukor ~ Icing sugar ~ Porcukor ~ kg ~ .5 ~ porcukor ~ 
pantry ~ Napraforgóolaj ~ Sunflower oil ~ Étolaj, napraforgó ~ l ~ 1 ~ napraf.*olaj ~ 
pantry ~ Olívaolaj, extra szűz ~ Olive oil, extra virgin ~ Extra szűz olívaolaj ~ l ~ .5 ~ olivaolaj ~ 
pantry ~ Fehér bab, vörösbab ~ Canned beans ~  ~ kg ~ .24 ~ feher bab|cann?ell?ini|voros ?bab|vesebab|feketebab|vajbab ~ 
pantry ~ Csicseriborsó ~ Chickpeas ~  ~ kg ~ .24 ~ csicseriborso ~ teszta
pantry ~ Lencse ~ Lentils ~ Lencse ~ kg ~ .5 ~ \blencse\b ~ 
pantry ~ Kukoricakonzerv ~ Canned sweetcorn ~ Csemegekukorica-konzerv ~ kg ~ .285 ~ kukoric ~ chips
pantry ~ Csemegeuborka ~ Pickled gherkins ~ Csemegeuborka ~ kg ~ .37 ~ csemege uborka|csemegeuborka ~ 
pantry ~ Paradicsomkonzerv ~ Canned tomatoes ~  ~ kg ~ .24 ~ hamoz.*paradicsom|passzirozott|san marzano ~ 
pantry ~ Hummusz ~ Hummus ~  ~ kg ~ .2 ~ hum+[mu]s ~ chips
pantry ~ Majonéz ~ Mayonnaise ~  ~ kg ~ .4 ~ majonez ~ 
pantry ~ Ecet ~ Vinegar ~  ~ l ~ 1 ~ etelecet ~ 
frozen ~ Zöldborsó, fagyasztott ~ Frozen peas ~ Gyorsfagyasztott zöldborsó ~ kg ~ .45 ~ fagy.*zoldborso ~ 
frozen ~ Brokkoli, fagyasztott ~ Frozen broccoli ~ Fagyasztott brokkoli ~ kg ~ .45 ~ fagy.*brokkoli ~ 
frozen ~ Hasábburgonya ~ Chips (fries) ~ Hasábburgonya ~ kg ~ .75 ~ hasabburgonya|sutni valo burgony ~ 
drinks ~ Kávékapszula ~ Coffee capsules ~  ~ db ~ 10 ~ kavekap|kapsz|nespresso ~ mosoga|\bmoso|etrend|tejserk
drinks ~ Őrölt kávé ~ Ground coffee ~ Őrölt kávé ~ kg ~ .25 ~ orolt kave ~ 
drinks ~ Szemes kávé ~ Coffee beans ~ Szemes kávé ~ kg ~ 1 ~ szemes kave ~ 
drinks ~ Tea ~ Tea ~ Tea ~ db ~ 20 ~ \btea\b ~ 
drinks ~ Narancslé ~ Orange juice ~ Narancslé ~ l ~ 1 ~ narancsle\b ~ 
drinks ~ Almalé ~ Apple juice ~ Almalé ~ l ~ 1 ~ almale\b ~ 
drinks ~ Ásványvíz ~ Mineral water ~ Ásványvíz ~ l ~ 1.5 ~ asvanyv|savmentes ~ 
drinks ~ Növényi ital ~ Plant drink ~ Növényi italok ~ l ~ 1 ~ zabital|mandulaital|szojaital ~ 
sweet ~ Túró Rudi, túródesszert ~ Curd dessert ~ Túródesszert ~ kg ~ .21 ~ turo ?rudi|turokrem ~ 
sweet ~ Csokoládé ~ Chocolate ~  ~ kg ~ .1 ~ csoki |csokolade ~ musli|zab|keksz|bebi
sweet ~ Keksz ~ Biscuits ~ Háztartási keksz ~ kg ~ .2 ~ \bkeksz ~ beb|baby|honapos
baby ~ Nadrágpelenka ~ Nappies (tape) ~ Nadrágpelenka ~ db ~ 60 ~  ~ 
baby ~ Bugyipelenka ~ Nappies (pants) ~ Bugyipelenka ~ db ~ 50 ~  ~ 
baby ~ Tápszer ~ Baby formula ~ Tápszer ~ kg ~ 1 ~  ~ 
baby ~ Bébiétel ~ Baby food jars ~ Pépes bébiétel ~ kg ~ .19 ~  ~ 
baby ~ Babasampon ~ Baby shampoo ~ Babasampon ~ l ~ .25 ~  ~ 
home ~ Toalettpapír ~ Toilet paper ~ Toalettpapír ~ roll ~ 16 ~  ~ 
home ~ Papírtörlő ~ Kitchen roll ~ Papír kéztörlő henger ~ db ~ 4 ~  ~ 
home ~ Papír zsebkendő ~ Tissues ~ Papír zsebkendő ~ db ~ 100 ~  ~ 
home ~ Mosószer, folyékony ~ Liquid detergent ~ Folyékony mosószer ~ l ~ 3 ~  ~ 
home ~ Mosókapszula ~ Laundry capsules ~ Mosókapszula ~ db ~ 40 ~  ~ 
home ~ Mosópor ~ Washing powder ~ Mosópor ~ kg ~ 3 ~  ~ 
home ~ Öblítő ~ Fabric softener ~ Öblítő ~ l ~ 1.5 ~  ~ 
home ~ Mosogatószer ~ Washing-up liquid ~ Mosogatószer ~ l ~ .9 ~  ~ 
home ~ Mosogatótabletta ~ Dishwasher tablets ~ Gépi mosogató tabletta ~ db ~ 60 ~  ~ 
home ~ Általános tisztítószer ~ All-purpose cleaner ~ Általános tisztítószer ~ l ~ 1 ~  ~ 
home ~ Alufólia ~ Foil ~ Alufólia ~ m ~ 20 ~  ~ 
care ~ Folyékony szappan ~ Liquid soap ~ Folyékony szappan ~ l ~ .5 ~  ~ 
care ~ Sampon ~ Shampoo ~ Sampon ~ l ~ .4 ~  ~ 
care ~ Tusfürdő ~ Shower gel ~ Tusfürdő ~ l ~ .5 ~  ~ 
care ~ Fogkrém ~ Toothpaste ~ Fogkrém ~ l ~ .075 ~  ~ 
care ~ Fogkefe ~ Toothbrush ~ Fogkefe ~ db ~ 1 ~  ~ 
care ~ Testápoló ~ Body lotion ~ Testápoló ~ l ~ .4 ~  ~ 
care ~ Egészségügyi betét ~ Sanitary pads ~ Egészségügyi betét ~ db ~ 20 ~  ~ 
care ~ Tisztasági betét ~ Panty liners ~ Tisztasági betét ~ db ~ 40 ~  ~ 
dairy ~ Laktózmentes tejföl ~ Lactose-free sour cream ~ Laktózmentes tejföl ~ kg ~ .175 ~  ~ 
dairy ~ Laktózmentes natúr joghurt ~ Lactose-free yoghurt ~ Laktózmentes natúr joghurt ~ kg ~ .15 ~  ~ 
dairy ~ Laktózmentes kefir ~ Lactose-free kefir ~ Laktózmentes kefir ~ kg ~ .4 ~  ~ 
dairy ~ Laktózmentes túró ~ Lactose-free curd ~ Laktózmentes túró ~ kg ~ .25 ~  ~ 
dairy ~ Laktózmentes trappista sajt ~ Lactose-free trappista ~ Laktózmentes trappista sajt ~ kg ~ .2 ~  ~ 
dairy ~ Laktózmentes vaj ~ Lactose-free butter ~ Laktózmentes vaj ~ kg ~ .25 ~  ~ 
dairy ~ Laktózmentes vajkrém ~ Lactose-free spread ~ Laktózmentes vajkrém ~ kg ~ .2 ~  ~ 
dairy ~ Laktózmentes túródesszert ~ Lactose-free curd dessert ~ Laktózmentes túródesszert ~ kg ~ .1 ~  ~ 
dairy ~ Laktózmentes margarin és sütőmargarin ~ Lactose-free margarine ~ Laktózmentes margarin és sütőmargarin ~ kg ~ .4 ~  ~ 
dairy ~ Tejföl helyettesítésére szolgáló vegán növényi krém ~ Vegan sour cream ~ Tejföl helyettesítésére szolgáló vegán növényi krém ~ kg ~ .2 ~  ~ 
bakery ~ Gluténmentes kenyér, cipó és vekni ~ Gluten-free bread ~ Gluténmentes kenyér, cipó és vekni ~ kg ~ .4 ~  ~ 
pantry ~ Gluténmentes száraztészta ~ Gluten-free pasta ~ Gluténmentes száraztészta ~ kg ~ .5 ~  ~ 
pantry ~ Gluténmentes liszt ~ Gluten-free flour ~ Gluténmentes liszt ~ kg ~ 1 ~  ~ 
pantry ~ Sütőmargarin ~ Baking margarine ~ Sütőmargarin ~ kg ~ .25 ~  ~ 
pantry ~ Olívapogácsa olaj ~ Olive pomace oil ~ Olívapogácsa olaj ~ l ~ 1 ~  ~ 
pantry ~ Kakaópor 10-12% kakaóvajjal ~ Cocoa powder 10-12% ~ Kakaópor 10-12% kakaóvajjal ~ kg ~ .1 ~  ~ 
pantry ~ Kakaópor 20-22% kakaóvajjal ~ Cocoa powder 20-22% ~ Kakaópor 20-22% kakaóvajjal ~ kg ~ .1 ~  ~ 
sweet ~ Földimogyoró ~ Peanuts ~ Földimogyoró ~ kg ~ .2 ~  ~ 
produce ~ Étkezési újburgonya ~ New potatoes ~ Étkezési újburgonya ~ kg ~ 1 ~  ~ 
home ~ Folyékony súrolószer ~ Scouring cream ~ Folyékony súrolószer ~ l ~ .5 ~  ~ 
care ~ Szappan ~ Soap bar ~ Szappan ~ kg ~ .1 ~  ~ 
care ~ Kézfertőtlenítő gél ~ Hand sanitiser ~ Kézfertőtlenítő gél ~ l ~ .05 ~  ~ 
care ~ Tampon ~ Tampons ~ Tampon ~ db ~ 16 ~  ~ 
care ~ Dezodor ~ Deodorant spray ~ Dezodor ~ l ~ .15 ~  ~ 
care ~ Golyós dezodor ~ Roll-on deodorant ~ Golyós dezodor ~ l ~ .05 ~  ~ 
care ~ Izzadásgátló stift ~ Deodorant stick ~ Izzadásgátló stift ~ l ~ .05 ~  ~ 
care ~ Eldobható borotva ~ Disposable razors ~ Eldobható borotva ~ db ~ 4 ~  ~ 
care ~ Utántöltő borotvafej ~ Razor refills ~ Utántöltő borotvafej ~ db ~ 4 ~  ~ 
care ~ Borotvahab ~ Shaving foam ~ Borotvahab ~ l ~ .2 ~  ~ 
care ~ Borotvazselé ~ Shaving gel ~ Borotvazselé ~ l ~ .2 ~  ~ 
baby ~ Tej- és gabonapép ~ Milk and cereal mash ~ Tej- és gabonapép ~ kg ~ .2 ~  ~ 
baby ~ Babatusfürdő és fürdető ~ Baby bath ~ Babatusfürdő és fürdető ~ l ~ .4 ~  ~ 
baby ~ Babatestápló ~ Baby lotion ~ Babatestápló ~ l ~ .4 ~  ~ 
baby ~ Hintőpor ~ Baby powder ~ Hintőpor ~ kg ~ .1 ~  ~ 
baby ~ Gyermek fogkrém ~ Children's toothpaste ~ Gyermek fogkrém ~ l ~ .05 ~  ~ 
baby ~ Gyermek fogkefe ~ Children's toothbrush ~ Gyermek fogkefe ~ db ~ 1 ~  ~ 
"""
class Words:
    """A word pattern that the owner's private products.json may extend with brand names."""

    def __init__(self, pattern):
        self.pattern = pattern
        self.search = re.compile(pattern).search if pattern else lambda s: None

    def add(self, more):
        self.__init__("|".join(x for x in (self.pattern, more) if x))


ITEMS, CATEGORY, WORDS = {}, {}, []
for _row in TABLE.strip().splitlines():
    _group, _hu, _en, _cats, _unit, _amount, _yes, _no = (x.strip() for x in _row.split("~"))
    _key = "g_" + re.sub(r"[^a-z0-9]+", "_", folded(_hu)).strip("_")
    ITEMS[_key] = dict(key=_key, group=_group, hu=_hu, en=_en, unit=_unit, amount=float(_amount),
                       cats=[c for c in _cats.split(";") if c])
    for _cat in ITEMS[_key]["cats"]:
        CATEGORY.setdefault(_cat, []).append(_key)
    WORDS.append((_key, Words(_yes), re.compile(_no) if _no else None))

NOT_FOOD = Words(r"honapos|bebi(?!.?spenot)|szappan|tusf|sampon|krem - |mososz|"
                      r"hajkefe|illatos|muskat|csokor|fuszerkev|puding|jegkr|zselatin|\\' '|torta|bejgli|fank|szalveta")
IRISH = re.compile(r"\bir\b|kerrygold")


@lru_cache(maxsize=8192)
def of_receipt(name):
    """Generic item for a food name on a receipt, or None."""
    s = folded(name)
    if NOT_FOOD.search(s):
        return None
    return next((key for key, yes, no in WORDS if yes.search(s) and not (no and no.search(s))), None)


def keep_days(key):
    """Days worth of stock that is sensible at home. 0 = fresh."""
    item = ITEMS[key]
    if item["group"] in ("home", "care") or re.search("uht|kave|asvany", key):
        return 60
    return 60 if item["group"] == "pantry" and key not in ("g_hummusz", "g_gnocchi") else 0


def of_offer(name, category):
    keys = CATEGORY.get(category, [])
    if "g_vaj" in keys:
        s = folded(name)
        if re.search(r"sozott|soval|kecske|fokhagym|fuszer|truff|izu\b|izesit|krem|felzsir|light", s):
            return None
        return "g_ir_vaj" if IRISH.search(s) else "g_vaj"
    return keys[0] if keys else None


BIO = re.compile(r"\bbio\b|\boko\b|organic|okologiai")
CHEAP = re.compile(r"\btipp\b|\bbasic\b|gazdasagos|\btesco value\b|s-budget|\bfeinster\b|light|novenyi zsir")
POOR_DAIRY = re.compile(r"lapka|omlesztett|reszelt|fustolt|\w*izu\b|izesit\w*|cukr\w*|zsirszegeny|sovany|felzsir\w*|\b0 ?%|krem-tehen\w*|toast")
WELFARE = r"tanyasi|haztaji|szabadtart\w*|gazdatol|gmo[ -]*mentes|mangalica"


@lru_cache(maxsize=32768)
def quality(name, group, key=""):
    """The level, with the deciding words as they are written in the name (with accents)."""
    level, why = _quality(name, group, key)
    at = folded(name).find(why) if why else -1
    return level, name[at:at + len(why)].lower() if at >= 0 and len(folded(name)) == len(name) else why


def _quality(name, group, key=""):
    """(level 1-4, the words that decided it). Empty words: the name says nothing, so medium."""
    s = folded(name)
    if hit := BIO.search(s):
        return 4, hit[0]
    if key == "g_tojas":
        if hit := re.search(r"szabadtart\w*|tanyasi|legelt\w*", s):
            return 3, hit[0]
        if hit := re.search(r"s-budget|\bs\b", s):
            return 1, "S méret" if hit[0] == "s" else hit[0]
        hit = re.search(r"melyalmos|alternativ", s)
        return (2, hit[0]) if hit else (1, "tartás nincs jelölve")
    if group == "cold":
        if hit := re.search(r"(\d{2,3})(?:[.,]\d+)?\s*%[- ]*(?:os |es |-os )?(?:\w+)?hus", s):
            meat = int(hit[1])
            return (3 if meat >= 90 else 2 if meat >= 70 else 1), f"{meat}% hús"
        if hit := re.search(rf"\bpure\b|adalekmentes|{WELFARE}", s):
            return 3, hit[0]
        hit = re.search(r"formazott|gazdasagos|\btipp\b|s-budget|csemege sonka", s)
        return (1, hit[0]) if hit else (2, "")
    if key.startswith("g_daralt"):
        if hit := re.search(r"(\d{1,2})\s*%", s):
            fat = int(hit[1])
            return (3 if fat <= 15 else 2 if fat <= 20 else 1), f"{fat}% zsír"
    if group == "meat":
        if hit := re.search(WELFARE, s):
            return 3, hit[0]
        hit = re.search(r"pacolt|fagyasztott|gyorsfagy", s)
        return (1, hit[0]) if hit else (2, "")
    if group == "dairy" and (hit := POOR_DAIRY.search(s)):
        return 1, hit[0]
    if key in ("g_narancsle", "g_almale") and "suritmenybol" in s:
        return 1, "sűrítményből"
    if hit := CHEAP.search(s):
        return 1, hit[0]
    if hit := GOOD.get(group, NONE).search(s):
        return 3, hit[0]
    return 2, ""


NONE = Words("")
GOOD = {k: Words(v) for k, v in {"dairy": r"\ba2\b|legel\w*|gazdatol|\bdop\b|bivaly\w*", "pantry": r"durum|extra szuz|\bdop\b",
            "bakery": r"kovaszos|teljes kiorl\w*", "drinks": r"direktprese?lt|frissen|friss|nem suritmeny\w*", "sweet": r"[7-9]\d ?%",
            "home": r"sensitive|\boko\w*|4 reteg\w*", "care": r"sensitive|hipoallergen",
            "baby": r"sensitive"}.items()}


def habit_level(names, group, key):
    """The level you usually buy: BIO if at least half of the last purchases were, else the middle one."""
    levels = [quality(n, group, key)[0] for n in names]
    if sum(x == 4 for x in levels) * 2 >= len(levels):
        return 4
    return max(2, median_low([min(x, 3) for x in levels]))


HOME = Words(r"mosos|mosog|oblito|szemetes|toalett|zsebkendo|torlo|folia|sutopapir|kesztyu|szivacs|tiszt")
BABY_FOOD = Words(r"tapszer|bebi(?!.*(sampon|furdet))")
BABY = Words(r"pelenk|bebi|honapos|cumi|tapszer")
CARE = Words(r"fogk|tusf|sampon|betet|dezodor|krem -|hajk|tejserkento|etrend-kieg")


def group_of(name):
    s = folded(name)
    return "baby" if BABY.search(s) else "home" if HOME.search(s) else "care" if CARE.search(s) else "other"


SHOPS = {"lidl": "Lidl", "auchan": "Auchan", "tesco": "Tesco", "spar": "Spar", "aldi": "Aldi",
         "penny": "Penny", "muller": "Müller",
         "rossmann": "Rossmann", "rossman": "Rossmann", "dm": "dm", "kifli": "Kifli"}
# Everyday names of one kind inside a wider catalogue item: (word in the text, item, word the product must have).
KINDS = [(re.compile(rf"\b{a}(?:ital|tej)\b"), "növényi ital", b) for a, b in
         (("zab", "zab"), ("mandula", "mandula"), ("szoja", "szoja"), ("rizs", "rizs"), ("kokusz", "kokusz"))]
KINDS.append((re.compile(r"\boat (?:milk|drink)\b"), "növényi ital", "zab"))


def wish(text):
    """'zabital dm' -> ('növényi ital', 'dm', 'zab'): the item, always from this shop, only with these words."""
    s, shop, words = " ".join(folded(text).split()), "", ""
    for word, chain in SHOPS.items():
        if re.search(rf"\b{word}(?:\b|-)", s) and s != word:
            shop, s = chain, re.sub(rf"\b{word}(?:-?(?:bol|ben|ban|nel|tol))?\b:?", " ", s)
            break
    for pattern, item, word in KINDS:
        if pattern.search(s):
            s, words = pattern.sub(folded(item), s), word
            break
    return " ".join(s.split()), shop, words


def find(text):
    """'2 kg sertéscomb magas' -> (key, amount, level). None when it is not a known item."""
    s = " ".join(folded(text).split())
    level = amount = None
    for n, pattern in ((4, r"\bbio\b"), (3, r"\b(magas|high|jo minoseg\w*)\b"), (2, r"\b(kozepes|medium)\b"),
                       (1, r"\b(barmilyen|alap|olcso|any)\b")):
        if re.search(pattern, s):
            level, s = level or n, re.sub(pattern, " ", s)
    if hit := re.search(r"(\d+(?:[.,]\d+)?)\s*(kg|dkg|g|l|dl|ml|db|tekercs)\b", s):
        factor = {"kg": 1, "dkg": .01, "g": .001, "l": 1, "dl": .1, "ml": .001, "db": 1, "tekercs": 1}[hit[2]]
        amount = (float(hit[1].replace(",", ".")) * factor,
                  {"dkg": "kg", "g": "kg", "dl": "l", "ml": "l", "tekercs": "roll"}.get(hit[2], hit[2]))
        rest = s.replace(hit[0], " ")
    else:
        rest = s
    squeeze = lambda x: re.sub(r"[^a-z0-9%]", "", folded(x))
    for candidate in (s, rest):          # "tej 2,8%" keeps its number, "vaj 250 g" does not
        want = squeeze(candidate)
        if len(want) < 3:
            continue
        names = [(squeeze(x), k) for k, i in ITEMS.items() for x in (i["hu"], i["en"], i["hu"].split(",")[0])]
        exact = [k for n, k in names if n == want]
        starts = sorted({(len(n), k) for n, k in names if len(want) >= 4 and n.startswith(want)})
        key = exact[0] if exact else starts[0][1] if starts else None
        if key:
            if amount and amount[1] != ITEMS[key]["unit"] and {amount[1], ITEMS[key]["unit"]} != {"kg", "l"}:
                amount = None
            return key, amount and round(amount[0], 3), level
    return None
