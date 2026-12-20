# Preparación de ubicaciones para el mapa

Ejecutar `python src/prepare_locations.py` después de construir la base. Los comandos `scripts/run_pipeline.ps1` y `.cmd` también realizan esta etapa.

Los resultados quedan en `data/processed/locations/`, con un README legible, grupos, cola de consultas y casos para revisar.

## Reglas

- Conservar siempre el texto original y el vínculo patente + acta → grupo.
- Unificar mayúsculas, acentos, abreviaturas verificadas y decimales de kilómetros equivalentes.
- Agrupar calles por tramo de cien números, como aproximación de cuadra. No afirmar que es una cuadra física ni ubicar cada infracción en una puerta inventada.
- Elegir para geocodificar una altura realmente informada dentro del grupo. Si solo hay un rango, dejar pendiente.
- Conservar sentidos de circulación y textos originales, aunque compartan el punto representativo del kilómetro.
- No fusionar kilómetros distintos, ramales no identificados, alturas cero ni calles solo porque sus nombres se parezcan.
- Los parecidos se exportan como sugerencias de revisión, no como equivalencias aprobadas.

## Próxima etapa

La API de [USIG del GCBA](https://usig.buenosaires.gob.ar/apis/) admite normalización y geocodificación de direcciones e intersecciones. La cola contiene únicamente esos formatos. Primero validar la dirección normalizada y luego guardar respuesta, coordenadas, precisión y fecha en una caché por query_id. Reutilizarla en futuras ejecuciones y conservar fallos/ambigüedades para revisión. No tomar automáticamente el primer resultado ambiguo.

Para autopistas se necesitan puntos de referencia de kilómetros, cámaras o peajes; no tratar un kilómetro como altura domiciliaria. Esos grupos ya están deduplicados y separados en la revisión.

Pruebas: `python -m unittest discover -s src -p test_prepare_locations.py`.
