"""Construye la base analítica reproducible de multas de vehículos oficiales."""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sqlite3
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "sources.json"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DATABASE_PATH = PROCESSED_DIR / "multas_oficiales.sqlite"
SNAPSHOTS_EXPORT = PROCESSED_DIR / "multas_snapshots.csv.gz"
EVOLUTION_EXPORT = PROCESSED_DIR / "multas_evolucion.csv.gz"
IMPUTATIONS_EXPORT = PROCESSED_DIR / "imputaciones_detectadas.csv.gz"
QUALITY_PATH = PROCESSED_DIR / "reporte_calidad.json"


JURISDICTION_MAP = {
    "CAPITAL FEDERAL": "Ciudad Autónoma de Buenos Aires",
    "PROVINCIA BUENOS AIRES": "Provincia de Buenos Aires",
    "BUENOS AIRES": "Provincia de Buenos Aires",
    "LOMAS DE ZAMORA": "Lomas de Zamora",
    "LANUS": "Lanús",
    "EZEIZA": "Ezeiza",
    "AVELLANEDA": "Avellaneda",
    "TRES DE FEBRERO": "Tres de Febrero",
    "BERISSO": "Berisso",
    "CANUELAS": "Cañuelas",
    "HURLINGHAM": "Hurlingham",
    "VICENTE LOPEZ": "Vicente López",
    "LA PLATA": "La Plata",
}


def ascii_key(value: Any) -> str | None:
    if pd.isna(value):
        return None
    decoded = html.unescape(str(value).strip())
    text = unicodedata.normalize("NFKD", decoded)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"\s+", " ", text).strip().upper()
    return text or None


def normalize_text(value: Any) -> str | None:
    key = ascii_key(value)
    return key.lower() if key else None


def normalize_identifier(series: pd.Series) -> pd.Series:
    normalized = (
        series.astype("string")
        .str.strip()
        .str.upper()
        .str.replace(r"[^A-Z0-9]", "", regex=True)
    )
    return normalized.mask(normalized.eq(""), pd.NA)


def normalize_jurisdiction(value: Any) -> str | None:
    key = ascii_key(value)
    if key is None:
        return None
    return JURISDICTION_MAP.get(key, str(value).strip())


def normalize_yes_no(value: Any) -> int | None:
    key = ascii_key(value)
    if key in {"SI", "YES", "TRUE", "1"}:
        return 1
    if key in {"NO", "FALSE", "0"}:
        return 0
    return None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def row_payload(row: pd.Series) -> str:
    return json.dumps(row.to_dict(), ensure_ascii=False, default=str, sort_keys=True)


def reject_rows(
    frame: pd.DataFrame,
    mask: pd.Series,
    snapshot: str,
    source_file: str,
    reason: str,
) -> pd.DataFrame:
    rejected = frame.loc[mask].copy()
    if rejected.empty:
        return pd.DataFrame(
            columns=["snapshot", "archivo_fuente", "fila_fuente", "motivo", "contenido_json"]
        )
    return pd.DataFrame(
        {
            "snapshot": snapshot,
            "archivo_fuente": source_file,
            "fila_fuente": rejected["_fila_fuente"].astype("int64"),
            "motivo": reason,
            "contenido_json": rejected.apply(row_payload, axis=1),
        }
    )


def load_config() -> dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as handle:
        config = json.load(handle)
    for source in config["sources"].values():
        path = (PROJECT_ROOT / source["path"]).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"No existe la fuente declarada: {path}")
        source["absolute_path"] = path
    taxonomy_path = (PROJECT_ROOT / config["taxonomy"]["path"]).resolve()
    if not taxonomy_path.is_file():
        raise FileNotFoundError(f"No existe la taxonomía declarada: {taxonomy_path}")
    config["taxonomy"]["absolute_path"] = taxonomy_path
    return config


def load_taxonomy(config: dict[str, Any]) -> tuple[dict[str, Any], pd.DataFrame]:
    path: Path = config["taxonomy"]["absolute_path"]
    with path.open("r", encoding="utf-8") as handle:
        taxonomy = json.load(handle)
    rules = sorted(taxonomy["reglas"], key=lambda rule: rule["prioridad"])
    ids = [rule["id"] for rule in rules]
    priorities = [rule["prioridad"] for rule in rules]
    if len(ids) != len(set(ids)):
        raise ValueError("La taxonomía contiene identificadores de regla duplicados")
    if len(priorities) != len(set(priorities)):
        raise ValueError("La taxonomía contiene prioridades duplicadas")
    for rule in rules:
        re.compile(rule["patron"])
    taxonomy["reglas"] = rules
    rules_frame = pd.DataFrame(rules)
    rules_frame["taxonomia_version"] = taxonomy["version"]
    return taxonomy, rules_frame


