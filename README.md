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

## Keyingi qadamlar

1. **Deploy**: backend'ni Render/Railway/Fly.io'ga, SQLite o'rniga PostgreSQL (Supabase).
2. **Login**: Telegram Login Widget — foydalanuvchi Telegram orqali kiradi,
   kontakt avtomatik olinadi, faqat e'lon egasi o'chira oladi.
3. **AI parser**: `parser.py` dagi `parse_announcement` ni LLM chaqiruviga almashtirish
   (kirish/chiqish formati o'zgarmaydi), regex esa zaxira bo'lib qoladi.
4. **Reyting**: yetkazishdan keyin ikki tomon bir-biriga baho qo'yadi.
5. **Moslashtirish**: yangi so'rov tushsa, mos yo'lovchilarga bildirishnoma (Telegram bot orqali).
6. **Til**: rus, tojik, qirg'iz tillari.
