# Laporan Terperinci Pipeline Cuaca dan Gempa

## Ringkasan eksekusi

- Waktu mulai: **2026-12-03T10:19:17.065640+07:00**
- Waktu selesai tahap pemrosesan: **2026-12-03T10:19:22.826015+07:00**
- Rentang tanggal: **2025-10-01 sampai 2026-09-30**
- Zona waktu: **Asia/Jakarta**
- Titik cuaca: banten, yogyakarta, bali
- Baris cuaca bersih: **26,280**
- Baris gempa bersih dari API: **126**
- Baris hasil gabungan per titik-jam: **26,280**
- Deteksi anomali: **24**

## Hasil utama

Pipeline berhasil dijalankan dari pengambilan data hingga pembuatan laporan. Dari **26,280 observasi cuaca mentah**, diperoleh **26,280 baris cuaca bersih**. USGS memberikan **126 kejadian gempa**; **112** berhasil dipasangkan ke data cuaca dan **14** berada di luar radius yang ditetapkan.

Detector menandai **24 baris** sebagai anomali setelah **30 lonjakan sintetis** disuntikkan untuk pengujian. Evaluasinya menghasilkan precision **0.875** dan recall **0.700**. Korelasi cuaca–gempa: Tidak ada dari 8 pasangan yang memiliki p-value Pearson atau Spearman di bawah 0,05.

## Alur proses dari awal sampai akhir

1. **Membaca konfigurasi dan menyiapkan pencatatan.** `main.py` membaca tanggal, zona waktu, titik koordinat, wilayah gempa, radius, parameter jaringan, serta parameter detector dari `config/config.json`. Pipeline menyiapkan folder dan mulai mencatat setiap tahap ke `logs/pipeline.log`.
2. **Mengambil data dari API.** Open-Meteo diminta menyediakan empat variabel cuaca per jam untuk tiga titik selama periode konfigurasi. USGS diminta menyediakan katalog gempa dalam batas wilayah dan ambang magnitudo yang dikonfigurasi. Permintaan memakai timeout **15 detik**, maksimal **3 percobaan**, dan jeda bertahap mulai **2 detik**. Respons mentah disimpan di `data/raw/`; bila API gagal, salinan lokal yang sudah ada dapat digunakan. Hasil tahap ini: 26,280 observasi cuaca dan 126 kejadian gempa mentah.
3. **Memvalidasi dan membersihkan data.** Skema serta kolom kunci diperiksa sebelum analisis. Timestamp diseragamkan ke `Asia/Jakarta`, nilai numerik dikonversi, baris dengan kunci tidak valid dan duplikat dibuang. Cleaning menghasilkan 26,280 baris cuaca dan 126 baris gempa; total baris yang dibuang masing-masing 0 dan 0.
4. **Menggabungkan data menurut waktu dan lokasi.** Timestamp gempa dibulatkan ke jam terdekat, lalu koordinatnya dicocokkan ke titik cuaca terdekat dengan jarak haversine dan radius maksimum 300 km. Hasilnya adalah 26,280 baris titik-jam, dengan 112 kejadian gempa terpasang, 14 di luar radius, dan 0 tanpa baris cuaca pada jam tersebut.
5. **Menganalisis statistik dan korelasi.** Sistem menghitung rata-rata, simpangan baku, minimum, dan maksimum per titik; kemudian menghitung Pearson, Spearman, dan p-value untuk delapan pasangan parameter cuaca dengan jumlah atau magnitudo gempa. Interpretasi hasilnya ada di bagian korelasi.
6. **Menguji detector dengan anomali berlabel.** Sebanyak 30 lonjakan sintetis dibuat menggunakan seed tetap 42. Detector menilai perubahan tekanan per jam menggunakan jendela 24 sampel dan ambang rata-rata bergerak + 3.0 kali simpangan baku. Detector menghasilkan 24 deteksi.
7. **Mengevaluasi dan menyimpan hasil akhir.** Hasil deteksi dibandingkan dengan berkas ground truth terpisah untuk memperoleh TP, FP, FN, precision, dan recall. CSV tahapan, grafik, ringkasan JSON, log, dan laporan ini kemudian disimpan. Daftar artefak berurutan tersedia di bagian **Berkas keluaran**.

## 1. Pengambilan data dari API

Sumber cuaca adalah Open-Meteo Historical Weather API dan sumber gempa USGS FDSN Event API.
Kolom cara akuisisi menyatakan apakah data baru diterima dari API (`api`) atau memakai berkas cache lokal (`local_cache`).

