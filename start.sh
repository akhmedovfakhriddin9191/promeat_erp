#!/bin/bash
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR/backend"

PORT=${PORT:-8080}
PID_FILE="$DIR/server.pid"
LOG_FILE="$DIR/server.log"

if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
    echo "⚠️ Server allaqachon ishlab turibdi (PID: $(cat "$PID_FILE"), Port: $PORT)"
    exit 0
fi

# Eski band portlarni tozalash
fuser -k $PORT/tcp 2>/dev/null || true
sleep 0.5

# Bazani tekshirish / to'ldirish
python3 seed_data.py

# Fonda ishga tushirish
nohup python3 server.py --port $PORT > "$LOG_FILE" 2>&1 &
SERVER_PID=$!
echo $SERVER_PID > "$PID_FILE"

sleep 1.5

if kill -0 $SERVER_PID 2>/dev/null; then
    echo "✅ PROMEAT ERP serveri fonda muvaffaqiyatli ishga tushdi!"
    echo "📌 PID: $SERVER_PID"
    echo "🌐 Port: $PORT"
    echo "📄 Loglar: $LOG_FILE"
    echo "👉 Brauzerda: http://localhost:$PORT"
else
    echo "❌ Serverni ishga tushirishda xatolik yuz berdi. Loglar:"
    cat "$LOG_FILE"
    exit 1
fi
