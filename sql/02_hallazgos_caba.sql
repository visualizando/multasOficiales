-- Evolución comparable, separada del universo externo exploratorio
SELECT
    universo_analisis,
    estado_comparacion,
    actas,
    vehiculos,
    monto_informado,
    actas_sin_monto
FROM v_resumen_evolucion_universo
ORDER BY universo_analisis, estado_comparacion;

-- Grandes grupos en el corte actual de CABA
SELECT
    grupo_infraccion,
    actas,
    vehiculos,
    monto_informado,
    actas_sin_monto
FROM v_resumen_grupos_caba_actual
ORDER BY actas DESC;

-- Casos compuestos: grupo principal y todas las categorías detectadas
SELECT
    patente,
    nro_acta,
    fecha_infraccion,
    descripcion,
    grupo_infraccion,
    grupos_infraccion_detectados,
    ministerio
FROM v_multas_caba_actual
WHERE grupos_infraccion_detectados LIKE '% | %'
ORDER BY fecha_infraccion DESC;

-- Descripciones todavía clasificadas como Otros para revisión editorial
SELECT
    descripcion,
    COUNT(*) AS actas
FROM v_multas_caba_actual
WHERE grupo_infraccion = 'Otros'
GROUP BY descripcion
ORDER BY actas DESC, descripcion;
