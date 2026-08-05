# Diccionario de datos

## Tablas principales

### `vehiculos`

Una fila por patente del padrón oficial.

- `patente`: dominio normalizado, clave única.
- `patente_original`: valor tal como llegó en la fuente.
- `marca`, `modelo`, `anio`, `tipo`, `ministerio`: atributos del vehículo.
- `archivo_fuente`: ruta relativa de procedencia.

### `multas_snapshots`

Una fila por combinación de corte, patente y número de acta.

- `snapshot`: `anterior` o `actual`.
- `clave_acta`: concatenación normalizada `patente|nro_acta`.
- `patente`, `nro_acta`: identificadores normalizados.
- `*_original`: texto recibido antes de normalizar.
- `jurisdiccion`: nombre homologado entre fuentes.
- `fecha_infraccion`, `fecha_vencimiento`: fechas convertidas.
- `monto`: monto informado; puede ser nulo.
- `descripcion`: texto original de la infracción.
- `descripcion_normalizada`: minúsculas, sin tildes y con espacios homologados.
- `autoridad`, `requiere_controlador`, `error_fuente`: campos disponibles sólo en
  algunas fuentes.
- `archivo_fuente`, `fila_fuente`: trazabilidad hasta el original.

### `multas_evolucion`

Una fila por acta presente en al menos uno de los cortes.

- `estado_comparacion`:
  - `persiste`: está en ambos cortes;
  - `nueva`: sólo está en el corte actual;
  - `ya_no_visible`: sólo está en el corte anterior.
- `en_anterior`, `en_actual`: indicadores binarios.
- Las columnas sin sufijo toman el valor del corte actual si el acta está allí;
  de lo contrario toman el anterior.
- Las columnas terminadas en `_anterior` y `_actual` permiten comparar cambios
  sin perder información.
- Incluye los atributos de la flota para analizar por organismo y tipo de vehículo.

`ya_no_visible` no significa necesariamente pagada o anulada.

## Auditoría

- `fuentes`: nombre original, ruta, SHA-256, tamaños y conteos de carga.
- `filas_rechazadas`: duplicados exactos y registros sin clave utilizable, con
  número de fila y contenido serializado.
- `controles_calidad`: resultados de las validaciones automáticas.
- `metadata`: versión del esquema y momento de construcción.

## Vistas útiles

- `v_multas_actual`
- `v_multas_anterior`
- `v_resumen_evolucion`
- `v_resumen_ministerio_actual`

