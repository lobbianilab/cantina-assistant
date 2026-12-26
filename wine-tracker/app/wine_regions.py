"""
Where a wine comes from: finds the country and wine region in the free text of
the region field, like "Valcalepio DOC, Lombardia, Italia".

A place ID is a country code ("IT") or a country code and region ("IT-toscana").
The shapes and centres of the European places are in static/europe-map.json,
which scripts/build-map.py generates from AREAS.
"""
import json
import os
import re
import unicodedata
from collections import Counter

# Regions drawn on the map: ID -> (name, administrative areas by ISO 3166-2 code,
# names and appellations that identify it). An appellation that spans several
# regions is left out, so its wines count for the country only.
AREAS = {
    # Italy: the 20 regions
    "IT-valledaosta": ("Valle d'Aosta", "AO", "valle d aosta, vallee d aoste, aosta, aostatal, aosta valley"),
    "IT-piemonte": ("Piemonte", "VB CN TO AT VC NO AL BI", "piemont, piedmont, barolo, barbaresco, langhe, roero, asti, monferrato, gavi, alba, barbera d alba, nebbiolo d alba, dolcetto d alba, dogliani, gattinara, ghemme, colline novaresi, canavese, ovada, novara"),
    "IT-lombardia": ("Lombardia", "VA CO SO BG BS CR MN MI LC MB LO PV", "lombardy, lombardei, lombardie, franciacorta, valtellina, oltrepo pavese, valcalepio, curtefranca, sforzato"),
    "IT-trentinoaltoadige": ("Trentino-Alto Adige", "BZ TN", "trentino, alto adige, sudtirol, south tyrol, trento, trento doc, teroldego rotaliano, bolzano, bozen, santa maddalena"),
    "IT-liguria": ("Liguria", "IM SP GE SV", "ligurien, ligurie, cinque terre, colli di luni, riviera ligure di ponente, dolceacqua"),
    "IT-emiliaromagna": ("Emilia-Romagna", "RN FE RA FC PC PR RE MO BO", "emilia, romagna, lambrusco di modena, lambrusco di sorbara, lambrusco grasparossa, reggiano, colli piacentini, gutturnio, rubicone, colli bolognesi, modena"),
    "IT-toscana": ("Toscana", "GR LI PI LU MS SI AR FI PT PO", "tuscany, toskana, toscane, chianti, montalcino, vino nobile di montepulciano, bolgheri, maremma, morellino di scansano, carmignano, suvereto, val d orcia, san gimignano, vernaccia di san gimignano"),
    "IT-marche": ("Marche", "PU AN MC FM AP", "marken, marches, castelli di jesi, matelica, conero, rosso piceno, offida, lacrima di morro d alba"),
    "IT-umbria": ("Umbria", "TR PG", "umbrien, ombrie, orvieto, montefalco, torgiano"),
    "IT-lazio": ("Lazio", "LT RM VT RI FR", "latium, latio, frascati, est est est, cesanese del piglio, castelli romani"),
    "IT-veneto": ("Veneto", "BL VE PD RO VI VR TV", "venetien, venetie, valpolicella, amarone, soave, bardolino, valdobbiadene, conegliano, cartizze, asolo, treviso, verona, colli euganei, colli berici, bianco di custoza"),
    "IT-friuliveneziagiulia": ("Friuli-Venezia Giulia", "UD GO TS PN", "friuli, friaul, frioul, collio, colli orientali, colli orientali del friuli, carso, isonzo"),
    "IT-abruzzo": ("Abruzzo", "TE PE CH AQ", "abruzzen, abruzzes, abruzzi, montepulciano d abruzzo, trebbiano d abruzzo, cerasuolo d abruzzo"),
    "IT-molise": ("Molise", "CB IS", "biferno, tintilia"),
    "IT-puglia": ("Puglia", "FG BT BA BR LE TA", "apulien, apulia, pouilles, salento, manduria, salice salentino, castel del monte, gioia del colle, locorotondo"),
    "IT-basilicata": ("Basilicata", "MT PZ", "lucania, vulture, aglianico del vulture, basilicate"),
    "IT-calabria": ("Calabria", "CS KR CZ RC VV", "kalabrien, calabre, ciro"),
    "IT-campania": ("Campania", "SA NA CE BN AV", "kampanien, campanie, irpinia, taurasi, fiano di avellino, greco di tufo, falerno, falanghina del sannio, vesuvio, lacryma christi, sannio, cilento"),
    "IT-sicilia": ("Sicilia", "TP ME PA AG CL RG SR CT EN", "sicily, sizilien, sicile, siciliane, etna, pantelleria, marsala, cerasuolo di vittoria, noto, menfi"),
    "IT-sardegna": ("Sardegna", "CI SS NU OT OR VS CA OG", "sardinia, sardinien, sardaigne, cerdena, gallura, cannonau di sardegna, carignano del sulcis, sulcis"),
    # France: wine regions, made of departments
    "FR-bordeaux": ("Bordeaux", "33", "bordelais, medoc, haut medoc, margaux, pauillac, saint julien, saint estephe, st estephe, saint emilion, st emilion, pomerol, graves, pessac leognan, sauternes, fronsac, entre deux mers, blaye, gironde"),
    "FR-bourgogne": ("Bourgogne", "21 71 89 58", "burgund, burgundy, borgogna, borgona, borgonha, chablis, cote de nuits, cote de beaune, beaune, meursault, gevrey chambertin, pommard, volnay, nuits saint georges, vosne romanee, puligny montrachet, chassagne montrachet, macon, maconnais, pouilly fuisse, mercurey, cremant de bourgogne"),
    "FR-champagne": ("Champagne", "51 10 02 52", "reims, epernay"),
    "FR-alsace": ("Alsace", "67 68", "elsass, alsazia, alsacia, elzas"),
    "FR-loire": ("Loire", "44 49 37 41 18 45", "loira, val de loire, loire valley, vallee de la loire, sancerre, pouilly fume, vouvray, chinon, bourgueil, saumur, anjou, touraine, muscadet, savennieres"),
    "FR-rhone": ("Rhône", "26 07 84", "rodano, cotes du rhone, vallee du rhone, rhone valley, chateauneuf du pape, hermitage, crozes hermitage, cote rotie, gigondas, vacqueyras, cornas, saint joseph, condrieu, ventoux, luberon, tavel"),
    "FR-beaujolais": ("Beaujolais", "69", "morgon, fleurie, moulin a vent, brouilly"),
    "FR-provence": ("Provence", "13 83 06 04", "provenza, provenca, cotes de provence, bandol, cassis"),
    "FR-languedocroussillon": ("Languedoc-Roussillon", "11 30 34 66 48", "languedoc, roussillon, linguadoca, pays d oc, corbieres, minervois, limoux, fitou, faugeres, banyuls, maury, pic saint loup"),
    "FR-sudouest": ("Sud-Ouest", "24 47 46 82 81 32 31 64 65 40 12", "sud ouest, sudwestfrankreich, south west france, bergerac, cahors, madiran, jurancon, gaillac, monbazillac, gascogne, fronton"),
    "FR-jura": ("Jura", "39 25 70", "arbois, chateau chalon, franche comte"),
    "FR-savoie": ("Savoie", "73 74 01", "savoia, savoy, savoyen, bugey"),
    "FR-corse": ("Corse", "2A 2B", "corsica, korsika, corcega, patrimonio, ajaccio"),
    # Spain: autonomous communities
    "ES-rioja": ("La Rioja", "LO", "rioja, rioja alta, rioja alavesa"),
    "ES-navarra": ("Navarra", "NA", "navarre"),
    "ES-paisvasco": ("País Vasco", "SS BI VI", "euskadi, baskenland, basque country, txakoli"),
    "ES-aragon": ("Aragón", "HU Z TE", "aragonien, somontano, carinena, campo de borja, calatayud"),
    "ES-cataluna": ("Cataluña", "L GI B T", "catalunya, katalonien, catalonia, catalogna, catalogne, catalunha, catalonie, penedes, priorat, priorato, montsant, emporda, terra alta, costers del segre, conca de barbera, alella, tarragona"),
    "ES-galicia": ("Galicia", "OR PO C LU", "galizien, galizia, galice, galiza, rias baixas, ribeiro, ribeira sacra, valdeorras, monterrei"),
    "ES-castillayleon": ("Castilla y León", "SA ZA LE SO BU AV P SG VA", "kastilien und leon, castile and leon, castiglia e leon, ribera del duero, rueda, toro, bierzo, cigales, arribes"),
    "ES-castillalamancha": ("Castilla-La Mancha", "AB CU TO CR GU", "la mancha, valdepenas, manchuela, almansa, uclés"),
    "ES-madrid": ("Madrid", "M", "vinos de madrid"),
    "ES-extremadura": ("Extremadura", "BA CC", "ribera del guadiana"),
    "ES-andalucia": ("Andalucía", "CA H AL GR MA SE CO J", "andalusien, andalusia, andalousie, jerez, sherry, montilla moriles, malaga, sanlucar de barrameda, condado de huelva"),
    "ES-valencia": ("Comunidad Valenciana", "CS V A", "valencia, valenciana, utiel requena, alicante"),
    "ES-murcia": ("Murcia", "MU", "jumilla, yecla, bullas"),
    "ES-baleares": ("Baleares", "PM", "balearen, balearic islands, mallorca, binissalem, islas baleares, illes balears"),
    # Portugal: wine regions, made of districts
    "PT-minho": ("Minho", "16 03 13", "vinho verde, vinhos verdes, moncao"),
    "PT-douro": ("Douro", "17 04", "porto, port, portwein, vinho do porto, tras os montes"),
    "PT-dao": ("Dão", "18", "lafoes"),
    "PT-bairrada": ("Bairrada", "01 06", "beira atlantico"),
    "PT-beirainterior": ("Beira Interior", "09 05", ""),
    "PT-lisboa": ("Lisboa", "11 10", "lisbon, lissabon, estremadura, colares, bucelas"),
    "PT-tejo": ("Tejo", "14", "ribatejo"),
    "PT-setubal": ("Península de Setúbal", "15", "setubal, palmela, peninsula de setubal"),
    "PT-alentejo": ("Alentejo", "07 12 02", "alentejano, borba, reguengos"),
    "PT-algarve": ("Algarve", "08", ""),
    # Germany: the states with vineyards
    "DE-rheinlandpfalz": ("Rheinland-Pfalz", "RP", "rhineland palatinate, renania palatinato, mosel, mosella, moselle, mosel saar ruwer, pfalz, palatinate, rheinhessen, rhenish hesse, nahe, ahr, mittelrhein"),
    "DE-badenwurttemberg": ("Baden-Württemberg", "BW", "baden, wurttemberg, kaiserstuhl"),
    "DE-bayern": ("Bayern", "BY", "franken, bavaria, franconia, bavière"),
    "DE-hessen": ("Hessen", "HE", "rheingau, hessische bergstrasse, hesse, assia"),
    "DE-sachsen": ("Sachsen", "SN", "saxony, sassonia, saxe"),
    "DE-sachsenanhalt": ("Sachsen-Anhalt", "ST", "saale unstrut"),
    "DE-saarland": ("Saarland", "SL", ""),
    # Austria: the states with vineyards
    "AT-niederosterreich": ("Niederösterreich", "3", "lower austria, bassa austria, wachau, kamptal, kremstal, weinviertel, traisental, wagram, thermenregion, carnuntum"),
    "AT-burgenland": ("Burgenland", "1", "neusiedlersee, leithaberg, mittelburgenland, eisenberg, rust"),
    "AT-steiermark": ("Steiermark", "6", "styria, stiria, styrie, sudsteiermark, weststeiermark, vulkanland"),
    "AT-wien": ("Wien", "9", "vienna, vienne, viena, wiener gemischter satz"),
    # Switzerland
    "CH-valais": ("Valais", "VS", "wallis, vallese"),
    "CH-vaud": ("Vaud", "VD", "waadt, lavaux, la cote, chablais, dezaley"),
    "CH-geneve": ("Genève", "GE", "genf, geneva, ginevra, ginebra"),
    "CH-neuchatel": ("Neuchâtel", "NE", "neuenburg"),
    "CH-ticino": ("Ticino", "TI", "tessin, merlot del ticino"),
    "CH-graubunden": ("Graubünden", "GR", "grisons, grigioni, bundner herrschaft"),
    "CH-zurich": ("Zürich", "ZH", "zurichsee, zurigo"),
    "CH-schaffhausen": ("Schaffhausen", "SH", "klettgau"),
    "CH-aargau": ("Aargau", "AG", "argovia"),
    "CH-thurgau": ("Thurgau", "TG", ""),
    "CH-bern": ("Bern", "BE", "bielersee, berna, berne"),
}

