"""
╔══════════════════════════════════════════════════════════════════╗
║           SIMIT - Automatización de Consultas                   ║
║           Versión mejorada con logging, reintentos y robustez   ║
╚══════════════════════════════════════════════════════════════════╝

Requisitos:
    pip install selenium pandas openpyxl

Uso:
    1. Ajusta la sección CONFIG con tu ruta y preferencias.
    2. Crea el archivo entrada.xlsx con una columna "valor" con las cédulas.
    3. Ejecuta: python simit_consultas.py
"""

from __future__ import annotations

import logging
import re
import shutil
import tempfile
import time
import random
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Dict, Generator, List, Optional, Tuple

import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import Select, WebDriverWait
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)

# ════════════════════════════════════════════════════════════
#  CONFIGURACIÓN  ─ edita solo esta sección
# ════════════════════════════════════════════════════════════

@dataclass
class Config:
    base_path: Path = Path(
        r"C:\Users\USUARIO\OneDrive - INSTELEC S.A.S\001 VEHICULOS\MANTENIMIENTO\Consultas"
    )
    entrada_xlsx: Path = field(init=False)
    hoja_preferida: str = "consultas"
    columna_preferida: str = "valor"
    max_registros: int = 500
    espera_min: float = 0.3
    espera_max: float = 0.8
    headless: bool = True   # ← True = Chrome corre en segundo plano (sin ventana)
    home_url: str = "https://www.fcm.org.co/simit/#/estado-cuenta"
    timeout_descarga: int = 30
    timeout_resultado: int = 20
    max_reintentos: int = 3
    pausa_entre_reintentos: float = 5.0

    def __post_init__(self) -> None:
        self.entrada_xlsx = self.base_path / "entrada.xlsx"
        marca = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.carpeta_salida = self.base_path / f"resultado_simit_{marca}"
        self.carpeta_paz_y_salvo = self.carpeta_salida / "paz_y_salvo"
        self.carpeta_estado_cuenta = self.carpeta_salida / "estado_cuenta"
        self.salida_xlsx = self.carpeta_salida / f"resumen_simit_{marca}.xlsx"


CFG = Config()

# ════════════════════════════════════════════════════════════
#  LOGGING
# ════════════════════════════════════════════════════════════

def configurar_logging() -> logging.Logger:
    """Configura el logger con salida a consola y archivo."""
    logger = logging.getLogger("simit")
    logger.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )

    # Consola
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    return logger


log = configurar_logging()


def agregar_log_archivo() -> None:
    """Agrega handler de archivo una vez que la carpeta de salida exista."""
    ruta = CFG.carpeta_salida / "simit_run.log"
    fh = logging.FileHandler(ruta, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(
        logging.Formatter("%(asctime)s  %(levelname)-8s  %(message)s", datefmt="%H:%M:%S")
    )
    logging.getLogger("simit").addHandler(fh)


# ════════════════════════════════════════════════════════════
#  DECORADORES
# ════════════════════════════════════════════════════════════

def con_reintentos(max_intentos: int = 3, pausa: float = 5.0, excepciones=(Exception,)):
    """Decorador que reintenta una función ante excepciones."""
    def decorador(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for intento in range(1, max_intentos + 1):
                try:
                    return func(*args, **kwargs)
                except excepciones as exc:
                    if intento == max_intentos:
                        raise
                    log.warning(
                        "Intento %d/%d falló en '%s': %s — reintentando en %.1fs",
                        intento, max_intentos, func.__name__, exc, pausa,
                    )
                    time.sleep(pausa)
        return wrapper
    return decorador


# ════════════════════════════════════════════════════════════
#  UTILIDADES
# ════════════════════════════════════════════════════════════

def crear_carpetas() -> None:
    """Crea la estructura de directorios de salida."""
    for carpeta in (CFG.carpeta_salida, CFG.carpeta_paz_y_salvo, CFG.carpeta_estado_cuenta):
        carpeta.mkdir(parents=True, exist_ok=True)
    agregar_log_archivo()
    log.debug("Carpetas creadas en: %s", CFG.carpeta_salida)


def normalizar_texto(s: str) -> str:
    """Convierte a minúsculas, elimina tildes y espacios extremos."""
    return (
        str(s).lower().strip()
        .replace("á", "a").replace("é", "e").replace("í", "i")
        .replace("ó", "o").replace("ú", "u").replace("\n", " ")
    )


def limpiar_numero_pesos(texto: Optional[str]) -> int:
    """Extrae el valor entero de un string de moneda colombiana."""
    if texto is None:
        return 0
    digits = re.sub(r"[^\d]", "", str(texto))
    return int(digits) if digits else 0


def sanitizar_nombre_archivo(texto: str) -> str:
    """Elimina caracteres inválidos para nombres de archivo."""
    texto = str(texto).strip()
    texto = re.sub(r'[<>:"/\\|?*]+', "_", texto)
    texto = re.sub(r"\s+", "_", texto)
    return texto or "archivo"


def pausa_aleatoria() -> None:
    """Espera un tiempo aleatorio entre peticiones para no sobrecargar el servidor."""
    t = random.uniform(CFG.espera_min, CFG.espera_max)
    time.sleep(t)


def esperar_archivo_descargado(carpeta: Path, archivos_antes: set, timeout: int = 80) -> Path:
    """Bloquea hasta que aparezca un nuevo archivo descargado en la carpeta."""
    inicio = time.time()
    while time.time() - inicio < timeout:
        actuales = set(carpeta.iterdir())
        nuevos = [p for p in (actuales - archivos_antes) if p.is_file()]
        if nuevos and not list(carpeta.glob("*.crdownload")):
            nuevos.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            return nuevos[0]
        time.sleep(0.3)
    raise TimeoutException(f"Sin descarga detectada tras {timeout}s en {carpeta}")


def renombrar_si_necesario(archivo: Path, base: str) -> Path:
    """Renombra el archivo descargado con un nombre descriptivo."""
    destino = archivo.with_name(f"{base}{archivo.suffix or '.pdf'}")
    contador = 1
    while destino.exists() and destino.resolve() != archivo.resolve():
        destino = archivo.with_name(f"{base}_{contador}{archivo.suffix or '.pdf'}")
        contador += 1
    if archivo.resolve() != destino.resolve():
        archivo.rename(destino)
    return destino


# ── webdriver-manager (descarga ChromeDriver automáticamente) ────────────────
try:
    from webdriver_manager.chrome import ChromeDriverManager
    from selenium.webdriver.chrome.service import Service as ChromeService
    _WDM = True
except ImportError:
    _WDM = False


# ════════════════════════════════════════════════════════════
#  DRIVER (SELENIUM)
# ════════════════════════════════════════════════════════════

def iniciar_driver() -> webdriver.Chrome:
    """
    Inicia Chrome con user-agent real y flags anti-detección completos.
    Funciona en PC nuevo sin configuración manual.
    """
    options = webdriver.ChromeOptions()

    if CFG.headless:
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1920,1080")

    # ── Flags esenciales ──────────────────────────────────────────
    for arg in (
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--log-level=3",
        "--disable-blink-features=AutomationControlled",
        "--disable-extensions",
        "--disable-popup-blocking",
        "--ignore-certificate-errors",
    ):
        options.add_argument(arg)

    # ── User-agent REAL — clave para que SIMIT no bloquee headless ──
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )

    # ── Anti-detección ─────────────────────────────────────────────
    options.add_experimental_option(
        "excludeSwitches", ["enable-logging", "enable-automation"]
    )
    options.add_experimental_option("useAutomationExtension", False)

    # ── Preferencias de descarga ───────────────────────────────────
    options.add_experimental_option("prefs", {
        "download.default_directory": str(CFG.carpeta_paz_y_salvo),
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "plugins.always_open_pdf_externally": True,
        "profile.default_content_settings.popups": 0,
        "safebrowsing.enabled": True,
    })

    driver = None

    # ── Intento 1: webdriver-manager ──────────────────────────────
    if _WDM:
        try:
            log.info("Descargando/verificando ChromeDriver...")
            service = ChromeService(ChromeDriverManager().install())
            driver  = webdriver.Chrome(service=service, options=options)
            log.info("ChromeDriver iniciado con webdriver-manager.")
        except Exception as e:
            log.warning("webdriver-manager falló: %s — intentando PATH...", e)

    # ── Intento 2: ChromeDriver desde PATH ────────────────────────
    if driver is None:
        try:
            driver = webdriver.Chrome(options=options)
            log.info("ChromeDriver iniciado desde PATH.")
        except Exception as e:
            msg = str(e).lower()
            if "chrome" in msg or "executable" in msg or "not found" in msg:
                raise RuntimeError(
                    "Google Chrome no está instalado en este PC.\n\n"
                    "Instálalo desde: https://www.google.com/intl/es/chrome/\n"
                    "Luego vuelve a intentarlo."
                ) from e
            elif "chromedriver" in msg:
                raise RuntimeError(
                    "No se pudo descargar ChromeDriver.\n\n"
                    "Verifica tu conexión a internet e intenta de nuevo."
                ) from e
            else:
                raise RuntimeError(
                    f"Error al iniciar Chrome:\n{e}\n\n"
                    "Asegúrate de que Google Chrome esté instalado."
                ) from e

    # ── Eliminar firma navigator.webdriver ────────────────────────
    try:
        driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', "
            "{get: () => undefined})"
        )
    except Exception:
        pass

    return driver



