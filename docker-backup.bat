@echo off
chcp 65001 >nul
title PROMEAT ERP - Baza Zaxira Nusxasi (Backup)
cls
echo =====================================================================
echo            PROMEAT ERP - MA'LUMOTLAR BAZASINI ZAXIRALASH
echo =====================================================================
echo.
if not exist "backups" mkdir backups

for /f "tokens=2 delims==" %%I in ('wmic os get localdatetime /value') do set dt=%%I
set TIMESTAMP=%dt:~0,4%-%dt:~4,2%-%dt:~6,2%_%dt:~8,2%-%dt:~10,2%-%dt:~12,2%

copy "data\erp.db" "backups\erp_backup_%TIMESTAMP%.db" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo [MUVAFFAQIN] Zaxira fayli yaratildi: backups\erp_backup_%TIMESTAMP%.db
) else (
    echo [OGOHLANTIRISH] 'data\erp.db' fayli topilmadi yoki nusxalab bo'lmadi.
)
echo.
pause
