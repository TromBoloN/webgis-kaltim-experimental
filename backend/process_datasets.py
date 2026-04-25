from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
RAW_PEMBANGKIT_PATH = BASE_DIR / "data" / "pembangkit_listrik_kalimantan.csv"
PROVINCE_GEOJSON_PATH = PROJECT_ROOT / "frontend" / "public" / "geo" / "provinsi_indonesia.geojson"
BOUNDARY_DIR = PROJECT_ROOT / "frontend" / "public" / "geo" / "raw"
POTENSI_JSON_PATH = PROJECT_ROOT / "frontend" / "src" / "data" / "potensi.json"
POTENSI_HIDRO_CSV_PATH = PROJECT_ROOT / "frontend" / "src" / "data" / "potensi_hidro_layer.csv"
OUTPUT_DIR = BASE_DIR / "processed"
OUTPUT_PEMBANGKIT_PATH = OUTPUT_DIR / "pembangkit_kaltim_cleaned.csv"
OUTPUT_SUMMARY_PATH = OUTPUT_DIR / "kabupaten_energy_summary.csv"
FRONTEND_SUMMARY_PATH = PROJECT_ROOT / "frontend" / "src" / "data" / "kabupaten_energy_summary.csv"

KALTIM_PROVINCE_NAME = "KALIMANTAN TIMUR"
VALID_LON_RANGE = (95.0, 141.0)
VALID_LAT_RANGE = (-11.0, 6.5)


ENERGY_TYPE_MAP = {
    "PLTA": "PLTA",
    "PLTM": "PLTM",
    "PLTMH": "PLTMH",
    "PLTS": "PLTS",
    "PLTB": "PLTB",
    "PLTBM": "PLTBm",
    "PLTBG": "PLTBg",
    "PLTP": "PLTP",
    "PLTD": "PLTD",
    "PLTU": "PLTU",
    "PLTG": "PLTG",
    "PLTMG": "PLTMG",
    "PLTGU": "PLTGU",
    "STEAM": "STEAM",
}

RENEWABLE_TYPES = {"PLTA", "PLTM", "PLTMH", "PLTS", "PLTB", "PLTBm", "PLTBg", "PLTP"}
NON_RENEWABLE_TYPES = {"PLTD", "PLTU", "PLTG", "PLTMG", "PLTGU", "STEAM"}


def load_kaltim_geometry() -> dict:
    geojson = json.loads(PROVINCE_GEOJSON_PATH.read_text(encoding="utf-8"))

    for feature in geojson.get("features", []):
        properties = feature.get("properties", {})
        if str(properties.get("Propinsi", "")).upper() == KALTIM_PROVINCE_NAME:
            return feature.get("geometry", {})

    raise ValueError(f"Province boundary '{KALTIM_PROVINCE_NAME}' was not found in {PROVINCE_GEOJSON_PATH}.")


def point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    inside = False
    if not ring:
        return False

    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]

        intersects = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi
        )
        if intersects:
            inside = not inside
        j = i

    return inside


def point_in_polygon(lon: float, lat: float, polygon_coords: list[list[list[float]]]) -> bool:
    if not polygon_coords:
        return False

    outer_ring = polygon_coords[0]
    if not point_in_ring(lon, lat, outer_ring):
        return False

    holes = polygon_coords[1:]
    return not any(point_in_ring(lon, lat, hole) for hole in holes)


def point_in_geometry(lon: float, lat: float, geometry: dict) -> bool:
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates", [])

    if geometry_type == "Polygon":
        return point_in_polygon(lon, lat, coordinates)
    if geometry_type == "MultiPolygon":
        return any(point_in_polygon(lon, lat, polygon) for polygon in coordinates)

    raise ValueError(f"Unsupported geometry type: {geometry_type}")


def normalize_energy_type(value: object) -> str:
    raw = str(value or "").strip().upper().replace(" ", "")
    return ENERGY_TYPE_MAP.get(raw, raw or "UNKNOWN")


def classify_energy_group(jenis_std: str) -> str:
    if jenis_std in RENEWABLE_TYPES:
        return "renewable"
    if jenis_std in NON_RENEWABLE_TYPES:
        return "non_renewable"
    return "other"


def parse_float(value: object) -> float | None:
    if value is None:
        return None

    if isinstance(value, str):
        value = value.strip().replace(",", ".")
        if not value:
            return None

    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(parsed):
        return None

    return parsed


def is_valid_coordinate(lon: object, lat: object) -> bool:
    lon_value = parse_float(lon)
    lat_value = parse_float(lat)

    if lon_value is None or lat_value is None:
        return False

    return -180.0 <= lon_value <= 180.0 and -90.0 <= lat_value <= 90.0


