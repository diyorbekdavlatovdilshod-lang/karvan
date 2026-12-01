"""
E'lon matnini (Telegram/WhatsApp'dan nusxalangan) tuzilgan ma'lumotga aylantiradi.

`parse_announcement`: agar ANTHROPIC_API_KEY berilgan bo'lsa, Claude (LLM) bilan
ajratadi; kalit bo'lmasa yoki xato bo'lsa — regex zaxira (`_regex_parse`) ishlaydi.
Kirish (matn) va chiqish formati ikkalasida bir xil. Regex mantig'i frontend'dagi
`parseLocal` bilan mos bo'lishi kerak (CLAUDE.md 2-qoida).
"""
import json
import os
import re
from datetime import date

# Shahar/davlat nomlari -> (shahar, davlat kodi)
PLACES = {
    # Koreya
    "seul": ("Seul", "KR"), "seoul": ("Seul", "KR"), "сеул": ("Seul", "KR"),
    "inchon": ("Inchon", "KR"), "incheon": ("Inchon", "KR"), "инчхон": ("Inchon", "KR"),
    "pusan": ("Pusan", "KR"), "busan": ("Pusan", "KR"), "пусан": ("Pusan", "KR"),
    "ansan": ("Ansan", "KR"), "ансан": ("Ansan", "KR"),
    "koreya": ("Koreya", "KR"), "korea": ("Koreya", "KR"), "корея": ("Koreya", "KR"), "корею": ("Koreya", "KR"),
    # Yaponiya
    "tokio": ("Tokio", "JP"), "tokyo": ("Tokio", "JP"), "токио": ("Tokio", "JP"),
    "osaka": ("Osaka", "JP"), "осака": ("Osaka", "JP"),
    "yaponiya": ("Yaponiya", "JP"), "japan": ("Yaponiya", "JP"), "япония": ("Yaponiya", "JP"), "японию": ("Yaponiya", "JP"),
    # O'zbekiston
    "toshkent": ("Toshkent", "UZ"), "tashkent": ("Toshkent", "UZ"), "ташкент": ("Toshkent", "UZ"),
    "samarqand": ("Samarqand", "UZ"), "samarkand": ("Samarqand", "UZ"), "самарканд": ("Samarqand", "UZ"),
    "buxoro": ("Buxoro", "UZ"), "bukhara": ("Buxoro", "UZ"), "бухара": ("Buxoro", "UZ"),
    "farg'ona": ("Farg'ona", "UZ"), "fargona": ("Farg'ona", "UZ"), "фергана": ("Farg'ona", "UZ"),
    "namangan": ("Namangan", "UZ"), "наманган": ("Namangan", "UZ"),
    "andijon": ("Andijon", "UZ"), "andijan": ("Andijon", "UZ"), "андижан": ("Andijon", "UZ"),
    "uzb": ("O'zbekiston", "UZ"), "uzbekistan": ("O'zbekiston", "UZ"), "o'zbekiston": ("O'zbekiston", "UZ"),
    "ozbekiston": ("O'zbekiston", "UZ"), "узбекистан": ("O'zbekiston", "UZ"), "узб": ("O'zbekiston", "UZ"),
    # Tojikiston
    "dushanbe": ("Dushanbe", "TJ"), "душанбе": ("Dushanbe", "TJ"),
    "xo'jand": ("Xo'jand", "TJ"), "khujand": ("Xo'jand", "TJ"), "худжанд": ("Xo'jand", "TJ"),
    "tojikiston": ("Tojikiston", "TJ"), "tajikistan": ("Tojikiston", "TJ"), "таджикистан": ("Tojikiston", "TJ"),
    # Qirg'iziston
    "bishkek": ("Bishkek", "KG"), "бишкек": ("Bishkek", "KG"),
    "o'sh": ("O'sh", "KG"), "osh": ("O'sh", "KG"), "ош": ("O'sh", "KG"),
    "qirg'iziston": ("Qirg'iziston", "KG"), "kyrgyzstan": ("Qirg'iziston", "KG"), "кыргызстан": ("Qirg'iziston", "KG"),
    # Germaniya
    "berlin": ("Berlin", "DE"), "берлин": ("Berlin", "DE"), "frankfurt": ("Frankfurt", "DE"), "франкфурт": ("Frankfurt", "DE"),
    "myunxen": ("Myunxen", "DE"), "munich": ("Myunxen", "DE"), "мюнхен": ("Myunxen", "DE"),
    "germaniya": ("Germaniya", "DE"), "germany": ("Germaniya", "DE"), "германия": ("Germaniya", "DE"), "германию": ("Germaniya", "DE"),
    # Italiya
    "rim": ("Rim", "IT"), "rome": ("Rim", "IT"), "рим": ("Rim", "IT"), "milan": ("Milan", "IT"), "милан": ("Milan", "IT"),
    "italiya": ("Italiya", "IT"), "italy": ("Italiya", "IT"), "италия": ("Italiya", "IT"), "италию": ("Italiya", "IT"),
    # Turkiya
    "istanbul": ("Istanbul", "TR"), "стамбул": ("Istanbul", "TR"), "anqara": ("Anqara", "TR"), "ankara": ("Anqara", "TR"),
    "анкара": ("Anqara", "TR"), "antaliya": ("Antaliya", "TR"), "antalya": ("Antaliya", "TR"), "анталья": ("Antaliya", "TR"),
    "turkiya": ("Turkiya", "TR"), "turkey": ("Turkiya", "TR"), "турция": ("Turkiya", "TR"), "турцию": ("Turkiya", "TR"),
    # Saudiya Arabistoni
    "riyod": ("Ar-Riyod", "SA"), "riyadh": ("Ar-Riyod", "SA"), "эр-рияд": ("Ar-Riyod", "SA"), "jidda": ("Jidda", "SA"),
    "jeddah": ("Jidda", "SA"), "джидда": ("Jidda", "SA"), "makka": ("Makka", "SA"), "madina": ("Madina", "SA"),
    "saudiya": ("Saudiya Arabistoni", "SA"), "saudi": ("Saudiya Arabistoni", "SA"), "саудовская": ("Saudiya Arabistoni", "SA"),
    # BAA
    "dubay": ("Dubay", "AE"), "dubai": ("Dubay", "AE"), "дубай": ("Dubay", "AE"), "дубая": ("Dubay", "AE"), "abu-dabi": ("Abu-Dabi", "AE"),
    "abu dhabi": ("Abu-Dabi", "AE"), "абу-даби": ("Abu-Dabi", "AE"), "baa": ("BAA", "AE"), "uae": ("BAA", "AE"), "оаэ": ("BAA", "AE"),
    # Tojik kirill yozuvi
    "душанбе": ("Dushanbe", "TJ"), "хуҷанд": ("Xo'jand", "TJ"), "тоҷикистон": ("Tojikiston", "TJ"),
    # Koreyscha (hangul)
    "서울": ("Seul", "KR"), "인천": ("Inchon", "KR"), "부산": ("Pusan", "KR"), "안산": ("Ansan", "KR"), "한국": ("Koreya", "KR"),
    "타슈켄트": ("Toshkent", "UZ"), "사마르칸트": ("Samarqand", "UZ"), "부하라": ("Buxoro", "UZ"), "우즈베키스탄": ("O'zbekiston", "UZ"),
    "두샨베": ("Dushanbe", "TJ"), "비슈케크": ("Bishkek", "KG"),
    # Yaponcha
    "東京": ("Tokio", "JP"), "大阪": ("Osaka", "JP"), "日本": ("Yaponiya", "JP"),
    "タシケント": ("Toshkent", "UZ"), "サマルカンド": ("Samarqand", "UZ"), "ウズベキスタン": ("O'zbekiston", "UZ"),
    # Qo'shimcha shaharlar (yirik/viloyat markazlari)
    "nukus": ("Nukus", "UZ"), "нукус": ("Nukus", "UZ"),
    "urganch": ("Urganch", "UZ"), "urgench": ("Urganch", "UZ"), "ургенч": ("Urganch", "UZ"),
    "xiva": ("Xiva", "UZ"), "khiva": ("Xiva", "UZ"), "хива": ("Xiva", "UZ"),
    "qarshi": ("Qarshi", "UZ"), "karshi": ("Qarshi", "UZ"), "карши": ("Qarshi", "UZ"),
    "termiz": ("Termiz", "UZ"), "termez": ("Termiz", "UZ"), "термез": ("Termiz", "UZ"),
    "jizzax": ("Jizzax", "UZ"), "jizzakh": ("Jizzax", "UZ"), "джизак": ("Jizzax", "UZ"),
    "guliston": ("Guliston", "UZ"), "гулистан": ("Guliston", "UZ"),
    "navoiy": ("Navoiy", "UZ"), "navoi": ("Navoiy", "UZ"), "навои": ("Navoiy", "UZ"),
    "qo'qon": ("Qo'qon", "UZ"), "qoqon": ("Qo'qon", "UZ"), "kokand": ("Qo'qon", "UZ"), "коканд": ("Qo'qon", "UZ"),
    "marg'ilon": ("Marg'ilon", "UZ"), "margilon": ("Marg'ilon", "UZ"), "маргилан": ("Marg'ilon", "UZ"),
    "angren": ("Angren", "UZ"), "ангрен": ("Angren", "UZ"),
    "chirchiq": ("Chirchiq", "UZ"), "chirchik": ("Chirchiq", "UZ"), "чирчик": ("Chirchiq", "UZ"),
    "shahrisabz": ("Shahrisabz", "UZ"), "шахрисабз": ("Shahrisabz", "UZ"),
    "bokhtar": ("Bokhtar", "TJ"), "boxtar": ("Bokhtar", "TJ"), "qurghonteppa": ("Bokhtar", "TJ"), "бохтар": ("Bokhtar", "TJ"), "курган-тюбе": ("Bokhtar", "TJ"),
    "kulob": ("Kulob", "TJ"), "kulyab": ("Kulob", "TJ"), "куляб": ("Kulob", "TJ"),
    "xorug'": ("Xorug'", "TJ"), "khorog": ("Xorug'", "TJ"), "хорог": ("Xorug'", "TJ"),
    "istaravshan": ("Istaravshan", "TJ"), "истаравшан": ("Istaravshan", "TJ"),
    "panjakent": ("Panjakent", "TJ"), "penjikent": ("Panjakent", "TJ"), "пенджикент": ("Panjakent", "TJ"),
    "isfara": ("Isfara", "TJ"), "исфара": ("Isfara", "TJ"),
    "konibodom": ("Konibodom", "TJ"), "канибадам": ("Konibodom", "TJ"),
    "tursunzoda": ("Tursunzoda", "TJ"), "турсунзаде": ("Tursunzoda", "TJ"),
    "vahdat": ("Vahdat", "TJ"), "вахдат": ("Vahdat", "TJ"),
    "jalolobod": ("Jalolobod", "KG"), "jalal-abad": ("Jalolobod", "KG"), "джалал-абад": ("Jalolobod", "KG"),
    "karakol": ("Karakol", "KG"), "qoraqo'l": ("Karakol", "KG"), "каракол": ("Karakol", "KG"),
    "tokmok": ("Tokmok", "KG"), "токмок": ("Tokmok", "KG"),
    "batken": ("Batken", "KG"), "баткен": ("Batken", "KG"),
    "talas": ("Talas", "KG"), "талас": ("Talas", "KG"),
    "naryn": ("Naryn", "KG"), "нарын": ("Naryn", "KG"),
    "qorasuv": ("Qorasuv", "KG"), "kara-suu": ("Qorasuv", "KG"), "кара-суу": ("Qorasuv", "KG"),
    "daegu": ("Daegu", "KR"), "대구": ("Daegu", "KR"), "тэгу": ("Daegu", "KR"),
    "daejeon": ("Daejeon", "KR"), "대전": ("Daejeon", "KR"), "тэджон": ("Daejeon", "KR"),
    "gwangju": ("Gwangju", "KR"), "gvanju": ("Gwangju", "KR"), "광주": ("Gwangju", "KR"), "кванджу": ("Gwangju", "KR"),
    "suwon": ("Suwon", "KR"), "suvon": ("Suwon", "KR"), "수원": ("Suwon", "KR"), "сувон": ("Suwon", "KR"),
    "ulsan": ("Ulsan", "KR"), "울산": ("Ulsan", "KR"), "ульсан": ("Ulsan", "KR"),
    "changwon": ("Changwon", "KR"), "changvon": ("Changwon", "KR"), "창원": ("Changwon", "KR"),
    "cheonan": ("Cheonan", "KR"), "chxonan": ("Cheonan", "KR"), "천안": ("Cheonan", "KR"), "чхонан": ("Cheonan", "KR"),
    "gimhae": ("Gimhae", "KR"), "kimhe": ("Gimhae", "KR"), "김해": ("Gimhae", "KR"), "кимхэ": ("Gimhae", "KR"),
    "hwaseong": ("Hwaseong", "KR"), "xvasong": ("Hwaseong", "KR"), "화성": ("Hwaseong", "KR"),
    "pyeongtaek": ("Pyeongtaek", "KR"), "평택": ("Pyeongtaek", "KR"), "пхёнтхек": ("Pyeongtaek", "KR"),
    "asan": ("Asan", "KR"), "아산": ("Asan", "KR"),
    "nagoya": ("Nagoya", "JP"), "名古屋": ("Nagoya", "JP"), "нагоя": ("Nagoya", "JP"),
    "yokohama": ("Yokohama", "JP"), "横浜": ("Yokohama", "JP"), "иокогама": ("Yokohama", "JP"),
    "kyoto": ("Kyoto", "JP"), "kioto": ("Kyoto", "JP"), "京都": ("Kyoto", "JP"), "киото": ("Kyoto", "JP"),
    "fukuoka": ("Fukuoka", "JP"), "福岡": ("Fukuoka", "JP"), "фукуока": ("Fukuoka", "JP"),
    "sapporo": ("Sapporo", "JP"), "札幌": ("Sapporo", "JP"), "саппоро": ("Sapporo", "JP"),
    "kobe": ("Kobe", "JP"), "神戸": ("Kobe", "JP"), "кобе": ("Kobe", "JP"),
    "hiroshima": ("Hiroshima", "JP"), "xerosima": ("Hiroshima", "JP"), "広島": ("Hiroshima", "JP"), "хиросима": ("Hiroshima", "JP"),
    "gamburg": ("Gamburg", "DE"), "hamburg": ("Gamburg", "DE"), "гамбург": ("Gamburg", "DE"),
    "keln": ("Keln", "DE"), "koln": ("Keln", "DE"), "cologne": ("Keln", "DE"), "кёльн": ("Keln", "DE"),
    "dyusseldorf": ("Dyusseldorf", "DE"), "dusseldorf": ("Dyusseldorf", "DE"), "дюссельдорф": ("Dyusseldorf", "DE"),
    "shtutgart": ("Shtutgart", "DE"), "stuttgart": ("Shtutgart", "DE"), "штутгарт": ("Shtutgart", "DE"),
    "nyurnberg": ("Nyurnberg", "DE"), "nurnberg": ("Nyurnberg", "DE"), "nuremberg": ("Nyurnberg", "DE"), "нюрнберг": ("Nyurnberg", "DE"),
    "leypsig": ("Leypsig", "DE"), "leipzig": ("Leypsig", "DE"), "лейпциг": ("Leypsig", "DE"),
    "drezden": ("Drezden", "DE"), "dresden": ("Drezden", "DE"), "дрезден": ("Drezden", "DE"),
    "gannover": ("Gannover", "DE"), "hannover": ("Gannover", "DE"), "ганновер": ("Gannover", "DE"),
    "bremen": ("Bremen", "DE"), "бремен": ("Bremen", "DE"),
    "neapol": ("Neapol", "IT"), "napoli": ("Neapol", "IT"), "naples": ("Neapol", "IT"), "неаполь": ("Neapol", "IT"),
    "turin": ("Turin", "IT"), "torino": ("Turin", "IT"), "турин": ("Turin", "IT"),
    "venetsiya": ("Venetsiya", "IT"), "venice": ("Venetsiya", "IT"), "venezia": ("Venetsiya", "IT"), "венеция": ("Venetsiya", "IT"),
    "florensiya": ("Florensiya", "IT"), "florence": ("Florensiya", "IT"), "firenze": ("Florensiya", "IT"), "флоренция": ("Florensiya", "IT"),
    "bolonya": ("Bolonya", "IT"), "bologna": ("Bolonya", "IT"), "болонья": ("Bolonya", "IT"),
    "verona": ("Verona", "IT"), "верона": ("Verona", "IT"),
    "genuya": ("Genuya", "IT"), "genoa": ("Genuya", "IT"), "genova": ("Genuya", "IT"), "генуя": ("Genuya", "IT"),
    "palermo": ("Palermo", "IT"), "палермо": ("Palermo", "IT"),
    "izmir": ("Izmir", "TR"), "измир": ("Izmir", "TR"),
    "bursa": ("Bursa", "TR"), "бурса": ("Bursa", "TR"),
    "adana": ("Adana", "TR"), "адана": ("Adana", "TR"),
    "konya": ("Konya", "TR"), "конья": ("Konya", "TR"),
    "gaziantep": ("Gaziantep", "TR"), "газиантеп": ("Gaziantep", "TR"),
    "trabzon": ("Trabzon", "TR"), "трабзон": ("Trabzon", "TR"),
    "mersin": ("Mersin", "TR"), "мерсин": ("Mersin", "TR"),
    "kayseri": ("Kayseri", "TR"), "кайсери": ("Kayseri", "TR"),
    "bodrum": ("Bodrum", "TR"), "бодрум": ("Bodrum", "TR"),
    "dammam": ("Dammam", "SA"), "даммам": ("Dammam", "SA"),
    "toif": ("Toif", "SA"), "taif": ("Toif", "SA"), "таиф": ("Toif", "SA"),
    "tabuk": ("Tabuk", "SA"), "табук": ("Tabuk", "SA"),
    "abha": ("Abha", "SA"), "абха": ("Abha", "SA"),
    "al-xobar": ("Al-Xobar", "SA"), "khobar": ("Al-Xobar", "SA"), "al-khobar": ("Al-Xobar", "SA"), "хобар": ("Al-Xobar", "SA"),
    "yanbu": ("Yanbu", "SA"), "янбу": ("Yanbu", "SA"),
    "sharja": ("Sharja", "AE"), "sharjah": ("Sharja", "AE"), "шарджа": ("Sharja", "AE"),
    "ajman": ("Ajman", "AE"), "аджман": ("Ajman", "AE"),
    "al-ayn": ("Al-Ayn", "AE"), "al ain": ("Al-Ayn", "AE"), "al-ain": ("Al-Ayn", "AE"), "эль-айн": ("Al-Ayn", "AE"),
    "ras al-xayma": ("Ras al-Xayma", "AE"), "ras al khaimah": ("Ras al-Xayma", "AE"), "рас-эль-хайма": ("Ras al-Xayma", "AE"),
    "fujayra": ("Fujayra", "AE"), "fujairah": ("Fujayra", "AE"), "фуджейра": ("Fujayra", "AE"),
}

