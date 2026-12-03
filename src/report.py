from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd


LIMITATIONS = (
    "Data cuaca merupakan reanalisis, bukan pengukuran stasiun; resolusi spasialnya kasar; "
    "jumlah kejadian gempa terbatas; pencocokan memakai titik cuaca terdekat dan pembulatan jam; "
    "korelasi tidak membuktikan hubungan sebab-akibat. Evaluasi anomali memakai lonjakan sintetis, "
    "bukan label anomali cuaca alami."
)

OUTPUT_FILES = {
    "process_details": "00_process_details.json",
    "cleaning_summary": "01_cleaning_summary.csv",
    "clean_weather": "02_clean_weather.csv",
    "clean_earthquakes": "03_clean_earthquakes.csv",
    "quake_mapping": "04_quake_mapping.csv",
    "merged_hourly": "05_merged_hourly.csv",
    "hourly_statistics": "06_hourly_statistics.csv",
    "correlations": "07_correlations.csv",
    "detector_series": "08_detector_series.csv",
    "anomaly_events": "09_anomaly_events.csv",
    "anomaly_hourly": "10_anomaly_hourly.csv",
    "metrics": "11_metrics.csv",
    "moving_average_banten": "12_moving_average_banten.png",
    "moving_average_yogyakarta": "13_moving_average_yogyakarta.png",
    "moving_average_bali": "14_moving_average_bali.png",
    "pressure_plot": "15_pressure_anomalies.png",
    "hour_plot": "16_anomaly_by_hour.png",
    "correlation_plot": "17_correlations.png",
    "report": "18_report.md",
}


def _markdown_table(frame: pd.DataFrame, columns: list[str] | None = None) -> str:
    if frame.empty:
        return "_Tidak ada baris._"
    selected = frame[columns] if columns else frame
    headers = [str(column) for column in selected.columns]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in selected.itertuples(index=False, name=None):
        values = ["—" if pd.isna(value) else str(value).replace("|", "\\|") for value in row]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def _number(value, digits: int = 3) -> str:
    return "—" if pd.isna(value) else f"{value:.{digits}f}"


def _weather_statistics_table(statistics: pd.DataFrame) -> str:
    rows = []
    for point, values in statistics.iterrows():
        for parameter in ("temperature_2m", "relative_humidity_2m", "surface_pressure", "precipitation"):
            rows.append({
                "Titik": point,
                "Parameter": parameter,
                "Rata-rata": _number(values[(parameter, "mean")]),
                "Simpangan baku": _number(values[(parameter, "std")]),
                "Minimum": _number(values[(parameter, "min")]),
                "Maksimum": _number(values[(parameter, "max")]),
            })
    return _markdown_table(pd.DataFrame(rows))


