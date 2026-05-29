@echo off
chcp 65001 > nul
setlocal

set "APPNAME=SIMIT Consultas"
set "SRC=%~dp0"
set "DEST=%LOCALAPPDATA%\Programs\SIMIT_Consultas"
set "EXE=%DEST%\SIMIT_Consultas.exe"
set "DESKTOP=%USERPROFILE%\Desktop\SIMIT Consultas.lnk"

echo.
echo ==========================================
echo   Instalador de %APPNAME%
echo ==========================================
echo.

echo Copiando archivos a:
echo   %DEST%
echo.

if exist "%DEST%" rmdir /s /q "%DEST%"
mkdir "%DEST%"
xcopy "%SRC%*" "%DEST%\" /E /I /Y > nul

if not exist "%EXE%" (
    echo [ERROR] No se encontro SIMIT_Consultas.exe despues de copiar.
    pause
    exit /b 1
)

echo Creando acceso directo en el escritorio...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -COM WScript.Shell).CreateShortcut('%DESKTOP%');$s.TargetPath='%EXE%';$s.WorkingDirectory='%DEST%';$s.IconLocation='%EXE%,0';$s.Save()" > nul 2>&1

echo Verificando Google Chrome...
where chrome > nul 2>&1
if errorlevel 1 (
    echo.
    echo Google Chrome no esta instalado o no esta en PATH.
    echo.
    echo Intentando instalar con winget...
    winget install -e --id Google.Chrome --accept-source-agreements --accept-package-agreements
    if errorlevel 1 (
        echo.
        echo No se pudo instalar Chrome automaticamente.
        echo Instala Google Chrome y luego abre la app.
        start https://www.google.com/chrome/
    )
)

echo.
echo Instalacion finalizada.
echo.
echo La app quedo en:
echo   %DEST%
echo.
echo Ya puedes abrirla desde el acceso directo del escritorio.
pause
endlocal