# Regions too far away for the map: ID -> (name, latitude, longitude, other names)
REMOTE = {
    "ES-canarias": ("Canarias", 28.3, -16.5, "canary islands, kanarische inseln, isole canarie, lanzarote, tenerife"),
    "PT-madeira": ("Madeira", 32.7, -17.0, ""),
    "PT-acores": ("Açores", 38.5, -28.0, "azores, azoren, azzorre"),
    "US-california": ("California", 36.8, -119.4, "kalifornien, californie, californië, napa, napa valley, sonoma, paso robles, santa barbara, lodi, mendocino, monterey, central coast"),
    "US-oregon": ("Oregon", 45.2, -122.8, "willamette valley"),
    "US-washington": ("Washington", 46.8, -120.5, "columbia valley, walla walla"),
    "US-newyork": ("New York", 42.7, -76.8, "finger lakes, long island"),
    "AR-mendoza": ("Mendoza", -33.0, -68.8, "uco valley, valle de uco, lujan de cuyo, maipu"),
    "AR-salta": ("Salta", -25.9, -65.9, "cafayate"),
    "AR-larioja": ("La Rioja", -29.4, -67.5, "famatina"),
    "AR-patagonia": ("Patagonia", -39.0, -67.0, "rio negro, neuquen"),
    "CL-valparaiso": ("Valparaíso", -33.1, -71.4, "casablanca, casablanca valley, aconcagua, san antonio, leyda"),
    "CL-maipo": ("Maipo", -33.7, -70.6, "maipo valley, valle del maipo"),
    "CL-colchagua": ("Colchagua", -34.7, -71.2, "rapel, cachapoal, apalta"),
    "CL-maule": ("Maule", -35.4, -71.7, "curico"),
    "AU-southaustralia": ("South Australia", -34.5, 138.9, "barossa, barossa valley, mclaren vale, clare valley, eden valley, coonawarra, adelaide hills, sudaustralien"),
    "AU-newsouthwales": ("New South Wales", -32.8, 151.2, "hunter valley"),
    "AU-victoria": ("Victoria", -37.7, 145.5, "yarra valley, mornington peninsula, heathcote"),
    "AU-westernaustralia": ("Western Australia", -33.9, 115.0, "margaret river"),
    "NZ-marlborough": ("Marlborough", -41.5, 174.0, ""),
    "NZ-hawkesbay": ("Hawke's Bay", -39.5, 176.8, "hawkes bay"),
    "NZ-centralotago": ("Central Otago", -45.0, 169.2, "otago"),
    "ZA-westerncape": ("Western Cape", -33.9, 18.9, "stellenbosch, paarl, franschhoek, swartland, constantia, westkap, coastal region"),
}

