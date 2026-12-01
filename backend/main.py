"""
Karvan — backend (FastAPI + SQLite).

Ishga tushirish:
    pip install -r requirements.txt
    uvicorn main:app --reload
Keyin brauzerda: http://localhost:8000
"""
import os
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from parser import parse_announcement

# Deployda doimiy diskka yo'naltirish uchun KARVAN_DB env'dan o'qiladi (default: shu papka)
DB_PATH = Path(os.environ.get("KARVAN_DB") or (Path(__file__).parent / "karvan.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)  # disk papkasi bo'lmasa yaratadi
FRONTEND = Path(__file__).parent.parent / "frontend"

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
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )""")
        c.commit()


init_db()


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


@app.get("/api/posts")
def list_posts(kind: str | None = None, from_country: str | None = None,
               to_country: str | None = None):
    sql = "SELECT * FROM posts WHERE date >= ?"
    args: list = [date.today().isoformat()]
    for col, val in (("kind", kind), ("from_country", from_country), ("to_country", to_country)):
        if val:
            sql += f" AND {col} = ?"
            args.append(val)
    sql += " ORDER BY date ASC LIMIT 200"
    with closing(db()) as c:
        return [dict(r) for r in c.execute(sql, args)]


@app.post("/api/posts", status_code=201)
def create_post(p: PostIn):
    if p.date < date.today():
        raise HTTPException(400, "Sana o'tib ketgan")
    if p.from_country == p.to_country:
        raise HTTPException(400, "Qayerdan va qayerga bir xil davlat")
    with closing(db()) as c:
        cur = c.execute(
            """INSERT INTO posts (kind, from_city, from_country, to_city, to_country,
                                  date, kg, price, contact, note)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (p.kind, p.from_city, p.from_country, p.to_city, p.to_country,
             p.date.isoformat(), p.kg, p.price, p.contact, p.note))
        c.commit()
        row = c.execute("SELECT * FROM posts WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


@app.delete("/api/posts/{post_id}", status_code=204)
def delete_post(post_id: int):
    # MVP: hali login yo'q. Keyingi bosqichda faqat e'lon egasi o'chira oladi.
    with closing(db()) as c:
        c.execute("DELETE FROM posts WHERE id = ?", (post_id,))
        c.commit()


@app.post("/api/parse")
def parse(body: ParseIn):
    return parse_announcement(body.text)


# Frontend (PWA) fayllarini shu serverning o'zi beradi
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
