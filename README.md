# Pipeline Otomatis Cuaca dan Gempa

## Overview

Pipeline ini menggabungkan data cuaca per jam dari [Open-Meteo](https://open-meteo.com/)
dan data gempa dari [USGS](https://earthquake.usgs.gov/) untuk Banten, Yogyakarta,
dan Bali. Pipeline membersihkan dan menggabungkan data, menganalisis korelasi,
mendeteksi anomali perubahan tekanan, lalu menyimpan hasil dalam bentuk tabel,
grafik, dan laporan.

## Menjalankan Program

```bash
python -m pip install -r requirements.txt
python main.py
```

Konfigurasi operasional ada di `config/config.json`. Respons mentah disimpan di
`data/raw/`, log di `logs/pipeline.log`, dan hasil di `output/`. Jika jaringan
gagal, respons mentah yang sudah ada digunakan kembali. Rentang data Open-Meteo
sebaiknya berakhir setidaknya tujuh hari sebelum tanggal eksekusi.

Semua file di `output/` diberi nomor sesuai urutan tahap pipeline. Mulai dari
`00_process_details.json` untuk detail akuisisi API dan ringkasan proses, lalu
ikuti nomor berikutnya untuk hasil cleaning, pemetaan gempa, merge, statistik,
korelasi, deteksi, dan evaluasi. Grafik moving average bulanan untuk Banten,
Yogyakarta, dan Bali bernomor `12`–`14`, diikuti tiga grafik ringkasan.
Baca `18_report.md` untuk rangkaian proses, kesimpulan, dan daftar hasil.
CSV/JSON rinci memungkinkan setiap baris dan ambang detektor diperiksa.

## Ringkasan hasil

Untuk periode 1 Oktober 2025–30 September 2026, pipeline menghasilkan 26.280
baris data cuaca bersih. Dari 126 gempa, 112 berhasil dipasangkan dengan data
cuaca berdasarkan waktu dan jarak. Tidak ditemukan korelasi yang signifikan
secara statistik pada delapan pasangan variabel yang diuji.

Uji deteksi menggunakan 30 lonjakan tekanan sintetis: 21 berhasil ditemukan,
9 terlewat, dan ada 3 deteksi tambahan. Precision sebesar 0,875 dan recall
sebesar 0,700. Hasil uji ini tidak mengukur kemampuan memprediksi gempa atau
mendeteksi anomali cuaca alami. Baca [laporan lengkap](output/18_report.md)
untuk rincian metode dan hasil.