MONTHS = {
    "yanvar": 1, "fevral": 2, "mart": 3, "aprel": 4, "may": 5, "iyun": 6,
    "iyul": 7, "avgust": 8, "sentabr": 9, "oktabr": 10, "noyabr": 11, "dekabr": 12,
    "январ": 1, "феврал": 2, "март": 3, "апрел": 4, "ма": 5, "июн": 6,
    "июл": 7, "август": 8, "сентябр": 9, "октябр": 10, "ноябр": 11, "декабр": 12,
}

# Inglizcha oylar (aniq moslik — xato topishning oldini olish uchun)
ENG_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9, "october": 10,
    "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}

TRIP_WORDS = ["ketaman", "uchaman", "kelaman", "yetkazaman", "olib ketaman", "olib kelaman",
              "joy bor", "chemodanim bo'sh", "chemadanim bo'sh", "лечу", "еду", "довезу", "есть место"]
REQUEST_WORDS = ["kerak", "jo'natmoqchiman", "jo'natish kerak", "berib yuborish", "kim olib",
                 "olib ketadigan", "нужно отправить", "кто летит", "передать"]


def _norm(text: str) -> str:
    return text.lower().replace("‘", "'").replace("’", "'").replace("ʻ", "'").replace("`", "'")


def _find_date(t: str, today: date) -> str | None:
    # Koreys/yapon: "12월 17일", "12月17日" (oy, kun)
    m = re.search(r"(\d{1,2})\s*[월月]\s*(\d{1,2})", t)
    if m:
        return _make_date(int(m.group(2)), int(m.group(1)), today)
    # "17 dekabr", "17-dekabrda", "17 декабря", "17 december" (kun oy)
    for m in re.finditer(r"(\d{1,2})\s*[-.]?\s*([a-zа-яё']+)", t):
        word = m.group(2)
        if word in ENG_MONTHS:
            return _make_date(int(m.group(1)), ENG_MONTHS[word], today)
        for name, num in MONTHS.items():
            if word.startswith(name) and (len(name) > 2 or word in ("мая", "май")):
                return _make_date(int(m.group(1)), num, today)
    # Inglizcha teskari tartib: "december 17", "dec 17" (oy kun)
    for m in re.finditer(r"([a-z]{3,9})\.?\s+(\d{1,2})", t):
        if m.group(1) in ENG_MONTHS:
            return _make_date(int(m.group(2)), ENG_MONTHS[m.group(1)], today)
    # "17.12" yoki "17/12"
    m = re.search(r"\b(\d{1,2})[./](\d{1,2})\b", t)
    if m:
        return _make_date(int(m.group(1)), int(m.group(2)), today)
    return None


