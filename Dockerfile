FROM python:3.12-slim

# Tizim paketlari va vaqt mintaqasi (Toshkent vaqti)
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Asia/Tashkent \
    PORT=8080

WORKDIR /app

# Tizim utilitalari (vaqt mintaqasi va healthcheck uchun)
RUN apt-get update && apt-get install -y --no-install-recommends \
    tzdata \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# Bog'liqliklarni o'rnatish
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Doimiy saqlanadigan kataloglar
RUN mkdir -p /app/data /app/exports /app/imports /app/backend /app/frontend

# Loyiha fayllarini ko'chirish (.dockerignore ortiqcha fayllarni chetlab o'tadi)
COPY backend/ /app/backend/
COPY frontend/ /app/frontend/
COPY data/ /app/data/

# Port
EXPOSE 8080

# Tizim holatini avtomatik tekshirish (Healthcheck)
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/api/system/sync-status', timeout=3)" || exit 1

# Ishga tushirish
CMD ["python3", "backend/server.py", "--port", "8080"]