# Country names in the languages of the app. Countries with coordinates are not on the map.
COUNTRIES = {
    "IT": "italia, italien, italy, italie, italië, trevenezie, delle venezie, venezie, triveneto",
    "FR": "francia, frankreich, france, franca, frankrijk",
    "ES": "spagna, spanien, spain, espana, espagne, espanha, spanje",
    "PT": "portogallo, portugal",
    "DE": "germania, deutschland, germany, allemagne, alemania, alemanha, duitsland",
    "AT": "austria, osterreich, autriche, oostenrijk",
    "CH": "svizzera, schweiz, switzerland, suisse, suiza, suica, zwitserland",
    "SI": "slovenia, slowenien, slovenie, eslovenia, goriska brda",
    "HR": "croazia, kroatien, croatia, croatie, croacia, kroatie, istria, istrien, dalmatia, dalmatien, dalmazia",
    "HU": "ungheria, ungarn, hungary, hongrie, hungria, hongarije, tokaj, tokaji, eger, villany",
    "GR": "grecia, griechenland, greece, grece, griekenland, santorini, nemea, naoussa, creta, kreta, crete",
    "RO": "romania, rumanien, roumanie, rumania, romenia, roemenie",
    "BG": "bulgaria, bulgarien, bulgarie, bulgarije",
    "MD": "moldova, moldavia, moldawien, moldavie",
    "GB": "regno unito, inghilterra, vereinigtes konigreich, england, united kingdom, uk, royaume uni, angleterre, reino unido, inglaterra, verenigd koninkrijk, engeland, sussex, kent",
    "LU": "lussemburgo, luxemburg, luxembourg, luxemburgo",
    "BE": "belgio, belgien, belgium, belgique, belgica, belgie",
    "NL": "paesi bassi, olanda, niederlande, netherlands, pays bas, paises bajos, paises baixos, nederland",
    "CZ": "repubblica ceca, cechia, tschechien, czech republic, czechia, tchequie, chequia, tsjechie, moravia",
    "SK": "slovacchia, slowakei, slovakia, slovaquie, eslovaquia, slowakije",
    "RS": "serbia, serbien, serbie, servia, servie",
    "BA": "bosnia, bosnien, bosnia erzegovina, bosnia and herzegovina, bosnie",
    "ME": "montenegro",
    "MK": "macedonia, macedonia del nord, nordmazedonien, north macedonia, macedoine",
    "AL": "albania, albanien, albanie",
    "GE": (42.0, 43.5, "georgia, georgien, georgie, kakheti, kachetien"),
    "CY": (34.9, 33.0, "cipro, zypern, cyprus, chypre, chipre, commandaria"),
    "MT": (35.9, 14.4, "malta, malte"),
    "TR": (38.5, 28.0, "turchia, turkei, turkey, turquie, turquia, turkije"),
    "LB": (33.9, 35.5, "libano, libanon, lebanon, liban, bekaa"),
    "IL": (32.8, 35.5, "israele, israel, golan"),
    "AM": (39.9, 45.0, "armenia, armenien, armenie"),
    "MA": (33.9, -5.5, "marocco, marokko, morocco, maroc, marruecos, marrocos"),
    "US": (38.5, -121.5, "usa, stati uniti, vereinigte staaten, united states, etats unis, estados unidos, verenigde staten"),
    "CA": (49.5, -119.5, "canada, kanada, okanagan, okanagan valley, ontario, niagara"),
    "MX": (32.1, -116.6, "messico, mexiko, mexico, mexique, valle de guadalupe"),
    "AR": (-33.4, -68.4, "argentina, argentinien, argentine, argentinie"),
    "CL": (-35.0, -71.2, "cile, chile, chili"),
    "UY": (-34.7, -56.2, "uruguay, uruguai"),
    "BR": (-29.2, -51.5, "brasile, brasilien, brazil, bresil, brasil, brazilie, serra gaucha"),
    "AU": (-35.0, 138.5, "australia, australien, australie"),
    "NZ": (-41.3, 174.8, "nuova zelanda, neuseeland, new zealand, nouvelle zelande, nueva zelanda, nova zelandia, nieuw zeeland"),
    "ZA": (-33.9, 18.9, "sudafrica, sudafrika, south africa, afrique du sud, africa do sul, zuid afrika"),
    "JP": (35.7, 138.6, "giappone, japan, japon, japao, yamanashi"),
    "CN": (38.5, 106.2, "cina, china, chine, ningxia"),
}

