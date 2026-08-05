-- Conteos principales
SELECT snapshot, COUNT(*) AS actas, COUNT(DISTINCT patente) AS vehiculos
FROM multas_snapshots
GROUP BY snapshot
ORDER BY snapshot;

-- Flujo entre cortes
SELECT *
FROM v_resumen_evolucion
ORDER BY estado_comparacion;

-- Cobertura actual por organismo
SELECT
    ministerio,
    vehiculos_flota,
    vehiculos_con_multas,
    actas,
    ROUND(100.0 * vehiculos_con_multas / vehiculos_flota, 1) AS pct_flota_con_multas,
    ROUND(1.0 * actas / vehiculos_flota, 2) AS actas_por_vehiculo
FROM v_resumen_ministerio_actual
ORDER BY actas_por_vehiculo DESC;

-- Todos los controles deben devolver estado OK
SELECT *
FROM controles_calidad
ORDER BY control;