def _make_date(day: int, month: int, today: date) -> str | None:
    try:
        d = date(today.year, month, day)
        if d < today:  # o'tib ketgan sana -> keyingi yil
            d = date(today.year + 1, month, day)
        return d.isoformat()
    except ValueError:
        return None


def _find_places(t: str) -> list[tuple[str, str]]:
    t = re.sub(r"@[a-z0-9_]+", " ", t)  # @username ichidagi so'zlarni hisobga olmaymiz
    found = []
    for key, val in PLACES.items():
        for m in re.finditer(r"(?<![a-zа-яёҷӣӯқғҳ0-9_'])" + re.escape(key), t):
            found.append((m.start(), val))
    found.sort()
    result = []
    for _, val in found:
        if not result or result[-1][1] != val[1]:
            result.append(val)
    return result


def _regex_parse(text: str, today: date | None = None) -> dict:
    today = today or date.today()
    t = _norm(text)

    kind = "trip"
    if any(w in t for w in REQUEST_WORDS) and not any(w in t for w in TRIP_WORDS):
        kind = "request"

    places = _find_places(t)
    origin = places[0] if places else None
    dest = places[1] if len(places) > 1 else None
    # "UZB ketaman" kabi: faqat bitta joy aytilgan bo'lsa, u — manzil;
    # jo'nash joyi foydalanuvchi Koreya/Yaponiyada deb taxmin qilinadi.
    if origin and not dest:
        dest, origin = origin, (("Koreya", "KR") if origin[1] != "KR" else None)

    kg = None
    m = re.search(r"(\d{1,3})\s*(kg|кг|kilo)(?!\s*\d)", t)
    if m:
        kg = int(m.group(1))

    price = None
    m = re.search(r"(1\s*(?:kg|кг)\s*)?(\d[\d\s,.]*\d|\d)\s?(\$|€|yen|euro|lira|dollar|usd|доллар|won|вон|₩|so'm|сум)", t)
    if m:
        price = m.group(0).strip()
    else:  # oldidan turuvchi valyuta: "$10", "€12", "₩5000"
        m = re.search(r"(\$|€|₩)\s?\d[\d.,]*", t)
        if m:
            price = m.group(0).strip()

    contact = None
    m = re.search(r"@[a-z0-9_]{4,32}", t)
    if m:
        contact = m.group(0)
    else:
        m = re.search(r"\+?\d[\d\s-]{8,}\d", text)
        if m:
            contact = m.group(0)

    return {
        "kind": kind,
        "from_city": origin[0] if origin else None,
        "from_country": origin[1] if origin else None,
        "to_city": dest[0] if dest else None,
        "to_country": dest[1] if dest else None,
        "date": _find_date(t, today),
        "kg": kg,
        "price": price,
        "contact": contact,
        "note": text.strip()[:500],
    }


