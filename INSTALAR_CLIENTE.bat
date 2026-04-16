@echo off
title GENESIS - Instalador Cliente
color 0E
echo.
echo  ========================================================
echo   GENESIS - INSTALADOR DEL CLIENTE
echo  ========================================================
echo.
pause >nul
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo  Python no encontrado. Descarga de https://python.org
    pause
    exit /b 0
)
python -m pip install websockets aiohttp aiosqlite rich --quiet
echo.
echo  [OK] Listo. Abre LM Studio, carga modelo, Start Server.
echo  Luego doble click en UNIRSE_AL_MUNDO.bat
echo.
pause
