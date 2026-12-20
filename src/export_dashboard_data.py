"""Exporta agregados del SQLite para el dashboard exploratorio.

No publica descripciones completas. La única apertura por vehículo corresponde
a casos editoriales destacados y conserva únicamente datos ya públicos.
"""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
from statistics import mean, median, quantiles


RISK_GROUPS = {
    "Velocidad",
    "Semáforos y cruces ferroviarios",
    "Peatones y prioridad de paso",
    "Celular y otras distracciones",
    "Cinturón y casco",
    "Alcohol y drogas",
    "Maniobras y conducción riesgosa",
}

MINISTRY_ALIASES = {
    "Jefatura de Gobierno": "Jefe de Gobierno",
}


def full_ministry_name(value: str) -> str:
    return value.split(" - ", 1)[1] if " - " in value else value


def load_authorities(path: Path) -> dict[str, dict[str, str]]:
    """Devuelve una autoridad superior por organismo, según el padrón 2025."""
    with path.open(encoding="latin-1", newline="") as source:
        source_rows = list(csv.DictReader(source))

    authorities: dict[str, dict[str, str]] = {}
    for row in source_rows:
        ministry = row["ministerio"].strip()
        if row["desc_rep"].strip() != ministry or row["car_sit_rev"].strip() != "Activo":
            continue
        authorities[ministry] = {
            "name": " ".join(row["ayn"].split()),
            "role": " ".join(row["lit_puesto"].split()),
            "sourceYear": "2025",
        }
    return authorities


def age_summary(vehicles: list[dict]) -> dict:
    ages = sorted(vehicle["age"] for vehicle in vehicles)
    q1, _, q3 = quantiles(ages, n=4, method="inclusive")
    iqr = q3 - q1
    lower_fence = q1 - 1.5 * iqr
    upper_fence = q3 + 1.5 * iqr
    inliers = [age for age in ages if lower_fence <= age <= upper_fence]
    outliers = [vehicle for vehicle in vehicles if vehicle["age"] < lower_fence or vehicle["age"] > upper_fence]
    outliers.sort(key=lambda vehicle: (-vehicle["age"], vehicle["plate"]))
    return {
        "vehicles": len(ages),
        "mean": round(mean(ages), 1),
        "median": round(median(ages), 1),
        "q1": round(q1, 1),
        "q3": round(q3, 1),
        "whiskerMin": min(inliers),
        "whiskerMax": max(inliers),
        "outliers": outliers,
    }


def rows(connection: sqlite3.Connection, sql: str, params: tuple = ()) -> list[dict]:
    cursor = connection.execute(sql, params)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def scalar(connection: sqlite3.Connection, sql: str, params: tuple = ()):
    return connection.execute(sql, params).fetchone()[0]


def es_number(value: int | float) -> str:
    if isinstance(value, float) and not value.is_integer():
        return f"{value:,.1f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{int(value):,}".replace(",", ".")