def enrich_penalties(frame: pd.DataFrame, taxonomy: dict[str, Any]) -> pd.DataFrame:
    enriched = frame.copy()
    enriched["universo_analisis"] = enriched["jurisdiccion"].map(
        lambda value: (
            "caba_principal"
            if ascii_key(value) == "CIUDAD AUTONOMA DE BUENOS AIRES"
            else "fuera_caba_exploratorio"
        )
    )
    default_group = taxonomy["grupo_por_defecto"]
    separator = taxonomy["separador_multietiqueta"]
    normalized = enriched["descripcion_normalizada"].fillna("")
    primary = pd.Series(default_group, index=enriched.index, dtype="string")
    detected = pd.Series("", index=enriched.index, dtype="string")
    primary_rule = pd.Series(pd.NA, index=enriched.index, dtype="string")

    for rule in taxonomy["reglas"]:
        matches = normalized.str.contains(rule["patron"], regex=True, na=False)
        first_match = matches & primary.eq(default_group)
        primary.loc[first_match] = rule["grupo"]
        primary_rule.loc[first_match] = rule["id"]
        empty = matches & detected.eq("")
        populated = matches & detected.ne("")
        detected.loc[empty] = rule["grupo"]
        detected.loc[populated] = detected.loc[populated] + separator + rule["grupo"]

    enriched["grupo_infraccion"] = primary
    enriched["grupos_infraccion_detectados"] = detected.mask(detected.eq(""), default_group)
    enriched["regla_grupo_principal"] = primary_rule.fillna("sin_regla")
    enriched["taxonomia_version"] = taxonomy["version"]
    return enriched


def build_detected_offenses(
    snapshots: pd.DataFrame, taxonomy: dict[str, Any]
) -> pd.DataFrame:
    base_columns = [
        "snapshot",
        "clave_acta",
        "patente",
        "nro_acta",
        "universo_analisis",
        "fecha_infraccion",
        "descripcion",
        "grupo_infraccion",
        "grupos_infraccion_detectados",
        "taxonomia_version",
    ]
    offenses = snapshots[base_columns].copy()
    separator = taxonomy["separador_multietiqueta"]
    offenses["grupo_detectado"] = offenses["grupos_infraccion_detectados"].str.split(
        separator, regex=False
    )
    offenses = offenses.explode("grupo_detectado", ignore_index=True)
    offenses["grupo_detectado"] = offenses["grupo_detectado"].str.strip()
    offenses["es_grupo_principal"] = offenses["grupo_detectado"].eq(
        offenses["grupo_infraccion"]
    ).astype("int8")

    rule_lookup = pd.DataFrame(
        [
            {
                "grupo_detectado": rule["grupo"],
                "regla_detectada": rule["id"],
                "prioridad_regla": rule["prioridad"],
            }
            for rule in taxonomy["reglas"]
        ]
    ).sort_values("prioridad_regla").drop_duplicates("grupo_detectado")
    offenses = offenses.merge(rule_lookup, on="grupo_detectado", how="left", validate="many_to_one")
    offenses["regla_detectada"] = offenses["regla_detectada"].fillna("sin_regla")
    offenses["prioridad_regla"] = pd.to_numeric(
        offenses["prioridad_regla"], errors="coerce"
    ).astype("Int64")

    final_columns = [
        "snapshot",
        "clave_acta",
        "patente",
        "nro_acta",
        "universo_analisis",
        "fecha_infraccion",
        "grupo_detectado",
        "es_grupo_principal",
        "regla_detectada",
        "prioridad_regla",
        "taxonomia_version",
        "descripcion",
    ]
    return offenses[final_columns].sort_values(
        ["snapshot", "clave_acta", "prioridad_regla"], na_position="last"
    ).reset_index(drop=True)


