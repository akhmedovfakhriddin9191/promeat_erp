#!/bin/bash
set -e

# PROMEAT ERP - Docker Ishga Tushirish Skripti (Ubuntu / Linux)

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "========================================================="
echo "      PROMEAT ERP - Docker Konteynerini Ishga Tushirish   "
echo "========================================================="

# 1. Kerakli doimiy papkalarni mavjudligini tekshirish
mkdir -p data exports imports backups

# 2. Docker buyrug'ini aniqlash (docker compose yoki docker-compose)
if docker compose version >/dev/null 2>&1; then
    DOCKER_COMPOSE="docker compose"
elif which docker-compose >/dev/null 2>&1; then
    DOCKER_COMPOSE="docker-compose"
else
    echo "❌ Xatolik: Docker Compose topilmadi!"
    echo "O'rnatish uchun: sudo apt-get install docker-compose-plugin"
    exit 1
fi

# 3. Docker ruxsatini tekshirish (kerak bo'lsa sudo orqali)
if ! docker ps >/dev/null 2>&1; then
    if sudo -n docker ps >/dev/null 2>&1 || sudo docker ps >/dev/null 2>&1; then
        DOCKER_COMPOSE="sudo $DOCKER_COMPOSE"
    else
        echo "❌ Xatolik: Docker xizmatiga ulanib bo'lmadi."
        echo "Docker ishlayotganini tekshiring: sudo systemctl status docker"
        exit 1
    fi
fi

# 4. Konteynerni qurish va fonda ishga tushirish
echo "📦 Konteyner tasviri (image) qurilmoqda va ishga tushirilmoqda..."
$DOCKER_COMPOSE up -d --build

echo ""
echo "✅ PROMEAT ERP konteyneri muvaffaqiyatli ishga tushdi!"
echo "---------------------------------------------------------"
echo "🌐 Veb dastur manzili: http://localhost:8080"
echo "🌐 Mahalliy tarmoqda:  http://$(hostname -I 2>/dev/null | awk '{print $1}' || echo '<SERVER_IP>'):8080"
echo "---------------------------------------------------------"
echo "📋 Loglarni ko'rish uchun:   ./docker-logs.sh"
echo "🛑 To'xtatish uchun:          ./docker-stop.sh"
echo "🔄 Qayta ishga tushirish:     ./docker-restart.sh"
echo "💾 Nusxa olish (Backup):     ./docker-backup.sh"
echo "========================================================="
