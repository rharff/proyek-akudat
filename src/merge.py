from __future__ import annotations

import numpy as np
import pandas as pd


def haversine_km(lat1, lon1, lat2, lon2):
    radius = 6371.0
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    return 2 * radius * np.arcsin(np.sqrt(np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2))


def merge_data(
    weather: pd.DataFrame, quakes: pd.DataFrame, config: dict, logger
) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    points = config["weather"]["points"]
    quake_copy = quakes.copy()
    quake_copy["original_timestamp"] = quake_copy["timestamp"]
    quake_copy["timestamp"] = (
        pd.to_datetime(quake_copy["timestamp"], utc=True)
        .dt.tz_convert(config.get("timezone", "Asia/Jakarta"))
        .dt.round("h")
    )
    mapping_rows: list[dict] = []
    for row in quake_copy.itertuples():
        distances = [haversine_km(row.latitude, row.longitude, p["lat"], p["lon"]) for p in points]
        index = int(np.argmin(distances))
        within_radius = distances[index] <= config["quake"]["match_radius_km"]
        mapping_rows.append({
            "earthquake_id": getattr(row, "id", None),
            "original_timestamp": row.original_timestamp,
            "rounded_timestamp": row.timestamp,
            "latitude": row.latitude,
            "longitude": row.longitude,
            "magnitude": row.mag,
            "nearest_point": points[index]["name"],
            "distance_km": float(distances[index]),
            "match_status": "within_radius" if within_radius else "outside_radius",
        })
    mapping = pd.DataFrame(mapping_rows, columns=[
        "earthquake_id", "original_timestamp", "rounded_timestamp", "latitude",
        "longitude", "magnitude", "nearest_point", "distance_km", "match_status",
    ])
    eligible = mapping[mapping["match_status"] == "within_radius"]
    mapped = eligible.rename(columns={"rounded_timestamp": "timestamp", "nearest_point": "point", "magnitude": "mag"})
    events = mapped[["timestamp", "point", "mag"]].copy()
    base = weather.copy()
    if events.empty:
        base["earthquake_count"], base["max_magnitude"] = 0, np.nan
    else:
        summary = events.groupby(["point", "timestamp"]).agg(
            earthquake_count=("mag", "size"), max_magnitude=("mag", "max")
        ).reset_index()
        base = base.merge(summary, on=["point", "timestamp"], how="left")
        base[["earthquake_count", "max_magnitude"]] = base[["earthquake_count", "max_magnitude"]].fillna({"earthquake_count": 0})
    weather_keys = set(zip(base["point"], base["timestamp"]))
    mapping["match_status"] = mapping.apply(
        lambda row: "outside_radius" if row["match_status"] == "outside_radius"
        else ("joined" if (row["nearest_point"], row["rounded_timestamp"]) in weather_keys
              else "no_weather_hour"),
        axis=1,
    )
    joined_events = int((mapping["match_status"] == "joined").sum())
    outside_radius = int((mapping["match_status"] == "outside_radius").sum())
    no_weather_hour = int((mapping["match_status"] == "no_weather_hour").sum())
    logger.info(
        "Join selesai: %d gempa masuk baris cuaca, %d di luar radius, %d tidak punya jam cuaca",
        joined_events, outside_radius, no_weather_hour,
    )
    base["pressure_delta"] = base.groupby("point")["surface_pressure"].diff()
    stats = {
        "weather_rows": len(weather),
        "earthquake_rows": len(quakes),
        "mapped_to_weather_rows": joined_events,
        "outside_radius": outside_radius,
        "no_matching_weather_hour": no_weather_hour,
        "unique_hourly_join_keys_with_quakes": int(
            base.loc[base["earthquake_count"] > 0, ["point", "timestamp"]].drop_duplicates().shape[0]
        ),
        "merged_rows": len(base),
        "match_radius_km": config["quake"]["match_radius_km"],
        "time_rounding": "nearest_hour",
    }
    return base.sort_values(["point", "timestamp"]).reset_index(drop=True), stats, mapping
