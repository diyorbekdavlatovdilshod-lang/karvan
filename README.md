# Karvan — MVP (PWA + FastAPI)

Koreya/Yaponiya ↔ O'zbekiston, Tojikiston, Qirg'iziston yo'nalishida uchayotgan
yo'lovchilar va yuk egalarini bog'laydigan bepul ilova.

## Tuzilma

```
karvan/
├── backend/
│   ├── main.py          # FastAPI: /api/posts (ro'yxat, qo'shish, o'chirish), /api/parse
│   ├── parser.py        # Telegram e'lonini ajratuvchi (hozir regex, keyin AI)
│   └── requirements.txt
└── frontend/            # PWA — telefonga "ilova" sifatida o'rnatiladi
    ├── index.html       # butun interfeys (HTML + CSS + JS)
    ├── manifest.json    # ilova nomi, rangi, ikonkasi
    ├── sw.js            # service worker (oflayn kesh)
    └── icon.svg
```

## Ishga tushirish

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

Brauzerda http://localhost:8000 ni oching. API hujjatlari: http://localhost:8000/docs

Frontend server topmasa, o'zi **Demo** rejimga o'tadi va ma'lumotlarni
brauzer xotirasida saqlaydi. Server topilsa, yuqorida **Server** yozuvi chiqadi.

## Telefonda sinash

PWA o'rnatish uchun HTTPS kerak. Tez yo'li — kompyuterda serverni ishga tushirib,
`ngrok http 8000` yoki `cloudflared tunnel --url http://localhost:8000` bilan
vaqtinchalik HTTPS havola olish. Telefonda ochib, "Bosh ekranga qo'shish" ni bosing.

## Deploy (internetga chiqarish)

Loyiha Docker bilan ishlaydi — `Dockerfile`, `render.yaml`, `Procfile` tayyor.
Server statik frontend'ni ham o'zi beradi, shuning uchun bitta xizmat yetarli.

**Render.com (eng oson):**
1. Kodni GitHub'ga joylang (`git push`).
2. Render'da **New → Blueprint** → shu repozitoriyni tanlang. `render.yaml` o'zi topiladi.
3. Deploy tugagach, `https://<nom>.onrender.com` havolasi beriladi — telefonda ochib
   PWA sifatida o'rnatasiz (HTTPS tayyor).

**Railway / Fly.io:** `Dockerfile` ni ishlatadi. `PORT` ni platforma beradi; SQLite
faylni saqlash uchun doimiy disk (volume) ulab, `KARVAN_DB` ni o'sha papkaga
yo'naltiring (masalan `/data/karvan.db`).

**Muhim — ma'lumotlar saqlanishi:** SQLite fayl doimiy diskda turishi kerak, aks
holda har deployda e'lonlar o'chadi. Render'ning bepul rejasida disk yo'q, shuning
uchun jiddiy foydalanish uchun keyingi qadam — **PostgreSQL** ga o'tish (Supabase).

Sozlamalar `.env.example` da; haqiqiy qiymatlar `.env` da (git'ga tushmaydi).

## Telegram login (ixtiyoriy)

Yoqilsa, foydalanuvchi Telegram orqali kiradi va e'lonni **faqat egasi** o'chira oladi.

1. Telegram'da **@BotFather** ga yozib, `/newbot` bilan bot yarating — token olasiz.
2. BotFather'da `/setdomain` → ilova domenini bog'lang (masalan `karvan.onrender.com`).
   Login Widget faqat bog'langan domenda ishlaydi (lokalda "Username invalid" chiqadi).
3. Serverда env sozlang:
   - `TELEGRAM_BOT_TOKEN` — BotFather bergan token
   - `TELEGRAM_BOT_USERNAME` — bot username (masalan `karvan_bot`)
4. Ikkisi ham berilsa login o'zi yoqiladi; bo'sh qoldirilsa — login o'chiq (hamma o'chira oladi).

Texnik tafsilot: [CLAUDE.md](CLAUDE.md#telegram-login-ixtiyoriy).

## Keyingi qadamlar

1. **Deploy**: backend'ni Render/Railway/Fly.io'ga, SQLite o'rniga PostgreSQL (Supabase).
2. **Login**: Telegram Login Widget — foydalanuvchi Telegram orqali kiradi,
   kontakt avtomatik olinadi, faqat e'lon egasi o'chira oladi.
3. **AI parser**: `parser.py` dagi `parse_announcement` ni LLM chaqiruviga almashtirish
   (kirish/chiqish formati o'zgarmaydi), regex esa zaxira bo'lib qoladi.
4. ~~**Reyting**~~: ✅ qo'shildi — kirgan foydalanuvchi e'lon egasiga 1–5 yulduz + izoh
   qo'yadi, kartada o'rtacha baho ko'rinadi (login yoqilganda).
5. ~~**Moslashtirish/bildirishnoma**~~: ✅ qo'shildi — foydalanuvchi yo'nalishga obuna
   bo'ladi (🔔), yangi mos e'lon chiqsa bot Telegram orqali xabar beradi.
6. **Til**: rus, tojik, qirg'iz tillari.
