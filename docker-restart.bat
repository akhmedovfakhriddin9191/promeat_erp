@echo off
chcp 65001 >nul
title PROMEAT ERP - Qayta Ishga Tushirish
cls
echo =====================================================================
echo                PROMEAT ERP - QAYTA ISHGA TUSHIRISH
echo =====================================================================
echo.
docker compose restart
echo.
echo [MUVAFFAQIN] Qayta ishga tushirildi: http://localhost:8080
echo.
pause