# Too common in the names of wines and producers to tell where a wine is from
NOT_IN_WINE_NAMES = {"alba", "toro", "rust", "la cote", "port", "porto", "graves", "noto", "carso", "eisenberg"}

MAP_FILE = os.path.join(os.path.dirname(__file__), "static", "europe-map.json")


def _normalize(text):
    text = unicodedata.normalize("NFKD", (text or "").casefold())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in text if not unicodedata.combining(c))))


def _build_index():
    index = {}

    def add(place_id, names):
        for name in map(_normalize, names):
            if name:
                index.setdefault(name, []).append(place_id)

    for regions in (AREAS, REMOTE):
        for place_id, region in regions.items():
            add(place_id, [region[0], *region[-1].split(",")])
    for place_id, country in COUNTRIES.items():
        add(place_id, (country if isinstance(country, str) else country[-1]).split(","))
    return index


_INDEX = _build_index()
_LONGEST = max(len(name.split()) for name in _INDEX)


def _places_in(text, skip=()):
    """IDs of the places named in a text, in order; longer names win over their parts."""
    words = _normalize(text).split()
    found, i = [], 0
    while i < len(words):
        for length in range(min(_LONGEST, len(words) - i), 0, -1):
            name = " ".join(words[i:i + length])
            if name in _INDEX and name not in skip:
                found += _INDEX[name]
                i += length
                break
        else:
            i += 1
    return found


