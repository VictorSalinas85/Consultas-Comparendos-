# SDD - Dominio

## Conceptos

- Consulta: identificador unico (cedula, nit o placa).
- Resultado: resumen + detalle + archivos PDF.
- Estado: con registros o sin registros.

## Reglas clave

- Maximo de registros por archivo (CFG.max_registros).
- Columna preferida de Excel: "valor" y fallback a otras.
- Si no hay registros, se omite estado de cuenta.
- Si hay datos en tablas pero resumen en cero, se reconcilia.

## Reglas de entrada (Excel)

- Hoja preferida: consultas.
- Columna preferida: valor.
- Fallback: placa, cedula, cédula, documento, nit, consulta, id.
- Ignorar filas vacias y limpiar espacios.
- Tratar valores como texto (placas o ceros iniciales).
- Limitar a 500 registros por ejecucion.

## Casos de uso

- Consultar un identificador.
- Consultar un lote de identificadores desde Excel.
- Generar resumen y detalle.
- Descargar PDFs asociados.

## Estados y salidas

- Resumen: comparendos, multas, acuerdos, total, sin_registros.
- Detalle: comparendos/multas y acuerdos de pago.
- Archivos: paz y salvo, estado de cuenta, log y excel.

## Estructura de salida

- Carpeta resultado_simit_YYYYMMDD_HHMMSS.
- Excel resumen_simit_YYYYMMDD_HHMMSS.xlsx.
- Subcarpetas: paz_y_salvo y estado_cuenta.
- Log simit_run.log.
- Evidencia en errores: PNG y HTML.

## Escenarios obligatorios

- Sin registros.
- Solo comparendos.
- Solo multas.
- Solo acuerdos.
- Comparendos + multas.
- Comparendos + acuerdos.
- Multas + acuerdos.
- Comparendos + multas + acuerdos.

## Contratos de datos

Resumen (por consulta)
- consulta, cedula_consultada, nombre_mascarado
- comparendos, multas, acuerdos_pago
- total_pesos, sin_registros, estado_espera
- rutas de PDF si existen

Detalle comparendos/multas
- numero_registro, tipo_registro, fecha_evento, placa, secretaria
- codigo_infraccion, descripcion_infraccion, estado, valores

Detalle acuerdos
- numero_acuerdo, fecha_acuerdo, secretaria
- valor_acuerdo, pendiente, cuota, valor_a_pagar, descuento

## Diagrama de estados

```mermaid
stateDiagram-v2
	[*] --> Consultando
	Consultando --> SinRegistros: Detecta "sin registros"
	Consultando --> ConRegistros: Detecta datos en resumen o tablas
	SinRegistros --> DescargarPazSalvo
	ConRegistros --> DescargarPazSalvo
	ConRegistros --> DescargarEstadoCuenta
	DescargarPazSalvo --> Finalizado
	DescargarEstadoCuenta --> Finalizado
	Finalizado --> [*]

```
