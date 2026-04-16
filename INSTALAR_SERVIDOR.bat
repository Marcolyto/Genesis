@echo off
title GENESIS - Instalador
color 0A
echo.
echo  ========================================================
echo   GENESIS - INSTALADOR
echo  ========================================================
echo.
pause >nul
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo  Python no encontrado. Descarga de https://python.org
    pause
    exit /b 0
)
python -m pip install fastapi uvicorn[standard] websockets aiohttp aiosqlite rich --quiet
netsh advfirewall firewall add rule name="GENESIS" dir=in action=allow protocol=TCP localport=8765 >nul 2>&1
echo.
echo  [OK] Instalacion completa.
echo  Abre LM Studio > Carga modelo > Developer > Start Server
echo  Luego doble click en INICIAR_SERVIDOR.bat
echo.
pause