| Data | Lokasi | Sumber | Cara | Baris mentah | Ukuran file (byte) |
| --- | --- | --- | --- | --- | --- |
| weather | banten | https://archive-api.open-meteo.com/v1/archive | api | 8760 | 340229 |
| weather | yogyakarta | https://archive-api.open-meteo.com/v1/archive | api | 8760 | 336826 |
| weather | bali | https://archive-api.open-meteo.com/v1/archive | api | 8760 | 333349 |
| earthquakes | configured_bbox | https://earthquake.usgs.gov/fdsnws/event/1/query | api | 126 | 24260 |

Parameter request yang digunakan:

- **weather / banten**: `{"latitude": -6.4, "longitude": 106.1, "start_date": "2025-10-01", "end_date": "2026-09-30", "hourly": "temperature_2m,relative_humidity_2m,surface_pressure,precipitation", "timezone": "Asia/Jakarta"}`
- **weather / yogyakarta**: `{"latitude": -7.8, "longitude": 110.37, "start_date": "2025-10-01", "end_date": "2026-09-30", "hourly": "temperature_2m,relative_humidity_2m,surface_pressure,precipitation", "timezone": "Asia/Jakarta"}`
- **weather / bali**: `{"latitude": -8.45, "longitude": 115.18, "start_date": "2025-10-01", "end_date": "2026-09-30", "hourly": "temperature_2m,relative_humidity_2m,surface_pressure,precipitation", "timezone": "Asia/Jakarta"}`
- **earthquakes / configured_bbox**: `{"format": "csv", "starttime": "2025-10-01", "endtime": "2026-09-30", "minmagnitude": 4.0, "minlatitude": -12, "maxlatitude": -5, "minlongitude": 105, "maxlongitude": 117}`

Berkas mentah disimpan di `data/raw/`. Baris mentah adalah jumlah observasi jam cuaca per titik dan kejadian gempa sebelum cleaning.

## 2. Validasi dan cleaning

Status validasi skema: **passed**.
Kolom wajib cuaca: `point, precipitation, relative_humidity_2m, surface_pressure, temperature_2m, time`.
Kolom wajib gempa: `time, latitude, longitude, mag`.

Cleaning menormalkan timestamp ke `Asia/Jakarta`, mengubah kolom numerik, membuang timestamp/kunci yang tidak valid, serta menghapus duplikat kunci titik-waktu (cuaca) atau ID gempa.
Nilai cuaca yang kosong pada kolom numerik dihitung, tetapi tidak otomatis menghapus barisnya.

| Data | input_rows | invalid_timestamps | missing_keys | duplicate_keys_removed | numeric_null_values | output_rows | removed_rows | invalid_records | duplicate_records_removed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| weather | 26280 | 0.0 | 0.0 | 0.0 | 0.0 | 26280 | 0 | — | — |
| earthquakes | 126 | — | — | — | — | 126 | 0 | 0.0 | 0.0 |

Berkas hasil tahap ini: `02_clean_weather.csv` dan `03_clean_earthquakes.csv`.

## 3. Penggabungan cuaca dan gempa

- Strategi waktu: timestamp gempa dibulatkan ke jam terdekat.
- Strategi lokasi: titik cuaca terdekat dihitung dengan rumus haversine.
- Radius maksimum: **300 km**.
- Baris cuaca hasil gabungan: **26,280**.
- Kejadian gempa yang masuk ke baris titik-jam cuaca: **112**.
- Kejadian di luar radius: **14**.
- Kejadian yang tidak memiliki baris jam cuaca pasangan: **0**.
- Kunci titik-jam yang memiliki gempa: **112**.

Rincian pemetaan setiap kejadian, jarak, jam pembulatan, dan statusnya ada di `04_quake_mapping.csv`.

Gempa yang berhasil digabung per titik:

| Titik cuaca | gempa_tergabung |
| --- | --- |
| bali | 28 |
| banten | 42 |
| yogyakarta | 42 |

Tabel hasil gabungan lengkap tersedia di `05_merged_hourly.csv`. Setiap baris mewakili satu titik cuaca pada satu jam, bukan satu kejadian gempa. Karena itu banyak baris mempunyai `earthquake_count = 0`.

Nilai kosong per kolom dalam tabel gabungan:

| Kolom | Nilai kosong |
| --- | --- |
| time | 0 |
| temperature_2m | 0 |
| relative_humidity_2m | 0 |
| surface_pressure | 0 |
| precipitation | 0 |
| point | 0 |
| lat | 0 |
| lon | 0 |
| timestamp | 0 |
| earthquake_count | 0 |
| max_magnitude | 26168 |
| pressure_delta | 3 |

