# SDD - Vision general

Fecha: 2026-05-29

## Alcance

- App de escritorio para consultas SIMIT con UI en Tkinter.
- Motor de automatizacion con Selenium para buscar y descargar PDFs.
- Entrada por Excel, salida a Excel + PDFs + log.
- Empaquetado opcional a exe con PyInstaller.

## Capas

- Presentacion: UI (Tkinter), validaciones y experiencia de usuario.
- Dominio: reglas de consulta, formatos de entrada/salida y estados.
- Infraestructura: Selenium, ChromeDriver, archivos, logging, Excel.
- Despliegue: build, instaladores, diagnostico.

## Puntos de integracion

- Portal SIMIT: https://www.fcm.org.co/simit/#/estado-cuenta
- Verificacion SIMIT: https://www.fcm.org.co/simit/
- Chrome: https://www.google.com/chrome/ y https://www.google.com/intl/es/chrome/
- Python: https://www.python.org/downloads/
- ChromeDriver via webdriver-manager (descarga automatica)

## Componentes principales

- simit_app.py: UI, colas, progreso, control de ejecucion.
- simit_consultas.py: motor de consultas, extraccion y descargas.
- build.py / construir_exe.bat: empaquetado e instaladores.
- diagnostico_simit.bat: pruebas de entorno y conectividad.

## Criterios de aceptacion

- Consulta individual y masiva.
- Lee columna valor con fallback y hasta 500 registros.
- Headless por defecto con opcion de desactivarlo.
- Genera carpeta de resultados con Excel, PDFs y log.
- Descarga paz y salvo y estado de cuenta cuando aplica.
- Registra errores y continua el proceso.
- Se puede empaquetar como exe y ejecutar sin Python.

## Cambios recientes

- Paginacion completa en tablas de comparendos/multas y acuerdos (todas las paginas numericas, Siguiente como respaldo).
- Ajuste de busqueda para evitar click interceptado (loader y modal).
- Ventana adaptable al tamano de pantalla y centrada al iniciar.
- SDD actualizado con diagramas y contratos por capa.

## Diagrama de componentes por capas

```mermaid
flowchart TD
	subgraph Presentacion
		UI[SimitApp (Tkinter)]
	end

	subgraph Dominio
		Reglas[Reglas de consulta]
		Estados[Estados y resultados]
	end

	subgraph Infraestructura
		Motor[simit_consultas.py]
		Selenium[Selenium + ChromeDriver]
		Archivos[Excel + PDFs + log]
	end

	subgraph Despliegue
		Build[build.py / construir_exe.bat]
		Diag[diagnostico_simit.bat]
		Instalador[Instalador bat]
	end

	UI --> Motor
	Motor --> Reglas
	Motor --> Estados
	Motor --> Selenium
	Motor --> Archivos
	Build --> Instalador
	Diag --> Instalador
	Build --> UI
	Build --> Motor

```