def haversine_km(origin: tuple[float, float], destination: tuple[float, float]) -> float:
    lat1, lon1 = map(radians, origin)
    lat2, lon2 = map(radians, destination)
    delta_lat, delta_lon = lat2 - lat1, lon2 - lon1
    value = sin(delta_lat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(delta_lon / 2) ** 2
    return 6371 * 2 * asin(sqrt(value))


def load_centroids(path: Path) -> dict[str, tuple[float, float]]:
    with path.open(encoding="utf-8", newline="") as source:
        return {
            row["jurisdiccion"]: (float(row["lat"]), float(row["lon"]))
            for row in csv.DictReader(source)
        }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=Path("data/processed/multas_oficiales.sqlite"))
    parser.add_argument("--authorities", type=Path, default=Path("data/raw/autoridades_superiores_y_funcionarios_2025.csv"))
    parser.add_argument("--centroids", type=Path, default=Path("data/reference/jurisdiction_centroids.csv"))
    parser.add_argument("--output", type=Path, default=Path("dashboard/app/data/dashboard-data.json"))
    args = parser.parse_args()

    connection = sqlite3.connect(args.db)
    connection.row_factory = sqlite3.Row
    risk_placeholders = ",".join("?" for _ in RISK_GROUPS)
    risk_params = tuple(sorted(RISK_GROUPS))
    authorities = load_authorities(args.authorities)
    centroids = load_centroids(args.centroids)

    fleet_vehicles = rows(connection, """
        SELECT patente AS plate, marca AS make, modelo AS model, anio AS year,
               ministerio AS ministry
        FROM vehiculos ORDER BY ministerio, patente
    """)
    for vehicle in fleet_vehicles:
        vehicle["age"] = 2026 - vehicle["year"]
        vehicle["ministryFullName"] = full_ministry_name(vehicle["ministry"])

    fleet_groups: dict[str, list[dict]] = {}
    for vehicle in fleet_vehicles:
        fleet_groups.setdefault(vehicle["ministry"], []).append(vehicle)

    fleet_by_ministry = []
    fleet_age_by_ministry = []
    for ministry, ministry_vehicles in fleet_groups.items():
        summary = age_summary(ministry_vehicles)
        fleet_by_ministry.append({
            "ministry": ministry,
            "fullName": full_ministry_name(ministry),
            "vehicles": len(ministry_vehicles),
            "share": round(100 * len(ministry_vehicles) / len(fleet_vehicles), 1),
            "meanAge": summary["mean"],
        })
        fleet_age_by_ministry.append({
            "ministry": ministry,
            "fullName": full_ministry_name(ministry),
            **summary,
        })
    fleet_by_ministry.sort(key=lambda item: (-item["vehicles"], item["fullName"]))
    fleet_age_by_ministry.sort(key=lambda item: (-item["mean"], item["fullName"]))
    fleet_age_overall = age_summary(fleet_vehicles)

    kpis = {
        "fleetVehicles": scalar(connection, "SELECT COUNT(*) FROM vehiculos"),
        "currentCabaActs": scalar(connection, "SELECT COUNT(*) FROM v_multas_caba_actual"),
        "currentCabaVehicles": scalar(connection, "SELECT COUNT(DISTINCT patente) FROM v_multas_caba_actual"),
        "currentOutsideActs": scalar(connection, "SELECT COUNT(*) FROM v_multas_fuera_caba_actual"),
        "currentCabaImputations": scalar(connection, "SELECT COUNT(*) FROM v_imputaciones_caba_actual"),
        "newCabaActs": scalar(connection, "SELECT COUNT(*) FROM multas_evolucion WHERE universo_analisis='caba_principal' AND estado_comparacion='nueva'"),
        "noLongerVisibleCabaActs": scalar(connection, "SELECT COUNT(*) FROM multas_evolucion WHERE universo_analisis='caba_principal' AND estado_comparacion='ya_no_visible'"),
    }

    primary_groups = rows(connection, """
        SELECT grupo_infraccion AS name, COUNT(*) AS acts,
               COUNT(DISTINCT patente) AS vehicles
        FROM v_multas_caba_actual
        GROUP BY grupo_infraccion ORDER BY acts DESC
    """)
    detected_groups = rows(connection, """
        SELECT grupo_detectado AS name, COUNT(*) AS imputations,
               COUNT(DISTINCT clave_acta) AS acts
        FROM v_imputaciones_caba_actual
        GROUP BY grupo_detectado ORDER BY imputations DESC
    """)

    amount_summary = rows(connection, """
        SELECT COUNT(*) AS acts,
               COUNT(monto) AS actsWithAmount,
               SUM(CASE WHEN monto IS NULL THEN 1 ELSE 0 END) AS actsWithoutAmount,
               ROUND(COALESCE(SUM(monto), 0), 2) AS amount,
               ROUND(AVG(monto), 2) AS averageAmount
        FROM v_multas_caba_actual
    """)[0]
    amount_summary["coverageShare"] = round(
        100 * amount_summary["actsWithAmount"] / amount_summary["acts"], 1
    )

    amount_by_ministry = rows(connection, """
        SELECT ministerio AS ministry, COUNT(*) AS acts,
               COUNT(monto) AS actsWithAmount,
               SUM(CASE WHEN monto IS NULL THEN 1 ELSE 0 END) AS actsWithoutAmount,
               ROUND(COALESCE(SUM(monto), 0), 2) AS amount,
               ROUND(AVG(monto), 2) AS averageAmount
        FROM v_multas_caba_actual
        GROUP BY ministerio
        ORDER BY amount DESC, acts DESC
    """)
    for item in amount_by_ministry:
        item["fullName"] = full_ministry_name(item["ministry"])
        item["coverageShare"] = round(100 * item["actsWithAmount"] / item["acts"], 1)
        item["amountShare"] = round(100 * item["amount"] / amount_summary["amount"], 1)

    amount_by_group = rows(connection, """
        SELECT grupo_infraccion AS name, COUNT(*) AS acts,
               COUNT(monto) AS actsWithAmount,
               SUM(CASE WHEN monto IS NULL THEN 1 ELSE 0 END) AS actsWithoutAmount,
               ROUND(COALESCE(SUM(monto), 0), 2) AS amount,
               ROUND(AVG(monto), 2) AS averageAmount
        FROM v_multas_caba_actual
        GROUP BY grupo_infraccion
        ORDER BY amount DESC, acts DESC
    """)
    for item in amount_by_group:
        item["coverageShare"] = round(100 * item["actsWithAmount"] / item["acts"], 1)
        item["amountShare"] = round(100 * item["amount"] / amount_summary["amount"], 1)

    speed_tier_definitions = [
        ("zeroToTenPercent", "De 0% a 10% sobre el límite", False),
        ("tenToThirtyPercent", "De 10% a 30% sobre el límite", False),
        ("overThirtyPercent", "Más de 30% y hasta 140 km/h", True),
        ("over140", "Más de 140 km/h", True),
        ("upToTenArterial", "Hasta 10 km/h sobre el límite (arteria)", False),
        ("tenToTwentyArterial", "Más de 10 y hasta 20 km/h (arteria)", False),
        ("overTwentyArterial", "Más de 20 km/h y hasta 140 km/h (arteria)", False),
        ("upToTwentyFastRoad", "Hasta 20 km/h sobre el límite (vía rápida)", False),
        ("twentyToFortyFastRoad", "Más de 20 y hasta 40 km/h (vía rápida)", False),
        ("overFortyFastRoad", "Más de 40 km/h y hasta 140 km/h (vía rápida)", False),
    ]
    speed_tiers = rows(connection, """
        WITH classified AS (
          SELECT patente,
            CASE
              WHEN descripcion_normalizada LIKE '%mas de 140km/h%'
                OR descripcion_normalizada LIKE '%+ de 140 km/h%' THEN 'over140'
              WHEN descripcion_normalizada LIKE '%30% mas de la velocidad permitida hasta 140km/h%' THEN 'overThirtyPercent'
              WHEN descripcion_normalizada LIKE '%10% a 30% mas de la velocidad permitida%' THEN 'tenToThirtyPercent'
              WHEN descripcion_normalizada LIKE '%0 a 10% mas de la velocidad permitida%' THEN 'zeroToTenPercent'
              WHEN descripcion_normalizada LIKE '%hasta 10km/h de la maxima permitida para el tipo de arteria%' THEN 'upToTenArterial'
              WHEN descripcion_normalizada LIKE '%mas de 10km/h y hasta 20km/h de la maxima permitida para el tipo de arteria%' THEN 'tenToTwentyArterial'
              WHEN descripcion_normalizada LIKE '%mas 20km de la maxima permitida para el tipo de arteria y hasta 140 km/h%' THEN 'overTwentyArterial'
              WHEN descripcion_normalizada LIKE '%hasta 20km/h de la maxima permitida en vias rapidas%' THEN 'upToTwentyFastRoad'
              WHEN descripcion_normalizada LIKE '%mas de 20km/h y hasta 40km/h de la maxima permitida en vias rapidas%' THEN 'twentyToFortyFastRoad'
              WHEN descripcion_normalizada LIKE '%mas de 40km/h de la maxima permitida en vias rapidas y hasta 140 km/h%' THEN 'overFortyFastRoad'
              ELSE 'unclassified'
            END AS tier
          FROM v_multas_caba_actual
          WHERE grupo_infraccion = 'Velocidad'
        )
        SELECT tier AS key, COUNT(*) AS acts, COUNT(DISTINCT patente) AS vehicles
        FROM classified GROUP BY tier
    """)
    speed_tier_lookup = {item["key"]: item for item in speed_tiers}
    if speed_tier_lookup.get("unclassified", {}).get("acts", 0):
        raise ValueError("Hay actas de velocidad cuyo tramo no pudo clasificarse")
    speed_tiers = [
        {
            "key": key,
            "name": name,
            "acts": speed_tier_lookup.get(key, {}).get("acts", 0),
            "vehicles": speed_tier_lookup.get(key, {}).get("vehicles", 0),
            "severe": severe,
        }
        for key, name, severe in speed_tier_definitions
    ]
    over_140_acts = rows(connection, """
        SELECT m.patente AS plate, m.fecha_infraccion AS date,
               v.marca AS make, v.modelo AS model, v.anio AS year,
               v.ministerio AS ministry
        FROM v_multas_caba_actual m
        JOIN vehiculos v USING (patente)
        WHERE m.descripcion_normalizada LIKE '%mas de 140km/h%'
           OR m.descripcion_normalizada LIKE '%+ de 140 km/h%'
        ORDER BY m.patente, m.fecha_infraccion
    """)
    over_140_by_vehicle: dict[str, dict] = {}
    for act in over_140_acts:
        vehicle = over_140_by_vehicle.setdefault(act["plate"], {
            "plate": act["plate"],
            "make": act["make"],
            "model": act["model"],
            "year": act["year"],
            "ministry": act["ministry"],
            "ministryFullName": full_ministry_name(act["ministry"]),
            "acts": 0,
            "dates": [],
        })
        vehicle["acts"] += 1
        vehicle["dates"].append(act["date"][:10])
    over_140_vehicles = sorted(
        over_140_by_vehicle.values(),
        key=lambda item: (-item["acts"], item["plate"]),
    )
    speed_total = sum(item["acts"] for item in speed_tiers)
    speed_severe = sum(item["acts"] for item in speed_tiers if item["severe"])
    speed_summary = {
        "acts": speed_total,
        "vehicles": scalar(connection, """
            SELECT COUNT(DISTINCT patente) FROM v_multas_caba_actual
            WHERE grupo_infraccion = 'Velocidad'
        """),
        "severeActs": speed_severe,
        "severeShare": round(100 * speed_severe / speed_total, 1),
        "overThirtyActs": speed_tier_lookup["overThirtyPercent"]["acts"],
        "over140Acts": speed_tier_lookup["over140"]["acts"],
        "over140Vehicles": len(over_140_vehicles),
    }

    red_light_acts = rows(connection, """
        SELECT m.patente AS plate, m.fecha_infraccion AS date,
               v.marca AS make, v.modelo AS model, v.anio AS year,
               v.ministerio AS ministry
        FROM v_multas_caba_actual m
        JOIN vehiculos v USING (patente)
        WHERE m.descripcion_normalizada LIKE '%violar luz roja%'
        ORDER BY m.patente, m.fecha_infraccion
    """)
    red_light_by_vehicle: dict[str, dict] = {}
    for act in red_light_acts:
        vehicle = red_light_by_vehicle.setdefault(act["plate"], {
            "plate": act["plate"],
            "make": act["make"],
            "model": act["model"],
            "year": act["year"],
            "ministry": act["ministry"],
            "ministryFullName": full_ministry_name(act["ministry"]),
            "acts": 0,
            "dates": [],
        })
        vehicle["acts"] += 1
        vehicle["dates"].append(act["date"][:10])
    red_light_vehicles_all = sorted(
        red_light_by_vehicle.values(),
        key=lambda item: (-item["acts"], item["plate"]),
    )
    red_light_vehicles = red_light_vehicles_all[:15]
    red_light_repeat_vehicles = [item for item in red_light_vehicles_all if item["acts"] > 1]
    red_light_ministries = rows(connection, """
        SELECT ministerio AS ministry, COUNT(*) AS acts,
               COUNT(DISTINCT patente) AS vehicles
        FROM v_multas_caba_actual
        WHERE descripcion_normalizada LIKE '%violar luz roja%'
        GROUP BY ministerio ORDER BY acts DESC, ministerio
    """)
    for item in red_light_ministries:
        item["fullName"] = full_ministry_name(item["ministry"])
        item["share"] = round(100 * item["acts"] / len(red_light_acts), 1)
    red_light_summary = {
        "acts": len(red_light_acts),
        "vehicles": len(red_light_vehicles_all),
        "ministries": len(red_light_ministries),
        "repeatVehicles": len(red_light_repeat_vehicles),
        "repeatActs": sum(item["acts"] for item in red_light_repeat_vehicles),
        "repeatShare": round(100 * sum(item["acts"] for item in red_light_repeat_vehicles) / len(red_light_acts), 1),
        "maxActs": red_light_vehicles_all[0]["acts"],
    }

    ministries = rows(connection, f"""
        WITH fleet AS (
          SELECT ministerio, COUNT(*) AS fleetVehicles FROM vehiculos GROUP BY ministerio
        ), current AS (
          SELECT ministerio, COUNT(*) AS acts, COUNT(DISTINCT patente) AS vehiclesWithActs,
                 SUM(CASE WHEN clave_acta IN (
                   SELECT DISTINCT clave_acta FROM v_imputaciones_caba_actual
                   WHERE grupo_detectado IN ({risk_placeholders})
                 ) THEN 1 ELSE 0 END) AS riskActs
          FROM v_multas_caba_actual GROUP BY ministerio
        )
        SELECT f.ministerio AS ministry, f.fleetVehicles,
               COALESCE(c.vehiclesWithActs,0) AS vehiclesWithActs,
               COALESCE(c.acts,0) AS acts, COALESCE(c.riskActs,0) AS riskActs,
               ROUND(1.0*COALESCE(c.acts,0)/f.fleetVehicles,2) AS actsPerFleetVehicle,
               ROUND(100.0*COALESCE(c.riskActs,0)/NULLIF(c.acts,0),1) AS riskShare
        FROM fleet f LEFT JOIN current c USING (ministerio)
        ORDER BY acts DESC
    """, risk_params)
    for ministry in ministries:
        full_name = full_ministry_name(ministry["ministry"])
        authority_key = MINISTRY_ALIASES.get(full_name, full_name)
        if authority_key not in authorities:
            raise ValueError(f"No se encontró autoridad superior para {full_name}")
        ministry["fullName"] = full_name
        ministry["authority"] = authorities[authority_key]

    evolution = rows(connection, """
        SELECT universo_analisis AS universe, estado_comparacion AS status,
               COUNT(*) AS acts, COUNT(DISTINCT patente) AS vehicles
        FROM multas_evolucion GROUP BY 1,2 ORDER BY 1,2
    """)

    monthly = rows(connection, """
        SELECT substr(fecha_infraccion,1,7) AS month, COUNT(*) AS acts,
               COUNT(DISTINCT patente) AS vehicles
        FROM v_multas_caba_actual
        WHERE fecha_infraccion >= '2020-01-01'
        GROUP BY 1 ORDER BY 1
    """)

    weekdays = rows(connection, """
        WITH weekday_names(dayNumber, name, shortName, sortOrder) AS (
          VALUES ('1','Lunes','Lun',1), ('2','Martes','Mar',2),
                 ('3','Miércoles','Mié',3), ('4','Jueves','Jue',4),
                 ('5','Viernes','Vie',5), ('6','Sábado','Sáb',6),
                 ('0','Domingo','Dom',7)
        )
        SELECT w.name, w.shortName, w.sortOrder,
               COUNT(m.clave_acta) AS acts,
               COUNT(DISTINCT m.patente) AS vehicles
        FROM weekday_names w
        LEFT JOIN v_multas_caba_actual m
          ON strftime('%w', m.fecha_infraccion) = w.dayNumber
        GROUP BY w.dayNumber, w.name, w.shortName, w.sortOrder
        ORDER BY w.sortOrder
    """)

    weekend_by_ministry = rows(connection, """
        SELECT ministerio AS ministry,
               COUNT(*) AS acts,
               SUM(CASE WHEN strftime('%w', fecha_infraccion) IN ('0','6') THEN 1 ELSE 0 END) AS weekendActs,
               COUNT(DISTINCT CASE WHEN strftime('%w', fecha_infraccion) IN ('0','6') THEN patente END) AS weekendVehicles,
               ROUND(100.0 * SUM(CASE WHEN strftime('%w', fecha_infraccion) IN ('0','6') THEN 1 ELSE 0 END) / COUNT(*), 1) AS weekendShare
        FROM v_multas_caba_actual
        GROUP BY ministerio
        ORDER BY weekendShare DESC, weekendActs DESC
    """)
    for item in weekend_by_ministry:
        item["fullName"] = full_ministry_name(item["ministry"])

    repeated_vehicle_days = rows(connection, """
        WITH repeated AS (
          SELECT patente AS plate, date(fecha_infraccion) AS day,
                 COUNT(*) AS acts, MIN(marca) AS make, MIN(modelo) AS model,
                 MIN(anio) AS year, MIN(ministerio) AS ministry
          FROM v_multas_caba_actual
          GROUP BY patente, date(fecha_infraccion)
          HAVING COUNT(*) > 1
        )
        SELECT plate, day, acts, make, model, year, ministry
        FROM repeated
        ORDER BY acts DESC, day DESC, plate
        LIMIT 12
    """)
    for item in repeated_vehicle_days:
        item["ministryFullName"] = full_ministry_name(item["ministry"])

    repeated_day_summary = rows(connection, """
        WITH repeated AS (
          SELECT patente, date(fecha_infraccion) AS day, COUNT(*) AS acts
          FROM v_multas_caba_actual
          GROUP BY patente, date(fecha_infraccion)
          HAVING COUNT(*) > 1
        )
        SELECT COUNT(*) AS vehicleDays, COUNT(DISTINCT patente) AS vehicles,
               SUM(acts) AS acts, MAX(acts) AS maxActs
        FROM repeated
    """)[0]

    time_values = rows(connection, """
        SELECT substr(fecha_hora_local,12,5) AS time, COUNT(*) AS acts
        FROM v_multas_caba_actual
        WHERE fecha_hora_local IS NOT NULL GROUP BY 1 ORDER BY acts DESC
    """)
    weekend_acts = sum(item["acts"] for item in weekdays if item["sortOrder"] >= 6)
    temporal_summary = {
        "weekendActs": weekend_acts,
        "weekendShare": round(100 * weekend_acts / kpis["currentCabaActs"], 1),
        "weekendVehicles": scalar(connection, """
            SELECT COUNT(DISTINCT patente) FROM v_multas_caba_actual
            WHERE strftime('%w', fecha_infraccion) IN ('0','6')
        """),
        "hourIsReliable": len(time_values) > 1,
        "reportedTimes": time_values,
    }

    outside_jurisdictions = rows(connection, """
        SELECT jurisdiccion AS name, COUNT(*) AS acts,
               COUNT(DISTINCT patente) AS vehicles
        FROM v_multas_fuera_caba_actual
        GROUP BY jurisdiccion
        ORDER BY acts DESC, name
    """)
    caba_centroid = centroids["Ciudad Autónoma de Buenos Aires"]
    for item in outside_jurisdictions:
        centroid = centroids.get(item["name"])
        item["distanceKm"] = round(haversine_km(caba_centroid, centroid), 1) if centroid else None
        item["share"] = round(100 * item["acts"] / kpis["currentOutsideActs"], 1)

    outside_groups = rows(connection, """
        SELECT grupo_infraccion AS name, COUNT(*) AS acts,
               COUNT(DISTINCT patente) AS vehicles
        FROM v_multas_fuera_caba_actual
        GROUP BY grupo_infraccion
        ORDER BY acts DESC, name
    """)

    outside_ministries = rows(connection, """
        WITH fleet AS (
          SELECT ministerio, COUNT(*) AS fleetVehicles
          FROM vehiculos GROUP BY ministerio
        ), outside AS (
          SELECT ministerio, COUNT(*) AS acts,
                 COUNT(DISTINCT patente) AS vehicles
          FROM v_multas_fuera_caba_actual GROUP BY ministerio
        )
        SELECT o.ministerio AS ministry, o.acts, o.vehicles, f.fleetVehicles,
               ROUND(1.0 * o.acts / f.fleetVehicles, 2) AS actsPerFleetVehicle,
               ROUND(100.0 * o.vehicles / f.fleetVehicles, 1) AS fleetCoverage
        FROM outside o JOIN fleet f USING (ministerio)
        ORDER BY o.acts DESC, o.ministerio
    """)
    for item in outside_ministries:
        item["fullName"] = full_ministry_name(item["ministry"])

    outside_vehicles = rows(connection, """
        SELECT patente AS plate, MAX(marca) AS make, MAX(modelo) AS model,
               MAX(anio) AS year, ministerio AS ministry,
               COUNT(*) AS acts, COUNT(DISTINCT jurisdiccion) AS jurisdictions
        FROM v_multas_fuera_caba_actual
        GROUP BY patente, ministerio
        ORDER BY acts DESC, plate
        LIMIT 10
    """)
    for item in outside_vehicles:
        item["ministryFullName"] = full_ministry_name(item["ministry"])

    outside_risk_acts = scalar(connection, f"""
        SELECT COUNT(*) FROM v_multas_fuera_caba_actual
        WHERE grupo_infraccion IN ({risk_placeholders})
    """, risk_params)
    farthest_jurisdiction = max(
        (item for item in outside_jurisdictions if item["distanceKm"] is not None),
        key=lambda item: item["distanceKm"],
    )
    outside_summary = {
        "acts": kpis["currentOutsideActs"],
        "vehicles": scalar(connection, "SELECT COUNT(DISTINCT patente) FROM v_multas_fuera_caba_actual"),
        "jurisdictions": len(outside_jurisdictions),
        "riskActs": outside_risk_acts,
        "riskShare": round(100 * outside_risk_acts / kpis["currentOutsideActs"], 1),
        "farthestJurisdiction": farthest_jurisdiction,
    }

    vehicles = rows(connection, f"""
        WITH risk AS (
          SELECT clave_acta, 1 AS isRisk
          FROM v_imputaciones_caba_actual
          WHERE grupo_detectado IN ({risk_placeholders})
          GROUP BY clave_acta
        ), new_acts AS (
          SELECT clave_acta, 1 AS isNew FROM multas_evolucion
          WHERE universo_analisis='caba_principal' AND estado_comparacion='nueva'
        )
        SELECT m.patente AS plate, m.ministerio AS ministry,
               MAX(m.marca) AS make, MAX(m.modelo) AS model, MAX(m.anio) AS year,
               COUNT(*) AS acts, SUM(COALESCE(r.isRisk,0)) AS riskActs,
               ROUND(100.0*SUM(COALESCE(r.isRisk,0))/COUNT(*),1) AS riskShare,
               SUM(COALESCE(n.isNew,0)) AS newActs
        FROM v_multas_caba_actual m
        LEFT JOIN risk r USING (clave_acta)
        LEFT JOIN new_acts n USING (clave_acta)
        GROUP BY m.patente, m.ministerio
        ORDER BY acts DESC
    """, risk_params)

    concentration = []
    total_acts = sum(item["acts"] for item in vehicles)
    cumulative = 0
    for index, vehicle in enumerate(vehicles, start=1):
        cumulative += vehicle["acts"]
        if index <= 20 or index in {25, 50, 100, 250, 500, len(vehicles)}:
            concentration.append({
                "vehicles": index,
                "acts": cumulative,
                "share": round(100 * cumulative / total_acts, 1),
            })

    group_lookup = {item["name"]: item for item in primary_groups}
    top_rate_ministry = max(ministries, key=lambda item: item["actsPerFleetVehicle"])
    top_vehicle = vehicles[0]
    top_ten_acts = sum(item["acts"] for item in vehicles[:10])
    findings = [
        {
            "title": "Alcance sobre la flota",
            "number": round(100 * kpis["currentCabaVehicles"] / kpis["fleetVehicles"]),
            "unit": "%",
            "data": f'{es_number(kpis["currentCabaVehicles"])} de {es_number(kpis["fleetVehicles"])} vehículos',
            "finding": "Dos de cada tres vehículos oficiales tienen al menos un acta vigente en CABA.",
            "tone": "blue",
        },
        {
            "title": "Actas por velocidad",
            "number": group_lookup["Velocidad"]["acts"],
            "unit": "",
            "data": f'{es_number(round(100 * group_lookup["Velocidad"]["acts"] / kpis["currentCabaActs"], 1))}% del total vigente',
            "finding": "La velocidad es el segundo grupo de infracciones más frecuente de la flota.",
            "tone": "red",
        },
        {
            "title": "Velocidades más graves",
            "number": speed_summary["severeActs"],
            "unit": " actas",
            "data": f'{es_number(speed_summary["overThirtyActs"])} superan el límite en más de 30% y {speed_summary["over140Acts"]} registran más de 140 km/h',
            "finding": "La fuente informa el tramo de velocidad, pero no la velocidad exacta registrada.",
            "tone": "red",
        },
        {
            "title": "Cruces con luz roja",
            "number": red_light_summary["acts"],
            "unit": " actas",
            "data": f'{es_number(red_light_summary["vehicles"])} vehículos; {es_number(red_light_summary["repeatVehicles"])} tienen más de una',
            "finding": f'Los vehículos reincidentes concentran {es_number(red_light_summary["repeatShare"])}% de estas actas.',
            "tone": "red",
        },
        {
            "title": "Peajes y barreras",
            "number": group_lookup["Peajes y barreras de autopista"]["acts"],
            "unit": "",
            "data": f'{es_number(round(100 * group_lookup["Peajes y barreras de autopista"]["acts"] / kpis["currentCabaActs"], 1))}% del total vigente',
            "finding": "Es la categoría individual más numerosa del corte actual.",
            "tone": "blue",
        },
        {
            "title": "Aparecieron entre cortes",
            "number": kpis["newCabaActs"],
            "unit": "",
            "data": f'{es_number(round(100 * kpis["newCabaActs"] / kpis["currentCabaActs"], 1))}% de las actas actuales',
            "finding": "Son infracciones que no estaban visibles en el primer relevamiento.",
            "tone": "green",
        },
        {
            "title": "Ya no aparecen",
            "number": kpis["noLongerVisibleCabaActs"],
            "unit": "",
            "data": "presentes en el corte anterior",
            "finding": "La base no permite saber si fueron pagadas, anuladas o retiradas por otra causa.",
            "tone": "amber",
        },
        {
            "title": "Vehículo con más actas",
            "number": top_vehicle["acts"],
            "unit": " actas",
            "data": f'{top_vehicle["plate"]} · {top_vehicle["make"]} {top_vehicle["model"]} {top_vehicle["year"]}',
            "finding": f'Pertenece a {full_ministry_name(top_vehicle["ministry"])}.',
            "tone": "red",
        },
        {
            "title": "Mayor tasa por organismo",
            "number": top_rate_ministry["actsPerFleetVehicle"],
            "unit": " por móvil",
            "data": f'{es_number(top_rate_ministry["acts"])} actas para {top_rate_ministry["fleetVehicles"]} vehículos',
            "finding": f'{top_rate_ministry["fullName"]} encabeza la tasa, aunque tiene una flota pequeña.',
            "tone": "red",
        },
        {
            "title": "Concentración en diez móviles",
            "number": round(100 * top_ten_acts / kpis["currentCabaActs"], 1),
            "unit": "%",
            "data": f'{es_number(top_ten_acts)} actas vigentes',
            "finding": "Una fracción pequeña de la flota concentra casi una de cada once actas.",
            "tone": "blue",
        },
        {
            "title": "Vehículos muy antiguos",
            "number": len(fleet_age_overall["outliers"]),
            "unit": "",
            "data": "modelos 2003 o anteriores",
            "finding": "Son unidades excepcionalmente antiguas frente al conjunto de la flota.",
            "tone": "amber",
        },
        {
            "title": "Actas de fin de semana",
            "number": temporal_summary["weekendActs"],
            "unit": "",
            "data": f'{es_number(temporal_summary["weekendShare"])}% de las actas vigentes',
            "finding": f'{es_number(temporal_summary["weekendVehicles"])} vehículos registran al menos un acta en sábado o domingo.',
            "tone": "amber",
        },
        {
            "title": "Varias actas en un día",
            "number": repeated_day_summary["vehicles"],
            "unit": " vehículos",
            "data": f'{es_number(repeated_day_summary["vehicleDays"])} combinaciones de vehículo y fecha',
            "finding": f'El máximo observado es de {repeated_day_summary["maxActs"]} actas para un mismo vehículo en una fecha.',
            "tone": "red",
        },
        {
            "title": "Actas fuera de CABA",
            "number": outside_summary["acts"],
            "unit": "",
            "data": f'{es_number(outside_summary["vehicles"])} vehículos en {outside_summary["jurisdictions"]} jurisdicciones',
            "finding": f'{es_number(outside_summary["riskShare"])}% corresponde a grupos de riesgo exploratorio.',
            "tone": "amber",
        },
        {
            "title": "Jurisdicción más distante",
            "number": farthest_jurisdiction["distanceKm"],
            "unit": " km",
            "data": f'{farthest_jurisdiction["name"]} · {farthest_jurisdiction["acts"]} actas',
            "finding": "Distancia aproximada entre centroides oficiales; no es la ubicación exacta de las infracciones.",
            "tone": "blue",
        },
    ]

    hourly = rows(connection, """
        SELECT substr(fecha_hora_local,12,2) AS hour, COUNT(*) AS acts
        FROM v_multas_caba_actual WHERE fecha_hora_local IS NOT NULL
        GROUP BY 1 ORDER BY 1
    """)
    metadata_summary = rows(connection, """
        SELECT COUNT(lugar) AS actsWithPlace, COUNT(fecha_hora_local) AS actsWithTime,
               MIN(consulta_fecha) AS firstQuery, MAX(consulta_fecha) AS lastQuery
        FROM v_multas_caba_actual
    """)[0]
    recent_by_plate = {}
    for act in rows(connection, """
        WITH ranked AS (
            SELECT patente AS plate, nro_acta AS number, date(fecha_infraccion) AS day,
                   substr(fecha_hora_local,12,5) AS time, lugar AS place,
                   descripcion AS description, monto AS amount,
                   ROW_NUMBER() OVER (PARTITION BY patente ORDER BY fecha_infraccion DESC, nro_acta) AS position
            FROM v_multas_caba_actual
        ) SELECT plate, number, day, time, place, description, amount FROM ranked
          WHERE position <= 5 ORDER BY plate, position
    """):
        recent_by_plate.setdefault(act.pop("plate"), []).append(act)
    for vehicle in vehicles:
        vehicle["recentActs"] = recent_by_plate.get(vehicle["plate"], [])
    payload = {
        "hourly": hourly,
        "metadataSummary": metadata_summary,
        "meta": {
            "title": "Multas de vehículos oficiales — explorador",
            "scope": "Actas vigentes en el corte actual, universo CABA",
            "riskDefinition": sorted(RISK_GROUPS),
            "riskCaveat": "Indicador exploratorio: porcentaje de actas con al menos una conducta del conjunto de riesgo. No es una escala legal de gravedad.",
            "speedCaveat": "Para este informe se consideran graves los tramos de más de 30% sobre el límite y de más de 140 km/h. Es una definición editorial, no una calificación jurídica. La fuente no informa la velocidad exacta ni el límite de la vía.",
            "redLightCaveat": "Para este informe, violar la luz roja se trata como una conducta vial grave por su potencial de daño. Es una definición editorial y no reemplaza la calificación jurídica de cada acta. Se cuenta una vez cada acta cuya descripción contiene 'Violar Luz Roja'.",
            "authoritiesCaveat": "Autoridades vinculadas según el padrón de autoridades superiores y funcionarios de 2025; su vigencia debe verificarse antes de publicar.",
            "fleetAgeCaveat": "Antigüedad estimada como 2026 menos el año de modelo informado; no representa necesariamente la fecha exacta de alta o incorporación a la flota.",
            "timeCaveat": "Las horas provienen de las actas originales de CABA y están expresadas en hora local. No indican el motivo del viaje.",
            "dayCaveat": "El día de la semana se calcula a partir de la fecha de infracción. Una acta de fin de semana no demuestra por sí sola un uso indebido del vehículo.",
            "outsideCaveat": "Universo exploratorio separado: la cobertura de actas fuera de CABA no es suficientemente estable para compararla entre cortes ni permite reconstruir recorridos o motivos de uso.",
            "distanceCaveat": "Distancias en línea recta entre el centroide oficial de CABA y el centroide de cada municipio, según la API Georef Argentina. La etiqueta 'Provincia de Buenos Aires' es demasiado amplia para estimarla.",
            "amountCaveat": "Suma nominal de los montos informados para las actas vigentes del corte actual en CABA. No incluye actas sin monto y no incorpora actualizaciones, intereses ni gastos; por eso no equivale necesariamente a una deuda exigible o actualizada.",
            "georefSource": "https://www.argentina.gob.ar/node/382958",
        },
        "kpis": kpis,
        "fleetByMinistry": fleet_by_ministry,
        "fleetAgeOverall": fleet_age_overall,
        "fleetAgeByMinistry": fleet_age_by_ministry,
        "primaryGroups": primary_groups,
        "detectedGroups": detected_groups,
        "amountSummary": amount_summary,
        "amountByMinistry": amount_by_ministry,
        "amountByGroup": amount_by_group,
        "speedSummary": speed_summary,
        "speedTiers": speed_tiers,
        "over140Vehicles": over_140_vehicles,
        "redLightSummary": red_light_summary,
        "redLightMinistries": red_light_ministries,
        "redLightVehicles": red_light_vehicles,
        "ministries": ministries,
        "evolution": evolution,
        "monthly": monthly,
        "weekdays": weekdays,
        "weekendByMinistry": weekend_by_ministry,
        "temporalSummary": temporal_summary,
        "repeatedDaySummary": repeated_day_summary,
        "repeatedVehicleDays": repeated_vehicle_days,
        "outsideSummary": outside_summary,
        "outsideJurisdictions": outside_jurisdictions,
        "outsideGroups": outside_groups,
        "outsideMinistries": outside_ministries,
        "outsideVehicles": outside_vehicles,
        "vehicles": vehicles,
        "concentration": concentration,
        "findings": findings,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Dashboard exportado: {args.output} ({args.output.stat().st_size:,} bytes)")
    connection.execute("PRAGMA optimize")
    connection.close()


if __name__ == "__main__":
    main()
