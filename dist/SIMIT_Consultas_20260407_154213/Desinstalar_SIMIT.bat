@echo off
chcp 65001 > nul
setlocal

set "DEST=%LOCALAPPDATA%\Programs\SIMIT_Consultas"
set "DESKTOP=%USERPROFILE%\Desktop\SIMIT Consultas.lnk"

echo.
echo ==========================================
echo   Desinstalador de SIMIT Consultas
echo ==========================================
echo.

if exist "%DESKTOP%" del /f /q "%DESKTOP%" > nul 2>&1
if exist "%DEST%" rmdir /s /q "%DEST%"

echo Aplicacion eliminada.
pause
endlocal
