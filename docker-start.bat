@echo off
chcp 65001 >nul
title PROMEAT ERP - Docker Desktop Ishga Tushirish
cls
echo =====================================================================
echo           PROMEAT ERP - WINDOWS DOCKER DESKTOP ISHGA TUSHIRISH
echo =====================================================================
echo.

echo [1/3] Docker Desktop holati tekshirilmoqda...
docker info >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [XATOLIK] Docker Desktop ishlamayapti yoki o'rnatilmagan!
    echo Iltimos, Windowsda Docker Desktop dasturini ishga tushiring va qayta urinib ko'ring.
    echo.
    pause
    exit /b 1
)

echo [2/3] Konteyner qurilmoqda va ishga tushirilmoqda (docker compose)...
docker compose up -d --build

if %ERRORLEVEL% EQU 0 (
    echo.
    echo =====================================================================
    echo [MUVAFFAQIN] PROMEAT ERP muvaffaqiyatli ishga tushdi!
    echo.
    echo Brauzer manzili:   http://localhost:8080
    echo Boshqaruvchi login: irgashev.a
    echo Parol:             admin123
    echo =====================================================================
    echo.
    echo [3/3] Brauzerda ochilmoqda...
    timeout /t 2 >nul
    start http://localhost:8080
) else (
    echo.
    echo [XATOLIK] Konteynerni ishga tushirishda xatolik yuz berdi.
    echo Tafsilotlar uchun 'docker-logs.bat' faylini oching.
)

echo.
pause
