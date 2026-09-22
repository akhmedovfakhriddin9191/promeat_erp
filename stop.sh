#!/bin/bash
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
PID_FILE="$DIR/server.pid"
PORT=${PORT:-8080}

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if kill -0 $PID 2>/dev/null; then
        kill $PID
        echo "🛑 Server to'xtatildi (PID: $PID)"
    else
        echo "⚠️ Server jarayoni topilmadi."
    fi
    rm -f "$PID_FILE"
fi

fuser -k $PORT/tcp 2>/dev/null || true
echo "✅ Port $PORT tozalandi."
