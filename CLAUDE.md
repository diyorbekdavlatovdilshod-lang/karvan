# Karvan

Koreya, Yaponiya, Turkiya, Germaniya, Italiya, Saudiya Arabistoni va BAA bilan
O'zbekiston, Tojikiston, Qirg'iziston o'rtasida uchayotgan yo'lovchilarni yuk
jo'natmoqchi bo'lgan odamlar bilan bog'laydigan bepul PWA ilova.

## Tuzilma

```
karvan/
├── backend/
│   ├── main.py          # FastAPI: /api/posts (ro'yxat, qo'shish, o'chirish), /api/parse
│   ├── parser.py        # E'lon matnini ajratuvchi (hozir regex, keyin LLM)
│   └── requirements.txt
├── frontend/            # PWA — telefonga "ilova" sifatida o'rnatiladi
│   ├── index.html       # butun interfeys (HTML + CSS + JS), tarjimalar, demo parser
│   ├── manifest.json    # ilova nomi, rangi, ikonkasi
│   ├── sw.js            # service worker (oflayn kesh)
│   └── icon.svg
├── CLAUDE.md
└── README.md
```

Texnologiyalar: frontend — PWA (vanilla HTML/CSS/JS, freymvorksiz), backend —
Python FastAPI + SQLite. Ilova 7 tilda ishlaydi: `uz, ru, en, ar, ko, ja, tg`.

Qo'llab-quvvatlanadigan davlat kodlari: `KR, JP, UZ, TJ, KG, DE, IT, TR, SA, AE`.

## Ishga tushirish buyruqlari

Virtual muhitni bir marta yaratish va kutubxonalarni o'rnatish (Windows / PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Serverni ishga tushirish (ildiz papkadan):