def set_carpeta_descarga(driver: webdriver.Chrome, carpeta: Path) -> None:
    """Cambia la carpeta de descarga en caliente vía CDP."""
    driver.execute_cdp_cmd(
        "Page.setDownloadBehavior",
        {"behavior": "allow", "downloadPath": str(carpeta)},
    )


@contextmanager
def driver_session() -> Generator[webdriver.Chrome, None, None]:
    """Context manager que garantiza el cierre del driver."""
    driver = iniciar_driver()
    try:
        yield driver
    finally:
        try:
            driver.quit()
            log.debug("Driver cerrado correctamente.")
        except Exception:
            pass


# ════════════════════════════════════════════════════════════
#  MANEJO DE PÁGINA / POPUPS
# ════════════════════════════════════════════════════════════

_XPATHS_CLOSE = [
    "//button[contains(@class,'close')]",
    "//span[contains(@class,'close')]",
    "//*[normalize-space()='×']",
    "//*[normalize-space()='x']",
    "//button[@aria-label='Close']",
    "//button[@aria-label='Cerrar']",
    "//*[contains(text(),'Cerrar')]",
]

_XPATHS_MODAL_CLOSE = [
    "//div[@role='dialog']//*[self::button or self::span][normalize-space()='×']",
    "//div[@role='dialog']//*[@aria-label='Close']",
    "//*[contains(@class,'modal')]//*[self::button or self::span][normalize-space()='×']",
]

_SCRIPT_LIMPIAR_OVERLAYS = """
const molesto = ['Acuerdo de pago 100% virtual','¿Qué bueno tenerte','Haz clic sobre mí'];
document.querySelectorAll('div,section,aside').forEach(el => {
    const st = window.getComputedStyle(el);
    const txt = (el.innerText || '').trim();
    const esOverlay = st.position === 'fixed' && parseInt(st.zIndex || '0') >= 1000;
    if (esOverlay && molesto.some(t => txt.includes(t))) el.remove();
});
"""


def _click_visibles(driver: webdriver.Chrome, xpaths: List[str]) -> None:
    for xp in xpaths:
        for el in driver.find_elements(By.XPATH, xp):
            try:
                if el.is_displayed():
                    driver.execute_script("arguments[0].click();", el)
                    time.sleep(0.1)
            except Exception:
                pass


def cerrar_popups(driver: webdriver.Chrome) -> None:
    _click_visibles(driver, _XPATHS_CLOSE)
    try:
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
    except Exception:
        pass


def cerrar_modal_visible(driver: webdriver.Chrome) -> None:
    _click_visibles(driver, _XPATHS_MODAL_CLOSE)


def limpiar_overlays(driver: webdriver.Chrome) -> None:
    try:
        driver.execute_script(_SCRIPT_LIMPIAR_OVERLAYS)
    except Exception:
        pass


def esperar_render(driver: webdriver.Chrome, timeout: int = 40) -> None:
    wait = WebDriverWait(driver, timeout)
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
    wait.until(lambda d: len(d.find_elements(By.TAG_NAME, "input")) > 0)
    # Sin sleep fijo — la condición ya garantiza que la página está lista


def abrir_pagina(driver: webdriver.Chrome) -> None:
    driver.get(CFG.home_url)
    esperar_render(driver, timeout=50)
    cerrar_popups(driver)
    limpiar_overlays(driver)


# ════════════════════════════════════════════════════════════
#  BÚSQUEDA
# ════════════════════════════════════════════════════════════

def obtener_input_consulta(driver: webdriver.Chrome):
    """Detecta el campo principal de búsqueda heurísticamente."""
    candidatos = driver.find_elements(
        By.XPATH,
        "//input[not(@type) or @type='text' or @type='search' or @type='number']",
    )
    visibles: List[Tuple] = []
    for el in candidatos:
        try:
            if el.is_displayed() and el.is_enabled() and el.size["width"] >= 250:
                loc = el.location
                visibles.append((loc["y"], -el.size["width"], el))
        except Exception:
            pass
    if not visibles:
        raise NoSuchElementException("No se encontró el campo principal de búsqueda.")
    visibles.sort(key=lambda x: (x[0], x[1]))
    return visibles[0][2]


def hacer_busqueda(driver: webdriver.Chrome, query: str) -> None:
    """Escribe la consulta y presiona buscar."""
    cerrar_popups(driver)
    limpiar_overlays(driver)
    _esperar_loader(driver)
    inp = obtener_input_consulta(driver)
    try:
        inp.click()
    except Exception:
        try:
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", inp)
            driver.execute_script("arguments[0].click();", inp)
        except Exception:
            _esperar_loader(driver)
            cerrar_modal_visible(driver)
            driver.execute_script("arguments[0].click();", inp)
    time.sleep(0.05)
    inp.send_keys(Keys.CONTROL, "a")
    inp.send_keys(Keys.BACKSPACE)
    time.sleep(0.05)
    inp.send_keys(str(query))
    time.sleep(0.1)

    # Intenta hacer clic en el botón de buscar más cercano
    loc_inp = inp.location
    size_inp = inp.size
    botones = driver.find_elements(By.XPATH, "//button | //a[@role='button']")
    candidatos = []
    for b in botones:
        try:
            if b.is_displayed() and b.is_enabled():
                lb = b.location
                sb = b.size
                if (
                    abs(lb["y"] - loc_inp["y"]) < 120
                    and lb["x"] > loc_inp["x"] + size_inp["width"] - 150
                    and sb["width"] >= 30
                    and sb["height"] >= 30
                ):
                    candidatos.append((lb["x"], b))
        except Exception:
            pass

    if candidatos:
        candidatos.sort(key=lambda x: x[0])
        driver.execute_script("arguments[0].click();", candidatos[0][1])
    else:
        inp.send_keys(Keys.ENTER)


