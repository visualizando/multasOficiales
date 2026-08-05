# Universos de análisis y taxonomía de infracciones

## Universo editorial

`universo_analisis` separa cada acta en uno de dos conjuntos:

- `caba_principal`: infracciones informadas por la jurisdicción Ciudad Autónoma
  de Buenos Aires. Es el universo recomendado para estadísticas principales y
  comparaciones entre cortes.
- `fuera_caba_exploratorio`: infracciones informadas por provincia o municipios.
  Su cobertura cambia mucho entre cortes y no debe tratarse como exhaustiva.

La asignación depende de la jurisdicción de la fuente, no de una geocodificación
del lugar físico de la infracción.

## Clasificación temática

Las reglas se encuentran en `config/taxonomia_infracciones.json`. Se evalúan por
prioridad sobre `descripcion_normalizada`.

- `grupo_infraccion`: primer grupo coincidente según la prioridad declarada.
- `grupos_infraccion_detectados`: todos los grupos encontrados, separados por
  ` | `. Conserva la naturaleza compuesta de algunas actas.
- `regla_grupo_principal`: identificador de la regla que produjo el grupo
  principal; `sin_regla` corresponde a `Otros`.
- `taxonomia_version`: versión aplicada durante la construcción.

Ejemplo: una descripción que combina exceso de velocidad e incumplimiento de
identificación queda en `Velocidad` como grupo principal y conserva ambas
categorías en `grupos_infraccion_detectados`.

La tabla SQLite `taxonomia_infracciones` reproduce las reglas usadas. La tabla
`metadata` registra versión y SHA-256 del archivo de taxonomía.

## Grupos principales

- Velocidad
- Peajes y barreras de autopista
- Circulación restringida
- Semáforos y cruces ferroviarios
- Peatones y prioridad de paso
- Celular y otras distracciones
- Cinturón y casco
- Alcohol y drogas
- Estacionamiento y detención
- Maniobras y conducción riesgosa
- Documentación e identificación
- Estado y equipamiento del vehículo
- Carga y transporte
- Administrativas y otras obligaciones
- Otros

`Otros` no debe reclasificarse automáticamente sin revisar sus descripciones.

## Vistas recomendadas

- `v_multas_caba_actual`
- `v_multas_caba_anterior`
- `v_multas_fuera_caba_actual`
- `v_multas_fuera_caba_anterior`
- `v_resumen_evolucion_universo`
- `v_resumen_grupos_caba_actual`
- `v_resumen_ministerio_caba_actual`
