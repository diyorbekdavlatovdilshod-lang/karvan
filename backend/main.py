"""
Karvan — backend (FastAPI + SQLite).

Ishga tushirish:
    pip install -r requirements.txt
    uvicorn main:app --reload
Keyin brauzerda: http://localhost:8000
"""
import hashlib
import hmac
import json
import os
import sqlite3
import time
import urllib.parse
import urllib.request
from contextlib import closing
from datetime import date
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from parser import parse_announcement

# Lokal ishda sozlamalarni .env dan yuklash (deployda platforma env beradi)
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent.parent / ".env")
except Exception:
    pass

# Deployda doimiy diskka yo'naltirish uchun KARVAN_DB env'dan o'qiladi (default: shu papka)
DB_PATH = Path(os.environ.get("KARVAN_DB") or (Path(__file__).parent / "karvan.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)  # disk papkasi bo'lmasa yaratadi
FRONTEND = Path(__file__).parent.parent / "frontend"

# Telegram login (ixtiyoriy). Ikkisi ham berilsa — login yoqiladi, o'chirish egaga bog'lanadi.
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
BOT_USERNAME = os.environ.get("TELEGRAM_BOT_USERNAME", "").lstrip("@")
LOGIN_ON = bool(BOT_TOKEN and BOT_USERNAME)

app = FastAPI(title="Karvan API")


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with closing(db()) as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL CHECK (kind IN ('trip','request')),
                from_city TEXT NOT NULL,
                from_country TEXT NOT NULL,
                to_city TEXT NOT NULL,
                to_country TEXT NOT NULL,
                date TEXT NOT NULL,
                kg INTEGER,
                price TEXT,
                contact TEXT NOT NULL,
                note TEXT,
                owner_id TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )""")
        # Eski bazaga owner_id ustunini qo'shish (migratsiya)
        cols = [r[1] for r in c.execute("PRAGMA table_info(posts)")]
        if "owner_id" not in cols:
            c.execute("ALTER TABLE posts ADD COLUMN owner_id TEXT")
        c.execute("""
            CREATE TABLE IF NOT EXISTS ratings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ratee_id TEXT NOT NULL,
                rater_id TEXT NOT NULL,
                stars INTEGER NOT NULL CHECK (stars BETWEEN 1 AND 5),
                comment TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(ratee_id, rater_id)
            )""")
        c.execute("""
            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                from_country TEXT NOT NULL,
                to_country TEXT NOT NULL,
                kind TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, from_country, to_country, kind)
            )""")
        c.commit()


init_db()


def verify_telegram(auth: dict) -> str | None:
    """Telegram Login Widget ma'lumotini HMAC bilan tekshiradi.
    To'g'ri va yangi bo'lsa — foydalanuvchi id (str), aks holda None."""
    if not BOT_TOKEN or not isinstance(auth, dict) or not auth.get("hash"):
        return None
    data = {k: v for k, v in auth.items() if k != "hash"}
    check = "\n".join(f"{k}={data[k]}" for k in sorted(data))
    secret = hashlib.sha256(BOT_TOKEN.encode()).digest()
    calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc, str(auth["hash"])):
        return None
    try:  # auth_date 1 kundan eski bo'lmasin
        if time.time() - int(auth.get("auth_date", 0)) > 86400:
            return None
    except (TypeError, ValueError):
        return None
    return str(auth.get("id")) if auth.get("id") is not None else None


def current_user(x_telegram_auth: str | None = Header(default=None)) -> str | None:
    """X-Telegram-Auth sarlavhasidagi JSON'ni tekshirib, user id qaytaradi."""
    if not x_telegram_auth:
        return None
    try:
        return verify_telegram(json.loads(x_telegram_auth))
    except Exception:
        return None


def send_telegram(chat_id: str, text: str):
    """Bot orqali shaxsiy xabar yuboradi (foydalanuvchi botni ishga tushirgan bo'lsa)."""
    if not BOT_TOKEN:
        return
    try:
        data = urllib.parse.urlencode({"chat_id": chat_id, "text": text,
                                       "disable_web_page_preview": "true"}).encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data=data)
        urllib.request.urlopen(req, timeout=10)
    except Exception:
        pass  # bloklangan yoki botni ishga tushirmagan — e'tiborsiz