_PATRONES_RESULTADO = [
    "Comparendos:", "Multas:", "Acuerdos de pago:",
    "Guardar paz y salvo", "Descargar paz y salvo", "Guardar estado",
    "No tienes comparendos",
    "No tienes comparendos ni multas",
    "Acuerdos de pago", "Comparendos y Multas",
    "Descargar paz y salvo",
]

# Frases que indican "sin registros"
_FRASES_SIN_REGISTROS = [
    "No tienes comparendos ni multas",
    "No tienes comparendos",
]


def _body_text(driver: webdriver.Chrome) -> str:
    try:
        return driver.find_element(By.TAG_NAME, "body").text
    except Exception:
        return ""


def _esperar_loader(driver: webdriver.Chrome, timeout: int = 12) -> None:
    """Espera a que el loader desaparezca si esta visible."""
    try:
        wait = WebDriverWait(driver, timeout)
        wait.until(
            lambda d: not d.find_elements(By.ID, "loader")
            or not d.find_element(By.ID, "loader").is_displayed()
        )
    except Exception:
        pass


def _input_value(driver: webdriver.Chrome) -> str:
    try:
        return obtener_input_consulta(driver).get_attribute("value") or ""
    except Exception:
        return ""


def _pagina_cargada(driver: webdriver.Chrome, query: str) -> bool:
    """True si la página ya mostró el resultado (con o sin registros)."""
    body  = _body_text(driver)
    inp   = _input_value(driver)
    query_up = str(query).upper()

    # La query debe estar en algún lado (body o input)
    tiene_query = (query_up in body.upper() or query_up in inp.upper())

    # Algún patrón de resultado visible
    tiene_patron = any(p.lower() in body.lower() for p in _PATRONES_RESULTADO)

    # Caso especial: "sin registros" ya visible aunque query no aparezca en body
    # (ocurre con placas en headless)
    sin_registros = any(f in body for f in _FRASES_SIN_REGISTROS)

    return (tiene_query and tiene_patron) or sin_registros


def esperar_resultado(driver: webdriver.Chrome, query: str) -> str:
    """
    Espera el resultado con dos fases:
    - Fase 1 (rápida, 8s): polling cada 0.5s buscando 'sin registros'
    - Fase 2 (normal): espera el resultado completo hasta timeout_resultado
    Retorna 'sin_registros' u 'ok'.
    """
    # ── Fase 1: detección rápida de "sin registros" ───────────────
    # Las placas sin deuda responden en 2-4 segundos en headless
    inicio = time.time()
    while time.time() - inicio < 8:
        cerrar_popups(driver)
        limpiar_overlays(driver)
        body = _body_text(driver)
        if any(f in body for f in _FRASES_SIN_REGISTROS):
            log.info("  ↷ Sin registros detectado rápidamente para '%s'.", query)
            return "sin_registros"
        if _pagina_cargada(driver, query):
            break
        time.sleep(0.2)

    # ── Fase 2: espera estándar si no se detectó en fase 1 ────────
    if not _pagina_cargada(driver, query):
        try:
            wait = WebDriverWait(driver, CFG.timeout_resultado)
            wait.until(lambda d: _pagina_cargada(d, query))
        except TimeoutException:
            # Último intento: revisar si hay sin registros
            body = _body_text(driver)
            if any(f in body for f in _FRASES_SIN_REGISTROS):
                log.warning("Timeout con 'sin registros' para '%s'.", query)
                return "sin_registros"
            raise

    body = _body_text(driver)
    if any(f in body for f in _FRASES_SIN_REGISTROS):
        return "sin_registros"
    return "ok"


# ════════════════════════════════════════════════════════════
#  EXTRACCIÓN DE DATOS
# ════════════════════════════════════════════════════════════

def extraer_resumen(driver: webdriver.Chrome) -> Dict:
    """Extrae el resumen numérico de la página de resultados."""
    body = driver.find_element(By.TAG_NAME, "body").text

    def find_int(pattern: str) -> int:
        m = re.search(pattern, body, re.IGNORECASE)
        return int(m.group(1)) if m else 0

    total = 0
    m_total = re.search(r"Total:\s*\$\s*([\d\.\,]+)", body, re.IGNORECASE)
    if m_total:
        total = limpiar_numero_pesos(m_total.group(1))

    cedula = None
    m_ced = re.search(r"C[eé]dula:\s*([A-Z0-9]+)", body, re.IGNORECASE)
    if m_ced:
        cedula = m_ced.group(1)

    nombre = None
    lineas = [x.strip() for x in body.splitlines() if x.strip()]
    for i, ln in enumerate(lineas):
        if ln.lower() == "resumen" and i + 1 < len(lineas):
            sig = lineas[i + 1]
            if not any(k in sig.lower() for k in ("comparendos:", "cédula:", "cedula:")):
                nombre = sig
            break

    sin = any(f in body for f in _FRASES_SIN_REGISTROS)

    return {
        "comparendos": find_int(r"Comparendos:\s*(\d+)"),
        "multas": find_int(r"Multas:\s*(\d+)"),
        "acuerdos_pago": find_int(r"Acuerdos\s*de\s*pago:\s*(\d+)"),
        "total_pesos": total,
        "sin_registros": sin,
        "cedula_consultada": cedula,
        "nombre_mascarado": nombre,
    }


def _texto_celdas(fila) -> List[str]:
    return [c.text.strip() for c in fila.find_elements(By.XPATH, "./td")]


def _seccion_por_titulo(driver: webdriver.Chrome, titulo: str):
    """Retorna un contenedor cercano al titulo de seccion si existe."""
    try:
        nodes = driver.find_elements(
            By.XPATH,
            f"//*[contains(normalize-space(.), '{titulo}')]/ancestor::*[self::section or self::div][1]",
        )
        return nodes[0] if nodes else None
    except Exception:
        return None


def _tabla_principal(driver: webdriver.Chrome, titulo: str):
    """Retorna la tabla principal asociada a un titulo de seccion."""
    try:
        nodes = driver.find_elements(
            By.XPATH,
            f"//*[contains(normalize-space(.), '{titulo}')]/following::table[1]",
        )
        return nodes[0] if nodes else None
    except Exception:
        return None


def _paginacion_container(driver: webdriver.Chrome, titulo: str, tabla=None):
    """Busca el contenedor de paginacion dentro de una seccion."""
    scope = None
    if tabla is not None:
        try:
            scope = tabla.find_element(By.XPATH, "./ancestor::*[self::section or self::div][1]")
        except Exception:
            scope = None
    if scope is None:
        scope = _seccion_por_titulo(driver, titulo)
    root = scope or driver
    try:
        nodes = root.find_elements(
            By.XPATH,
            ".//*[contains(normalize-space(.), 'Anterior') or contains(normalize-space(.), 'Siguiente')]"
            "[ancestor::*[self::ul or self::nav or self::div]]/ancestor::*[self::ul or self::nav or self::div][1]",
        )
        if nodes:
            return nodes[0]
    except Exception:
        pass

    try:
        nodes = driver.find_elements(
            By.XPATH,
            "//*[contains(normalize-space(.), 'Anterior') or contains(normalize-space(.), 'Siguiente')]"
            "[ancestor::*[self::ul or self::nav or self::div]]/ancestor::*[self::ul or self::nav or self::div][1]",
        )
        return nodes[0] if nodes else None
    except Exception:
        return None


def _paginas_disponibles(container) -> List[str]:
    """Retorna lista de numeros de pagina visibles."""
    paginas: List[str] = []
    try:
        for el in container.find_elements(By.XPATH, ".//a|.//button"):
            txt = (el.text or "").strip()
            if txt.isdigit():
                paginas.append(txt)
    except Exception:
        pass
    # mantener orden y sin duplicados
    vistos = set()
    ordenadas = []
    for p in paginas:
        if p not in vistos:
            vistos.add(p)
            ordenadas.append(p)
    return ordenadas


