@echo off
title GENESIS - Unirse al Mundo
color 0D
echo.
echo  ========================================================
echo   GENESIS - UNIRSE AL MUNDO
echo  ========================================================
echo.
echo  LM Studio debe estar abierto con modelo cargado.
echo.
set /p SERVER_IP="  IP del servidor (localhost si es tu PC): "
if "%SERVER_IP%"=="" set SERVER_IP=localhost
set /p CIV_NAME="  Nombre de tu civilizacion: "
if "%CIV_NAME%"=="" set CIV_NAME=Civilizacion_%RANDOM%
echo.
cd /d "%~dp0client"
python join_world.py --server ws://%SERVER_IP%:8765/ws --name "%CIV_NAME%" --engine lmstudio
echo.
pause