## 4. Statistik cuaca dan gempa

Rata-rata, simpangan baku, nilai minimum, dan maksimum dihitung per titik dari data bersih:

| Titik | Parameter | Rata-rata | Simpangan baku | Minimum | Maksimum |
| --- | --- | --- | --- | --- | --- |
| bali | temperature_2m | 23.753 | 2.685 | 16.500 | 32.000 |
| bali | relative_humidity_2m | 82.520 | 11.854 | 38.000 | 100.000 |
| bali | surface_pressure | 972.526 | 2.518 | 965.700 | 979.700 |
| bali | precipitation | 0.236 | 1.008 | 0.000 | 22.500 |
| banten | temperature_2m | 25.757 | 2.870 | 20.700 | 36.200 |
| banten | relative_humidity_2m | 84.091 | 15.017 | 30.000 | 100.000 |
| banten | surface_pressure | 1001.439 | 1.946 | 994.800 | 1007.100 |
| banten | precipitation | 0.318 | 1.026 | 0.000 | 18.600 |
| yogyakarta | temperature_2m | 26.103 | 2.850 | 19.200 | 36.500 |
| yogyakarta | relative_humidity_2m | 80.362 | 14.914 | 25.000 | 100.000 |
| yogyakarta | surface_pressure | 999.386 | 2.349 | 993.100 | 1006.600 |
| yogyakarta | precipitation | 0.263 | 0.994 | 0.000 | 19.200 |

Hasil statistik mentah lengkap disimpan di `06_hourly_statistics.csv`.

## 5. Korelasi cuaca dan gempa

Pearson mengukur hubungan linear, sedangkan Spearman mengukur hubungan monotonik berbasis peringkat. Nilai p disertakan untuk setiap pasangan. Ini menguji nilai parameter cuaca terhadap jumlah gempa atau magnitudo maksimum pada jam gabungan, bukan hubungan sebab-akibat.

| Kode | Parameter cuaca | Ukuran gempa | Pearson r | p (Pearson) | Spearman rho | p (Spearman) | n |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | temperature_2m | earthquake_count | 0.0016 | 0.7970 | 0.0038 | 0.5395 | 26280 |
| C2 | temperature_2m | max_magnitude | 0.0154 | 0.8717 | -0.0056 | 0.9532 | 112 |
| C3 | relative_humidity_2m | earthquake_count | 0.0012 | 0.8470 | -0.0008 | 0.8929 | 26280 |
| C4 | relative_humidity_2m | max_magnitude | -0.0206 | 0.8292 | -0.0315 | 0.7419 | 112 |
| C5 | surface_pressure | earthquake_count | 0.0110 | 0.0755 | 0.0084 | 0.1730 | 26280 |
| C6 | surface_pressure | max_magnitude | 0.0866 | 0.3641 | 0.0488 | 0.6096 | 112 |
| C7 | precipitation | earthquake_count | -0.0014 | 0.8235 | -0.0031 | 0.6100 | 26280 |
| C8 | precipitation | max_magnitude | -0.1072 | 0.2604 | -0.1115 | 0.2418 | 112 |

Grafik memberi kode C1, C2, dan seterusnya yang cocok dengan tabel di atas. Hasil lengkap juga tersedia di `07_correlations.csv`.

## 6. Deteksi anomali

- Deret yang dianalisis: **`pressure_delta`** (perubahan tekanan udara antarjam).
- Jendela bergerak: **24 sampel**.
- Faktor ambang: **k = 3.0**.
- Rumus ambang: **rata-rata bergerak + k × simpangan baku bergerak**.
- Data bersuntikan: **30** baris lonjakan sintetis.
- Baris yang ditandai detector: **24**.
- Jam dengan jumlah deteksi terbanyak: **05:00, 07:00, 17:00** (3 deteksi).

`08_detector_series.csv` memuat nilai perubahan tekanan, rata-rata bergerak, simpangan baku, ambang tiap baris, label deteksi, dan penanda data sintetis. Detector tidak membaca berkas ground truth; evaluasi dilakukan terpisah.

Grafik moving average disajikan per titik dan dipotong menjadi panel bulanan agar perubahan, garis moving average, ambang, titik yang terdeteksi, dan lokasi injeksi sintetis dapat diperiksa dengan lebih jelas:

- `12_moving_average_banten.png`
- `13_moving_average_yogyakarta.png`
- `14_moving_average_bali.png`