def _ir_pagina_num(driver: webdriver.Chrome, container, numero: str) -> bool:
    try:
        btns = container.find_elements(
            By.XPATH,
            f".//a[normalize-space(text())='{numero}'] | .//button[normalize-space(text())='{numero}']",
        )
        if not btns:
            return False
        btn = btns[0]
        if _esta_deshabilitado(btn):
            return False
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
        driver.execute_script("arguments[0].click();", btn)
        return True
    except Exception:
        return False


def _pagina_activa(container) -> str:
    """Intenta identificar el numero de pagina activo."""
    try:
        active = container.find_elements(
            By.XPATH,
            ".//*[contains(@class,'active') or @aria-current='page']",
        )
        if active:
            return active[0].text.strip()
    except Exception:
        pass
    return ""


def _primer_fila_texto(driver: webdriver.Chrome) -> str:
    try:
        fila = driver.find_elements(By.XPATH, "//table//tr[td]")
        return fila[0].text.strip() if fila else ""
    except Exception:
        return ""


def _tabla_hash(tabla) -> str:
    try:
        filas = tabla.find_elements(By.XPATH, ".//tr[td]")
        textos = [f.text.strip() for f in filas[:8]]
        return "||".join(textos)
    except Exception:
        return ""


def _clave_fila(driver: webdriver.Chrome) -> str:
    try:
        fila = driver.find_elements(By.XPATH, "//table//tr[td]")
        if not fila:
            return ""
        celdas = [c.text.strip() for c in fila[0].find_elements(By.XPATH, "./td")]
        return " | ".join(celdas[:3])
    except Exception:
        return ""


def _boton_siguiente(container):
    try:
        btns = container.find_elements(
            By.XPATH,
            ".//a[contains(normalize-space(.), 'Siguiente')] | .//button[contains(normalize-space(.), 'Siguiente')]",
        )
        return btns[0] if btns else None
    except Exception:
        return None


def _esta_deshabilitado(el) -> bool:
    try:
        if el.get_attribute("disabled"):
            return True
        cls = (el.get_attribute("class") or "").lower()
        return "disabled" in cls
    except Exception:
        return True


def _ajustar_mostrar_maximo(driver: webdriver.Chrome, titulo: str) -> None:
    """Intenta ajustar el selector de 'Mostrar' al maximo para reducir paginas."""
    scope = _seccion_por_titulo(driver, titulo)
    root = scope or driver
    try:
        selects = root.find_elements(By.TAG_NAME, "select")
        for sel in selects:
            try:
                if not sel.is_displayed() or not sel.is_enabled():
                    continue
                opt_vals = []
                for opt in sel.find_elements(By.TAG_NAME, "option"):
                    txt = opt.text.strip()
                    if txt.isdigit():
                        opt_vals.append(int(txt))
                if not opt_vals:
                    continue
                max_val = max(opt_vals)
                Select(sel).select_by_visible_text(str(max_val))
                time.sleep(0.3)
                return
            except Exception:
                continue
    except Exception:
        pass


def _iterar_paginas(driver: webdriver.Chrome, titulo: str, extraer_pagina_cb):
    """Itera paginacion si existe y acumula resultados."""
    registros: List[Dict] = []
    paginas_visitadas = set()
    rangos_visitados = set()

    _ajustar_mostrar_maximo(driver, titulo)

    for _ in range(80):
        tabla = _tabla_principal(driver, titulo)
        cont = _paginacion_container(driver, titulo, tabla=tabla)
        registros.extend(extraer_pagina_cb())
        if not cont:
            break

        paginas = _paginas_disponibles(cont)
        if paginas:
            rango_key = "-".join(paginas)
            if rango_key in rangos_visitados:
                break
            rangos_visitados.add(rango_key)

            for p in paginas:
                if p in paginas_visitadas:
                    continue
                prev_key = _tabla_hash(tabla) if tabla is not None else ""
                if not _ir_pagina_num(driver, cont, p):
                    continue
                try:
                    wait = WebDriverWait(driver, 12)
                    wait.until(
                        lambda d: (
                            _tabla_hash(_tabla_principal(d, titulo))
                            or _clave_fila(d)
                            or _primer_fila_texto(d)
                        ) != prev_key
                    )
                except Exception:
                    pass
                cerrar_popups(driver)
                limpiar_overlays(driver)
                tabla = _tabla_principal(driver, titulo)
                registros.extend(extraer_pagina_cb())
                paginas_visitadas.add(p)

            btn_next = _boton_siguiente(cont)
            if btn_next and not _esta_deshabilitado(btn_next):
                try:
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn_next)
                    driver.execute_script("arguments[0].click();", btn_next)
                    time.sleep(0.4)
                    cerrar_popups(driver)
                    limpiar_overlays(driver)
                    continue
                except Exception:
                    break
            break

        btn_next = _boton_siguiente(cont)
        if not btn_next or _esta_deshabilitado(btn_next):
            break
        prev_key = _tabla_hash(tabla) if tabla is not None else ""
        try:
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn_next)
            driver.execute_script("arguments[0].click();", btn_next)
            wait = WebDriverWait(driver, 12)
            wait.until(
                lambda d: (
                    _tabla_hash(_tabla_principal(d, titulo))
                    or _clave_fila(d)
                    or _primer_fila_texto(d)
                ) != prev_key
            )
        except Exception:
            break
        cerrar_popups(driver)
        limpiar_overlays(driver)

    return registros


def _extraer_comparendos_multas_pagina(driver: webdriver.Chrome, query: str) -> List[Dict]:
    registros: List[Dict] = []
    xpaths = [
        "//*[contains(normalize-space(.), 'Comparendos y Multas')]/following::table[1]//tr[td]",
        "//table//tr[td]",
    ]
    for xp in xpaths:
        for fila in driver.find_elements(By.XPATH, xp):
            try:
                celdas = _texto_celdas(fila)
                if len(celdas) < 8 or not celdas[0]:
                    continue
                if "Número acuerdo" in celdas[0]:
                    continue
                if not any(k in celdas[0].lower() for k in ("comparendo", "multa")):
                    continue
                registros.append(_parsear_comparendo(celdas[:8], query))
            except Exception:
                continue
        if registros:
            break
    return registros


def extraer_comparendos_multas(driver: webdriver.Chrome, query: str) -> List[Dict]:
    """Extrae la tabla de comparendos y multas (todas las paginas)."""
    body = driver.find_element(By.TAG_NAME, "body").text
    if "Comparendos y Multas" not in body:
        return []

    registros = _iterar_paginas(
        driver,
        titulo="Comparendos y Multas",
        extraer_pagina_cb=lambda: _extraer_comparendos_multas_pagina(driver, query),
    )

    m_total = re.search(r"Total\s*\(\d+\):\s*\$\s*([\d\.\,]+)", body, re.IGNORECASE)
    total_footer = limpiar_numero_pesos(m_total.group(1)) if m_total else 0

    vistos: set = set()
    unicos: List[Dict] = []
    for r in registros:
        r["total_comparendos_multas_footer"] = total_footer
        clave = (r["consulta"], r["numero_registro"], r["tipo_registro"], r["placa"], r["valor_a_pagar"])
        if clave not in vistos:
            vistos.add(clave)
            unicos.append(r)
    return unicos