def locate(region, wine_name=""):
    """Place ID for a region text, or None.

    The country in the text decides between regions of the same name. If the
    text names no region, the wine name may ("Barolo Riserva").
    """
    places = _places_in(region)
    countries = [p for p in places if "-" not in p]
    for candidates in (places, _places_in(wine_name, skip=NOT_IN_WINE_NAMES)):
        for place in candidates:
            if "-" in place and (not countries or place[:2] in countries):
                return place
    return countries[0] if countries else None


def load_places():
    """Name and coordinates for every place ID; countries get their name from the browser."""
    with open(MAP_FILE, encoding="utf-8") as f:
        shapes = json.load(f)["places"]
    places = {pid: {"name": AREAS[pid][0] if pid in AREAS else None, "lat": shape["lat"], "lon": shape["lon"]}
              for pid, shape in shapes.items()}
    for pid, (name, lat, lon, _) in REMOTE.items():
        places[pid] = {"name": name, "lat": lat, "lon": lon}
    for pid, country in COUNTRIES.items():
        if not isinstance(country, str):
            places[pid] = {"name": None, "lat": country[0], "lon": country[1]}
    return places


PLACES = load_places()
REGION_COUNTRIES = {pid[:2] for pid in AREAS}   # countries with a map of their regions
ENOUGH = 0.9   # a map is close enough if it shows this share of the bottles


