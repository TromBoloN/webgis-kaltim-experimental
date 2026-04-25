from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import pandas as pd


SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = SCRIPT_DIR / "criteria_config.json"


@dataclass
class CriterionSpec:
    criterion_id: str
    label: str
    weight: float
    required: bool
    direction: str
    input_file: Path
    value_field: str
    normalized_score_field: str
    notes: str


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def resolve_from_config(config_dir: Path, relative_path: str) -> Path:
    return (config_dir / relative_path).resolve()


def build_criterion_specs(config: dict) -> list[CriterionSpec]:
    config_dir = CONFIG_PATH.parent
    return [
        CriterionSpec(
            criterion_id=item["id"],
            label=item["label"],
            weight=float(item["weight"]),
            required=bool(item["required"]),
            direction=item["direction"],
            input_file=resolve_from_config(config_dir, item["input_file"]),
            value_field=item.get("value_field", "value"),
            normalized_score_field=item.get("normalized_score_field", "normalized_score"),
            notes=item.get("notes", ""),
        )
        for item in config["criteria"]
    ]


def column_or_default(frame: gpd.GeoDataFrame, column: str, default: str) -> pd.Series:
    if column in frame.columns:
        return frame[column].fillna(default).astype(str)
    return pd.Series([default] * len(frame), index=frame.index, dtype="string").fillna(default)


def load_district_boundaries(config: dict) -> gpd.GeoDataFrame:
    frames: list[gpd.GeoDataFrame] = []
    config_dir = CONFIG_PATH.parent

    for relative_path in config["boundary_files"]:
        boundary_path = resolve_from_config(config_dir, relative_path)
        gdf = gpd.read_file(boundary_path)
        if gdf.empty:
            continue

        gdf = gdf.to_crs(epsg=4326)
        gdf["area_id"] = column_or_default(gdf, "CC_2", "")
        gdf["area_name"] = column_or_default(gdf, "NAME_2", "Tidak Diketahui")
        gdf["area_type"] = column_or_default(gdf, "TYPE_2", "Wilayah")
        gdf["area_label"] = gdf["area_type"] + " " + gdf["area_name"]
        frames.append(gdf[["area_id", "area_name", "area_type", "area_label", "geometry"]].copy())

    if not frames:
        raise FileNotFoundError("No district boundary files could be loaded.")

    boundaries = pd.concat(frames, ignore_index=True)
    return gpd.GeoDataFrame(boundaries, geometry="geometry", crs="EPSG:4326")


def load_existing_facilities(config: dict) -> gpd.GeoDataFrame:
    config_dir = CONFIG_PATH.parent
    facilities_path = resolve_from_config(config_dir, config["existing_facilities_file"])
    df = pd.read_csv(facilities_path)

    if df.empty:
        return gpd.GeoDataFrame(df, geometry=[], crs="EPSG:4326")

    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df = df.dropna(subset=["longitude", "latitude"]).copy()

    geometry = gpd.points_from_xy(df["longitude"], df["latitude"])
    return gpd.GeoDataFrame(df, geometry=geometry, crs="EPSG:4326")


def summarize_existing_facilities(
    boundaries: gpd.GeoDataFrame, facilities: gpd.GeoDataFrame
) -> pd.DataFrame:
    records: list[dict] = []

    for row in boundaries.itertuples(index=False):
        area_points = facilities[facilities.within(row.geometry)].copy()
        total = int(len(area_points))
        renewable = int((area_points["energy_group"] == "renewable").sum()) if total else 0
        non_renewable = int((area_points["energy_group"] == "non_renewable").sum()) if total else 0
        renewable_share = (renewable / total) if total else 0.0

        records.append(
            {
                "area_id": row.area_id,
                "area_name": row.area_name,
                "area_type": row.area_type,
                "existing_total_facilities": total,
                "existing_renewable_facilities": renewable,
                "existing_non_renewable_facilities": non_renewable,
                "existing_renewable_share": round(renewable_share, 4),
            }
        )

    return pd.DataFrame(records)


def load_criterion_table(spec: CriterionSpec) -> pd.DataFrame:
    if not spec.input_file.exists():
        return pd.DataFrame(columns=["area_id", f"{spec.criterion_id}_value", f"{spec.criterion_id}_score"])

    frame = pd.read_csv(spec.input_file)
    if frame.empty:
        return pd.DataFrame(columns=["area_id", f"{spec.criterion_id}_value", f"{spec.criterion_id}_score"])

    if "area_id" not in frame.columns:
        raise ValueError(f"Criterion file {spec.input_file} must contain an 'area_id' column.")

    missing_fields = [
        field for field in [spec.value_field, spec.normalized_score_field] if field not in frame.columns
    ]
    if missing_fields:
        raise ValueError(
            f"Criterion file {spec.input_file} is missing required columns: {', '.join(missing_fields)}."
        )

    cleaned = frame.copy()
    cleaned["area_id"] = cleaned["area_id"].astype(str)
    cleaned[spec.value_field] = pd.to_numeric(cleaned[spec.value_field], errors="coerce")
    cleaned[spec.normalized_score_field] = pd.to_numeric(
        cleaned[spec.normalized_score_field], errors="coerce"
    )

    return cleaned.rename(
        columns={
            spec.value_field: f"{spec.criterion_id}_value",
            spec.normalized_score_field: f"{spec.criterion_id}_score",
        }
    )[[
        "area_id",
        f"{spec.criterion_id}_value",
        f"{spec.criterion_id}_score",
    ]]


