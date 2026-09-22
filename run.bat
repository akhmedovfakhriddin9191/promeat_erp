@echo off
chcp 65001 >nul
title PROMEAT ERP Server (Windows Python)
cls
echo =========================================================
echo          PROMEAT ERP - WEB SERVER (WINDOWS PYTHON)
echo =========================================================
echo.
pip install -r requirements.txt >nul 2>&1
echo Boshlang'ich ma'lumotlar tekshirilmoqda...
python backend\seed_data.py
echo.
echo Server ishga tushmoqda: http://localhost:8080
start http://localhost:8080
python backend\server.py --port 8080
pause