def _parsear_comparendo(celdas: List[str], query: str) -> Dict:
    tipo_raw = celdas[0]
    lineas = [x.strip() for x in str(tipo_raw).splitlines() if x.strip()]
    numero = lineas[0] if lineas else tipo_raw.strip()

    tipo_registro = None
    for ln in lineas[1:]:
        l = ln.lower()
        if "comparendo" in l:
            tipo_registro = "Comparendo"
            break
        if "multa" in l:
            tipo_registro = "Multa"
            break

    m_fecha = re.search(
        r"(Fecha imposici[oó]n|Fecha resoluci[oó]n|Fecha coactivo)\s*:\s*(\d{2}/\d{2}/\d{4})",
        tipo_raw, re.IGNORECASE,
    )

    infraccion_raw = celdas[4]
    lineas_inf = [x.strip() for x in str(infraccion_raw).splitlines() if x.strip()]

    estado_raw = celdas[5]
    lineas_est = [x.strip() for x in str(estado_raw).splitlines() if x.strip()]

    valor_raw = celdas[6]
    valor_pagar_raw = celdas[7]

    m_val = re.search(r"\$\s*([\d\.\,]+)", valor_raw)
    m_int = re.search(r"Inter[eé]s\s*\$?\s*([\d\.\,]+)", valor_raw, re.IGNORECASE)
    m_pag = re.search(r"\$\s*([\d\.\,]+)", valor_pagar_raw)

    return {
        "consulta": str(query),
        "numero_registro": numero,
        "tipo_registro": tipo_registro,
        "tipo_fecha": m_fecha.group(1) if m_fecha else None,
        "fecha_evento": m_fecha.group(2) if m_fecha else None,
        "notificacion": celdas[1],
        "placa": celdas[2],
        "secretaria": celdas[3],
        "codigo_infraccion": lineas_inf[0] if lineas_inf else None,
        "descripcion_infraccion": lineas_inf[1] if len(lineas_inf) >= 2 else None,
        "proyeccion_pago": "Sí" if "proyección pago" in infraccion_raw.lower() else "No",
        "estado_principal": lineas_est[0] if lineas_est else None,
        "estado_detalle": " | ".join(lineas_est[1:]) if len(lineas_est) > 1 else None,
        "valor": limpiar_numero_pesos(m_val.group(1)) if m_val else 0,
        "interes": limpiar_numero_pesos(m_int.group(1)) if m_int else 0,
        "valor_a_pagar": limpiar_numero_pesos(m_pag.group(1)) if m_pag else 0,
        "detalle_pago": "Sí" if "detalle pago" in valor_pagar_raw.lower() else "No",
        "raw_tipo": tipo_raw,
        "raw_infraccion": infraccion_raw,
        "raw_estado": estado_raw,
        "raw_valor": valor_raw,
        "raw_valor_a_pagar": valor_pagar_raw,
    }


def _extraer_acuerdos_pagina(driver: webdriver.Chrome, query: str) -> List[Dict]:
    acuerdos: List[Dict] = []
    xpaths = [
        "//*[contains(normalize-space(.), 'Acuerdos de pago')]/following::table[1]//tr[td]",
        "//table//tr[td]",
    ]
    for xp in xpaths:
        for fila in driver.find_elements(By.XPATH, xp):
            try:
                celdas = _texto_celdas(fila)
                if len(celdas) < 6 or not celdas[0] or "Número acuerdo" in celdas[0]:
                    continue
                if not re.search(r"\d{4,}", celdas[0]):
                    continue
                acuerdos.append(_parsear_acuerdo(celdas[:6], query))
            except Exception:
                continue
        if acuerdos:
            break
    return acuerdos


def extraer_acuerdos(driver: webdriver.Chrome, query: str) -> List[Dict]:
    """Extrae la tabla de acuerdos de pago (todas las paginas)."""
    body = driver.find_element(By.TAG_NAME, "body").text
    if "Acuerdos de pago" not in body:
        return []

    acuerdos = _iterar_paginas(
        driver,
        titulo="Acuerdos de pago",
        extraer_pagina_cb=lambda: _extraer_acuerdos_pagina(driver, query),
    )

    m_total = re.search(r"Total acuerdos\s*\(\d+\):\s*\$\s*([\d\.\,]+)", body, re.IGNORECASE)
    total = limpiar_numero_pesos(m_total.group(1)) if m_total else 0

    vistos: set = set()
    unicos: List[Dict] = []
    for a in acuerdos:
        a["total_acuerdos_footer"] = total
        clave = (a["consulta"], a["numero_acuerdo"], a["secretaria"], a["valor_a_pagar"])
        if clave not in vistos:
            vistos.add(clave)
            unicos.append(a)
    return unicos


def _reconciliar_resumen(resumen: Dict, comparendos_multas: List[Dict], acuerdos: List[Dict]) -> Dict:
    """
    Ajusta el resumen cuando SIMIT deja valores provisionales en cero,
    pero la tabla ya trae comparendos, multas o acuerdos reales.
    """
    resumen = dict(resumen)

    n_comp = sum(1 for r in comparendos_multas if (r.get("tipo_registro") or "").lower() == "comparendo")
    n_mult = sum(1 for r in comparendos_multas if (r.get("tipo_registro") or "").lower() == "multa")
    n_acue = len(acuerdos)

    total_cm_footer = max((int(r.get("total_comparendos_multas_footer") or 0) for r in comparendos_multas), default=0)
    total_ac_footer = max((int(a.get("total_acuerdos_footer") or 0) for a in acuerdos), default=0)
    total_cm_sum = sum(int(r.get("valor_a_pagar") or 0) for r in comparendos_multas)
    total_ac_sum = sum(int(a.get("valor_a_pagar") or 0) for a in acuerdos)

    total_derivado = max(total_cm_footer + total_ac_footer, total_cm_sum + total_ac_sum)

    if n_comp and int(resumen.get("comparendos") or 0) == 0:
        resumen["comparendos"] = n_comp
    if n_mult and int(resumen.get("multas") or 0) == 0:
        resumen["multas"] = n_mult
    if n_acue and int(resumen.get("acuerdos_pago") or 0) == 0:
        resumen["acuerdos_pago"] = n_acue

    if total_derivado and int(resumen.get("total_pesos") or 0) == 0:
        resumen["total_pesos"] = total_derivado

    if (n_comp or n_mult or n_acue or total_derivado) and resumen.get("sin_registros"):
        resumen["sin_registros"] = False

    return resumen


def _extraer_datos_estables(driver: webdriver.Chrome, query: str, estado: str) -> Tuple[Dict, List[Dict], List[Dict]]:
    """
    Reintenta brevemente la extracción para evitar capturar los ceros temporales
    que SIMIT muestra antes de renderizar por completo la tabla.
    """
    ultimo_resumen: Dict = {}
    ultimo_cm: List[Dict] = []
    ultimo_ac: List[Dict] = []

    for intento in range(14):
        cerrar_popups(driver)
        limpiar_overlays(driver)

        resumen = extraer_resumen(driver)
        cm = extraer_comparendos_multas(driver, query)
        ac = extraer_acuerdos(driver, query)
        resumen = _reconciliar_resumen(resumen, cm, ac)

        ultimo_resumen, ultimo_cm, ultimo_ac = resumen, cm, ac

        if estado == "sin_registros":
            break

        hay_datos = (
            bool(cm) or bool(ac)
            or int(resumen.get("comparendos") or 0) > 0
            or int(resumen.get("multas") or 0) > 0
            or int(resumen.get("acuerdos_pago") or 0) > 0
            or int(resumen.get("total_pesos") or 0) > 0
        )

        if hay_datos:
            # una lectura adicional corta para consolidar números finales
            time.sleep(0.35)
            resumen2 = extraer_resumen(driver)
            cm2 = extraer_comparendos_multas(driver, query)
            ac2 = extraer_acuerdos(driver, query)
            resumen2 = _reconciliar_resumen(resumen2, cm2, ac2)
            return resumen2, cm2, ac2

        time.sleep(0.25)

    return ultimo_resumen, ultimo_cm, ultimo_ac


