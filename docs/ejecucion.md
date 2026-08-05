# Ejecución reproducible

## Entorno nuevo

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\build_database.py
```

## Entorno con pandas y openpyxl instalados

```powershell
python src\build_database.py
```

## Lanzador para Windows

Si la política local bloquea scripts `.ps1`, usar el lanzador `.cmd`:

```powershell
.\scripts\run_pipeline.cmd .\.venv\Scripts\python.exe
```

El proceso puede ejecutarse repetidas veces. Reconstruye de manera atómica los
archivos de `data/processed` a partir de `data/raw` y detiene la ejecución si
falla un control de calidad.

