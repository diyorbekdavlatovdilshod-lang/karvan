# Karvan — Docker image (FastAPI + statik PWA)
FROM python:3.12-slim

WORKDIR /app

# Avval faqat requirements — kesh samaradorligi uchun
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Kod va frontend
COPY backend/ backend/
COPY frontend/ frontend/

WORKDIR /app/backend

# SQLite faylni doimiy diskka yozish (platformada /data ni ulang)
ENV KARVAN_DB=/data/karvan.db

EXPOSE 8000

# PORT ni platforma beradi (Render/Railway), bo'lmasa 8000
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
