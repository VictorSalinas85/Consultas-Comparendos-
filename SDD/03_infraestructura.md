# SDD - Infraestructura

## Selenium y navegador

- Chrome headless opcional.
- webdriver-manager descarga ChromeDriver automaticamente.
- Flags anti-deteccion y user-agent real.
- Carpeta de descargas controlada por CDP.

## Extraccion

- Detecta input principal por heuristica.
- Espera resultado con doble fase (rapida y normal).
- Extrae resumen, comparendos/multas y acuerdos.
- Deduplica registros por claves compuestas.

## Reintentos y tiempos de espera

- Reintentos por consulta (max_reintentos).
- Pausa entre reintentos (pausa_entre_reintentos).
- Timeout de resultado y timeout de descarga.
- Pausa aleatoria corta entre consultas.

## Manejo de popups y overlays

- Cierra modales con botones de cerrar y tecla ESC.
- Remueve overlays con texto conocido.

## Descargas

- Espera a que termine el archivo (sin .crdownload).
- Renombra archivos con el valor consultado.
- Evita sobrescribir nombres existentes.

## Archivos

- Lee Excel de entrada (pandas + openpyxl).
- Escribe Excel de salida con 4 hojas.
- Log en archivo simit_run.log.
- Captura de pantalla y HTML en errores.

## Manejo de errores

- No detiene el proceso completo.
- Registra en hoja errores con screenshot y HTML.
- Continua con la siguiente consulta.

## Dependencias

- selenium
- pandas
- openpyxl
- webdriver-manager
- pillow (solo para icono)

## Contratos y efectos colaterales

Funciones clave
- iniciar_driver(): retorna webdriver.Chrome
- consultar(driver, query): retorna dict con resumen, detalles y rutas de PDF
- ejecutar(...): orquesta lectura Excel y escritura de salida

Archivos creados
- Carpeta resultado_simit_YYYYMMDD_HHMMSS
- PDFs en subcarpetas paz_y_salvo y estado_cuenta
- Excel resumen y simit_run.log
- En error: PNG y HTML de debug

## Diagramas de flujo del motor

### Consulta individual en el motor

```mermaid
flowchart TD
	A[Iniciar driver Chrome] --> B[Abrir portal SIMIT]
	B --> C[Detectar input principal]
	C --> D[Enviar query]
	D --> E[Esperar resultado]
	E --> F{Sin registros?}
	F -- Si --> G[Extraer resumen minimo]
	F -- No --> H[Extraer resumen + tablas]
	G --> I[Descargar paz y salvo]
	H --> J[Descargar paz y salvo]
	H --> K[Descargar estado de cuenta]
	I --> L[Retornar resultado]
	J --> L
	K --> L

```

### Consulta masiva en el motor

```mermaid
flowchart TD
	A[Leer Excel de entrada] --> B[Preparar carpetas de salida]
	B --> C[Iniciar driver Chrome]
	C --> D[Iterar queries]
	D --> E[Consultar query]
	E --> F[Agregar a resumen y detalle]
	F --> G{Hay mas queries?}
	G -- Si --> D
	G -- No --> H[Guardar Excel de salida]
	H --> I[Retornar resumen global]

```

## Tipos de consulta SIMIT y paso a paso

### Pasos base (siempre)

1. Iniciar Chrome con flags y carpeta de descargas.
2. Abrir portal SIMIT.
3. Detectar el input principal.
4. Escribir el query y disparar busqueda.
5. Esperar resultado (fase rapida + fase normal).
6. Extraer resumen y tablas (si existen).
7. Reconciliar resumen si hay ceros temporales.

### Sin registros

- La pagina muestra texto de "sin registros".
- Se extrae resumen minimo (sin_registros=True).
- Se descarga solo paz y salvo (boton directo).
- No se descarga estado de cuenta.

### Solo comparendos

- Se detecta tabla de comparendos/multas con tipo_registro=Comparendo.
- Se extrae resumen y detalle de comparendos.
- Se descarga paz y salvo.
- Se descarga estado de cuenta.

### Solo multas

- Se detecta tabla de comparendos/multas con tipo_registro=Multa.
- Se extrae resumen y detalle de multas.
- Se descarga paz y salvo.
- Se descarga estado de cuenta.

### Solo acuerdos

- Tabla de comparendos/multas vacia.
- Tabla de acuerdos presente.
- Se extrae resumen y detalle de acuerdos.
- Se descarga paz y salvo.
- Se descarga estado de cuenta.

### Comparendos + multas

- Tabla comparendos/multas contiene ambos tipos.
- Se extrae resumen y detalle de ambos.
- Se descarga paz y salvo.
- Se descarga estado de cuenta.

### Multas + acuerdos

- Tabla comparendos/multas con tipo_registro=Multa.
- Tabla acuerdos presente.
- Se extrae resumen y detalles de ambos.
- Se descarga paz y salvo.
- Se descarga estado de cuenta.

### Comparendos + acuerdos

- Tabla comparendos/multas con tipo_registro=Comparendo.
- Tabla acuerdos presente.
- Se extrae resumen y detalles de ambos.
- Se descarga paz y salvo.
- Se descarga estado de cuenta.

### Comparendos + multas + acuerdos

- Tabla comparendos/multas con ambos tipos.
- Tabla acuerdos presente.
- Se extrae resumen y detalle completo.
- Se descarga paz y salvo.
- Se descarga estado de cuenta.

## Diagrama de estados por tipo

```mermaid
stateDiagram-v2
	[*] --> Consultar
	Consultar --> SinRegistros: Sin registros
	Consultar --> SoloComparendos: Solo comparendos
	Consultar --> SoloMultas: Solo multas
	Consultar --> SoloAcuerdos: Solo acuerdos
	Consultar --> ComparendosMultas: Comparendos + multas
	Consultar --> MultasAcuerdos: Multas + acuerdos
	Consultar --> ComparendosAcuerdos: Comparendos + acuerdos
	Consultar --> Todos: Comparendos + multas + acuerdos

	SinRegistros --> PazSalvo
	SoloComparendos --> PazSalvo
	SoloMultas --> PazSalvo
	SoloAcuerdos --> PazSalvo
	ComparendosMultas --> PazSalvo
	MultasAcuerdos --> PazSalvo
	ComparendosAcuerdos --> PazSalvo
	Todos --> PazSalvo

	PazSalvo --> EstadoCuenta: Con registros
	PazSalvo --> Final: Sin registros
	EstadoCuenta --> Final
	Final --> [*]

```

## Tabla comparativa de salidas

| Escenario | Resumen | Detalle CM | Detalle acuerdos | PDF paz y salvo | PDF estado cuenta |
| --- | --- | --- | --- | --- | --- |
| Sin registros | Si | No | No | Si | No |
| Solo comparendos | Si | Si | No | Si | Si |
| Solo multas | Si | Si | No | Si | Si |
| Solo acuerdos | Si | No | Si | Si | Si |
| Comparendos + multas | Si | Si | No | Si | Si |
| Multas + acuerdos | Si | Si | Si | Si | Si |
| Comparendos + acuerdos | Si | Si | Si | Si | Si |
| Comparendos + multas + acuerdos | Si | Si | Si | Si | Si |
