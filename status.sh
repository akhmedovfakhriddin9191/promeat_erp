#!/bin/bash
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
PID_FILE="$DIR/server.pid"
PORT=${PORT:-8080}

if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
    echo "🟢 PROMEAT ERP serveri ISHLAMOQDA (PID: $(cat "$PID_FILE"), Port: $PORT)"
    python3 -c "
import urllib.request
try:
    with urllib.request.urlopen('http://127.0.0.1:$PORT/') as r:
        print('HTTP Status:', r.status, 'OK')
except Exception as e:
    print('HTTP Xatolik:', e)
"
else
    echo "🔴 PROMEAT ERP serveri TO'XTATILGAN"
fi
