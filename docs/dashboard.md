# Dashboard exploratorio

El dashboard sirve como mesa de exploración previa a la producción gráfica de la nota. Su universo principal son las actas de CABA que aparecen en el corte actual.

## Regeneración

1. Ejecutar el pipeline principal para reconstruir `data/processed/multas_oficiales.sqlite`.
2. Instalar una sola vez las dependencias dentro de `dashboard` con `npm install`.
3. Ejecutar `scripts/build_dashboard.cmd`.

## Versión estática para DreamHost

Dentro de `dashboard`, ejecutar:

```bash
npm run build:dreamhost
```

El comando genera `dashboard/dist-static/` con las rutas preparadas para `https://test.soviet.com.ar/multas/`. Para publicar, subir por SFTP **el contenido de esa carpeta** al directorio remoto `multas/`. No subir la carpeta contenedora, `dist/`, el repositorio completo, los CSV ni la base SQLite.

La salida incluye un `index.html`, los recursos necesarios y un `.htaccess` mínimo que desactiva el listado de directorios. Si cambia la ruta pública, modificar el argumento `--base /multas/` del script `build:dreamhost`.

Para conservar la interactividad hay que subir **todo el contenido** regenerado de `dist-static`, incluidos `_next/` y `.htaccess`. El HTML se publica sin caché persistente para evitar que una portada vieja intente cargar archivos JavaScript de otra compilación.

El exportador `src/export_dashboard_data.py` consulta SQLite y escribe agregados en `dashboard/app/data/dashboard-data.json`. No exporta descripciones ni filas individuales.

## Gráficos incluidos

- panorama completo de la flota por organismo;
- boxplots de antigüedad estimada por organismo, con promedio, mediana y vehículos excepcionalmente antiguos;
- frecuencia por grupo principal y por todas las imputaciones detectadas;
- evolución entre cortes: persiste, nueva y ya no visible;
- scatter por vehículo: cantidad de actas versus proporción con conductas de riesgo;
- comparación de organismos por volumen, actas por vehículo de flota y porcentaje de riesgo;
- ranking de vehículos;
- serie mensual según fecha de infracción.
- distribución por día de la semana y peso de sábados y domingos por organismo;
- ranking de vehículos con varias actas en una misma fecha;
- resumen separado de actas fuera de CABA por jurisdicción, organismo, grupo principal y vehículo;
- carrusel final de hallazgos breves, calculados desde los mismos agregados del informe.

La sección de organismos vincula cada repartición con la autoridad superior registrada en el padrón de funcionarios de 2025. Esa referencia sirve para exploración y debe verificarse antes de publicar, porque el corte de autoridades no coincide con el corte actual de multas.

La antigüedad de la flota es una estimación calculada como `2026 - año de modelo`. Los outliers se identifican por organismo mediante la regla de Tukey: valores fuera de 1,5 veces el rango intercuartílico. El año de modelo no necesariamente coincide con el año de incorporación del vehículo a la flota.

Las distancias del capítulo fuera de CABA se calculan en línea recta entre centroides oficiales. Las coordenadas consultadas en la [API Georef Argentina](https://www.argentina.gob.ar/node/382958) se conservan en `data/reference/jurisdiction_centroids.csv`. Son una referencia entre jurisdicciones, no una estimación del recorrido ni del punto exacto de cada acta.

## Indicador de riesgo

Es exploratorio, no una escala legal de gravedad. Cuenta actas que contienen al menos una imputación de estos grupos: velocidad; semáforos y cruces ferroviarios; peatones y prioridad de paso; celular y otras distracciones; cinturón y casco; alcohol y drogas; maniobras y conducción riesgosa.

La definición está centralizada en `RISK_GROUPS` dentro del exportador. Antes de publicar la nota conviene transformarla en una taxonomía versionada y justificar cada inclusión.

## Precauciones editoriales

- “Ya no visible” no equivale a pagada o anulada.
- Fuera de CABA se muestra como universo exploratorio separado.
- La cobertura fuera de CABA no se considera exhaustiva ni comparable entre cortes.
- Los montos pertenecen al acta y nunca deben sumarse desde la tabla de imputaciones múltiples.
- La serie temporal refleja la fecha de infracción de las actas aún vigentes, no el flujo mensual completo de nuevas infracciones.
- La hora no es analizable: todas las actas fueron entregadas con `12:00`, valor tratado como relleno. No se clasifican horarios laborales, nocturnos ni fuera de hora.
- Una infracción de fin de semana no demuestra por sí sola un uso indebido del vehículo oficial.
- Varias actas para un vehículo en una fecha no implican necesariamente un único evento; sin hora real ni recorrido pueden corresponder a episodios distintos.
