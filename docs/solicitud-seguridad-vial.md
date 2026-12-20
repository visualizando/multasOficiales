# Pedido de acceso a información pública sobre vehículos oficiales

Solicito al Gobierno de la Ciudad de Buenos Aires los siguientes registros existentes para el período del 1 de enero de 2024 al 31 de julio de 2026, en formato digital reutilizable, con una fila por vehículo, salida o actuación según corresponda.

1. Padrón histórico por patente, organismo, dependencia, función, régimen de guardia, alta, baja y kilometraje mensual.
2. Para AD977LT, las órdenes de salida, partes de guardia y hojas de ruta de sábados y domingos entre las 0 y las 6. Para AF975NR y AC225JV, los registros equivalentes de las jornadas con actas por luz roja. Solicito fecha, horario, zona, motivo de servicio y constancia de emergencia si corresponde. Se pueden omitir nombres, domicilios personales y datos de pacientes.
3. Para cada acta de velocidad o luz roja, número, patente, fecha de recepción de la notificación, dependencia responsable, fecha de identificación del conductor si se completó, resolución y medidas de prevención, capacitación o control adoptadas con sus fechas.
4. Protocolos vigentes para reiteración de infracciones, identificación de responsables y seguimiento de actas. Cantidades de actuaciones iniciadas y resueltas por organismo y año.
5. Siniestros registrados por patente, fecha y lugar, con gravedad de las lesiones sin información identificatoria de terceros.
6. Importes abonados por organismo y reintegros de conductores por año.

Solicito entrega parcial si algún campo requiere reserva e indicación de los registros que no se llevan.

---

Para reproducir el informe local, ejecutar `python src/road_report.py` después de generar SQLite. El catálogo de cámaras queda en data/processed/cameras_gcba.csv. El exportador genera dashboard/app/data/road.json y dashboard/public/actas. Al actualizar el período revisar la portada y las cifras de cobertura antes de publicar.
