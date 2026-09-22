#!/bin/bash
set -e

echo "=========================================="
echo "🚀 PROMEAT ERP: GitHub orqali yangilash"
echo "=========================================="

# 1. Yangi kodni olish
echo "📥 1. GitHub dan yangi o'zgarishlar olinmoqda..."
git pull origin main || git pull origin master

# 2. Docker konteynerlarni qayta yig'ish va ishga tushirish
echo "📦 2. Docker konteynerlari qayta ishga tushirilmoqda..."
if command -v docker-compose &> /dev/null; then
    docker-compose down
    docker-compose up -d --build
else
    docker compose down
    docker compose up -d --build
fi

echo "=========================================="
echo "✅ Muvaffaqiyatli yangilandi!"
echo "=========================================="
docker compose ps 2>/dev/null || docker-compose ps
