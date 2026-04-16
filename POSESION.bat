@echo off
title GENESIS - Modo Posesion
color 0C

echo.
echo  ========================================================
echo   GENESIS - MODO POSESION
echo.
echo   Toma el control de un individuo y conversa
echo   con los habitantes del mundo.
echo  ========================================================
echo.

cd /d "%~dp0client"
python possession_mode.py

pause
