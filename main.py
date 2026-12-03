from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.acquire import acquire, load_quakes, load_weather
from src.analyze import analyze
from src.clean import clean_quakes_with_stats, clean_weather_with_stats
from src.common import ensure_directories, load_config, setup_logging
from src.detect import detect, hourly_histogram
from src.evaluate import evaluate
from src.inject import inject, save_ground_truth
from src.merge import merge_data
from src.report import write_report
from src.validate import validate_config_and_inputs, validate_quakes, validate_weather


def run(config_path: str = "config/config.json") -> int:
    try:
        config = load_config(config_path)
        ensure_directories(config)
        logger = setup_logging(config["paths"]["log_file"])
        logger.info("Pipeline dimulai")
        process_details = {
            "started_at": datetime.now().astimezone().isoformat(),
            "network": config["network"],
            "acquisition": [],
        }
        weather_files, quake_file, acquisition_details = acquire(config, logger)
        validate_config_and_inputs(config, weather_files, quake_file)
        logger.info("Memuat hasil API dan menghitung jumlah data mentah")
        weather_parts = []
        for path, point in zip(weather_files, config["weather"]["points"]):
            part = load_weather(path, point)
            weather_parts.append(part)
            next(entry for entry in acquisition_details
                 if entry["dataset"] == "weather" and entry["location"] == point["name"])["raw_rows"] = len(part)
            logger.info("Data mentah cuaca %s: %d baris, %d byte",
                        point["name"], len(part), Path(path).stat().st_size)
        weather = pd.concat(weather_parts, ignore_index=True)
        quakes = load_quakes(quake_file)
        next(entry for entry in acquisition_details if entry["dataset"] == "earthquakes")["raw_rows"] = len(quakes)
        logger.info("Data mentah gempa: %d kejadian, %d byte",
                    len(quakes), Path(quake_file).stat().st_size)
        process_details["acquisition"] = acquisition_details

        logger.info("Validasi skema dimulai: %d baris cuaca, %d baris gempa", len(weather), len(quakes))
        validate_weather(weather)
        validate_quakes(quakes)
        process_details["validation"] = {
            "weather_required_columns": sorted({
                "time", "temperature_2m", "relative_humidity_2m",
                "surface_pressure", "precipitation", "point",
            }),
            "weather_columns_found": list(weather.columns),
            "quake_required_columns": ["time", "latitude", "longitude", "mag"],
            "quake_columns_found": list(quakes.columns),
            "status": "passed",
        }

        logger.info("Cleaning data cuaca dan gempa dimulai")
        weather, weather_cleaning = clean_weather_with_stats(weather, config["timezone"])
        quakes, quake_cleaning = clean_quakes_with_stats(quakes, config["timezone"])
        process_details["cleaning"] = {
            "weather": weather_cleaning,
            "earthquakes": quake_cleaning,
        }
        logger.info("Cleaning selesai: %d baris cuaca, %d baris gempa", len(weather), len(quakes))
        logger.info(
            "Baris dibuang saat cleaning: cuaca=%d (timestamp invalid=%d, duplikat=%d), "
            "gempa=%d (record invalid=%d, duplikat=%d)",
            weather_cleaning["removed_rows"], weather_cleaning["invalid_timestamps"],
            weather_cleaning["duplicate_keys_removed"], quake_cleaning["removed_rows"],
            quake_cleaning["invalid_records"], quake_cleaning["duplicate_records_removed"],
        )

        logger.info("Join waktu dan lokasi dimulai")
        merged, merge_stats, quake_mapping = merge_data(weather, quakes, config, logger)
        process_details["merge"] = merge_stats
        process_details["merged_missing_values"] = {
            column: int(count) for column, count in merged.isna().sum().items()
        }
        logger.info("Tabel gabungan selesai: %d baris, %d kolom", len(merged), len(merged.columns))

        logger.info("Analisis statistik dan korelasi dimulai")
        statistics, correlations = analyze(merged)
        logger.info("Analisis selesai: %d pasangan korelasi dihitung", len(correlations))

        logger.info("Injeksi lonjakan sintetis untuk pengujian dimulai")
        injected, key = inject(merged, config)
        save_ground_truth(key, config["paths"]["ground_truth"])
        process_details["injection"] = {
            "requested_anomalies": config["inject"]["n_anomalies"],
            "injected_anomalies": len(key),
            "seed": config["inject"]["seed"],
            "magnitude_sigma": config["inject"]["magnitude_sigma"],
        }
        logger.info("Injeksi selesai: %d lonjakan sintetis ditambahkan", len(key))

        logger.info("Deteksi moving average dan ambang k-sigma dimulai")
        logger.info(
            "Parameter detector: deret=%s, jendela=%d sampel, k=%.3f",
            config["detector"]["series"], config["detector"]["window"], config["detector"]["k"],
        )
        detected, events = detect(injected, config)
        logger.info("Deteksi selesai: %d baris ditandai anomali", len(events))

        logger.info("Evaluasi terhadap berkas ground truth dimulai")
        metrics = evaluate(events, config["paths"]["ground_truth"])
        metric = metrics.iloc[0]
        logger.info(
            "Evaluasi selesai: TP=%d FP=%d FN=%d precision=%.3f recall=%.3f",
            metric["tp"], metric["fp"], metric["fn"], metric["precision"], metric["recall"],
        )
        process_details["completed_at"] = datetime.now().astimezone().isoformat()
        write_report(
            detected, merged, weather, quakes, statistics, correlations, metrics,
            hourly_histogram(events), events, quake_mapping, process_details, config,
            config["paths"]["output_dir"],
        )
        logger.info(
            "Pipeline selesai: %d baris gabungan, %d gempa dipetakan, %d di luar radius",
            len(merged), merge_stats["mapped_to_weather_rows"], merge_stats["outside_radius"],
        )
        return 0
    except (FileNotFoundError, ValueError, AssertionError, RuntimeError, OSError, KeyError) as error:
        log_path = Path("logs/pipeline.log")
        if log_path.parent.exists():
            with log_path.open("a", encoding="utf-8") as file:
                file.write(f" ERROR Pipeline dihentikan: {error}\n")
        print(f"Pipeline dihentikan: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(run())
