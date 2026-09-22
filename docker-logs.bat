@echo off
chcp 65001 >nul
title PROMEAT ERP - Jonli Loglar
cls
echo =====================================================================
echo                PROMEAT ERP - JONLI LOGLAR (Chiqish uchun Ctrl+C)
echo =====================================================================
echo.
docker compose logs -f --tail=100