```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Keyin brauzerda: http://localhost:8000 — API hujjatlari: http://localhost:8000/docs

Server frontend fayllarini ham o'zi beradi (`StaticFiles` orqali `/` ga ulangan),
shuning uchun alohida frontend server kerak emas.

## Arxitektura va qanday ishlaydi

- **Ma'lumotlar bazasi**: SQLite, `backend/karvan.db` (ilk so'rovda avtomatik
  yaratiladi, `init_db()` orqali). Git'ga tushmaydi (`.gitignore` da `*.db`).
- **Server/Demo rejim**: frontend ishga tushganda `api/posts` ni tekshiradi.
  Server topilsa — "Server" rejimi (API orqali ishlaydi). Topilmasa — "Demo"
  rejimi: ma'lumotlar `localStorage` da (`karvan_posts_v2`) saqlanadi, boshida
  `SEED` namuna e'lonlari ko'rinadi.
- **Endpointlar** (`backend/main.py`):
  - `GET  /api/posts` — faqat kelajakdagi e'lonlar; `kind`, `from_country`,
    `to_country` bo'yicha filtr; sana bo'yicha tartib, limit 200.
  - `POST /api/posts` — yangi e'lon (Pydantic validatsiyasi; o'tgan sana va
    bir xil davlat rad etiladi).
  - `DELETE /api/posts/{id}` — o'chirish. Login yoqilgan bo'lsa (quyida), faqat
    e'lon egasi o'chira oladi (401/403), aks holda ochiq.
  - `POST /api/parse` — erkin matnni (Telegram e'loni) tuzilgan ma'lumotga aylantiradi.
  - `GET  /api/config` — frontend uchun: login yoqilganmi va bot username.
  - `POST /api/posts/{id}/rate` — e'lon egasiga baho (1–5 yulduz + izoh). Login shart;
    o'ziga baho bera olmaydi; har juftlik (ega+baholovchi) uchun bitta baho (yangilanadi).
  - `GET/POST/DELETE /api/subscribe` — yo'nalishga obuna (from_country, to_country, kind).
    Login shart. Yangi mos e'lon chiqsa, bot obunachiga xabar yuboradi (bildirishnoma).

### Reyting

`ratings` jadvali: `ratee_id` (baholanuvchi), `rater_id` (baholovchi), `stars` (1–5),
`comment`, `UNIQUE(ratee_id, rater_id)`. Baho e'lon **id** orqali beriladi — server
e'lon egasini (`owner_id`) aniqlab, uni `ratee` qiladi (egani oshkor qilmaslik uchun).
`/api/posts` har e'longa egasining `rating` (avg, count), `can_rate` va `my_stars` ni
qo'shadi. Reyting login yoqilganda ishlaydi.

## Telegram login (ixtiyoriy)

Env'da `TELEGRAM_BOT_TOKEN` va `TELEGRAM_BOT_USERNAME` berilsa — login yoqiladi
(`LOGIN_ON`). Oqim:
- Frontend `/api/config` ni o'qib, login yoqilgan bo'lsa Telegram Login Widget'ni
  ko'rsatadi (e'lon berish sahifasida).
- Kirgach, foydalanuvchi ma'lumoti `localStorage` (`karvan_tg`) da saqlanadi va
  har bir yozish/o'chirish so'rovida `X-Telegram-Auth` sarlavhasida yuboriladi.
- Backend `verify_telegram()` HMAC-SHA256 bilan imzoni tekshiradi (bot token kaliti).
  To'g'ri bo'lsa `posts.owner_id` ga Telegram user id yoziladi.
- `/api/posts` javobида `owner_id` oshkor qilinmaydi; o'rniga `mine` bayrog'i
  qaytadi (frontend shunga qarab o'chirish tugmasini ko'rsatadi).
- Login **o'chiq** bo'lsa (token berilmagan) — eski MVP xatti-harakati: o'chirish ochiq.

Lokal sinash: bot domenini @BotFather'da bog'lamasangiz, widget "Username invalid"
deydi — bu normal; haqiqiy bot bilan tugma chiqadi. Lokalда sozlamalar `main.py`
tomonidan `.env` dan o'qiladi (`python-dotenv`); `.env` git'ga tushmaydi.

## Bildirishnomalar

`subscriptions` jadvali: `user_id` (Telegram id = chat_id), `from_country`,
`to_country`, `kind`, `UNIQUE(...)`. Foydalanuvchi filtrда 🔔 tugма bilan joriy
yo'nalish+tabга obuna bo'ladi. Yangi e'lon berilganда `create_post` **fon vazifasi**
(`BackgroundTasks`) orqали `notify_matching` ishga tushadi: mos obunachilarga
`send_telegram()` (Telegram Bot API `sendMessage`) bilan xabar yuboradi. Foydalanuvchi
avval botni ishga tushirgan bo'lishi kerak (aks holда yuborish jim o'tadi).

## Loyiha qoidalari (MUHIM)

1. **Tarjimalar** — `frontend/index.html` ichidagi `T` obyektida turadi. Yangi
   matn qo'shsangiz, uni **7 tilning hammasiga** (`uz, ru, en, ar, ko, ja, tg`)
   qo'shing, aks holda `uz` ga qaytadi (fallback). Til nomlari `LANGS` da,
   davlat nomlari `COUNTRY_UZ` / `COUNTRY_TG` da.

2. **Parser bir xil mantiqda** — regex mantig'i ikki joyda bor va bir xil natija
   berishi kerak:
   - `backend/parser.py` — `_regex_parse()` (zaxira; Server rejimi uchun, Python).
   - `frontend/index.html` — `parseLocal()` (Demo rejimi uchun, JavaScript).
   Regexlarни (joy/shahar, oy nomlari, narx/kg/kontakt, trip/request so'zlari)
   o'zgartirsangiz, **ikkala joyни ham mos ravishda yangilang**. Chiqish formati
   (`kind, from_city, from_country, to_city, to_country, date, kg, price,
   contact, note`) hamma joyda bir xil.

   **LLM qatlami:** `parse_announcement()` avval `_llm_parse()` ni sinaydi —
   `ANTHROPIC_API_KEY` berilgan bo'lsa Claude bilan ajratadi (`anthropic` SDK,
   `KARVAN_LLM_MODEL`, default `claude-opus-5-5`). Kalit yo'q yoki xato bo'lsa
   `_regex_parse` ga qaytadi. LLM — faqat serverда; regex esa barqaror zaxira va
   `parseLocal` bilan mos bo'lib qoladi.

3. **Shahar kodlari** — `index.html` dagi `CODES` obyektida (chipta uslubidagi
   kartada ko'rsatiladi). Yangi shahar qo'shsangiz, parserlarga (`PLACES`) va
   kerak bo'lsa `CODES` ga ham qo'shing.

4. **Yangi davlat qo'shish** — bir nechta joyni birga yangilash kerak:
   `main.py` dagi Pydantic `pattern` (`PostIn`), `index.html` dagi
   `COUNTRY_LIST` + `COUNTRY_UZ` (+ `COUNTRY_TG`) + `COUNTRY_COLOR` (kartadagi
   rangli nishoncha uchun alohida rang), va ikkala parserdagi `PLACES`.

5. **Freymvork yo'q** — frontend sof vanilla. Qurish (build) bosqichi yo'q;
   `index.html` ni to'g'ridan-to'g'ri tahrirlanadi.

## Keyingi qadamlar (rejada)

Deploy (Render/Railway + PostgreSQL), Telegram Login, `parse_announcement` ni
LLM ga almashtirish (regex zaxira bo'lib qoladi), reyting, bildirishnomalar.
Batafsil: [README.md](README.md).
