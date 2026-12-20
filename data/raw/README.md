# Fuentes originales

Esta carpeta contiene las fuentes recibidas. No deben editarse manualmente.

| Archivo estable | Nombre recibido | Función |
|---|---|---|
| `flota_gcba.csv` | `Listado de vehículos.xlsx - Flota GCBA.csv` | Padrón de vehículos |
| `multas_corte_anterior.csv` | `multas reporte - penalties.csv` | Corte anterior |
| `multas_corte_actual.xlsx` | `reporte_andy_tareas.xlsx` | Corte actual |

El pipeline calcula tamaño y SHA-256 de cada archivo y los guarda en la tabla
`fuentes` y en `data/processed/reporte_calidad.json`.

Las fechas exactas de extracción no están en los archivos. Cuando se confirmen,
deben cargarse en `config/sources.json` sin renombrar las fuentes.


El archivo local reporte_andy-completo.json complementa el XLSX con las respuestas originales. Ver docs/integracion_reporte_completo.md. Debe estar disponible para regenerar la base; no se versiona por contener información operativa.

