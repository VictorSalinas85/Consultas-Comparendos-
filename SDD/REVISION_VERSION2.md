# Revision tecnica - VERSION 2

Fecha: 2026-05-29

## Resumen de conexiones externas

- Portal SIMIT (consulta y descargas): https://www.fcm.org.co/simit/#/estado-cuenta
- Verificacion de conectividad SIMIT (diagnostico): https://www.fcm.org.co/simit/
- Verificacion de Chrome (diagnostico): https://www.google.com
- Descarga de Google Chrome (si falta): https://www.google.com/chrome/ y https://www.google.com/intl/es/chrome/
- Descarga de Python (instrucciones): https://www.python.org/downloads/
- Descarga automatica de ChromeDriver (webdriver-manager) cuando se ejecuta Selenium.
- Actualizacion automatica (opcional): simit_app.py referencia un modulo `updater` con URLs de GitHub (si se configura).

## Archivo: build.py

Conexion externa
- Invoca pip para instalar dependencias (pillow, pyinstaller, selenium, pandas, openpyxl, webdriver-manager).
- En el instalador generado, puede abrir URL de descarga de Chrome si no esta instalado.

Flujo principal
- Prepara carpetas temporales de build.
- Mata proceso `SIMIT_Consultas.exe` si esta abierto.
- Genera icono ejecutando crear_icono.py (si existe).
- Ejecuta PyInstaller para construir el .exe (modo windowed).
- Copia el resultado final a `dist\SIMIT_Consultas`.
- Genera instaladores y archivo de instrucciones dentro de la carpeta de salida.

## Archivo: crear_icono.py

Conexion externa
- No realiza conexiones externas.

Flujo principal
- Usa Pillow para crear `simit.ico` y `simit_icon.png`.
- Dibuja un circulo azul con una letra S blanca y sombra.

## Archivo: simit_app.py

Conexion externa
- No consume directamente el portal; delega la consulta a `simit_consultas.py`.
- Tiene soporte de actualizacion opcional via modulo `updater` (no incluido en esta carpeta).

Flujo principal
- Carga el motor `simit_consultas.py` como `motor`.
- Crea una UI en Tkinter con dos modos:
  - Consulta individual (cedula/nit/placa).
  - Carga masiva desde Excel.
- Permite seleccionar carpeta de destino antes de ejecutar.
- Lanza un hilo que llama `motor.ejecutar()` y actualiza UI con cola de eventos.
- Muestra progreso, log, estadisticas y botones para abrir o copiar resultados.
- Permite detener la ejecucion con un evento de cancelacion.

## Archivo: simit_consultas.py

Conexion externa
- Abre el portal SIMIT en Chrome (Selenium) y navega: https://www.fcm.org.co/simit/#/estado-cuenta
- Descarga ChromeDriver automaticamente con webdriver-manager.

Flujo principal
- Define configuracion (ruta base, archivo de entrada, tiempos, headless, URL).
- Configura logging a consola y archivo `simit_run.log`.
- Inicializa Chrome en modo headless con flags anti-deteccion y carpeta de descargas.
- Abre pagina, detecta el input de busqueda y ejecuta la consulta.
- Espera el resultado y extrae:
  - Resumen (comparendos, multas, acuerdos, total).
  - Detalle de comparendos/multas.
  - Detalle de acuerdos de pago.
- Descarga PDFs de paz y salvo y estado de cuenta cuando aplica.
- Lee Excel de entrada y genera Excel de salida con 4 hojas.
- Devuelve resumen general para la UI.

## Archivo: construir_exe.bat

Conexion externa
- Verifica Python y ejecuta `build.py`.

Flujo principal
- Valida la existencia de simit_app.py, simit_consultas.py y build.py.
- Lanza el proceso de construccion del ejecutable.

## Archivo: diagnostico_simit.bat

Conexion externa
- Comprueba Chrome en el registro.
- Prueba acceso a Google y al portal SIMIT.

Flujo principal
- Verifica Python y dependencias.
- Instala/actualiza dependencias via pip.
- Prueba Chrome headless con Selenium.
- Prueba conectividad a SIMIT.
- Verifica archivos de la app y el motor.

## Archivo: INSTRUCCIONES_INSTALACION.txt

Conexion externa
- Referencias a descarga de Python y Google Chrome.
- URL del portal SIMIT para pruebas.

Flujo principal
- Explica requisitos, uso en modo script y modo exe.
- Detalla estructura del Excel de entrada.
- Describe la carpeta de salida y hojas del Excel de resultados.
- Incluye solucion de problemas frecuentes.

---

Si quieres, continuamos con la carpeta SDD y la estructura de specs.