def normalize_boundary_feature(feature: dict) -> dict:
    properties = feature.get("properties", {})
    area_name = str(properties.get("NAME_2", "")).strip() or "Tidak Diketahui"
    area_type = str(properties.get("TYPE_2", "")).strip() or "Wilayah"
    area_id = str(properties.get("CC_2", "")).strip() or area_name

    return {
        "area_id": area_id,
        "kabupaten_kota": area_name,
        "area_type": area_type,
        "area_label": f"{area_type} {area_name}",
        "geometry": feature.get("geometry", {}),
    }


def load_kabupaten_boundaries() -> list[dict]:
    boundaries: list[dict] = []

    for path in sorted(BOUNDARY_DIR.glob("*.geojson")):
        content = json.loads(path.read_text(encoding="utf-8"))

        if content.get("type") == "FeatureCollection":
            features = content.get("features", [])
        elif content.get("type") == "Feature":
            features = [content]
        else:
            features = []

        boundaries.extend(normalize_boundary_feature(feature) for feature in features if feature.get("geometry"))

    if not boundaries:
        raise ValueError(f"No kabupaten/kota boundaries were found in {BOUNDARY_DIR}.")

    return sorted(boundaries, key=lambda item: (item["area_type"], item["kabupaten_kota"]))


def clean_main_dataset() -> pd.DataFrame:
    df = pd.read_csv(RAW_PEMBANGKIT_PATH)

    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["thnopr"] = pd.to_numeric(df["thnopr"], errors="coerce")
    df["namobj"] = df["namobj"].fillna("").astype(str).str.strip()
    df["jnspls"] = df["jnspls"].fillna("").astype(str).str.strip()

    df = df.dropna(subset=["longitude", "latitude"])
    df = df[df["longitude"].between(*VALID_LON_RANGE) & df["latitude"].between(*VALID_LAT_RANGE)].copy()

    kaltim_geometry = load_kaltim_geometry()
    within_kaltim = df.apply(
        lambda row: point_in_geometry(float(row["longitude"]), float(row["latitude"]), kaltim_geometry),
        axis=1,
    )
    df = df.loc[within_kaltim].copy()

    df["jenis_std"] = df["jnspls"].apply(normalize_energy_type)
    df["energy_group"] = df["jenis_std"].apply(classify_energy_group)
    df["provinsi"] = "Kalimantan Timur"
    df["nama_normalized"] = df["namobj"].str.upper().str.replace(r"\s+", " ", regex=True)
    df = df.drop_duplicates(subset=["nama_normalized", "longitude", "latitude", "jenis_std"]).copy()

    cleaned = df.rename(
        columns={
            "objectid_1": "facility_id",
            "namobj": "nama",
            "jnspls": "jenis_raw",
            "thnopr": "tahun_operasi",
            "regpln": "region",
        }
    )

    cleaned["tahun_operasi"] = cleaned["tahun_operasi"].where(cleaned["tahun_operasi"].notna(), pd.NA)

    cleaned = cleaned[
        [
            "facility_id",
            "nama",
            "jenis_raw",
            "jenis_std",
            "energy_group",
            "tahun_operasi",
            "region",
            "provinsi",
            "longitude",
            "latitude",
        ]
    ].sort_values(["energy_group", "jenis_std", "nama", "facility_id"], na_position="last")

    return cleaned.reset_index(drop=True)


def load_curated_potential_dataset() -> pd.DataFrame:
    records = json.loads(POTENSI_JSON_PATH.read_text(encoding="utf-8"))

    rows = []
    for index, item in enumerate(records, start=1):
        rows.append(
            {
                "dataset_name": "Curated Potential Dataset",
                "dataset_key": "curated_potential",
                "site_id": str(item.get("id") or f"curated-{index}"),
                "nama": str(item.get("nama", "")).strip(),
                "jenis": str(item.get("jenis", "")).strip(),
                "region": str(item.get("region", "")).strip(),
                "longitude": parse_float(item.get("longitude")),
                "latitude": parse_float(item.get("latitude")),
                "capacity_mw": parse_float(item.get("prediksi_mw")),
            }
        )

    return pd.DataFrame(rows)


def load_geoesdm_hydro_dataset() -> pd.DataFrame:
    df = pd.read_csv(POTENSI_HIDRO_CSV_PATH)

    rows = []
    for index, row in df.iterrows():
        rows.append(
            {
                "dataset_name": "GeoESDM Hydro Layer",
                "dataset_key": "geoesdm_hydro",
                "site_id": str(row.get("dataset_id") or row.get("objectid") or f"geoesdm-{index + 1}"),
                "nama": str(row.get("nama") or row.get("nama_asli") or f"Potensi Hidro {index + 1}").strip(),
                "jenis": str(row.get("jenis") or "Hidro").strip(),
                "region": str(row.get("region") or row.get("provinsi") or "").strip(),
                "longitude": parse_float(row.get("longitude")),
                "latitude": parse_float(row.get("latitude")),
                "capacity_mw": parse_float(row.get("pot_mw")),
            }
        )

    return pd.DataFrame(rows)


