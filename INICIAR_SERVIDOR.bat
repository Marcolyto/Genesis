@echo off
title GENESIS - Mundo Activo
color 0B
echo.
echo  ========================================================
echo   GENESIS - INICIANDO MUNDO
echo  ========================================================
echo.
echo  Requisito: LM Studio abierto con modelo cargado
echo  y server local activo (Developer ^> Start Server)
echo.
cd /d "%~dp0server"
python run_server.py --port 8765 --public
echo.
echo  Servidor detenido.
pause
