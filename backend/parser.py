"""
E'lon matnini (Telegram/WhatsApp'dan nusxalangan) tuzilgan ma'lumotga aylantiradi.

Hozircha bu qoidalarga (regex) asoslangan parser. Keyingi bosqichda uni
LLM (masalan, Claude yoki boshqa model) bilan almashtirish mumkin:
`parse_announcement` funksiyasining kirish va chiqishi o'zgarmaydi.
"""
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


def parse_announcement(text: str, today: date | None = None) -> dict:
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