# ---------- LLM (Claude) parser — ixtiyoriy, ANTHROPIC_API_KEY bilan ----------

_COUNTRIES = {"KR", "JP", "UZ", "TJ", "KG", "DE", "IT", "TR", "SA", "AE"}

_LLM_SYSTEM = (
    "Siz yuk tashish e'lonlarini tahlil qiluvchisiz. Foydalanuvchi matnidan quyidagi "
    "maydonlarni ajrating va FAQAT JSON obyekt qaytaring (boshqa hech qanday matnsiz):\n"
    '{"kind","from_city","from_country","to_city","to_country","date","kg","price","contact","note"}\n'
    "- kind: 'trip' (uchuvchi joy taklif qiladi) yoki 'request' (yuk jo'natmoqchi).\n"
    "- from_country/to_country: faqat shu kodlardan biri yoki null: KR JP UZ TJ KG DE IT TR SA AE.\n"
    "- from_city/to_city: shahar nomi (lotin yozuvida), topilmasa null.\n"
    "- date: YYYY-MM-DD (kelajakdagi eng yaqin sana), topilmasa null.\n"
    "- kg: butun son yoki null. price: narx matni yoki null. contact: @username/telefon yoki null.\n"
    "- note: asl matn. Ma'lumot topilmasa null qo'ying — hech narsani to'qib chiqarmang."
)