def _parsear_acuerdo(celdas: List[str], query: str) -> Dict:
    num_raw = celdas[0]
    lineas = [x.strip() for x in str(num_raw).splitlines() if x.strip()]
    m_fecha = re.search(r"(\d{2}/\d{2}/\d{4}(?:\s+\d{2}:\d{2}:\d{2})?)", num_raw)
    val_pag_raw = celdas[5]
    m_pag = re.search(r"\$\s*([\d\.\,]+)", val_pag_raw)
    m_desc = re.search(r"Descuento:\s*\$?\s*([\d\.\,]+)", val_pag_raw, re.IGNORECASE)
    return {
        "consulta": str(query),
        "numero_acuerdo": lineas[0] if lineas else num_raw.strip(),
        "fecha_acuerdo": m_fecha.group(1) if m_fecha else None,
        "secretaria": celdas[1],
        "valor_acuerdo": limpiar_numero_pesos(celdas[2]),
        "pendiente": limpiar_numero_pesos(celdas[3]),
        "cuota": celdas[4],
        "valor_a_pagar": limpiar_numero_pesos(m_pag.group(1)) if m_pag else 0,
        "descuento": limpiar_numero_pesos(m_desc.group(1)) if m_desc else 0,
        "raw_numero": num_raw,
        "raw_valor_a_pagar": val_pag_raw,
    }


# ════════════════════════════════════════════════════════════
#  DESCARGAS
# ════════════════════════════════════════════════════════════

def _encontrar_clickable(el):
    tag = el.tag_name.lower()
    if tag in ("a", "button"):
        return el
    try:
        return el.find_element(By.XPATH, "./ancestor::*[self::a or self::button][1]")
    except Exception:
        return el


def _click_elemento_por_texto(driver: webdriver.Chrome, xpaths: List[str]) -> bool:
    for xp in xpaths:
        for el in driver.find_elements(By.XPATH, xp):
            try:
                clickable = _encontrar_clickable(el)
                if clickable.is_displayed():
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", clickable)
                    time.sleep(0.1)
                    driver.execute_script("arguments[0].click();", clickable)
                    time.sleep(0.3)
                    return True
            except Exception:
                continue
    return False


def _modal_visible(driver: webdriver.Chrome, clave: str, extra: str = "") -> bool:
    try:
        body = driver.find_element(By.TAG_NAME, "body").text
        tiene_clave = clave in body
        tiene_extra = (extra in body) if extra else True
        tiene_descarga = any(k in body for k in ("Descargar PDF", "Descargar", "Ingresa el correo"))
        return tiene_clave and tiene_extra and tiene_descarga
    except Exception:
        return False


_XPATHS_ESTADO = [
    "//div[.//*[contains(normalize-space(.),'Estado de cuenta')]]//*[self::a or self::button]"
    "[contains(normalize-space(.), 'Guardar estado')]",
    "//*[self::a or self::button][contains(normalize-space(.), 'Guardar estado')]",
    "//*[contains(normalize-space(.), 'Guardar estado')]",
]


def _descargar_desde_modal(driver: webdriver.Chrome, tipo: str) -> None:
    """Interactúa con el modal de descarga de PDFs."""
    body = driver.find_element(By.TAG_NAME, "body").text

    # Algunos modales requieren seleccionar el tipo de documento primero
    if tipo == "paz_y_salvo" and "Tipo de identificación" in body:
        for s in driver.find_elements(By.TAG_NAME, "select"):
            try:
                if s.is_displayed():
                    sel = Select(s)
                    for op in sel.options:
                        if normalizar_texto(op.text) == "cedula":
                            sel.select_by_visible_text(op.text)
                            time.sleep(0.15)
                            break
                    break
            except Exception:
                pass

    # Botón Descargar / Descargar PDF
    for xp in (
        "//button[normalize-space()='Descargar'] | //a[normalize-space()='Descargar']",
        "//button[contains(normalize-space(), 'Descargar PDF')] | //a[contains(normalize-space(), 'Descargar PDF')]",
    ):
        for b in driver.find_elements(By.XPATH, xp):
            try:
                if b.is_displayed() and b.is_enabled():
                    driver.execute_script("arguments[0].click();", b)
                    time.sleep(0.3)
                    return
            except Exception:
                pass

    raise Exception(f"No se encontró botón de descarga en modal de {tipo}.")


def _boton_visible_en_pagina(driver: webdriver.Chrome, xpaths: List[str], timeout: float = 3.0) -> bool:
    """
    Comprobación RÁPIDA (máx. `timeout` segundos) de si algún botón de la lista
    está visible en la página actual. Evita esperar 80s cuando el botón no existe.
    """
    fin = time.time() + timeout
    while time.time() < fin:
        for xp in xpaths:
            for el in driver.find_elements(By.XPATH, xp):
                try:
                    if el.is_displayed():
                        return True
                except Exception:
                    pass
        time.sleep(0.15)
    return False


def descargar_pdf(
    driver: webdriver.Chrome,
    query: str,
    xpaths_boton: List[str],
    carpeta: Path,
    sufijo: str,
    clave_modal: str,
) -> Optional[Path]:
    """
    Flujo genérico de descarga de PDF (paz y salvo o estado de cuenta).
    Primero verifica rápidamente si el botón existe para no esperar 80 s en vano.
    """
    # ── Verificación rápida (3 s) antes de comprometerse con la descarga ──
    if not _boton_visible_en_pagina(driver, xpaths_boton, timeout=1.5):
        log.debug("Botón '%s' no disponible en la página — omitiendo descarga.", sufijo)
        return None

    archivos_antes = set(carpeta.iterdir())
    set_carpeta_descarga(driver, carpeta)

    if not _click_elemento_por_texto(driver, xpaths_boton):
        log.debug("Botón '%s' no clickeable para query: %s", sufijo, query)
        return None

    time.sleep(0.3)
    if _modal_visible(driver, clave_modal):
        _descargar_desde_modal(driver, sufijo)

    try:
        archivo = esperar_archivo_descargado(carpeta, archivos_antes, CFG.timeout_descarga)
    except TimeoutException:
        log.warning("Tiempo agotado esperando PDF '%s' para query: %s", sufijo, query)
        cerrar_modal_visible(driver)
        return None

    nombre_base = f"{sanitizar_nombre_archivo(query)}_{sufijo}"
    archivo_final = renombrar_si_necesario(archivo, nombre_base)
    cerrar_modal_visible(driver)
    log.debug("PDF guardado: %s", archivo_final.name)
    return archivo_final


# ── XPaths paz y salvo cuando hay registros  (botón "Guardar paz y salvo")
_XPATHS_PAZ_SALVO_CON_DATOS = [
    "//div[.//*[contains(normalize-space(.),'Paz y salvo')]]//*[self::a or self::button]"
    "[contains(normalize-space(.), 'Guardar paz y salvo') or contains(normalize-space(.), 'Descargar paz y salvo')]",
    "//*[self::a or self::button][contains(normalize-space(.), 'Guardar paz y salvo') or "
    "contains(normalize-space(.), 'Descargar paz y salvo')]",
    "//*[contains(normalize-space(.), 'Guardar paz y salvo') or contains(normalize-space(.), 'Descargar paz y salvo')]",
]

# ── XPaths paz y salvo cuando NO hay registros  (botón "Descargar paz y salvo" directo)
_XPATHS_PAZ_SALVO_SIN_DATOS = [
    "//button[contains(normalize-space(.), 'Descargar paz y salvo')]",
    "//a[contains(normalize-space(.), 'Descargar paz y salvo')]",
    "//*[contains(normalize-space(.), 'Descargar paz y salvo')]",
    "//*[contains(normalize-space(.), 'Paz y salvo') and (contains(normalize-space(.), 'Descargar') or contains(normalize-space(.), 'PDF'))]",
]


