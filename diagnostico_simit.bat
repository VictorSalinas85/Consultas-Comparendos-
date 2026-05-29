@echo off
chcp 65001 > nul
title SIMIT — Diagnostico del Sistema

echo.
echo  =====================================================
echo       SIMIT Raider - Diagnostico del Sistema
echo   Ejecuta esto si la app no funciona en un PC nuevo
echo  =====================================================
echo.

cd /d "%~dp0"

echo  [1] Verificando Python...
python --version 2>nul
if errorlevel 1 (
    echo      ERROR: Python NO encontrado
    echo      Solucion: instala Python desde https://www.python.org
    echo                marca "Add Python to PATH" al instalar
) else (
    echo      OK
)

echo.
echo  [2] Verificando dependencias Python...
python -c "import selenium; print('     selenium:', selenium.__version__)" 2>nul || echo      FALTA: selenium
python -c "import pandas; print('     pandas:', pandas.__version__)" 2>nul || echo      FALTA: pandas
python -c "import openpyxl; print('     openpyxl: OK')" 2>nul || echo      FALTA: openpyxl
python -c "import webdriver_manager; print('     webdriver-manager: OK')" 2>nul || echo      FALTA: webdriver-manager

echo.
echo  [3] Verificando Google Chrome...
reg query "HKCU\Software\Google\Chrome\BLBeacon" /v version 2>nul | find "version" || (
    reg query "HKLM\SOFTWARE\Google\Chrome\BLBeacon" /v version 2>nul | find "version" || (
        echo      ADVERTENCIA: Chrome no detectado en el registro
        echo      Instala Chrome desde https://www.google.com/chrome/
    )
)

echo.
echo  [4] Instalando/actualizando todo lo necesario...
python -m pip install --upgrade selenium pandas openpyxl webdriver-manager pillow
echo      Hecho.

echo.
echo  [5] Probando Chrome headless (puede tardar 20s)...
python -c "
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
try:
    from webdriver_manager.chrome import ChromeDriverManager
    from selenium.webdriver.chrome.service import Service
    opts = Options()
    opts.add_argument('--headless=new')
    opts.add_argument('--no-sandbox')
    opts.add_argument('--disable-gpu')
    opts.add_argument('--window-size=1920,1080')
    opts.add_argument('--disable-blink-features=AutomationControlled')
    svc = Service(ChromeDriverManager().install())
    d = webdriver.Chrome(service=svc, options=opts)
    d.set_page_load_timeout(20)
    d.get('https://www.google.com')
    print('     Chrome headless OK - titulo:', d.title[:40])
    d.quit()
except Exception as e:
    print('     ERROR:', str(e)[:200])
    print('     Solucion: verifica que Chrome este instalado y actualizado')
"

echo.
echo  [6] Probando conexion al SIMIT...
python -c "
import urllib.request
try:
    r = urllib.request.urlopen('https://www.fcm.org.co/simit/', timeout=10)
    print('     Conexion OK - Status:', r.status)
except Exception as e:
    print('     ERROR de conexion:', str(e))
    print('     Verifica internet o si un firewall bloquea el sitio')
"

echo.
echo  [7] Verificando archivos de la app...
if exist "%~dp0simit_app.py"       (echo      simit_app.py: OK) else (echo      FALTA: simit_app.py)
if exist "%~dp0simit_consultas.py" (echo      simit_consultas.py: OK) else (echo      FALTA: simit_consultas.py)
if exist "%~dp0simit.ico"          (echo      simit.ico: OK) else (echo      simit.ico: opcional)

echo.
echo  [8] Probando importacion del motor...
python -c "
import sys
sys.path.insert(0, r'%~dp0'[:-1])
try:
    import simit_consultas as m
    print('     Motor OK')
    print('     Headless:', m.CFG.headless)
    print('     URL:', m.CFG.home_url)
except Exception as e:
    print('     ERROR:', str(e)[:200])
"

echo.
echo  =====================================================
echo   Diagnostico completado - comparte estos resultados
echo   si necesitas soporte tecnico
echo  =====================================================
echo.
pause