def _plot_monthly_moving_average(frame: pd.DataFrame, point: str, output_path: Path) -> None:
    point_data = frame[frame["point"] == point].sort_values("timestamp").copy()
    point_data["month"] = point_data["timestamp"].dt.strftime("%Y-%m")
    months = point_data["month"].drop_duplicates().tolist()
    fig, axes = plt.subplots(4, 3, figsize=(16, 11), sharey=True)
    flat_axes = axes.flatten()

    for axis, month in zip(flat_axes, months):
        section = point_data[point_data["month"] == month]
        axis.plot(section["timestamp"], section["pressure_delta"], color="0.72",
                  linewidth=0.65, label="Perubahan tekanan")
        axis.plot(section["timestamp"], section["rolling_mean"], color="#1769aa",
                  linewidth=1.2, label="Moving average (24 jam)")
        axis.plot(section["timestamp"], section["anomaly_threshold"], color="#d97706",
                  linestyle="--", linewidth=1.0, label="Ambang MA + 3σ")
        detected = section[section["anomaly"]]
        synthetic = section[section["synthetic_anomaly"]]
        axis.scatter(detected["timestamp"], detected["pressure_delta"], color="red",
                     s=20, zorder=4, label="Terdeteksi")
        axis.scatter(synthetic["timestamp"], synthetic["pressure_delta"], color="#7c3aed",
                     marker="x", s=24, zorder=5, label="Suntikan sintetis")
        month_label = pd.Period(month).strftime("%b %Y")
        axis.set_title(f"{month_label} | deteksi {len(detected)}, suntikan {len(synthetic)}", fontsize=9)
        axis.xaxis.set_major_locator(mdates.DayLocator(interval=7))
        axis.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
        axis.tick_params(axis="x", labelsize=7)
        axis.grid(True, alpha=0.2)

    for axis in flat_axes[len(months):]:
        axis.set_visible(False)
    for axis in flat_axes[::3]:
        axis.set_ylabel("Perubahan tekanan (hPa/jam)")
    for axis in flat_axes[-3:]:
        if axis.get_visible():
            axis.set_xlabel("Tanggal")

    handles, labels = flat_axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.96), ncol=5, fontsize=9)
    fig.suptitle(
        f"Moving average dan deteksi anomali per bulan — {point.title()}",
        fontsize=14,
        y=0.99,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def write_report(
    frame: pd.DataFrame,
    merged_frame: pd.DataFrame,
    clean_weather: pd.DataFrame,
    clean_quakes: pd.DataFrame,
    statistics: pd.DataFrame,
    correlations: pd.DataFrame,
    metrics: pd.DataFrame,
    histogram: pd.DataFrame,
    events: pd.DataFrame,
    quake_mapping: pd.DataFrame,
    process_details: dict,
    config: dict,
    output_dir: str | Path,
) -> None:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    clean_weather.to_csv(output / OUTPUT_FILES["clean_weather"], index=False)
    clean_quakes.to_csv(output / OUTPUT_FILES["clean_earthquakes"], index=False)
    merged_frame.to_csv(output / OUTPUT_FILES["merged_hourly"], index=False)
    events.to_csv(output / OUTPUT_FILES["anomaly_events"], index=False)
    metrics.to_csv(output / OUTPUT_FILES["metrics"], index=False)
    statistics.to_csv(output / OUTPUT_FILES["hourly_statistics"])
    correlations.to_csv(output / OUTPUT_FILES["correlations"], index=False)
    histogram.to_csv(output / OUTPUT_FILES["anomaly_hourly"], index=False)
    quake_mapping.to_csv(output / OUTPUT_FILES["quake_mapping"], index=False)

    detector_columns = [
        "timestamp", "point", config["detector"]["series"], "rolling_mean",
        "rolling_std", "anomaly_threshold", "anomaly", "synthetic_anomaly",
    ]
    frame[detector_columns].to_csv(output / OUTPUT_FILES["detector_series"], index=False)

    cleaning_rows = [
        {"dataset": dataset, "metric": metric, "value": value}
        for dataset, values in process_details["cleaning"].items()
        for metric, value in values.items()
    ]
    pd.DataFrame(cleaning_rows).to_csv(output / OUTPUT_FILES["cleaning_summary"], index=False)
    (output / OUTPUT_FILES["process_details"]).write_text(
        json.dumps(process_details, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )

    for point in config["weather"]["points"]:
        output_key = f"moving_average_{point['name']}"
        if output_key in OUTPUT_FILES:
            _plot_monthly_moving_average(frame, point["name"], output / OUTPUT_FILES[output_key])

    first = frame.sort_values(["point", "timestamp"])
    fig, axis = plt.subplots(figsize=(11, 4))
    for point, group in first.groupby("point"):
        axis.plot(group["timestamp"], group["surface_pressure"], label=point, linewidth=0.7)
    anomaly_rows = first[first["anomaly"]]
    axis.scatter(anomaly_rows["timestamp"], anomaly_rows["surface_pressure"], color="red",
                 label="Baris yang terdeteksi", s=18)
    axis.set(title="Tekanan udara dan waktu deteksi", xlabel="Waktu (Asia/Jakarta)", ylabel="Tekanan (hPa)")
    axis.legend(); fig.tight_layout(); fig.savefig(output / OUTPUT_FILES["pressure_plot"]); plt.close(fig)

    fig, axis = plt.subplots(figsize=(8, 4))
    axis.bar(histogram["hour"], histogram["detections"])
    axis.set(title="Jumlah deteksi menurut jam lokal", xlabel="Jam (Asia/Jakarta)", ylabel="Jumlah deteksi")
    fig.tight_layout(); fig.savefig(output / OUTPUT_FILES["hour_plot"]); plt.close(fig)

    fig, axis = plt.subplots(figsize=(11, 5))
    if not correlations.empty:
        for index, row in correlations.reset_index(drop=True).iterrows():
            code = f"C{index + 1}"
            axis.scatter(row["pearson_r"], row["spearman_r"])
            axis.annotate(code, (row["pearson_r"], row["spearman_r"]),
                          xytext=(5, 5), textcoords="offset points", fontsize=9, fontweight="bold")
    axis.axhline(0, color="grey", linewidth=0.8); axis.axvline(0, color="grey", linewidth=0.8)
    axis.set(title="Korelasi parameter cuaca dan gempa", xlabel="Pearson r", ylabel="Spearman rho")
    if not correlations.empty:
        legend_lines = [
            f"C{i + 1}: {row['weather_parameter']} vs {row['quake_measure']}"
            for i, row in correlations.reset_index(drop=True).iterrows()
        ]
        axis.text(1.03, 0.50, "\n".join(legend_lines), transform=axis.transAxes,
                  fontsize=8, va="center", family="monospace")
    fig.tight_layout(); fig.savefig(output / OUTPUT_FILES["correlation_plot"], bbox_inches="tight"); plt.close(fig)

    acquisition_rows = []
    for entry in process_details["acquisition"]:
        acquisition_rows.append({
            "Data": entry["dataset"],
            "Lokasi": entry["location"],
            "Sumber": entry["endpoint"],
            "Cara": entry["retrieval"],
            "Baris mentah": entry["raw_rows"],
            "Ukuran file (byte)": entry["file_bytes"],
        })
    acquisition_table = _markdown_table(pd.DataFrame(acquisition_rows))
    acquisition_query = "\n".join(
        f"- **{entry['dataset']} / {entry['location']}**: `{json.dumps(entry['query'], ensure_ascii=False)}`"
        for entry in process_details["acquisition"]
    )

    clean_rows = []
    for dataset, values in process_details["cleaning"].items():
        clean_rows.append({"Data": dataset, **values})
    cleaning_table = _markdown_table(pd.DataFrame(clean_rows))

    join_stats = process_details["merge"]
    mapping_by_point = (
        quake_mapping[quake_mapping["match_status"] == "joined"]
        .groupby("nearest_point").size().rename("gempa_tergabung").reset_index()
        .rename(columns={"nearest_point": "Titik cuaca"})
    )
    point_join_table = _markdown_table(mapping_by_point)
    missing_columns = process_details["merged_missing_values"]
    missing_table = _markdown_table(pd.DataFrame(
        [{"Kolom": column, "Nilai kosong": count} for column, count in missing_columns.items()]
    ))

    correlation_rows = []
    for index, row in correlations.reset_index(drop=True).iterrows():
        correlation_rows.append({
            "Kode": f"C{index + 1}",
            "Parameter cuaca": row["weather_parameter"],
            "Ukuran gempa": row["quake_measure"],
            "Pearson r": _number(row["pearson_r"], 4),
            "p (Pearson)": _number(row["pearson_p"], 4),
            "Spearman rho": _number(row["spearman_r"], 4),
            "p (Spearman)": _number(row["spearman_p"], 4),
            "n": int(row["n"]),
        })
    correlation_table = _markdown_table(pd.DataFrame(correlation_rows))

    top_count = int(histogram["detections"].max()) if not histogram.empty else 0
    top_hours = histogram.loc[histogram["detections"] == top_count, "hour"].astype(int).tolist() if top_count else []
    top_hours_text = ", ".join(f"{hour:02d}:00" for hour in top_hours) if top_hours else "Belum ada deteksi"
    metric = metrics.iloc[0]
    weather_raw_rows = sum(
        entry["raw_rows"] for entry in process_details["acquisition"] if entry["dataset"] == "weather"
    )
    quake_raw_rows = sum(
        entry["raw_rows"] for entry in process_details["acquisition"] if entry["dataset"] == "earthquakes"
    )
    significant_pairs = int(
        ((correlations["pearson_p"] < 0.05) | (correlations["spearman_p"] < 0.05)).sum()
    ) if not correlations.empty else 0
    correlation_conclusion = (
        f"Tidak ada dari {len(correlations)} pasangan yang memiliki p-value Pearson atau Spearman di bawah 0,05."
        if significant_pairs == 0
        else f"{significant_pairs} dari {len(correlations)} pasangan memiliki setidaknya satu p-value di bawah 0,05; hasil ini tetap bukan bukti sebab-akibat."
    )
    report = f"""# Laporan Terperinci Pipeline Cuaca dan Gempa

## Ringkasan eksekusi

- Waktu mulai: **{process_details['started_at']}**
- Waktu selesai tahap pemrosesan: **{process_details['completed_at']}**
- Rentang tanggal: **{config['date_range']['start']} sampai {config['date_range']['end']}**
- Zona waktu: **{config['timezone']}**
- Titik cuaca: {', '.join(point['name'] for point in config['weather']['points'])}
- Baris cuaca bersih: **{len(clean_weather):,}**
- Baris gempa bersih dari API: **{len(clean_quakes):,}**
- Baris hasil gabungan per titik-jam: **{len(frame):,}**
- Deteksi anomali: **{len(events):,}**

## Hasil utama

Pipeline berhasil dijalankan dari pengambilan data hingga pembuatan laporan. Dari **{weather_raw_rows:,} observasi cuaca mentah**, diperoleh **{len(clean_weather):,} baris cuaca bersih**. USGS memberikan **{quake_raw_rows:,} kejadian gempa**; **{join_stats['mapped_to_weather_rows']:,}** berhasil dipasangkan ke data cuaca dan **{join_stats['outside_radius']:,}** berada di luar radius yang ditetapkan.

Detector menandai **{len(events):,} baris** sebagai anomali setelah **{int(frame['synthetic_anomaly'].sum()):,} lonjakan sintetis** disuntikkan untuk pengujian. Evaluasinya menghasilkan precision **{metric['precision']:.3f}** dan recall **{metric['recall']:.3f}**. Korelasi cuaca–gempa: {correlation_conclusion}

## Alur proses dari awal sampai akhir

1. **Membaca konfigurasi dan menyiapkan pencatatan.** `main.py` membaca tanggal, zona waktu, titik koordinat, wilayah gempa, radius, parameter jaringan, serta parameter detector dari `config/config.json`. Pipeline menyiapkan folder dan mulai mencatat setiap tahap ke `{config['paths']['log_file']}`.
2. **Mengambil data dari API.** Open-Meteo diminta menyediakan empat variabel cuaca per jam untuk tiga titik selama periode konfigurasi. USGS diminta menyediakan katalog gempa dalam batas wilayah dan ambang magnitudo yang dikonfigurasi. Permintaan memakai timeout **{process_details['network']['timeout_s']} detik**, maksimal **{process_details['network']['max_retries']} percobaan**, dan jeda bertahap mulai **{process_details['network']['backoff_s']} detik**. Respons mentah disimpan di `data/raw/`; bila API gagal, salinan lokal yang sudah ada dapat digunakan. Hasil tahap ini: {weather_raw_rows:,} observasi cuaca dan {quake_raw_rows:,} kejadian gempa mentah.
3. **Memvalidasi dan membersihkan data.** Skema serta kolom kunci diperiksa sebelum analisis. Timestamp diseragamkan ke `{config['timezone']}`, nilai numerik dikonversi, baris dengan kunci tidak valid dan duplikat dibuang. Cleaning menghasilkan {len(clean_weather):,} baris cuaca dan {len(clean_quakes):,} baris gempa; total baris yang dibuang masing-masing {process_details['cleaning']['weather']['removed_rows']} dan {process_details['cleaning']['earthquakes']['removed_rows']}.
4. **Menggabungkan data menurut waktu dan lokasi.** Timestamp gempa dibulatkan ke jam terdekat, lalu koordinatnya dicocokkan ke titik cuaca terdekat dengan jarak haversine dan radius maksimum {join_stats['match_radius_km']} km. Hasilnya adalah {join_stats['merged_rows']:,} baris titik-jam, dengan {join_stats['mapped_to_weather_rows']:,} kejadian gempa terpasang, {join_stats['outside_radius']:,} di luar radius, dan {join_stats['no_matching_weather_hour']:,} tanpa baris cuaca pada jam tersebut.
5. **Menganalisis statistik dan korelasi.** Sistem menghitung rata-rata, simpangan baku, minimum, dan maksimum per titik; kemudian menghitung Pearson, Spearman, dan p-value untuk delapan pasangan parameter cuaca dengan jumlah atau magnitudo gempa. Interpretasi hasilnya ada di bagian korelasi.
6. **Menguji detector dengan anomali berlabel.** Sebanyak {process_details['injection']['injected_anomalies']} lonjakan sintetis dibuat menggunakan seed tetap {process_details['injection']['seed']}. Detector menilai perubahan tekanan per jam menggunakan jendela {config['detector']['window']} sampel dan ambang rata-rata bergerak + {config['detector']['k']} kali simpangan baku. Detector menghasilkan {len(events)} deteksi.
7. **Mengevaluasi dan menyimpan hasil akhir.** Hasil deteksi dibandingkan dengan berkas ground truth terpisah untuk memperoleh TP, FP, FN, precision, dan recall. CSV tahapan, grafik, ringkasan JSON, log, dan laporan ini kemudian disimpan. Daftar artefak berurutan tersedia di bagian **Berkas keluaran**.

## 1. Pengambilan data dari API

Sumber cuaca adalah Open-Meteo Historical Weather API dan sumber gempa USGS FDSN Event API.
Kolom cara akuisisi menyatakan apakah data baru diterima dari API (`api`) atau memakai berkas cache lokal (`local_cache`).

{acquisition_table}

Parameter request yang digunakan:

{acquisition_query}

Berkas mentah disimpan di `data/raw/`. Baris mentah adalah jumlah observasi jam cuaca per titik dan kejadian gempa sebelum cleaning.

## 2. Validasi dan cleaning

Status validasi skema: **{process_details['validation']['status']}**.
Kolom wajib cuaca: `{', '.join(process_details['validation']['weather_required_columns'])}`.
Kolom wajib gempa: `{', '.join(process_details['validation']['quake_required_columns'])}`.

Cleaning menormalkan timestamp ke `{config['timezone']}`, mengubah kolom numerik, membuang timestamp/kunci yang tidak valid, serta menghapus duplikat kunci titik-waktu (cuaca) atau ID gempa.
Nilai cuaca yang kosong pada kolom numerik dihitung, tetapi tidak otomatis menghapus barisnya.

{cleaning_table}

Berkas hasil tahap ini: `{OUTPUT_FILES['clean_weather']}` dan `{OUTPUT_FILES['clean_earthquakes']}`.

## 3. Penggabungan cuaca dan gempa

- Strategi waktu: timestamp gempa dibulatkan ke jam terdekat.
- Strategi lokasi: titik cuaca terdekat dihitung dengan rumus haversine.
- Radius maksimum: **{join_stats['match_radius_km']} km**.
- Baris cuaca hasil gabungan: **{join_stats['merged_rows']:,}**.
- Kejadian gempa yang masuk ke baris titik-jam cuaca: **{join_stats['mapped_to_weather_rows']:,}**.
- Kejadian di luar radius: **{join_stats['outside_radius']:,}**.
- Kejadian yang tidak memiliki baris jam cuaca pasangan: **{join_stats['no_matching_weather_hour']:,}**.
- Kunci titik-jam yang memiliki gempa: **{join_stats['unique_hourly_join_keys_with_quakes']:,}**.

Rincian pemetaan setiap kejadian, jarak, jam pembulatan, dan statusnya ada di `{OUTPUT_FILES['quake_mapping']}`.

Gempa yang berhasil digabung per titik:

{point_join_table}

Tabel hasil gabungan lengkap tersedia di `{OUTPUT_FILES['merged_hourly']}`. Setiap baris mewakili satu titik cuaca pada satu jam, bukan satu kejadian gempa. Karena itu banyak baris mempunyai `earthquake_count = 0`.

Nilai kosong per kolom dalam tabel gabungan:

{missing_table}

## 4. Statistik cuaca dan gempa

Rata-rata, simpangan baku, nilai minimum, dan maksimum dihitung per titik dari data bersih:

{_weather_statistics_table(statistics)}

Hasil statistik mentah lengkap disimpan di `{OUTPUT_FILES['hourly_statistics']}`.

## 5. Korelasi cuaca dan gempa

Pearson mengukur hubungan linear, sedangkan Spearman mengukur hubungan monotonik berbasis peringkat. Nilai p disertakan untuk setiap pasangan. Ini menguji nilai parameter cuaca terhadap jumlah gempa atau magnitudo maksimum pada jam gabungan, bukan hubungan sebab-akibat.

{correlation_table}

Grafik memberi kode C1, C2, dan seterusnya yang cocok dengan tabel di atas. Hasil lengkap juga tersedia di `{OUTPUT_FILES['correlations']}`.

## 6. Deteksi anomali

- Deret yang dianalisis: **`{config['detector']['series']}`** (perubahan tekanan udara antarjam).
- Jendela bergerak: **{config['detector']['window']} sampel**.
- Faktor ambang: **k = {config['detector']['k']}**.
- Rumus ambang: **rata-rata bergerak + k × simpangan baku bergerak**.
- Data bersuntikan: **{int(frame['synthetic_anomaly'].sum()):,}** baris lonjakan sintetis.
- Baris yang ditandai detector: **{len(events):,}**.
- Jam dengan jumlah deteksi terbanyak: **{top_hours_text}** ({top_count} deteksi).

`{OUTPUT_FILES['detector_series']}` memuat nilai perubahan tekanan, rata-rata bergerak, simpangan baku, ambang tiap baris, label deteksi, dan penanda data sintetis. Detector tidak membaca berkas ground truth; evaluasi dilakukan terpisah.

Grafik moving average disajikan per titik dan dipotong menjadi panel bulanan agar perubahan, garis moving average, ambang, titik yang terdeteksi, dan lokasi injeksi sintetis dapat diperiksa dengan lebih jelas:

- `{OUTPUT_FILES['moving_average_banten']}`
- `{OUTPUT_FILES['moving_average_yogyakarta']}`
- `{OUTPUT_FILES['moving_average_bali']}`

Legenda: abu-abu = perubahan tekanan per jam; biru = moving average; oranye putus-putus = ambang; merah = terdeteksi; tanda silang ungu = injeksi sintetis. Tanda silang ungu yang tidak memiliki titik merah menunjukkan anomali sintetis yang tidak terdeteksi.

### Jumlah deteksi per jam

{_markdown_table(histogram.rename(columns={'hour': 'Jam lokal', 'detections': 'Jumlah deteksi'}))}

## 7. Evaluasi detector terhadap ground truth sintetis

- True positive (TP): **{int(metric['tp'])}**
- False positive (FP): **{int(metric['fp'])}**
- False negative (FN): **{int(metric['fn'])}**
- Precision: **{metric['precision']:.3f}**
- Recall: **{metric['recall']:.3f}**

Precision adalah proporsi deteksi yang cocok dengan lonjakan sintetis; recall adalah proporsi lonjakan sintetis yang ditemukan. Metrik ini tidak mengukur kemampuan memprediksi gempa atau mendeteksi anomali cuaca alami.

Daftar deteksi ada di `{OUTPUT_FILES['anomaly_events']}`, sedangkan ground truth tersimpan terpisah di `data/ground_truth/anomaly_key.csv`.

## 8. Berkas keluaran

| Berkas | Isi |
|---|---|
| `{OUTPUT_FILES['process_details']}` | Detail konfigurasi request serta ringkasan tiap tahap |
| `{OUTPUT_FILES['cleaning_summary']}` | Jumlah baris dan catatan cleaning per sumber |
| `{OUTPUT_FILES['clean_weather']}` | Data cuaca setelah cleaning |
| `{OUTPUT_FILES['clean_earthquakes']}` | Data gempa setelah cleaning |
| `{OUTPUT_FILES['quake_mapping']}` | Hasil pencocokan tiap gempa terhadap titik/jam cuaca |
| `{OUTPUT_FILES['merged_hourly']}` | Tabel gabungan per titik dan jam |
| `{OUTPUT_FILES['hourly_statistics']}` | Statistik deskriptif per titik |
| `{OUTPUT_FILES['correlations']}` | Pearson, Spearman, p-value, dan jumlah sampel |
| `{OUTPUT_FILES['detector_series']}` | Nilai moving average, simpangan baku, ambang, dan flag |
| `{OUTPUT_FILES['anomaly_events']}` | Baris yang ditandai sebagai anomali |
| `{OUTPUT_FILES['anomaly_hourly']}` | Frekuensi deteksi menurut jam |
| `{OUTPUT_FILES['metrics']}` | TP, FP, FN, precision, dan recall |
| `{OUTPUT_FILES['moving_average_banten']}`, `{OUTPUT_FILES['moving_average_yogyakarta']}`, `{OUTPUT_FILES['moving_average_bali']}` | Moving average bulanan dan hasil deteksi untuk tiap titik |
| `{OUTPUT_FILES['pressure_plot']}`, `{OUTPUT_FILES['hour_plot']}`, `{OUTPUT_FILES['correlation_plot']}` | Grafik ringkasan hasil pipeline |
| `{OUTPUT_FILES['report']}` | Laporan yang menjadi pintu masuk membaca hasil |

Log berurutan dari akuisisi sampai laporan dicatat di `{config['paths']['log_file']}`.

## Hasil akhir dan interpretasi

Pipeline menyelesaikan seluruh tahap dan menghasilkan data gabungan, hasil statistik, korelasi, daftar deteksi, metrik evaluasi, grafik bulanan moving average untuk tiap titik cuaca, serta grafik ringkasan. Pada data ini **{join_stats['mapped_to_weather_rows']} kejadian gempa** berhasil dipasangkan ke rangkaian cuaca. Detektor mengidentifikasi **{int(metric['tp'])} dari {process_details['injection']['injected_anomalies']}** lonjakan sintetis dengan **{int(metric['fp'])}** deteksi tambahan; **{int(metric['fn'])}** lonjakan sintetis tidak terdeteksi.

{correlation_conclusion} Temuan tersebut hanya berlaku untuk rentang, titik, ambang magnitudo, radius, dan resolusi data yang digunakan. Metrik anomaly menguji lonjakan sintetis, bukan prediksi gempa atau deteksi anomali cuaca nyata.

### Batasan metodologis

{LIMITATIONS}

## Atribusi sumber

- Cuaca: Open-Meteo Historical Weather API (CC BY 4.0).
- Gempa: USGS FDSN Event API.
"""
    (output / OUTPUT_FILES["report"]).write_text(report, encoding="utf-8")
