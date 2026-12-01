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
from contextlib import closing
from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from parser import parse_announcement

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
    # owner_id ni oshkor qilmaymiz; faqat "mening e'lonim"mi degan bayroq
    for r in rows:
        oid = r.pop("owner_id", None)
        r["mine"] = user is not None and oid == user
    return rows


@app.post("/api/posts", status_code=201)
def create_post(p: PostIn, user: str | None = Depends(current_user)):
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
        return row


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


@app.post("/api/parse")
def parse(body: ParseIn):
    return parse_announcement(body.text)


# Frontend (PWA) fayllarini shu serverning o'zi beradi
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
