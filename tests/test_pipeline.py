import logging

import pandas as pd

from src.clean import clean_quakes, clean_quakes_with_stats, clean_weather, clean_weather_with_stats
from src.detect import detect
from src.evaluate import evaluate
from src.merge import merge_data
from src.validate import validate_quakes, validate_weather


def config():
    return {
        "timezone": "Asia/Jakarta",
        "weather": {"points": [{"name": "p1", "lat": -7.8, "lon": 110.3}]},
        "quake": {"match_radius_km": 300},
        "detector": {"series": "pressure_delta", "window": 3, "k": 2.0},
    }


def test_clean_validate_merge_and_detect(tmp_path):
    weather = pd.DataFrame({
        "time": pd.date_range("2025-01-01", periods=8, freq="h").astype(str),
        "temperature_2m": [25] * 8, "relative_humidity_2m": [70] * 8,
        "surface_pressure": [1000, 1001, 1000, 1001, 1000, 1001, 1000, 1001],
        "precipitation": [0] * 8, "point": ["p1"] * 8,
    })
    quakes = pd.DataFrame({"time": ["2024-12-31T18:20:00Z"], "latitude": [-7.8],
                           "longitude": [110.3], "mag": [4.5]})
    validate_weather(weather); validate_quakes(quakes)
    merged, merge_stats, mapping = merge_data(
        clean_weather(weather, "Asia/Jakarta"),
        clean_quakes(quakes, "Asia/Jakarta"),
        config(),
        logging.getLogger(),
    )
    detected, events = detect(merged, config())
    assert merge_stats["outside_radius"] == 0
    assert merge_stats["mapped_to_weather_rows"] == 1
    assert mapping.iloc[0]["match_status"] == "joined"
    assert {"timestamp", "point", "earthquake_count"}.issubset(detected.columns)
    assert "anomaly_threshold" in detected
    assert len(events) >= 0


def test_cleaning_reports_invalid_and_duplicate_rows():
    weather = pd.DataFrame({
        "time": ["2025-01-01 00:00", "2025-01-01 00:00", "not-a-time"],
        "temperature_2m": [25, 25, 24],
        "relative_humidity_2m": [70, 70, 60],
        "surface_pressure": [1000, 1000, 999],
        "precipitation": [0, 0, 0],
        "point": ["p1", "p1", "p1"],
    })
    cleaned, stats = clean_weather_with_stats(weather, "Asia/Jakarta")
    assert len(cleaned) == 1
    assert stats["invalid_timestamps"] == 1
    assert stats["duplicate_keys_removed"] == 1

    quakes = pd.DataFrame({
        "time": ["2025-01-01T00:00:00Z", "bad-time"],
        "latitude": [-7.8, -7.8],
        "longitude": [110.3, 110.3],
        "mag": [4.1, 4.0],
        "id": ["event-1", "event-2"],
    })
    clean_events, quake_stats = clean_quakes_with_stats(quakes, "Asia/Jakarta")
    assert len(clean_events) == 1
    assert quake_stats["invalid_records"] == 1


def test_merge_reports_empty_quake_input():
    weather = pd.DataFrame({
        "timestamp": pd.date_range("2025-01-01", periods=1, freq="h", tz="Asia/Jakarta"),
        "point": ["p1"],
        "surface_pressure": [1000],
    })
    quakes = pd.DataFrame(columns=["timestamp", "latitude", "longitude", "mag"])
    merged, merge_stats, mapping = merge_data(weather, quakes, config(), logging.getLogger())
    assert merged.iloc[0]["earthquake_count"] == 0
    assert merge_stats["earthquake_rows"] == 0
    assert mapping.empty


def test_evaluate_counts_metrics(tmp_path):
    truth = tmp_path / "key.csv"
    pd.DataFrame({"timestamp": ["2025-01-01 08:00:00+07:00"], "point": ["p1"]}).to_csv(truth, index=False)
    events = pd.DataFrame({"timestamp": ["2025-01-01 08:00:00+07:00", "2025-01-01 09:00:00+07:00"], "point": ["p1", "p1"]})
    result = evaluate(events, truth).iloc[0]
    assert (result["tp"], result["fp"], result["fn"]) == (1, 1, 0)