def descargar_paz_y_salvo(driver: webdriver.Chrome, query: str, sin_registros: bool = False) -> Optional[Path]:
    """
    Descarga el paz y salvo.
    - Con registros: busca 'Guardar paz y salvo' dentro de la sección de resultados.
    - Sin registros: busca el botón directo 'Descargar paz y salvo' del panel inferior.
    """
    if sin_registros:
        xpaths = _XPATHS_PAZ_SALVO_SIN_DATOS + _XPATHS_PAZ_SALVO_CON_DATOS
    else:
        xpaths = _XPATHS_PAZ_SALVO_CON_DATOS
    return descargar_pdf(
        driver, query,
        xpaths_boton=xpaths,
        carpeta=CFG.carpeta_paz_y_salvo,
        sufijo="paz_y_salvo",
        clave_modal="Paz y salvo",
    )


def descargar_estado_cuenta(driver: webdriver.Chrome, query: str) -> Optional[Path]:
    return descargar_pdf(
        driver, query,
        xpaths_boton=_XPATHS_ESTADO,
        carpeta=CFG.carpeta_estado_cuenta,
        sufijo="estado_cuenta",
        clave_modal="Estado de cuenta",
    )


# ════════════════════════════════════════════════════════════
#  CONSULTA COMPLETA POR CÉDULA
# ════════════════════════════════════════════════════════════

@con_reintentos(max_intentos=CFG.max_reintentos, pausa=CFG.pausa_entre_reintentos)
def consultar(driver: webdriver.Chrome, query: str, step_cb=None) -> Dict:
    """
    Realiza la consulta completa de una cédula/placa:
    búsqueda → extracción → descarga de PDFs.

    Optimización: cuando no hay registros (sin_registros=True) se omite la
    descarga del Estado de Cuenta (el botón no existe en esa vista) y se usa
    el botón directo 'Descargar paz y salvo', evitando esperas de hasta 80 s.
    """
    if step_cb:
        step_cb("Abriendo pagina")
    abrir_pagina(driver)
    if step_cb:
        step_cb("Buscando en SIMIT")
    hacer_busqueda(driver, query)
    if step_cb:
        step_cb("Esperando resultado")
    estado = esperar_resultado(driver, query)

    if step_cb:
        step_cb("Extrayendo datos")
    resumen, comparendos_multas, acuerdos = _extraer_datos_estables(driver, query, estado)
    resumen["estado_espera"] = estado
    sin_datos = estado == "sin_registros" or resumen.get("sin_registros", False)

    # ── Paz y salvo ───────────────────────────────────────────────
    # Envuelto en try-except: un PDF fallido no debe cancelar la consulta
    pdf_paz = None
    try:
        if step_cb:
            step_cb("Descargando paz y salvo")
        pdf_paz = descargar_paz_y_salvo(driver, query, sin_registros=sin_datos)
        if pdf_paz:
            log.info("  ✔ Paz y salvo: %s", pdf_paz.name)
        else:
            log.info("  ↷ Paz y salvo: no disponible para esta consulta.")
    except Exception as e:
        log.warning("  ⚠ No se pudo descargar paz y salvo para '%s': %s", query, e)

    # ── Estado de cuenta ──────────────────────────────────────────
    # Solo existe cuando hay comparendos/multas/acuerdos
    pdf_estado = None
    if sin_datos:
        if step_cb:
            step_cb("Sin registros: omitiendo estado de cuenta")
        log.info("  ↷ Sin registros — omitiendo Estado de Cuenta.")
    else:
        try:
            if step_cb:
                step_cb("Descargando estado de cuenta")
            pdf_estado = descargar_estado_cuenta(driver, query)
            if pdf_estado:
                log.info("  ✔ Estado de cuenta: %s", pdf_estado.name)
            else:
                log.info("  ↷ Estado de cuenta: no disponible.")
        except Exception as e:
            log.warning("  ⚠ No se pudo descargar estado de cuenta para '%s': %s", query, e)

    return {
        "resumen": resumen,
        "comparendos_multas": comparendos_multas,
        "acuerdos": acuerdos,
        "pdf_paz": pdf_paz,
        "pdf_estado": pdf_estado,
    }


# ════════════════════════════════════════════════════════════
#  LECTURA DEL EXCEL DE ENTRADA
# ════════════════════════════════════════════════════════════

def leer_excel() -> Tuple[pd.DataFrame, str, str]:
    """Lee el Excel de entrada y retorna (DataFrame, hoja_usada, columna_usada)."""
    if not CFG.entrada_xlsx.exists():
        raise FileNotFoundError(f"Archivo de entrada no encontrado: {CFG.entrada_xlsx}")

    # Copiar a temporal para evitar conflictos con OneDrive / Excel abierto
    tmp = Path(tempfile.gettempdir()) / f"entrada_tmp_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.xlsx"
    try:
        shutil.copy2(CFG.entrada_xlsx, tmp)
    except PermissionError as e:
        raise PermissionError(
            f"No se puede leer '{CFG.entrada_xlsx}'. Ciérralo en Excel y espera la sincronización de OneDrive."
        ) from e

    try:
        with pd.ExcelFile(tmp) as xlsx:
            hoja = CFG.hoja_preferida if CFG.hoja_preferida in xlsx.sheet_names else xlsx.sheet_names[0]
            if hoja != CFG.hoja_preferida:
                log.warning("Hoja '%s' no existe. Usando: '%s'", CFG.hoja_preferida, hoja)

            df = pd.read_excel(tmp, sheet_name=hoja)
            df.columns = [str(c).strip().lower() for c in df.columns]

            # Detectar columna
            pref = CFG.columna_preferida.lower()
            cols_norm = {normalizar_texto(c): c for c in df.columns}
            if pref in df.columns:
                col = pref
            else:
                fallback = ["valor", "cedula", "cédula", "documento", "consulta", "id"]
                col = next(
                    (cols_norm[normalizar_texto(c)] for c in fallback if normalizar_texto(c) in cols_norm),
                    df.columns[0],
                )
                log.warning("Columna '%s' no existe. Usando: '%s'", pref, col)

            df = df.dropna(subset=[col]).copy()
            df[col] = df[col].apply(
                lambda x: str(int(x)) if isinstance(x, float) and x.is_integer() else str(x).strip()
            )
            df = df[~df[col].str.lower().isin(["", "nan", "none", "null"])].copy()
            if len(df) > CFG.max_registros:
                log.warning("Limitando a %d registros (total: %d).", CFG.max_registros, len(df))
                df = df.head(CFG.max_registros).copy()

            return df, hoja, col
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass


# ════════════════════════════════════════════════════════════
#  ESCRITURA DEL EXCEL DE SALIDA
# ════════════════════════════════════════════════════════════

def guardar_excel(
    resumen_rows: List[Dict],
    comparendos_rows: List[Dict],
    acuerdos_rows: List[Dict],
    errores_rows: List[Dict],
) -> None:
    """Escribe los 4 DataFrames en hojas del Excel de salida."""
    with pd.ExcelWriter(CFG.salida_xlsx, engine="openpyxl") as writer:
        pd.DataFrame(resumen_rows).to_excel(writer, index=False, sheet_name="resumen")
        pd.DataFrame(comparendos_rows).to_excel(writer, index=False, sheet_name="comparendos_multas")
        pd.DataFrame(acuerdos_rows).to_excel(writer, index=False, sheet_name="acuerdos_pago")
        pd.DataFrame(errores_rows).to_excel(writer, index=False, sheet_name="errores")
    log.info("Excel guardado: %s", CFG.salida_xlsx)


