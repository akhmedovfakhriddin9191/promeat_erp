#!/bin/bash
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

echo "🔄 PROMEAT ERP konteyneri qayta ishga tushirilmoqda..."

DOCKER_COMPOSE="docker compose"
if ! docker compose version >/dev/null 2>&1 && which docker-compose >/dev/null 2>&1; then
    DOCKER_COMPOSE="docker-compose"
fi

if ! docker ps >/dev/null 2>&1; then
    DOCKER_COMPOSE="sudo $DOCKER_COMPOSE"
fi

$DOCKER_COMPOSE restart

echo "✅ Qayta ishga tushirildi! Loglarni ko'rish uchun: ./docker-logs.sh"
