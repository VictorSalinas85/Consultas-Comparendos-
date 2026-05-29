import os
import sys
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path

DIR = Path(__file__).parent.resolve()
APP_NAME = "SIMIT_Consultas"
PROJECT_DIST_ROOT = DIR / "dist"
PROJECT_DIST_DIR = PROJECT_DIST_ROOT / APP_NAME
TEMP_ROOT = Path(tempfile.gettempdir()) / "SIMIT_Consultas_build"
TEMP_WORK = TEMP_ROOT / "work"
TEMP_DIST = TEMP_ROOT / "dist"
TEMP_SPEC = TEMP_ROOT / "spec"


def paso(n, total, texto):
    print(f"\n  [{n}/{total}] {texto}...")


def cmd(args, error_msg, cwd=None):
    result = subprocess.run(args, cwd=str(cwd or DIR))
    if result.returncode != 0:
        print(f"\n  [ERROR] {error_msg}")
        sys.exit(1)


def intentar_taskkill(nombre_proceso: str):
    try:
        subprocess.run(
            ["taskkill", "/F", "/IM", nombre_proceso],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except Exception:
        pass


def forzar_borrado(func, ruta, exc_info):
    import stat
    try:
        os.chmod(ruta, stat.S_IWRITE)
        func(ruta)
    except Exception:
        pass


def borrar_si_existe(p: Path):
    if not p.exists():
        return
    if p.is_dir():
        shutil.rmtree(p, onerror=forzar_borrado)
    else:
        p.unlink(missing_ok=True)


def preparar_carpetas_temporales():
    TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    for p in (TEMP_WORK, TEMP_DIST, TEMP_SPEC):
        borrar_si_existe(p)
        p.mkdir(parents=True, exist_ok=True)


def crear_instaladores(dist: Path):
    instalar_bat = r'''@echo off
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
'''

    desinstalar_bat = r'''@echo off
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
'''

    instrucciones = """SIMIT Consultas — Instrucciones de instalacion

1. Ejecute Instalar_SIMIT.bat
2. El instalador copiara la app a:
   %LOCALAPPDATA%\\Programs\\SIMIT_Consultas
3. Creara un acceso directo en el escritorio
4. Si Google Chrome no esta instalado, intentara instalarlo con winget
5. Luego abra la app desde el acceso directo

Notas:
- No necesita instalar Python en el equipo destino
- Distribuya la carpeta completa generada
- Si winget no esta disponible, el instalador abrira la pagina de Chrome
"""

    (dist / "Instalar_SIMIT.bat").write_text(instalar_bat, encoding="utf-8")
    (dist / "Desinstalar_SIMIT.bat").write_text(desinstalar_bat, encoding="utf-8")
    (dist / "INSTRUCCIONES_INSTALACION.txt").write_text(instrucciones, encoding="utf-8")
    (dist / "Abrir_SIMIT.bat").write_text(
        "@echo off\ncd /d \"%~dp0\"\nstart \"\" \"%~dp0SIMIT_Consultas.exe\"\n",
        encoding="utf-8",
    )


def copiar_resultado_final(temp_app_dir: Path) -> Path:
    PROJECT_DIST_ROOT.mkdir(parents=True, exist_ok=True)

    try:
        if PROJECT_DIST_DIR.exists():
            shutil.rmtree(PROJECT_DIST_DIR, onerror=forzar_borrado)
        shutil.copytree(temp_app_dir, PROJECT_DIST_DIR)
        return PROJECT_DIST_DIR
    except Exception:
        marca = datetime.now().strftime("%Y%m%d_%H%M%S")
        alt = PROJECT_DIST_ROOT / f"{APP_NAME}_{marca}"
        if alt.exists():
            shutil.rmtree(alt, onerror=forzar_borrado)
        shutil.copytree(temp_app_dir, alt)
        return alt


def main():
    print()
    print("  =" * 30)
    print("  SIMIT Raider — Constructor de Aplicacion")
    print("  =" * 30)
    print()

    TOTAL = 7

    paso(1, TOTAL, "Instalando dependencias")
    cmd(
        [
            sys.executable, "-m", "pip", "install", "--quiet",
            "pillow", "pyinstaller", "selenium", "pandas",
            "openpyxl", "webdriver-manager",
        ],
        "No se pudieron instalar las dependencias",
    )
    print("     OK")

    paso(2, TOTAL, "Verificando archivos")
    for f in ["simit_app.py", "simit_consultas.py"]:
        if not (DIR / f).exists():
            print(f"  [ERROR] No se encontro: {f}")
            sys.exit(1)
    print("     OK")

    paso(3, TOTAL, "Cerrando procesos que bloquean archivos")
    for proc in ["SIMIT_Consultas.exe"]:
        intentar_taskkill(proc)
    time.sleep(2)
    print("     OK")

    paso(4, TOTAL, "Creando icono")
    if (DIR / "crear_icono.py").exists():
        subprocess.run([sys.executable, str(DIR / "crear_icono.py")], cwd=str(DIR))
    if (DIR / "simit.ico").exists():
        print("     simit.ico listo")
    else:
        print("     Icono no generado — se usara el predeterminado")

    paso(5, TOTAL, "Preparando construccion limpia")
    preparar_carpetas_temporales()
    # Intentar limpiar artefactos del proyecto sin fallar si estan bloqueados
    for ruta in [PROJECT_DIST_DIR, DIR / "build", DIR / f"{APP_NAME}.spec", DIR / "SIMIT_Consultas.spec"]:
        try:
            borrar_si_existe(Path(ruta))
        except Exception as e:
            print(f"     Advertencia al limpiar {ruta}: {e}")
            print("     Continuando de todas formas...")
    print("     OK")

    paso(6, TOTAL, "Construyendo ejecutable (puede tardar varios minutos)")
    print("     Por favor espera...\n")

    pyinstaller_args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onedir",
        "--name", APP_NAME,
        "--distpath", str(TEMP_DIST),
        "--workpath", str(TEMP_WORK),
        "--specpath", str(TEMP_SPEC),
        "--add-data", f"{DIR / 'simit_consultas.py'}{os.pathsep}.",
        "--hidden-import", "simit_consultas",
        "--hidden-import", "pandas",
        "--hidden-import", "openpyxl",
        "--hidden-import", "selenium",
        "--hidden-import", "selenium.webdriver.chrome.service",
        "--hidden-import", "webdriver_manager",
        "--hidden-import", "webdriver_manager.chrome",
        "--hidden-import", "tkinter",
        "--hidden-import", "tkinter.ttk",
        "--hidden-import", "tkinter.filedialog",
        "--hidden-import", "tkinter.messagebox",
        "--collect-all", "selenium",
        "--collect-all", "webdriver_manager",
        "--collect-all", "pandas",
        "--collect-all", "openpyxl",
    ]

    ico = DIR / "simit.ico"
    if ico.exists():
        pyinstaller_args += ["--icon", str(ico)]

    pyinstaller_args.append(str(DIR / "simit_app.py"))

    cmd(pyinstaller_args, "Fallo la construccion del ejecutable")
    print("\n     Ejecutable creado correctamente")

    paso(7, TOTAL, "Organizando archivos de salida")
    temp_app_dir = TEMP_DIST / APP_NAME
    if not temp_app_dir.exists():
        print("  [ERROR] PyInstaller no genero la carpeta esperada.")
        sys.exit(1)

    final_dir = copiar_resultado_final(temp_app_dir)

    if ico.exists():
        shutil.copy2(ico, final_dir / "simit.ico")

    crear_instaladores(final_dir)
    print("     OK")

    print()
    print("  " + "=" * 56)
    print("  CONSTRUCCION EXITOSA")
    print("  " + "=" * 56)
    print(f"  Carpeta de salida: {final_dir}")
    if final_dir != PROJECT_DIST_DIR:
        print("  Nota: la carpeta habitual estaba bloqueada, por eso se genero una carpeta con fecha.")
    print()
    print("  Para distribuir la app:")
    print("  1. Copia la carpeta completa generada")
    print("  2. En el PC destino ejecuta: Instalar_SIMIT.bat")
    print("  3. El instalador copiara la app y creara acceso directo")
    print("  4. Si falta Google Chrome, intentara instalarlo")
    print("  " + "=" * 56)
    print()

    try:
        os.startfile(str(final_dir))
    except Exception:
        pass


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        input("\n  Presiona Enter para cerrar...")
        sys.exit(e.code)
    except Exception as e:
        print(f"\n  [ERROR INESPERADO] {e}")
        import traceback
        traceback.print_exc()
        input("\n  Presiona Enter para cerrar...")
        sys.exit(1)

    input("\n  Proceso terminado. Presiona Enter para cerrar...")