def _coerce(d: dict, text: str) -> dict | None:
    if not isinstance(d, dict):
        return None
    fc = d.get("from_country") if d.get("from_country") in _COUNTRIES else None
    tc = d.get("to_country") if d.get("to_country") in _COUNTRIES else None
    if not fc and not tc:
        return None  # LLM joyni topa olmadi — regexga qaytamiz
    kind = d.get("kind") if d.get("kind") in ("trip", "request") else "trip"
    try:
        kg = int(d["kg"]) if d.get("kg") is not None else None
    except (TypeError, ValueError):
        kg = None
    dt = d.get("date")
    if dt is not None:
        try:
            date.fromisoformat(str(dt))
        except ValueError:
            dt = None

    def s(v, n):
        return str(v)[:n] if v not in (None, "") else None

    return {
        "kind": kind,
        "from_city": s(d.get("from_city"), 40),
        "from_country": fc,
        "to_city": s(d.get("to_city"), 40),
        "to_country": tc,
        "date": dt,
        "kg": kg,
        "price": s(d.get("price"), 40),
        "contact": s(d.get("contact"), 60),
        "note": text.strip()[:500],
    }


def _llm_parse(text: str) -> dict | None:
    """Claude bilan ajratadi. Kalit yo'q / SDK yo'q / xato bo'lsa — None (regexga qaytamiz)."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
    except ImportError:
        return None
    model = os.environ.get("KARVAN_LLM_MODEL", "claude-opus-5-5")
    try:
        client = anthropic.Anthropic()
        resp = client.with_options(timeout=20.0).messages.create(
            model=model,
            max_tokens=500,
            output_config={"effort": "low"},
            system=_LLM_SYSTEM,
            messages=[{"role": "user", "content": text[:2000]}],
        )
        out = "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")
        m = re.search(r"\{.*\}", out, re.S)
        if not m:
            return None
        return _coerce(json.loads(m.group(0)), text)
    except Exception:
        return None


def parse_announcement(text: str, today: date | None = None) -> dict:
    """Avval LLM (ANTHROPIC_API_KEY bo'lsa), bo'lmasa yoki xato bo'lsa — regex zaxira."""
    today = today or date.today()
    result = _llm_parse(text)
    if result is not None:
        return result
    return _regex_parse(text, today)