def notify_matching(post: dict, exclude_user: str | None):
    """Yangi e'longa mos obunachilarga Telegram orqali xabar yuboradi."""
    with closing(db()) as c:
        subs = [r["user_id"] for r in c.execute(
            "SELECT user_id FROM subscriptions WHERE from_country=? AND to_country=? AND kind=?",
            (post["from_country"], post["to_country"], post["kind"]))]
    if not subs:
        return
    label = "yo'lovchi" if post["kind"] == "trip" else "yuk egasi"
    text = (f"🔔 Yangi e'lon ({label}): {post['from_city']} → {post['to_city']}, "
            f"{post['date']}. Karvan ilovasida ko'ring.")
    for uid in subs:
        if uid and uid != exclude_user:
            send_telegram(uid, text)


class PostIn(BaseModel):
    kind: str = Field(pattern="^(trip|request)$")
    from_city: str = Field(min_length=2, max_length=40)
    from_country: str = Field(pattern="^(KR|JP|UZ|TJ|KG|DE|IT|TR|SA|AE)$")
    to_city: str = Field(min_length=2, max_length=40)
    to_country: str = Field(pattern="^(KR|JP|UZ|TJ|KG|DE|IT|TR|SA|AE)$")
    date: date
    kg: int | None = Field(default=None, ge=0, le=100)
    price: str | None = Field(default=None, max_length=40)
    contact: str = Field(min_length=3, max_length=60)
    note: str | None = Field(default=None, max_length=500)


class ParseIn(BaseModel):
    text: str = Field(min_length=5, max_length=2000)


class RateIn(BaseModel):
    stars: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=300)


class SubIn(BaseModel):
    from_country: str = Field(pattern="^(KR|JP|UZ|TJ|KG|DE|IT|TR|SA|AE)$")
    to_country: str = Field(pattern="^(KR|JP|UZ|TJ|KG|DE|IT|TR|SA|AE)$")
    kind: str = Field(pattern="^(trip|request)$")


@app.get("/api/config")
def config():
    """Frontend uchun: login yoqilganmi va bot username."""
    return {"login": LOGIN_ON, "bot": BOT_USERNAME or None}


@app.get("/api/posts")
def list_posts(kind: str | None = None, from_country: str | None = None,
               to_country: str | None = None, user: str | None = Depends(current_user)):
    sql = "SELECT * FROM posts WHERE date >= ?"
    args: list = [date.today().isoformat()]
    for col, val in (("kind", kind), ("from_country", from_country), ("to_country", to_country)):
        if val:
            sql += f" AND {col} = ?"
            args.append(val)
    sql += " ORDER BY date ASC LIMIT 200"
    with closing(db()) as c:
        rows = [dict(r) for r in c.execute(sql, args)]
        # e'lon egalarining o'rtacha bahosi
        agg = {row["ratee_id"]: (row["a"], row["n"]) for row in
               c.execute("SELECT ratee_id, AVG(stars) a, COUNT(*) n FROM ratings GROUP BY ratee_id")}
        mine_r = {}
        if user:
            mine_r = {row["ratee_id"]: row["stars"] for row in
                      c.execute("SELECT ratee_id, stars FROM ratings WHERE rater_id = ?", (user,))}
    # owner_id ni oshkor qilmaymiz; faqat kerakli belgilarni qaytaramiz
    for r in rows:
        oid = r.pop("owner_id", None)
        r["mine"] = user is not None and oid == user
        a = agg.get(oid)
        r["rating"] = {"avg": round(a[0], 1), "count": a[1]} if a else {"avg": None, "count": 0}
        r["can_rate"] = LOGIN_ON and oid is not None and oid != user
        r["my_stars"] = mine_r.get(oid)
    return rows


