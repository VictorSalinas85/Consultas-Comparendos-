# SDD - Despliegue

## Empaquetado

- build.py prepara carpetas y ejecuta PyInstaller.
- construir_exe.bat valida requisitos y llama build.py.
- Ejecutable: SIMIT_Consultas.exe (modo windowed, onedir).

## Instaladores

- Instalar_SIMIT.bat copia archivos a %LOCALAPPDATA%\Programs\SIMIT_Consultas.
- Desinstalar_SIMIT.bat elimina carpeta y acceso directo.
- Instalar_SIMIT.bat crea acceso directo en escritorio.
- Verifica Google Chrome e intenta instalarlo con winget.

## Diagnostico

- diagnostico_simit.bat verifica Python, dependencias, Chrome y conectividad.
- Prueba Chrome headless y acceso al portal SIMIT.

## Requisitos en PC destino

- Google Chrome instalado.
- Conexion a internet.
- No requiere Python si usa el exe.

## Contratos de artefactos

- build.py genera carpeta dist\SIMIT_Consultas con ejecutable y assets.
- Instalar_SIMIT.bat copia a %LOCALAPPDATA%\Programs\SIMIT_Consultas.
- Desinstalar_SIMIT.bat elimina carpeta y acceso directo.
- diagnostico_simit.bat solo valida entorno; no modifica archivos de la app.

## Diagrama de despliegue

```mermaid
flowchart TD
	Usuario[Usuario] --> App[App SIMIT Consultas (exe o .py)]
	App --> Chrome[Google Chrome]
	App --> FS[Carpeta de resultados]
	Chrome --> Portal[SIMIT - fcm.org.co]
	App --> Excel[Entrada.xlsx]
	FS --> ExcelOut[Resumen Excel + PDFs + log]

```