def load_potential_dataset() -> pd.DataFrame:
    potential = pd.concat(
        [
            load_curated_potential_dataset(),
            load_geoesdm_hydro_dataset(),
        ],
        ignore_index=True,
    )

    potential = potential.drop_duplicates(subset=["dataset_key", "site_id"]).reset_index(drop=True)
    return potential


def assign_points_to_boundaries(points: pd.DataFrame, boundaries: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    matched_rows: list[dict] = []
    unmatched_rows: list[dict] = []

    for record in points.to_dict(orient="records"):
        lon = parse_float(record.get("longitude"))
        lat = parse_float(record.get("latitude"))

        if lon is None or lat is None or not is_valid_coordinate(lon, lat):
            unmatched_rows.append({**record, "unmatched_reason": "invalid_coordinate"})
            continue

        matched_boundary = next(
            (boundary for boundary in boundaries if point_in_geometry(lon, lat, boundary["geometry"])),
            None,
        )

        if matched_boundary is None:
            unmatched_rows.append({**record, "unmatched_reason": "outside_boundary_inventory"})
            continue

        matched_rows.append(
            {
                **record,
                "longitude": lon,
                "latitude": lat,
                "area_id": matched_boundary["area_id"],
                "kabupaten_kota": matched_boundary["kabupaten_kota"],
                "area_type": matched_boundary["area_type"],
                "area_label": matched_boundary["area_label"],
            }
        )

    return pd.DataFrame(matched_rows), pd.DataFrame(unmatched_rows)


def summarize_facilities_by_kabupaten(cleaned: pd.DataFrame, boundaries: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    assigned, unmatched = assign_points_to_boundaries(cleaned, boundaries)

    rows = []
    for boundary in boundaries:
        area_points = assigned[assigned["area_id"] == boundary["area_id"]] if not assigned.empty else pd.DataFrame()

        total_facilities = int(len(area_points))
        renewable_facilities = int((area_points.get("energy_group") == "renewable").sum()) if total_facilities else 0
        non_renewable_facilities = (
            int((area_points.get("energy_group") == "non_renewable").sum()) if total_facilities else 0
        )

        type_counts = (
            area_points["jenis_std"].value_counts().sort_values(ascending=False)
            if total_facilities and "jenis_std" in area_points
            else pd.Series(dtype="int64")
        )
        dominant_energy_type_count = int(type_counts.iloc[0]) if not type_counts.empty else 0
        dominant_candidates = type_counts[type_counts == dominant_energy_type_count].index.tolist()
        has_clear_dominant_type = len(dominant_candidates) == 1
        dominant_energy_type = dominant_candidates[0] if has_clear_dominant_type else ""
        dominant_energy_type_label = (
            dominant_energy_type
            if dominant_energy_type
            else "Belum ada dominasi" if total_facilities else "Tidak ada data"
        )

        rows.append(
            {
                "area_id": boundary["area_id"],
                "kabupaten_kota": boundary["kabupaten_kota"],
                "area_type": boundary["area_type"],
                "area_label": boundary["area_label"],
                "total_facilities": total_facilities,
                "renewable_facilities": renewable_facilities,
                "non_renewable_facilities": non_renewable_facilities,
                "renewable_share": round((renewable_facilities / total_facilities) * 100, 4) if total_facilities else 0.0,
                "dominant_energy_type": dominant_energy_type,
                "dominant_energy_type_label": dominant_energy_type_label,
                "dominant_energy_type_count": dominant_energy_type_count,
                "has_clear_dominant_type": has_clear_dominant_type,
                "no_data_status": total_facilities == 0,
            }
        )

    return pd.DataFrame(rows), unmatched


def summarize_potential_by_kabupaten(potential: pd.DataFrame, boundaries: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    assigned, unmatched = assign_points_to_boundaries(potential, boundaries)

    if assigned.empty:
        rows = [
            {
                "area_id": boundary["area_id"],
                "potential_site_count": 0,
                "potential_capacity_mw": 0.0,
                "potential_capacity_site_count": 0,
            }
            for boundary in boundaries
        ]
        return pd.DataFrame(rows), unmatched

    grouped = (
        assigned.groupby("area_id", as_index=False)
        .agg(
            potential_site_count=("site_id", "count"),
            potential_capacity_mw=("capacity_mw", "sum"),
            potential_capacity_site_count=("capacity_mw", lambda values: int(values.notna().sum())),
        )
        .fillna({"potential_capacity_mw": 0.0, "potential_capacity_site_count": 0})
    )

    rows = []
    grouped_map = {row["area_id"]: row for row in grouped.to_dict(orient="records")}
    for boundary in boundaries:
        row = grouped_map.get(boundary["area_id"], {})
        rows.append(
            {
                "area_id": boundary["area_id"],
                "potential_site_count": int(row.get("potential_site_count", 0)),
                "potential_capacity_mw": round(float(row.get("potential_capacity_mw", 0.0)), 4),
                "potential_capacity_site_count": int(row.get("potential_capacity_site_count", 0)),
            }
        )

    return pd.DataFrame(rows), unmatched


def create_summary(cleaned: pd.DataFrame, potential: pd.DataFrame, boundaries: list[dict]) -> tuple[pd.DataFrame, dict]:
    facility_summary, unmatched_facilities = summarize_facilities_by_kabupaten(cleaned, boundaries)
    potential_summary, unmatched_potential = summarize_potential_by_kabupaten(potential, boundaries)

    summary = facility_summary.merge(potential_summary, on="area_id", how="left")
    summary["potential_site_count"] = summary["potential_site_count"].fillna(0).astype(int)
    summary["potential_capacity_mw"] = summary["potential_capacity_mw"].fillna(0.0).astype(float)
    summary["potential_capacity_site_count"] = summary["potential_capacity_site_count"].fillna(0).astype(int)

    summary = summary.sort_values(["area_type", "kabupaten_kota"]).reset_index(drop=True)

    audit = {
        "facility_total": int(len(cleaned)),
        "facility_unmatched": int(len(unmatched_facilities)),
        "potential_total": int(len(potential)),
        "potential_unmatched": int(len(unmatched_potential)),
        "boundary_count": int(len(boundaries)),
        "boundaries": [boundary["kabupaten_kota"] for boundary in boundaries],
        "potential_regions_without_boundary": sorted(
            {
                str(region).strip()
                for region in potential.get("region", pd.Series(dtype="object")).dropna().tolist()
                if str(region).strip() and str(region).strip() not in {boundary["kabupaten_kota"] for boundary in boundaries}
            }
        ),
    }

    return summary, audit


def print_audit(cleaned: pd.DataFrame, summary: pd.DataFrame, audit: dict) -> None:
    print("\nRAW TYPE FREQUENCY")
    print(cleaned["jenis_raw"].value_counts().sort_index().to_string())

    print("\nSTANDARDIZED TYPE FREQUENCY")
    print(cleaned["jenis_std"].value_counts().sort_index().to_string())

    print("\nENERGY_GROUP FREQUENCY")
    print(cleaned["energy_group"].value_counts().sort_index().to_string())

    print("\nRAW TO STANDARDIZED CROSSWALK")
    crosswalk = (
        cleaned[["jenis_raw", "jenis_std", "energy_group"]]
        .drop_duplicates()
        .sort_values(["jenis_raw", "jenis_std"])
    )
    print(crosswalk.to_string(index=False))

    print("\nBOUNDARY INVENTORY")
    print(", ".join(audit["boundaries"]))

    print("\nSUMMARY COVERAGE")
    print(f"Facility points matched to kabupaten boundaries: {audit['facility_total'] - audit['facility_unmatched']}/{audit['facility_total']}")
    print(f"Potential points matched to kabupaten boundaries: {audit['potential_total'] - audit['potential_unmatched']}/{audit['potential_total']}")
    print(f"Kabupaten rows exported: {len(summary)}")

    if audit["potential_regions_without_boundary"]:
        print(
            "Potential regions with no matching boundary file: "
            + ", ".join(audit["potential_regions_without_boundary"])
        )


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    FRONTEND_SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)

    boundaries = load_kabupaten_boundaries()
    cleaned = clean_main_dataset()
    potential = load_potential_dataset()
    summary, audit = create_summary(cleaned, potential, boundaries)

    cleaned.to_csv(OUTPUT_PEMBANGKIT_PATH, index=False)
    summary.to_csv(OUTPUT_SUMMARY_PATH, index=False)
    summary.to_csv(FRONTEND_SUMMARY_PATH, index=False)

    print_audit(cleaned, summary, audit)

    print(f"\nSaved {len(cleaned)} cleaned records to {OUTPUT_PEMBANGKIT_PATH}")
    print(f"Saved district summary to {OUTPUT_SUMMARY_PATH}")
    print(f"Mirrored district summary to {FRONTEND_SUMMARY_PATH}")


if __name__ == "__main__":
    main()
