from __future__ import annotations

import re

import pandas as pd


def clean_weather_with_stats(frame: pd.DataFrame, timezone: str) -> tuple[pd.DataFrame, dict[str, int]]:
    result = frame.copy()
    input_rows = len(result)
    result["time"] = result["time"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    result["timestamp"] = pd.to_datetime(result["time"], errors="coerce")
    if result["timestamp"].dt.tz is None:
        result["timestamp"] = result["timestamp"].dt.tz_localize(timezone)
    else:
        result["timestamp"] = result["timestamp"].dt.tz_convert(timezone)
    numeric = ["temperature_2m", "relative_humidity_2m", "surface_pressure", "precipitation"]
    result[numeric] = result[numeric].apply(pd.to_numeric, errors="coerce")
    invalid_timestamps = int(result["timestamp"].isna().sum())
    missing_keys = int(result["point"].isna().sum())
    numeric_nulls = int(result[numeric].isna().sum().sum())
    duplicate_keys = int(result.dropna(subset=["timestamp", "point"]).duplicated(["point", "timestamp"]).sum())
    cleaned = result.dropna(subset=["timestamp", "point"]).drop_duplicates(["point", "timestamp"])
    stats = {
        "input_rows": input_rows,
        "invalid_timestamps": invalid_timestamps,
        "missing_keys": missing_keys,
        "duplicate_keys_removed": duplicate_keys,
        "numeric_null_values": numeric_nulls,
        "output_rows": len(cleaned),
        "removed_rows": input_rows - len(cleaned),
    }
    return cleaned, stats


def clean_weather(frame: pd.DataFrame, timezone: str) -> pd.DataFrame:
    return clean_weather_with_stats(frame, timezone)[0]


def clean_quakes_with_stats(frame: pd.DataFrame, timezone: str) -> tuple[pd.DataFrame, dict[str, int]]:
    result = frame.copy()
    input_rows = len(result)
    result["time"] = result["time"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    result["timestamp"] = pd.to_datetime(result["time"], errors="coerce", utc=True).dt.tz_convert(timezone)
    for column in ("latitude", "longitude", "mag"):
        result[column] = pd.to_numeric(result[column], errors="coerce")
    key_columns = ["timestamp", "latitude", "longitude", "mag"]
    invalid_records = int(result[key_columns].isna().any(axis=1).sum())
    duplicate_key = "id" if "id" in result else "timestamp"
    eligible = result.dropna(subset=key_columns)
    duplicates = int(eligible.duplicated(duplicate_key).sum())
    cleaned = eligible.drop_duplicates(duplicate_key)
    stats = {
        "input_rows": input_rows,
        "invalid_records": invalid_records,
        "duplicate_records_removed": duplicates,
        "output_rows": len(cleaned),
        "removed_rows": input_rows - len(cleaned),
    }
    return cleaned, stats


def clean_quakes(frame: pd.DataFrame, timezone: str) -> pd.DataFrame:
    return clean_quakes_with_stats(frame, timezone)[0]
