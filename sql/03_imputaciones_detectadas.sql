-- Distribución de categorías detectadas en CABA actual.
-- Una acta puede aparecer en más de una fila.
SELECT
    grupo_detectado,
    actas_con_imputacion,
    vehiculos,
    actas_con_grupo_principal
FROM v_resumen_imputaciones_caba_actual
ORDER BY actas_con_imputacion DESC;

-- Cantidad de grupos diferentes por acta.
SELECT
    cantidad_grupos,
    COUNT(*) AS actas
FROM (
    SELECT
        clave_acta,
        COUNT(*) AS cantidad_grupos
    FROM v_imputaciones_caba_actual
    GROUP BY clave_acta
)
GROUP BY cantidad_grupos
ORDER BY cantidad_grupos;

-- Actas con varias conductas, sin repetir el monto.
SELECT
    clave_acta,
    patente,
    nro_acta,
    fecha_infraccion,
    GROUP_CONCAT(grupo_detectado, ' | ') AS grupos_detectados,
    MAX(descripcion) AS descripcion
FROM v_imputaciones_caba_actual
GROUP BY clave_acta, patente, nro_acta, fecha_infraccion
HAVING COUNT(*) > 1
ORDER BY fecha_infraccion DESC;

-- Ejemplo seguro para sumar montos de actas que contienen velocidad:
-- se seleccionan claves distintas antes de volver a la tabla monetaria.
WITH actas_velocidad AS (
    SELECT DISTINCT clave_acta
    FROM v_imputaciones_caba_actual
    WHERE grupo_detectado = 'Velocidad'
)
SELECT
    COUNT(*) AS actas,
    SUM(m.monto) AS monto_informado
FROM v_multas_caba_actual AS m
INNER JOIN actas_velocidad AS v USING (clave_acta);