def attach_criteria(summary: pd.DataFrame, specs: list[CriterionSpec]) -> tuple[pd.DataFrame, list[dict]]:
    merged = summary.copy()
    criterion_status: list[dict] = []

    for spec in specs:
        table = load_criterion_table(spec)
        merged = merged.merge(table, on="area_id", how="left")
        available_rows = int(merged[f"{spec.criterion_id}_score"].notna().sum())
        criterion_status.append(
            {
                "criterion_id": spec.criterion_id,
                "label": spec.label,
                "weight": spec.weight,
                "required": spec.required,
                "direction": spec.direction,
                "input_file": str(spec.input_file),
                "available_rows": available_rows,
                "missing_rows": int(len(merged) - available_rows),
                "notes": spec.notes,
            }
        )

    return merged, criterion_status


def priority_label(score: float | None) -> str:
    if score is None or pd.isna(score):
        return "pending_data"
    if score >= 0.75:
        return "high"
    if score >= 0.5:
        return "medium"
    if score >= 0.25:
        return "low"
    return "very_low"


def compute_suitability(summary: pd.DataFrame, specs: list[CriterionSpec]) -> pd.DataFrame:
    scored = summary.copy()
    score_columns = [f"{spec.criterion_id}_score" for spec in specs]
    required_columns = [f"{spec.criterion_id}_score" for spec in specs if spec.required]

    for column in score_columns:
        if column not in scored.columns:
            scored[column] = pd.NA

    scored["criteria_ready_count"] = scored[score_columns].notna().sum(axis=1)
    scored["criteria_required_ready"] = scored[required_columns].notna().all(axis=1)
    scored["criteria_ready_ratio"] = (
        scored["criteria_ready_count"] / len(score_columns) if score_columns else 0.0
    )

    def weighted_score(row: pd.Series) -> float | None:
        if not bool(row["criteria_required_ready"]):
            return None

        total = 0.0
        weight_sum = 0.0
        for spec in specs:
            value = row.get(f"{spec.criterion_id}_score")
            if pd.isna(value):
                continue
            total += float(value) * spec.weight
            weight_sum += spec.weight

        if weight_sum == 0:
            return None
        return round(total / weight_sum, 4)

    scored["suitability_score"] = scored.apply(weighted_score, axis=1)
    scored["priority_label"] = scored["suitability_score"].apply(priority_label)
    scored["analysis_status"] = scored["criteria_required_ready"].map(
        lambda ready: "ready_for_scoring" if ready else "pending_input_data"
    )
    return scored


def build_geojson(boundaries: gpd.GeoDataFrame, scored: pd.DataFrame, output_path: Path) -> None:
    merged = boundaries.merge(scored, on=["area_id", "area_name", "area_type"], how="left")
    payload = merged.to_json(drop_id=True)
    output_path.write_text(payload, encoding="utf-8")


def write_metadata(config: dict, specs: list[CriterionSpec], criterion_status: list[dict], output_path: Path) -> None:
    metadata = {
        "analysis_id": config["analysis_id"],
        "title": config["title"],
        "analysis_stage": config["analysis_stage"],
        "target_energy": config["target_energy"],
        "analysis_unit": config["analysis_unit"],
        "score_range": config["score_range"],
        "criteria": [
            {
                "criterion_id": spec.criterion_id,
                "label": spec.label,
                "weight": spec.weight,
                "required": spec.required,
                "direction": spec.direction,
                "input_file": str(spec.input_file),
                "notes": spec.notes,
            }
            for spec in specs
        ],
        "criterion_status": criterion_status,
    }
    output_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")


def main() -> None:
    config = load_config()
    specs = build_criterion_specs(config)
    boundaries = load_district_boundaries(config)
    facilities = load_existing_facilities(config)
    summary = summarize_existing_facilities(boundaries, facilities)
    summary, criterion_status = attach_criteria(summary, specs)
    scored = compute_suitability(summary, specs)

    config_dir = CONFIG_PATH.parent
    outputs = config["outputs"]
    district_csv_path = resolve_from_config(config_dir, outputs["district_summary_csv"])
    geojson_path = resolve_from_config(config_dir, outputs["suitability_geojson"])
    metadata_path = resolve_from_config(config_dir, outputs["metadata_json"])

    district_csv_path.parent.mkdir(parents=True, exist_ok=True)
    geojson_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.parent.mkdir(parents=True, exist_ok=True)

    scored.sort_values(["suitability_score", "existing_total_facilities", "area_name"], ascending=[False, False, True]).to_csv(
        district_csv_path,
        index=False,
    )
    build_geojson(boundaries, scored, geojson_path)
    write_metadata(config, specs, criterion_status, metadata_path)

    print(f"Saved district summary to {district_csv_path}")
    print(f"Saved suitability GeoJSON to {geojson_path}")
    print(f"Saved metadata to {metadata_path}")


if __name__ == "__main__":
    main()
