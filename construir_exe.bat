@echo off
chcp 65001 > nul
title SIMIT — Constructor de Aplicacion

echo.
echo  ==========================================
echo     SIMIT Raider - Constructor de App
echo  ==========================================
echo.

:: ── Verificar Python ──────────────────────────────────────────────
python --version > nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python no encontrado.
    echo.
    echo  Solucion:
    echo    1. Descarga Python: https://www.python.org/downloads/
    echo    2. Marca "Add Python to PATH" al instalar
    echo    3. Reinicia el PC y vuelve a ejecutar este archivo
    echo.
    pause
    exit /b 1
)

:: ── Verificar archivos requeridos ─────────────────────────────────
if not exist "%~dp0simit_app.py" (
    echo  [ERROR] No se encontro simit_app.py
    echo  Asegurate de que todos los archivos esten en la misma carpeta.
    pause
    exit /b 1
)
if not exist "%~dp0simit_consultas.py" (
    echo  [ERROR] No se encontro simit_consultas.py
    pause
    exit /b 1
)
if not exist "%~dp0build.py" (
    echo  [ERROR] No se encontro build.py
    pause
    exit /b 1
)

:: ── Lanzar el constructor Python ──────────────────────────────────
cd /d "%~dp0"
python build.py

exit /b 0