# ════════════════════════════════════════════════════════════
#  PUNTO DE ENTRADA
# ════════════════════════════════════════════════════════════

def main() -> None:
    ejecutar()


# ════════════════════════════════════════════════════════════
#  API PÚBLICA PARA LA APP GUI
# ════════════════════════════════════════════════════════════

def ejecutar(
    ruta_entrada: Optional[str] = None,
    carpeta_salida: Optional[str] = None,
    log_cb=None,
    progreso_cb=None,
    step_cb=None,
    detener: Optional[object] = None,
    pausa: Optional[object] = None,
) -> Dict:
    """
    Punto de entrada para uso programático (GUI u otros scripts).

    Parámetros
    ----------
    ruta_entrada : str | None
        Ruta al archivo entrada.xlsx. Si es None usa CFG.entrada_xlsx.
    carpeta_salida : str | None
        Carpeta donde guardar los resultados. Si es None usa la carpeta
        del archivo de entrada.
    log_cb : callable(nivel, mensaje) | None
        Función llamada con cada evento de log.
    progreso_cb : callable(actual, total, query) | None
        Función llamada al iniciar cada consulta.
    step_cb : callable(mensaje) | None
        Función llamada con cada paso relevante del proceso.
    detener : threading.Event | None
        Cuando se activa, el loop termina limpiamente.
    pausa : threading.Event | None
        Cuando se activa, el loop espera hasta reanudar.

    Retorna
    -------
    dict con claves: procesados, errores, total_pesos, ruta_salida, ruta_excel
    """
    import threading

    def _log(nivel: str, msg: str) -> None:
        log.info(msg) if nivel in ("INFO", "OK") else log.warning(msg)
        if log_cb:
            try:
                log_cb(nivel, msg)
            except Exception:
                pass

    def _step(msg: str) -> None:
        if step_cb:
            try:
                step_cb(msg)
            except Exception:
                pass

    # Override ruta de entrada
    if ruta_entrada:
        CFG.entrada_xlsx = Path(ruta_entrada)
        CFG.base_path = CFG.entrada_xlsx.parent

    # Override carpeta de salida si se especificó
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    if carpeta_salida:
        base_out = Path(carpeta_salida)
    else:
        base_out = CFG.base_path

    CFG.carpeta_salida     = base_out / f"resultado_simit_{marca}"
    CFG.carpeta_paz_y_salvo  = CFG.carpeta_salida / "paz_y_salvo"
    CFG.carpeta_estado_cuenta = CFG.carpeta_salida / "estado_cuenta"
    CFG.salida_xlsx        = CFG.carpeta_salida / f"resumen_simit_{marca}.xlsx"

    crear_carpetas()
    df_in, hoja, col = leer_excel()

    _log("INFO", f"Archivo  : {CFG.entrada_xlsx}")
    _log("INFO", f"Hoja     : {hoja}  |  Columna: {col}")
    _log("INFO", f"Registros: {len(df_in)}  |  Salida: {CFG.carpeta_salida}")

    resumen_rows: List[Dict] = []
    comparendos_rows: List[Dict] = []
    acuerdos_rows: List[Dict] = []
    errores_rows: List[Dict] = []
    total_pesos_global = 0

    pausado = False

    def _esperar_si_pausado() -> bool:
        nonlocal pausado
        if pausa and pausa.is_set():
            if not pausado:
                _log("WARN", "⏸ Proceso en pausa por el usuario.")
                _step("Pausado")
                pausado = True
            while pausa and pausa.is_set():
                if detener and detener.is_set():
                    return False
                time.sleep(0.3)
            _log("INFO", "▶ Proceso reanudado.")
            _step("Reanudando")
            pausado = False
        return True

    queries = df_in[col].tolist()
    total = len(queries)

    with driver_session() as driver:
        for i, query in enumerate(queries, start=1):
            # ── Verificar señal de detención ──
            if detener and detener.is_set():
                _log("WARN", "⏹ Proceso detenido por el usuario.")
                break

            if not _esperar_si_pausado():
                _log("WARN", "⏹ Proceso detenido durante pausa.")
                break

            query = str(query).strip()
            _log("INFO", f"[{i}/{total}] Consultando: {query}")
            _step("Preparando consulta")

            if progreso_cb:
                try:
                    progreso_cb(i, total, query)
                except Exception:
                    pass

            try:
                resultado = consultar(driver, query, step_cb=step_cb)
                res = resultado["resumen"]
                cm = resultado["comparendos_multas"]
                ac = resultado["acuerdos"]
                pdf_paz = resultado["pdf_paz"]
                pdf_est = resultado["pdf_estado"]

                resumen_rows.append({
                    "consulta": query,
                    "cedula_consultada": res.get("cedula_consultada"),
                    "nombre_mascarado": res.get("nombre_mascarado"),
                    "comparendos": res["comparendos"],
                    "multas": res["multas"],
                    "acuerdos_pago": res["acuerdos_pago"],
                    "total_pesos": res["total_pesos"],
                    "sin_registros": res["sin_registros"],
                    "estado_espera": res["estado_espera"],
                    "detalle_cm_encontrados": len(cm),
                    "detalle_acuerdos_encontrados": len(ac),
                    "archivo_paz_y_salvo": pdf_paz.name if pdf_paz else None,
                    "ruta_paz_y_salvo": str(pdf_paz) if pdf_paz else None,
                    "archivo_estado_cuenta": pdf_est.name if pdf_est else None,
                    "ruta_estado_cuenta": str(pdf_est) if pdf_est else None,
                })
                comparendos_rows.extend(cm)
                acuerdos_rows.extend(ac)
                total_pesos_global += res["total_pesos"]

                detalle = (
                    f"  ✔ Sin deuda" if res["sin_registros"] else
                    f"  ✔ C={res['comparendos']} M={res['multas']} "
                    f"A={res['acuerdos_pago']} Total=${res['total_pesos']:,}"
                )
                _log("OK", detalle)

            except Exception as exc:
                _log("ERROR", f"  ✘ Error en '{query}': {exc}")
                log.error("Detalle error:", exc_info=True)
                png = CFG.carpeta_salida / f"debug_{sanitizar_nombre_archivo(query)}.png"
                html_f = CFG.carpeta_salida / f"debug_{sanitizar_nombre_archivo(query)}.html"
                try:
                    driver.save_screenshot(str(png))
                    html_f.write_text(driver.page_source, encoding="utf-8")
                except Exception:
                    pass
                errores_rows.append({
                    "consulta": query,
                    "tipo_error": type(exc).__name__,
                    "error": repr(exc),
                    "screenshot": str(png),
                    "html_debug": str(html_f),
                })

            pausa_aleatoria()

    _step("Guardando resultados")
    guardar_excel(resumen_rows, comparendos_rows, acuerdos_rows, errores_rows)

    _log("INFO", "══════════════════════════════════")
    _log("OK",   f"Proceso finalizado")
    _log("INFO", f"Procesados : {len(resumen_rows)}  |  Errores: {len(errores_rows)}")
    _log("INFO", f"Total deuda: ${total_pesos_global:,}")
    _log("INFO", f"Excel      : {CFG.salida_xlsx}")
    _log("INFO", "══════════════════════════════════")

    return {
        "procesados": len(resumen_rows),
        "errores": len(errores_rows),
        "total_pesos": total_pesos_global,
        "ruta_salida": str(CFG.carpeta_salida),
        "ruta_excel": str(CFG.salida_xlsx),
    }


if __name__ == "__main__":
    main()
