#!/bin/bash
# PROMEAT ERP 2.0 ishga tushirish skripti

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR/backend"

echo "========================================================="
echo "    PROMEAT ERP 2.0 - GO'SHT VA KOLBASA ZAVODI TIZIMI    "
echo "========================================================="

# 1. Bazani initsializatsiya qilish va dastlabki ma'lumotlarni tekshirish
python3 seed_data.py

# 2. Serverni ishga tushirish
PORT=${PORT:-8080}
echo ""
echo "🔄 Eski jarayonlar tozalanmoqda (port: $PORT)..."
fuser -k $PORT/tcp 2>/dev/null || true
sleep 0.5

echo "🚀 Server ishga tushmoqda..."
echo "👉 Brauzerda oching: http://localhost:$PORT"
echo "To'xtatish uchun: Ctrl + C"
echo "========================================================="

python3 server.py --port $PORT