Legenda: abu-abu = perubahan tekanan per jam; biru = moving average; oranye putus-putus = ambang; merah = terdeteksi; tanda silang ungu = injeksi sintetis. Tanda silang ungu yang tidak memiliki titik merah menunjukkan anomali sintetis yang tidak terdeteksi.

### Jumlah deteksi per jam

| Jam lokal | Jumlah deteksi |
| --- | --- |
| 0 | 0 |
| 1 | 2 |
| 2 | 1 |
| 3 | 2 |
| 4 | 0 |
| 5 | 3 |
| 6 | 0 |
| 7 | 3 |
| 8 | 0 |
| 9 | 0 |
| 10 | 0 |
| 11 | 0 |
| 12 | 0 |
| 13 | 1 |
| 14 | 0 |
| 15 | 1 |
| 16 | 1 |
| 17 | 3 |
| 18 | 0 |
| 19 | 2 |
| 20 | 1 |
| 21 | 1 |
| 22 | 2 |
| 23 | 1 |

## 7. Evaluasi detector terhadap ground truth sintetis

- True positive (TP): **21**
- False positive (FP): **3**
- False negative (FN): **9**
- Precision: **0.875**
- Recall: **0.700**

Precision adalah proporsi deteksi yang cocok dengan lonjakan sintetis; recall adalah proporsi lonjakan sintetis yang ditemukan. Metrik ini tidak mengukur kemampuan memprediksi gempa atau mendeteksi anomali cuaca alami.

Daftar deteksi ada di `09_anomaly_events.csv`, sedangkan ground truth tersimpan terpisah di `data/ground_truth/anomaly_key.csv`.

## 8. Berkas keluaran

| Berkas | Isi |
|---|---|
| `00_process_details.json` | Detail konfigurasi request serta ringkasan tiap tahap |
| `01_cleaning_summary.csv` | Jumlah baris dan catatan cleaning per sumber |
| `02_clean_weather.csv` | Data cuaca setelah cleaning |
| `03_clean_earthquakes.csv` | Data gempa setelah cleaning |
| `04_quake_mapping.csv` | Hasil pencocokan tiap gempa terhadap titik/jam cuaca |
| `05_merged_hourly.csv` | Tabel gabungan per titik dan jam |
| `06_hourly_statistics.csv` | Statistik deskriptif per titik |
| `07_correlations.csv` | Pearson, Spearman, p-value, dan jumlah sampel |
| `08_detector_series.csv` | Nilai moving average, simpangan baku, ambang, dan flag |
| `09_anomaly_events.csv` | Baris yang ditandai sebagai anomali |
| `10_anomaly_hourly.csv` | Frekuensi deteksi menurut jam |
| `11_metrics.csv` | TP, FP, FN, precision, dan recall |
| `12_moving_average_banten.png`, `13_moving_average_yogyakarta.png`, `14_moving_average_bali.png` | Moving average bulanan dan hasil deteksi untuk tiap titik |
| `15_pressure_anomalies.png`, `16_anomaly_by_hour.png`, `17_correlations.png` | Grafik ringkasan hasil pipeline |
| `18_report.md` | Laporan yang menjadi pintu masuk membaca hasil |

Log berurutan dari akuisisi sampai laporan dicatat di `logs/pipeline.log`.

## Hasil akhir dan interpretasi

Pipeline menyelesaikan seluruh tahap dan menghasilkan data gabungan, hasil statistik, korelasi, daftar deteksi, metrik evaluasi, grafik bulanan moving average untuk tiap titik cuaca, serta grafik ringkasan. Pada data ini **112 kejadian gempa** berhasil dipasangkan ke rangkaian cuaca. Detektor mengidentifikasi **21 dari 30** lonjakan sintetis dengan **3** deteksi tambahan; **9** lonjakan sintetis tidak terdeteksi.

Tidak ada dari 8 pasangan yang memiliki p-value Pearson atau Spearman di bawah 0,05. Temuan tersebut hanya berlaku untuk rentang, titik, ambang magnitudo, radius, dan resolusi data yang digunakan. Metrik anomaly menguji lonjakan sintetis, bukan prediksi gempa atau deteksi anomali cuaca nyata.

### Batasan metodologis

Data cuaca merupakan reanalisis, bukan pengukuran stasiun; resolusi spasialnya kasar; jumlah kejadian gempa terbatas; pencocokan memakai titik cuaca terdekat dan pembulatan jam; korelasi tidak membuktikan hubungan sebab-akibat. Evaluasi anomali memakai lonjakan sintetis, bukan label anomali cuaca alami.

## Atribusi sumber

- Cuaca: Open-Meteo Historical Weather API (CC BY 4.0).
- Gempa: USGS FDSN Event API.
