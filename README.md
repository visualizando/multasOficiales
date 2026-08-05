# Multas de vehículos oficiales del GCBA

Proyecto reproducible para integrar el padrón de vehículos con dos cortes de
multas y analizar su evolución.

## Tecnología

- Python para lectura, normalización y controles.
- pandas para transformar CSV/XLSX.
- SQLite como base analítica portable y autocontenida.
- CSV comprimido como salida interoperable.

SQLite es suficiente para el volumen actual y no agrega dependencias. Si el
proyecto crece a muchos cortes o millones de filas, la misma estructura puede
migrarse a DuckDB.

## Estructura

```text
config/          configuración y metadatos de las fuentes
data/raw/        fuentes originales; no editar
data/processed/  base y exportaciones regenerables
docs/            metodología y diccionario de datos
scripts/         comandos de ejecución
src/             código del pipeline
```

## Primera ejecución

En PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\scripts\run_pipeline.ps1 -Python .\.venv\Scripts\python.exe
```

Si pandas y openpyxl ya están instalados:

```powershell
python src\build_database.py
```

## Productos

- `data/processed/multas_oficiales.sqlite`: base principal.
- `data/processed/multas_snapshots.csv.gz`: los dos cortes en formato largo.
- `data/processed/multas_evolucion.csv.gz`: comparación antes/ahora.
- `data/processed/reporte_calidad.json`: hashes, conteos y controles.

Cada ejecución vuelve a leer `data/raw`, reconstruye los productos y falla si
encuentra claves duplicadas, columnas inesperadas, patentes fuera del padrón o
fechas de infracción inválidas.

## Consulta rápida

Desde Python:

```python
import sqlite3
import pandas as pd

con = sqlite3.connect("data/processed/multas_oficiales.sqlite")
resumen = pd.read_sql_query("SELECT * FROM v_resumen_evolucion", con)
print(resumen)
```

## Decisiones metodológicas

- La clave de una acta es `patente + número de acta`.
- Se preservan todos los textos originales y se agregan versiones normalizadas.
- Los duplicados exactos se apartan y quedan documentados.
- Una acta que desaparece se llama `ya_no_visible`; la base no presume que fue
  pagada o anulada.
- Las fechas de extracción exactas deben completarse en `config/sources.json`
  cuando estén confirmadas.

