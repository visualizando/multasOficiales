# Integración del reporte completo

`data/raw/reporte_andy-completo.json` contiene las respuestas de las consultas del 5 de agosto de 2026. El 6 de octubre de 2026 es la fecha de exportación, no una nueva consulta de multas.

El pipeline conserva el XLSX como base y cruza por patente + número de acta. En Vicente López usa `nroActa`, porque `unique_id` identifica la causa. Deduplica respuestas repetidas y verifica que monto, descripción, lugar y horario no entren en conflicto; los textos de autoridad pueden variar en sus avisos administrativos.

Se incorporan lugar, horario local explícito, estado del acta, autoridad, requisito de controlador y fecha de consulta. Los horarios se toman de `emitted_at_raw` cuando contiene fecha y hora completas; no se infieren a partir del valor 12:00 del XLSX. La fecha y hora local original reemplaza la fecha del XLSX cuando está disponible; se conserva la anterior en fecha_infraccion_xlsx. Esto corrige 1.982 actas de las 21 a las 23 que aparecían con fecha del día siguiente por conversión a UTC.

Las actas adicionales de Entre Ríos y Santa Fe se agregan al universo fuera de CABA. Para ellas se utiliza `infracted_at` o, si no está, `emitted_at`, convertido a UTC-3. No se incluyen en el gráfico de horarios de CABA.

Productos de auditoría:

- `data/processed/reporte_integracion_json.json`: hash, coincidencias, duplicados, diferencias de montos y actas adicionales.
- `metadatos_actas` en SQLite: campos seleccionados por acta.
- `reporte_calidad.json`: controles y resumen de integración.

El JSON original incluye información operativa, datos de terceros y enlaces firmados. Permanece local y está excluido de Git. El dashboard solo exporta campos seleccionados de multas y agregados; no exporta logs, credenciales, datos de infractores ni URLs de archivos.

Para regenerar:

```powershell
python src/build_database.py
python src/export_dashboard_data.py
```

