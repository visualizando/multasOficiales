"""Integrate original responses without exporting infrastructure or personal metadata."""
import json
import re
from datetime import datetime, timezone, timedelta
from collections import Counter
from pathlib import Path
import pandas as pd


def identifier(value):
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


def enrich_current(current, path):
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    existing = set(current.clave_acta)
    records = {}
    duplicates = 0
    for task in document["tables"]["tasks"]:
        for penalty in (task.get("output") or {}).get("penalties", []):
            plate = identifier(task["search_value"])
            number = identifier(penalty.get("nroActa") or penalty["unique_id"])
            key = plate + "|" + number
            meta = penalty.get("metadata") or {}
            raw_time = meta.get("emitted_at_raw")
            local_time = raw_time if raw_time and re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", raw_time) else None
            record = dict(clave_acta=key, patente=plate, nro_acta=number,
                lugar=meta.get("Lugar"), fecha_hora_local=local_time,
                estado_acta=meta.get("Estado del acta"), autoridad=penalty.get("authority"),
                requiere_controlador=penalty.get("requires_controller"),
                consulta_fecha=task.get("completed_at"), jurisdiccion_runner=task["runner"],
                monto_json=penalty.get("amount"), descripcion_json=penalty.get("description"),
                fecha_json=penalty.get("infracted_at") or penalty.get("emitted_at"), en_xlsx=int(key in existing))
            if key in records:
                duplicates += 1
                if any(records[key][field] != record[field] for field in ["monto_json", "fecha_hora_local", "lugar", "descripcion_json"]):
                    raise ValueError(f"Conflicting JSON records: {key}")
            records[key] = record
    metadata = pd.DataFrame(records.values())
    matched = metadata.loc[metadata.en_xlsx.eq(1)].set_index("clave_acta")
    if existing - set(matched.index):
        raise ValueError("Some XLSX acts have no corresponding original response")
    enriched = current.copy()
    for column in ["lugar", "fecha_hora_local", "estado_acta", "consulta_fecha"]:
        enriched[column] = enriched.clave_acta.map(matched[column])
    for column in ["autoridad", "requiere_controlador"]:
        enriched[column] = enriched.clave_acta.map(matched[column]).combine_first(enriched[column])
    report = dict(source=Path(path).name, exported_at=document["metadata"]["started_at"],
        tasks=len(document["tables"]["tasks"]),
        task_statuses=dict(Counter(t["status"] for t in document["tables"]["tasks"])),
        unique_acts=len(metadata), duplicate_acts=duplicates, matched_acts=len(matched),
        additional_acts=json.loads(metadata.loc[metadata.en_xlsx.eq(0)].to_json(orient="records")),
        acts_with_place=int(enriched.lugar.notna().sum()),
        acts_with_local_time=int(enriched.fecha_hora_local.notna().sum()),
        amount_differences=int((enriched.monto.fillna(-1) != enriched.clave_acta.map(matched.monto_json).fillna(-1)).sum()))
    local_dates = pd.to_datetime(enriched["fecha_hora_local"], errors="raise")
    has_local = local_dates.notna()
    report["corrected_local_dates"] = int((enriched.loc[has_local, "fecha_infraccion"].dt.date != local_dates.loc[has_local].dt.date).sum())
    enriched["fecha_infraccion_xlsx"] = enriched["fecha_infraccion"]
    enriched.loc[has_local, "fecha_infraccion"] = local_dates.loc[has_local]
    additions = []
    jurisdictions = {"arg.entre-rios.entre-rios": "Entre Ríos", "arg.santa-fe.santa-fe": "Santa Fe"}
    for record in report["additional_acts"]:
        if record["jurisdiccion_runner"] not in jurisdictions:
            raise ValueError("Unknown additional jurisdiction")
        date = datetime.fromisoformat(record["fecha_json"].replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=-3))).replace(tzinfo=None)
        additions.append(dict(snapshot="actual", clave_acta=record["clave_acta"], patente=record["patente"],
            patente_original=record["patente"], nro_acta=record["nro_acta"], nro_acta_original=record["nro_acta"],
            jurisdiccion=jurisdictions[record["jurisdiccion_runner"]], jurisdiccion_original=jurisdictions[record["jurisdiccion_runner"]],
            fecha_infraccion=date, monto=record["monto_json"], descripcion=record["descripcion_json"],
            autoridad=record["autoridad"], requiere_controlador=record["requiere_controlador"],
            archivo_fuente="data/raw/" + Path(path).name, fila_fuente=None))
    if additions:
        from build_database import normalize_text
        extra = pd.DataFrame(additions)
        extra["descripcion_normalizada"] = extra.descripcion.map(normalize_text)
        enriched = pd.concat([enriched, extra], ignore_index=True)
    return enriched, metadata, report



