# Imputaciones detectadas

## Propósito

`imputaciones_detectadas` es una tabla hija de `multas_snapshots`. Permite que
una acta participe en más de un grupo temático sin convertir artificialmente
cada categoría en una multa independiente.

La unidad documental y monetaria continúa siendo la acta. La tabla hija no
incluye ningún campo de monto, para evitar duplicaciones en sumas o cálculos de
deuda.

## Clave y relación

Cada fila es única por:

```text
snapshot + clave_acta + grupo_detectado
```

Una acta produce al menos una fila y exactamente una de ellas tiene
`es_grupo_principal = 1`.

## Campos

- `snapshot`: corte anterior o actual.
- `clave_acta`, `patente`, `nro_acta`: vínculo con la acta original.
- `universo_analisis`: CABA principal o fuera de CABA exploratorio.
- `fecha_infraccion`: fecha de la acta.
- `grupo_detectado`: categoría temática presente en la descripción.
- `es_grupo_principal`: indica el grupo principal de la acta.
- `regla_detectada`, `prioridad_regla`: trazabilidad a la taxonomía.
- `taxonomia_version`: versión usada para clasificar.
- `descripcion`: texto completo de la fuente para auditoría.

## Cómo contar

- Cantidad de multas o actas: usar `multas_snapshots` y contar `clave_acta`.
- Actas que contienen una conducta: filtrar `imputaciones_detectadas` por grupo
  y contar actas distintas.
- Cantidad de categorías detectadas: contar filas de `imputaciones_detectadas`.
- Montos: usar exclusivamente `multas_snapshots` o `multas_evolucion`.

No debe sumarse dinero después de unir una acta con todas sus imputaciones.

## Vistas

- `v_imputaciones_caba_actual`: imputaciones actuales del universo principal,
  enriquecidas con los datos del vehículo.
- `v_resumen_imputaciones_caba_actual`: actas y vehículos por cada categoría
  detectada, distinguiendo cuántas veces fue además el grupo principal.

El archivo interoperable equivalente es
`data/processed/imputaciones_detectadas.csv.gz`.