def load_fleet(source: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    path: Path = source["absolute_path"]
    raw = pd.read_csv(path, encoding="utf-8-sig", low_memory=False)
    expected = ["Dominio", "Marca", "Modelo", "Año", "Tipo", "Ministerio"]
    if list(raw.columns) != expected:
        raise ValueError(f"Columnas inesperadas en flota: {list(raw.columns)}")

    vehicles = raw.rename(
        columns={
            "Dominio": "patente_original",
            "Marca": "marca",
            "Modelo": "modelo",
            "Año": "anio",
            "Tipo": "tipo",
            "Ministerio": "ministerio",
        }
    ).copy()
    vehicles["patente"] = normalize_identifier(vehicles["patente_original"])
    vehicles["anio"] = pd.to_numeric(vehicles["anio"], errors="coerce").astype("Int64")
    vehicles["archivo_fuente"] = source["path"]
    vehicles = vehicles[
        ["patente", "patente_original", "marca", "modelo", "anio", "tipo", "ministerio", "archivo_fuente"]
    ]

    if vehicles["patente"].isna().any():
        raise ValueError("La flota contiene patentes vacías después de normalizar")
    if vehicles["patente"].duplicated().any():
        duplicates = vehicles.loc[vehicles["patente"].duplicated(False), "patente"].tolist()
        raise ValueError(f"La flota contiene patentes duplicadas: {duplicates[:10]}")

    stats = {
        "filas_originales": int(len(raw)),
        "filas_aceptadas": int(len(vehicles)),
        "duplicados_exactos": int(raw.duplicated().sum()),
        "filas_rechazadas": 0,
    }
    return vehicles, stats


def clean_penalty_frame(
    raw: pd.DataFrame,
    snapshot: str,
    source: dict[str, Any],
    column_map: dict[str, str],
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    source_file = source["path"]
    raw = raw.copy()
    raw["_fila_fuente"] = range(2, len(raw) + 2)
    content_columns = [column for column in raw.columns if column != "_fila_fuente"]
    duplicate_mask = raw[content_columns].duplicated(keep="first")
    rejected_duplicates = reject_rows(
        raw, duplicate_mask, snapshot, source_file, "duplicado_exacto"
    )
    deduplicated = raw.loc[~duplicate_mask].rename(columns=column_map).copy()

    standard_columns = [
        "patente_original",
        "nro_acta_original",
        "jurisdiccion_original",
        "fecha_infraccion_original",
        "monto_original",
        "fecha_vencimiento_original",
        "descripcion",
        "autoridad",
        "requiere_controlador_original",
        "error_fuente",
        "_fila_fuente",
    ]
    for column in standard_columns:
        if column not in deduplicated.columns:
            deduplicated[column] = pd.NA

    deduplicated["patente"] = normalize_identifier(deduplicated["patente_original"])
    deduplicated["nro_acta"] = normalize_identifier(deduplicated["nro_acta_original"])
    missing_key_mask = deduplicated["patente"].isna() | deduplicated["nro_acta"].isna()
    rejected_missing = reject_rows(
        deduplicated,
        missing_key_mask,
        snapshot,
        source_file,
        "clave_patente_acta_incompleta",
    )
    accepted = deduplicated.loc[~missing_key_mask].copy()
    accepted["clave_acta"] = accepted["patente"] + "|" + accepted["nro_acta"]

    if accepted["clave_acta"].duplicated().any():
        examples = accepted.loc[accepted["clave_acta"].duplicated(False), "clave_acta"].tolist()
        raise ValueError(
            f"El corte {snapshot} contiene claves patente+acta no únicas: {examples[:10]}"
        )

    accepted["snapshot"] = snapshot
    accepted["jurisdiccion"] = accepted["jurisdiccion_original"].map(normalize_jurisdiction)
    accepted["fecha_infraccion"] = pd.to_datetime(
        accepted["fecha_infraccion_original"], errors="coerce"
    )
    accepted["monto"] = pd.to_numeric(accepted["monto_original"], errors="coerce")
    accepted["fecha_vencimiento"] = pd.to_datetime(
        accepted["fecha_vencimiento_original"], errors="coerce"
    )
    accepted["descripcion_normalizada"] = accepted["descripcion"].map(normalize_text)
    accepted["requiere_controlador"] = accepted["requiere_controlador_original"].map(
        normalize_yes_no
    )
    accepted["archivo_fuente"] = source_file
    accepted["fila_fuente"] = accepted["_fila_fuente"].astype("int64")

    final_columns = [
        "snapshot",
        "clave_acta",
        "patente",
        "patente_original",
        "nro_acta",
        "nro_acta_original",
        "jurisdiccion",
        "jurisdiccion_original",
        "fecha_infraccion",
        "monto",
        "fecha_vencimiento",
        "descripcion",
        "descripcion_normalizada",
        "autoridad",
        "requiere_controlador",
        "error_fuente",
        "archivo_fuente",
        "fila_fuente",
    ]
    accepted = accepted[final_columns].reset_index(drop=True)
    rejected = pd.concat([rejected_duplicates, rejected_missing], ignore_index=True)
    stats = {
        "filas_originales": int(len(raw)),
        "filas_aceptadas": int(len(accepted)),
        "duplicados_exactos": int(duplicate_mask.sum()),
        "filas_rechazadas": int(len(rejected_missing)),
        "fecha_minima": accepted["fecha_infraccion"].min(),
        "fecha_maxima": accepted["fecha_infraccion"].max(),
    }
    return accepted, rejected, stats


def load_previous(source: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    raw = pd.read_csv(source["absolute_path"], encoding="utf-8-sig", low_memory=False)
    expected = [
        "domain",
        "entity",
        "unique_id",
        "description",
        "authority",
        "amount",
        "emitted_at",
        "expires_at",
        "requires_controller",
        "error",
    ]
    if list(raw.columns) != expected:
        raise ValueError(f"Columnas inesperadas en corte anterior: {list(raw.columns)}")
    mapping = {
        "domain": "patente_original",
        "entity": "jurisdiccion_original",
        "unique_id": "nro_acta_original",
        "description": "descripcion",
        "authority": "autoridad",
        "amount": "monto_original",
        "emitted_at": "fecha_infraccion_original",
        "expires_at": "fecha_vencimiento_original",
        "requires_controller": "requiere_controlador_original",
        "error": "error_fuente",
    }
    return clean_penalty_frame(raw, "anterior", source, mapping)


def load_current(source: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    raw = pd.read_excel(
        source["absolute_path"], sheet_name=source.get("sheet", 0), engine="openpyxl"
    )
    expected = [
        "Patente",
        "Nro acta",
        "Jurisdicción",
        "Fecha infracción",
        "Monto",
        "Fecha vencimiento",
        "Descripción",
    ]
    if list(raw.columns) != expected:
        raise ValueError(f"Columnas inesperadas en corte actual: {list(raw.columns)}")
    mapping = {
        "Patente": "patente_original",
        "Nro acta": "nro_acta_original",
        "Jurisdicción": "jurisdiccion_original",
        "Fecha infracción": "fecha_infraccion_original",
        "Monto": "monto_original",
        "Fecha vencimiento": "fecha_vencimiento_original",
        "Descripción": "descripcion",
    }
    return clean_penalty_frame(raw, "actual", source, mapping)


def build_evolution(
    previous: pd.DataFrame, current: pd.DataFrame, vehicles: pd.DataFrame
) -> pd.DataFrame:
    compare_columns = [
        "clave_acta",
        "patente",
        "nro_acta",
        "jurisdiccion",
        "universo_analisis",
        "grupo_infraccion",
        "grupos_infraccion_detectados",
        "regla_grupo_principal",
        "taxonomia_version",
        "jurisdiccion_original",
        "fecha_infraccion",
        "monto",
        "fecha_vencimiento",
        "descripcion",
        "descripcion_normalizada",
        "autoridad",
        "requiere_controlador",
        "archivo_fuente",
        "fila_fuente",
    ]
    previous_wide = previous[compare_columns].add_suffix("_anterior").rename(
        columns={"clave_acta_anterior": "clave_acta"}
    )
    current_wide = current[compare_columns].add_suffix("_actual").rename(
        columns={"clave_acta_actual": "clave_acta"}
    )
    evolution = previous_wide.merge(current_wide, on="clave_acta", how="outer", validate="one_to_one")
    evolution["en_anterior"] = evolution["patente_anterior"].notna()
    evolution["en_actual"] = evolution["patente_actual"].notna()
    evolution["estado_comparacion"] = "persiste"
    evolution.loc[evolution["en_anterior"] & ~evolution["en_actual"], "estado_comparacion"] = (
        "ya_no_visible"
    )
    evolution.loc[~evolution["en_anterior"] & evolution["en_actual"], "estado_comparacion"] = "nueva"

    canonical_columns = [
        "patente",
        "nro_acta",
        "jurisdiccion",
        "universo_analisis",
        "grupo_infraccion",
        "grupos_infraccion_detectados",
        "regla_grupo_principal",
        "taxonomia_version",
        "jurisdiccion_original",
        "fecha_infraccion",
        "monto",
        "fecha_vencimiento",
        "descripcion",
        "descripcion_normalizada",
        "autoridad",
        "requiere_controlador",
    ]
    for column in canonical_columns:
        evolution[column] = evolution[f"{column}_actual"].where(
            evolution["en_actual"], evolution[f"{column}_anterior"]
        )

    evolution["en_anterior"] = evolution["en_anterior"].astype("int8")
    evolution["en_actual"] = evolution["en_actual"].astype("int8")
    fleet_columns = ["patente", "marca", "modelo", "anio", "tipo", "ministerio"]
    evolution = evolution.merge(
        vehicles[fleet_columns], on="patente", how="left", validate="many_to_one"
    )

    first_columns = [
        "clave_acta",
        "patente",
        "nro_acta",
        "estado_comparacion",
        "en_anterior",
        "en_actual",
        "marca",
        "modelo",
        "anio",
        "tipo",
        "ministerio",
        "jurisdiccion",
        "universo_analisis",
        "grupo_infraccion",
        "grupos_infraccion_detectados",
        "regla_grupo_principal",
        "taxonomia_version",
        "fecha_infraccion",
        "monto",
        "fecha_vencimiento",
        "descripcion",
        "descripcion_normalizada",
        "autoridad",
        "requiere_controlador",
    ]
    remaining = [column for column in evolution.columns if column not in first_columns]
    return evolution[first_columns + remaining].sort_values("clave_acta").reset_index(drop=True)


def build_checks(
    vehicles: pd.DataFrame,
    snapshots: pd.DataFrame,
    evolution: pd.DataFrame,
    offenses: pd.DataFrame,
    taxonomy: dict[str, Any],
) -> pd.DataFrame:
    fleet_plates = set(vehicles["patente"])
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, observed: Any, expected: Any, detail: str) -> None:
        checks.append(
            {
                "control": name,
                "estado": "OK" if ok else "ERROR",
                "observado": str(observed),
                "esperado": str(expected),
                "detalle": detail,
            }
        )

    add(
        "patentes_unicas_en_flota",
        vehicles["patente"].is_unique,
        vehicles["patente"].nunique(),
        len(vehicles),
        "La patente es la clave primaria del padrón.",
    )
    for snapshot, group in snapshots.groupby("snapshot", sort=False):
        add(
            f"claves_unicas_{snapshot}",
            group["clave_acta"].is_unique,
            group["clave_acta"].nunique(),
            len(group),
            "Cada corte debe tener una fila por patente y número de acta.",
        )
        outside = int((~group["patente"].isin(fleet_plates)).sum())
        add(
            f"patentes_fuera_de_flota_{snapshot}",
            outside == 0,
            outside,
            0,
            "Todas las multas deberían corresponder al padrón provisto.",
        )
        invalid_dates = int(group["fecha_infraccion"].isna().sum())
        add(
            f"fechas_infraccion_invalidas_{snapshot}",
            invalid_dates == 0,
            invalid_dates,
            0,
            "Las fechas se convierten a un tipo temporal normalizado.",
        )
    add(
        "claves_unicas_en_evolucion",
        evolution["clave_acta"].is_unique,
        evolution["clave_acta"].nunique(),
        len(evolution),
        "La tabla comparativa debe tener una fila por acta.",
    )
    valid_states = {"persiste", "ya_no_visible", "nueva"}
    observed_states = set(evolution["estado_comparacion"].dropna())
    add(
        "estados_de_comparacion_validos",
        observed_states <= valid_states,
        sorted(observed_states),
        sorted(valid_states),
        "No se interpreta ya_no_visible como pagada o anulada.",
    )
    valid_universes = {"caba_principal", "fuera_caba_exploratorio"}
    observed_universes = set(snapshots["universo_analisis"].dropna())
    add(
        "universos_de_analisis_validos",
        observed_universes == valid_universes,
        sorted(observed_universes),
        sorted(valid_universes),
        "CABA es el universo principal y el resto es exploratorio.",
    )
    valid_groups = {taxonomy["grupo_por_defecto"]} | {
        rule["grupo"] for rule in taxonomy["reglas"]
    }
    observed_groups = set(snapshots["grupo_infraccion"].dropna())
    add(
        "grupos_de_infraccion_validos",
        snapshots["grupo_infraccion"].notna().all() and observed_groups <= valid_groups,
        sorted(observed_groups),
        sorted(valid_groups),
        "Cada acta debe tener exactamente un grupo principal válido.",
    )
    current_caba = snapshots.loc[
        (snapshots["snapshot"] == "actual")
        & (snapshots["universo_analisis"] == "caba_principal")
    ]
    other_count = int(current_caba["grupo_infraccion"].eq(taxonomy["grupo_por_defecto"]).sum())
    other_rate = other_count / len(current_caba) if len(current_caba) else 1.0
    add(
        "cobertura_taxonomia_caba_actual",
        other_rate <= 0.05,
        f"{other_rate:.2%} ({other_count}/{len(current_caba)})",
        "<= 5% en Otros",
        "La taxonomía debe cubrir al menos 95% del universo editorial principal.",
    )
    offense_key_columns = ["snapshot", "clave_acta", "grupo_detectado"]
    add(
        "imputaciones_unicas_por_acta_y_grupo",
        not offenses.duplicated(offense_key_columns).any(),
        int(offenses.duplicated(offense_key_columns).sum()),
        0,
        "Una acta puede tener varios grupos, pero no repetir el mismo grupo.",
    )
    represented_acts = offenses[["snapshot", "clave_acta"]].drop_duplicates()
    add(
        "todas_las_actas_tienen_imputacion",
        len(represented_acts) == len(snapshots),
        len(represented_acts),
        len(snapshots),
        "Toda acta debe producir al menos una imputación, incluyendo Otros.",
    )
    principal_counts = offenses.groupby(["snapshot", "clave_acta"])[
        "es_grupo_principal"
    ].sum()
    invalid_principal = int(principal_counts.ne(1).sum())
    add(
        "una_imputacion_principal_por_acta",
        invalid_principal == 0,
        invalid_principal,
        0,
        "Cada acta debe conservar exactamente un grupo principal.",
    )
    monetary_columns = {"monto", "monto_original"} & set(offenses.columns)
    add(
        "imputaciones_sin_monto_repetido",
        not monetary_columns,
        sorted(monetary_columns),
        [],
        "Los montos permanecen únicamente en la tabla de actas.",
    )
    return pd.DataFrame(checks)


def file_inventory(
    config: dict[str, Any], stats: dict[str, dict[str, Any]]
) -> pd.DataFrame:
    records = []
    for source_id, source in config["sources"].items():
        path: Path = source["absolute_path"]
        source_stats = stats.get(source_id, {})
        records.append(
            {
                "fuente_id": source_id,
                "archivo": source["path"],
                "nombre_original": source.get("original_name", path.name),
                "formato": source["format"],
                "fecha_extraccion_declarada": source.get("extracted_at"),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
                **source_stats,
            }
        )
    return pd.DataFrame(records)


def sqlite_safe(frame: pd.DataFrame) -> pd.DataFrame:
    safe = frame.copy()
    for column in safe.select_dtypes(include=["datetime", "datetimetz"]).columns:
        safe[column] = safe[column].dt.strftime("%Y-%m-%d %H:%M:%S")
    return safe


def write_csv_gzip(frame: pd.DataFrame, destination: Path) -> None:
    temporary = destination.with_name(destination.name + ".tmp")
    frame.to_csv(temporary, index=False, encoding="utf-8", compression="gzip")
    os.replace(temporary, destination)


def write_database(
    vehicles: pd.DataFrame,
    snapshots: pd.DataFrame,
    evolution: pd.DataFrame,
    offenses: pd.DataFrame,
    rejected: pd.DataFrame,
    inventory: pd.DataFrame,
    checks: pd.DataFrame,
    taxonomy_rules: pd.DataFrame,
    schema_version: str,
    taxonomy: dict[str, Any],
    taxonomy_path: Path,
) -> None:
    temporary = DATABASE_PATH.with_suffix(".sqlite.tmp")
    if temporary.exists():
        temporary.unlink()

    connection = sqlite3.connect(temporary)
    try:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA foreign_keys = ON")
        sqlite_safe(vehicles).to_sql("vehiculos", connection, index=False, if_exists="replace")
        sqlite_safe(snapshots).to_sql("multas_snapshots", connection, index=False, if_exists="replace")
        sqlite_safe(evolution).to_sql("multas_evolucion", connection, index=False, if_exists="replace")
        sqlite_safe(offenses).to_sql(
            "imputaciones_detectadas", connection, index=False, if_exists="replace"
        )
        sqlite_safe(rejected).to_sql("filas_rechazadas", connection, index=False, if_exists="replace")
        sqlite_safe(inventory).to_sql("fuentes", connection, index=False, if_exists="replace")
        checks.to_sql("controles_calidad", connection, index=False, if_exists="replace")
        taxonomy_rules.to_sql(
            "taxonomia_infracciones", connection, index=False, if_exists="replace"
        )
        metadata = pd.DataFrame(
            [
                {
                    "schema_version": schema_version,
                    "taxonomia_version": taxonomy["version"],
                    "taxonomia_sha256": sha256_file(taxonomy_path),
                    "construido_utc": datetime.now(timezone.utc).isoformat(),
                    "pipeline": "src/build_database.py",
                }
            ]
        )
        metadata.to_sql("metadata", connection, index=False, if_exists="replace")

        connection.executescript(
            """
            CREATE UNIQUE INDEX ux_vehiculos_patente ON vehiculos(patente);
            CREATE UNIQUE INDEX ux_multas_snapshot_clave
                ON multas_snapshots(snapshot, clave_acta);
            CREATE INDEX ix_multas_snapshot_patente ON multas_snapshots(snapshot, patente);
            CREATE INDEX ix_multas_snapshot_fecha ON multas_snapshots(snapshot, fecha_infraccion);
            CREATE INDEX ix_multas_snapshot_jurisdiccion ON multas_snapshots(snapshot, jurisdiccion);
            CREATE INDEX ix_multas_snapshot_universo ON multas_snapshots(snapshot, universo_analisis);
            CREATE INDEX ix_multas_snapshot_grupo ON multas_snapshots(snapshot, grupo_infraccion);
            CREATE UNIQUE INDEX ux_evolucion_clave ON multas_evolucion(clave_acta);
            CREATE INDEX ix_evolucion_estado ON multas_evolucion(estado_comparacion);
            CREATE INDEX ix_evolucion_ministerio ON multas_evolucion(ministerio);
            CREATE INDEX ix_evolucion_universo ON multas_evolucion(universo_analisis);
            CREATE INDEX ix_evolucion_grupo ON multas_evolucion(grupo_infraccion);
            CREATE UNIQUE INDEX ux_imputaciones_clave_grupo
                ON imputaciones_detectadas(snapshot, clave_acta, grupo_detectado);
            CREATE INDEX ix_imputaciones_universo
                ON imputaciones_detectadas(snapshot, universo_analisis);
            CREATE INDEX ix_imputaciones_grupo
                ON imputaciones_detectadas(snapshot, grupo_detectado);

            CREATE VIEW v_multas_actual AS
            SELECT m.*, v.marca, v.modelo, v.anio, v.tipo, v.ministerio
            FROM multas_snapshots AS m
            LEFT JOIN vehiculos AS v USING (patente)
            WHERE m.snapshot = 'actual';

            CREATE VIEW v_multas_anterior AS
            SELECT m.*, v.marca, v.modelo, v.anio, v.tipo, v.ministerio
            FROM multas_snapshots AS m
            LEFT JOIN vehiculos AS v USING (patente)
            WHERE m.snapshot = 'anterior';

            CREATE VIEW v_multas_caba_actual AS
            SELECT * FROM v_multas_actual
            WHERE universo_analisis = 'caba_principal';

            CREATE VIEW v_multas_caba_anterior AS
            SELECT * FROM v_multas_anterior
            WHERE universo_analisis = 'caba_principal';

            CREATE VIEW v_multas_fuera_caba_actual AS
            SELECT * FROM v_multas_actual
            WHERE universo_analisis = 'fuera_caba_exploratorio';

            CREATE VIEW v_multas_fuera_caba_anterior AS
            SELECT * FROM v_multas_anterior
            WHERE universo_analisis = 'fuera_caba_exploratorio';

            CREATE VIEW v_resumen_evolucion AS
            SELECT
                estado_comparacion,
                COUNT(*) AS actas,
                COUNT(DISTINCT patente) AS vehiculos,
                SUM(CASE WHEN monto IS NOT NULL THEN monto ELSE 0 END) AS monto_informado,
                SUM(CASE WHEN monto IS NULL THEN 1 ELSE 0 END) AS actas_sin_monto
            FROM multas_evolucion
            GROUP BY estado_comparacion;

            CREATE VIEW v_resumen_evolucion_universo AS
            SELECT
                universo_analisis,
                estado_comparacion,
                COUNT(*) AS actas,
                COUNT(DISTINCT patente) AS vehiculos,
                SUM(CASE WHEN monto IS NOT NULL THEN monto ELSE 0 END) AS monto_informado,
                SUM(CASE WHEN monto IS NULL THEN 1 ELSE 0 END) AS actas_sin_monto
            FROM multas_evolucion
            GROUP BY universo_analisis, estado_comparacion;

            CREATE VIEW v_imputaciones_caba_actual AS
            SELECT i.*, v.marca, v.modelo, v.anio, v.tipo, v.ministerio
            FROM imputaciones_detectadas AS i
            LEFT JOIN vehiculos AS v USING (patente)
            WHERE i.snapshot = 'actual' AND i.universo_analisis = 'caba_principal';

            CREATE VIEW v_resumen_imputaciones_caba_actual AS
            SELECT
                grupo_detectado,
                COUNT(*) AS actas_con_imputacion,
                COUNT(DISTINCT patente) AS vehiculos,
                SUM(es_grupo_principal) AS actas_con_grupo_principal
            FROM imputaciones_detectadas
            WHERE snapshot = 'actual' AND universo_analisis = 'caba_principal'
            GROUP BY grupo_detectado;

            CREATE VIEW v_resumen_grupos_caba_actual AS
            SELECT
                grupo_infraccion,
                COUNT(*) AS actas,
                COUNT(DISTINCT patente) AS vehiculos,
                SUM(CASE WHEN monto IS NOT NULL THEN monto ELSE 0 END) AS monto_informado,
                SUM(CASE WHEN monto IS NULL THEN 1 ELSE 0 END) AS actas_sin_monto
            FROM multas_snapshots
            WHERE snapshot = 'actual' AND universo_analisis = 'caba_principal'
            GROUP BY grupo_infraccion;

            CREATE VIEW v_resumen_ministerio_actual AS
            SELECT
                v.ministerio,
                COUNT(DISTINCT v.patente) AS vehiculos_flota,
                COUNT(DISTINCT m.patente) AS vehiculos_con_multas,
                COUNT(m.clave_acta) AS actas,
                SUM(CASE WHEN m.monto IS NOT NULL THEN m.monto ELSE 0 END) AS monto_informado
            FROM vehiculos AS v
            LEFT JOIN multas_snapshots AS m
                ON v.patente = m.patente AND m.snapshot = 'actual'
            GROUP BY v.ministerio;

            CREATE VIEW v_resumen_ministerio_caba_actual AS
            SELECT
                v.ministerio,
                COUNT(DISTINCT v.patente) AS vehiculos_flota,
                COUNT(DISTINCT m.patente) AS vehiculos_con_multas,
                COUNT(m.clave_acta) AS actas,
                SUM(CASE WHEN m.monto IS NOT NULL THEN m.monto ELSE 0 END) AS monto_informado
            FROM vehiculos AS v
            LEFT JOIN multas_snapshots AS m
                ON v.patente = m.patente
                AND m.snapshot = 'actual'
                AND m.universo_analisis = 'caba_principal'
            GROUP BY v.ministerio;
            """
        )
        connection.commit()

        db_counts = {
            "vehiculos": connection.execute("SELECT COUNT(*) FROM vehiculos").fetchone()[0],
            "multas_snapshots": connection.execute(
                "SELECT COUNT(*) FROM multas_snapshots"
            ).fetchone()[0],
            "multas_evolucion": connection.execute(
                "SELECT COUNT(*) FROM multas_evolucion"
            ).fetchone()[0],
            "imputaciones_detectadas": connection.execute(
                "SELECT COUNT(*) FROM imputaciones_detectadas"
            ).fetchone()[0],
        }
        expected_counts = {
            "vehiculos": len(vehicles),
            "multas_snapshots": len(snapshots),
            "multas_evolucion": len(evolution),
            "imputaciones_detectadas": len(offenses),
        }
        if db_counts != expected_counts:
            raise RuntimeError(
                f"Los conteos escritos en SQLite no coinciden: {db_counts} != {expected_counts}"
            )
    finally:
        connection.close()

    os.replace(temporary, DATABASE_PATH)


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    config = load_config()
    taxonomy, taxonomy_rules = load_taxonomy(config)

    vehicles, fleet_stats = load_fleet(config["sources"]["flota"])
    previous, previous_rejected, previous_stats = load_previous(
        config["sources"]["anterior"]
    )
    current, current_rejected, current_stats = load_current(config["sources"]["actual"])
    from import_complete_report import enrich_current
    complete_path = config["sources"]["completo"]["absolute_path"]
    current, complete_metadata, complete_report = enrich_current(current, complete_path)
    complete_report["sha256"] = sha256_file(complete_path)
    previous = enrich_penalties(previous, taxonomy)
    current = enrich_penalties(current, taxonomy)
    snapshots = pd.concat([previous, current], ignore_index=True)
    rejected = pd.concat([previous_rejected, current_rejected], ignore_index=True)
    evolution = build_evolution(previous, current, vehicles)
    offenses = build_detected_offenses(snapshots, taxonomy)
    checks = build_checks(vehicles, snapshots, evolution, offenses, taxonomy)

    stats = {
        "flota": fleet_stats,
        "anterior": previous_stats,
        "actual": current_stats,
    }
    inventory = file_inventory(config, stats)

    failed = checks.loc[checks["estado"] != "OK"]
    if not failed.empty:
        raise RuntimeError(
            "Fallaron controles de calidad:\n" + failed.to_string(index=False)
        )

    write_database(
        vehicles,
        snapshots,
        evolution,
        offenses,
        rejected,
        inventory,
        checks,
        taxonomy_rules,
        config["schema_version"],
        taxonomy,
        config["taxonomy"]["absolute_path"],
    )
    with sqlite3.connect(DATABASE_PATH) as connection:
        complete_metadata.to_sql("metadatos_actas", connection, index=False, if_exists="replace")
    (PROCESSED_DIR / "reporte_integracion_json.json").write_text(json.dumps(complete_report, ensure_ascii=False, indent=2), encoding="utf-8")
    write_csv_gzip(snapshots, SNAPSHOTS_EXPORT)
    write_csv_gzip(evolution, EVOLUTION_EXPORT)
    write_csv_gzip(offenses, IMPUTATIONS_EXPORT)

    status_counts = evolution["estado_comparacion"].value_counts().to_dict()
    report = {
        "schema_version": config["schema_version"],
        "taxonomia": {
            "version": taxonomy["version"],
            "sha256": sha256_file(config["taxonomy"]["absolute_path"]),
        },
        "construido_utc": datetime.now(timezone.utc).isoformat(),
        "archivos": json.loads(inventory.to_json(orient="records", date_format="iso")),
        "integracion_json": complete_report,
        "conteos": {
            "vehiculos": int(len(vehicles)),
            "multas_anterior": int(len(previous)),
            "multas_actual": int(len(current)),
            "multas_snapshots": int(len(snapshots)),
            "imputaciones_detectadas": int(len(offenses)),
            "imputaciones_actual": int((offenses["snapshot"] == "actual").sum()),
            "imputaciones_caba_actual": int(
                (
                    (offenses["snapshot"] == "actual")
                    & (offenses["universo_analisis"] == "caba_principal")
                ).sum()
            ),
            "actas_union": int(len(evolution)),
            "filas_rechazadas_total": int(len(rejected)),
            "estados": {key: int(value) for key, value in status_counts.items()},
            "universos_actual": {
                key: int(value)
                for key, value in current["universo_analisis"].value_counts().items()
            },
            "grupos_caba_actual": {
                key: int(value)
                for key, value in current.loc[
                    current["universo_analisis"] == "caba_principal", "grupo_infraccion"
                ].value_counts().items()
            },
        },
        "controles": checks.to_dict(orient="records"),
        "nota": (
            "El estado ya_no_visible no distingue pago, anulación, resolución ni cambios "
            "de cobertura de la fuente."
        ),
    }
    temporary_report = QUALITY_PATH.with_suffix(".json.tmp")
    temporary_report.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    os.replace(temporary_report, QUALITY_PATH)

    print("Base construida correctamente")
    print(f"  Vehículos: {len(vehicles):,}")
    print(f"  Actas corte anterior: {len(previous):,}")
    print(f"  Actas corte actual: {len(current):,}")
    print(f"  Unión de actas: {len(evolution):,}")
    for status, count in status_counts.items():
        print(f"    {status}: {count:,}")
    print(f"  Filas rechazadas documentadas: {len(rejected):,}")
    current_caba = current[current["universo_analisis"] == "caba_principal"]
    other_count = int(current_caba["grupo_infraccion"].eq(taxonomy["grupo_por_defecto"]).sum())
    print(f"  Universo CABA actual: {len(current_caba):,}")
    print(f"  Grupo Otros en CABA actual: {other_count:,} ({other_count / len(current_caba):.2%})")
    current_caba_offenses = offenses.loc[
        (offenses["snapshot"] == "actual")
        & (offenses["universo_analisis"] == "caba_principal")
    ]
    print(f"  Imputaciones detectadas en CABA actual: {len(current_caba_offenses):,}")
    print(f"  SQLite: {DATABASE_PATH}")


if __name__ == "__main__":
    main()