@app.post("/api/posts", status_code=201)
def create_post(p: PostIn, bg: BackgroundTasks, user: str | None = Depends(current_user)):
    if p.date < date.today():
        raise HTTPException(400, "Sana o'tib ketgan")
    if p.from_country == p.to_country:
        raise HTTPException(400, "Qayerdan va qayerga bir xil davlat")
    with closing(db()) as c:
        cur = c.execute(
            """INSERT INTO posts (kind, from_city, from_country, to_city, to_country,
                                  date, kg, price, contact, note, owner_id)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (p.kind, p.from_city, p.from_country, p.to_city, p.to_country,
             p.date.isoformat(), p.kg, p.price, p.contact, p.note, user))
        c.commit()
        row = dict(c.execute("SELECT * FROM posts WHERE id = ?", (cur.lastrowid,)).fetchone())
        oid = row.pop("owner_id", None)
        row["mine"] = user is not None and oid == user
        bg.add_task(notify_matching,
                    {"from_country": p.from_country, "to_country": p.to_country, "kind": p.kind,
                     "from_city": p.from_city, "to_city": p.to_city, "date": p.date.isoformat()},
                    user)
        return row


@app.get("/api/subscribe")
def list_subs(user: str | None = Depends(current_user)):
    if not user:
        return []
    with closing(db()) as c:
        return [dict(r) for r in c.execute(
            "SELECT from_country, to_country, kind FROM subscriptions WHERE user_id = ?", (user,))]


@app.post("/api/subscribe", status_code=204)
def subscribe(s: SubIn, user: str | None = Depends(current_user)):
    if not LOGIN_ON:
        raise HTTPException(400, "Obuna uchun login yoqilishi kerak")
    if user is None:
        raise HTTPException(401, "Kirish kerak")
    with closing(db()) as c:
        c.execute("""INSERT OR IGNORE INTO subscriptions (user_id, from_country, to_country, kind)
                     VALUES (?,?,?,?)""", (user, s.from_country, s.to_country, s.kind))
        c.commit()


@app.delete("/api/subscribe", status_code=204)
def unsubscribe(s: SubIn, user: str | None = Depends(current_user)):
    if user is None:
        raise HTTPException(401, "Kirish kerak")
    with closing(db()) as c:
        c.execute("DELETE FROM subscriptions WHERE user_id=? AND from_country=? AND to_country=? AND kind=?",
                  (user, s.from_country, s.to_country, s.kind))
        c.commit()


@app.delete("/api/posts/{post_id}", status_code=204)
def delete_post(post_id: int, user: str | None = Depends(current_user)):
    with closing(db()) as c:
        row = c.execute("SELECT owner_id FROM posts WHERE id = ?", (post_id,)).fetchone()
        if row is None:
            return  # yo'q e'lon — 204 (idempotent)
        if LOGIN_ON:  # login yoqilgan bo'lsa — faqat egasi
            if user is None:
                raise HTTPException(401, "Kirish kerak")
            if row["owner_id"] is None or row["owner_id"] != user:
                raise HTTPException(403, "Faqat e'lon egasi o'chira oladi")
        c.execute("DELETE FROM posts WHERE id = ?", (post_id,))
        c.commit()


@app.post("/api/posts/{post_id}/rate", status_code=204)
def rate_post(post_id: int, body: RateIn, user: str | None = Depends(current_user)):
    if not LOGIN_ON:
        raise HTTPException(400, "Baho berish uchun login yoqilishi kerak")
    if user is None:
        raise HTTPException(401, "Kirish kerak")
    with closing(db()) as c:
        row = c.execute("SELECT owner_id FROM posts WHERE id = ?", (post_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "E'lon topilmadi")
        ratee = row["owner_id"]
        if ratee is None:
            raise HTTPException(400, "E'lon egasi aniqlanmagan")
        if ratee == user:
            raise HTTPException(400, "O'zingizga baho bera olmaysiz")
        # Har juftlik (ratee+rater) uchun bitta baho — bo'lsa yangilanadi
        c.execute(
            """INSERT INTO ratings (ratee_id, rater_id, stars, comment, created_at)
               VALUES (?,?,?,?,CURRENT_TIMESTAMP)
               ON CONFLICT(ratee_id, rater_id)
               DO UPDATE SET stars=excluded.stars, comment=excluded.comment, created_at=CURRENT_TIMESTAMP""",
            (ratee, user, body.stars, body.comment))
        c.commit()


@app.post("/api/parse")
def parse(body: ParseIn):
    return parse_announcement(body.text)


# Frontend (PWA) fayllarini shu serverning o'zi beradi
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
