# SDD - Presentacion

## Responsabilidades

- Interfaz grafica en Tkinter (modo individual y masivo).
- Recoleccion de inputs del usuario.
- Seleccion de carpeta de salida.
- Progreso, estadisticas y log en tiempo real.
- Control de inicio y detencion.

## Flujo principal (UI)

1. Usuario elige modo (individual o masivo).
2. UI valida entrada (campo o Excel).
3. UI solicita carpeta de salida.
4. Inicia hilo de trabajo y cola de eventos.
5. UI actualiza progreso, log y contadores.
6. Al finalizar habilita botones y muestra resumen.

## Componentes UI clave

- SimitApp (tk.Tk): contenedor principal, tabs y acciones.
- RobotWalker: animacion en header (decorativo).
- Consola y progreso: cola de eventos + polling.

## Entradas

- Individual: texto (cedula, nit o placa).
- Masivo: archivo Excel con columna valida.

## Salidas

- Mensajes en consola UI.
- Resumen visual con contadores y total.
- Acceso a carpeta de resultados.

## Indicadores visibles

- Procesados.
- Sin deuda.
- Errores.
- Total deuda.
- Consulta actual y porcentaje.
- Ruta de salida (en log y resumen).

## Acciones y botones

- Iniciar consulta (individual o masiva).
- Detener proceso.
- Limpiar log.
- Seleccionar Excel.
- Seleccionar carpeta destino.
- Abrir carpeta de resultados.
- Copiar/guardar resultados en otra ruta.

## Detencion segura

- Se activa una senal (threading.Event).
- Se finaliza la consulta actual.
- Se guarda el Excel con lo procesado.
- Se cierra el driver al terminar.

## Contratos con Dominio/Infraestructura

Entrada a motor
- Funcion: motor.ejecutar(ruta_entrada, carpeta_salida, log_cb, progreso_cb, detener)
- ruta_entrada: path a Excel (individual o masivo)
- carpeta_salida: directorio elegido por usuario
- log_cb: callback con (nivel, mensaje)
- progreso_cb: callback con (actual, total, query)
- detener: threading.Event para cancelar

Salida del motor
- Dict con: procesados, errores, total_pesos, ruta_salida, ruta_excel
- Eventos de log y progreso se consumen en UI (cola)

## Diagramas de flujo

### Consulta individual

```mermaid
flowchart TD
	A[Usuario ingresa cedula/nit/placa] --> B{Campo valido?}
	B -- No --> C[Mostrar advertencia]
	B -- Si --> D[Seleccionar carpeta destino]
	D --> E[Iniciar hilo motor]
	E --> F[Motor ejecuta consulta]
	F --> G[UI actualiza progreso y log]
	G --> H{Finalizo?}
	H -- No --> G
	H -- Si --> I[Mostrar resumen y habilitar botones]

```

### Carga masiva (Excel)

```mermaid
flowchart TD
	A[Usuario selecciona archivo Excel] --> B{Archivo valido?}
	B -- No --> C[Mostrar error]
	B -- Si --> D[Seleccionar carpeta destino]
	D --> E[Iniciar hilo motor]
	E --> F[Motor procesa lista de consultas]
	F --> G[UI actualiza progreso y log]
	G --> H{Finalizo?}
	H -- No --> G
	H -- Si --> I[Mostrar resumen y habilitar botones]

```