def origin_map(wines):
    """Data for the origin map: wines per place, available views and the automatic one.

    A view is "world", "europe" or a country code. The automatic view is the
    closest one that still shows nearly all located bottles.
    """
    places, unknown = {}, []
    by_country, europe = Counter(), 0
    for wine in wines:
        entry = {"n": wine["name"], "y": wine["year"], "q": wine["quantity"], "id": wine["id"]}
        place_id = locate(wine["region"], wine["name"])
        if place_id is None:
            unknown.append(entry)
            continue
        place = places.setdefault(place_id, {**PLACES[place_id], "qty": 0, "wines": []})
        place["qty"] += wine["quantity"]
        place["wines"].append(entry)
        by_country[place_id[:2]] += wine["quantity"]
        if isinstance(COUNTRIES[place_id[:2]], str):
            europe += wine["quantity"]

    countries = [c for c, _ in by_country.most_common() if c in REGION_COUNTRIES]
    enough = ENOUGH * sum(by_country.values())
    if countries and by_country[countries[0]] >= enough:
        auto = countries[0]
    elif europe and europe >= enough:
        auto = "europe"
    else:
        auto = "world"
    return {"places": places, "unknown": unknown, "auto": auto,
            "europe": sorted({c for c in by_country if isinstance(COUNTRIES[c], str)}),
            "views": ["world"] + (["europe"] if europe else []) + countries}
