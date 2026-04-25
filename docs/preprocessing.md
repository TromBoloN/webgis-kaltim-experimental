# Preprocessing Flow

Dokumen ini menjelaskan alur preprocessing baseline sebelum proyek masuk ke fase suitability modeling.

## Tujuan
- membersihkan dataset pembangkit mentah
- membatasi data ke wilayah Kalimantan Timur
- menyeragamkan tipe energi
- mengagregasikan ringkasan resmi per kabupaten/kota
- menghasilkan file olahan yang bisa direproduksi

## Input Utama
- `backend/data/pembangkit_listrik_kalimantan.csv`
- `frontend/public/geo/provinsi_indonesia.geojson`
- `frontend/public/geo/raw/*.geojson`
- `frontend/src/data/potensi.json`
- `frontend/src/data/potensi_hidro_layer.csv`

## Script Utama
- `backend/process_datasets.py`

## Langkah Preprocessing
1. Membaca CSV pembangkit mentah dengan Pandas.
2. Mengonversi `longitude`, `latitude`, dan `thnopr` menjadi numerik.
3. Membersihkan kolom teks penting seperti `namobj` dan `jnspls`.
4. Menghapus record yang tidak memiliki koordinat valid.
5. Menyaring koordinat ke rentang Indonesia yang masuk akal.
6. Memuat geometri provinsi Kalimantan Timur dari `provinsi_indonesia.geojson`.
7. Melakukan pengecekan point-in-polygon agar hanya fasilitas di dalam batas Kalimantan Timur yang dipertahankan.
8. Menstandarkan jenis pembangkit ke label seperti `PLTD`, `PLTU`, `PLTS`, `PLTA`, `PLTMG`, dan lainnya.
9. Mengelompokkan jenis pembangkit ke `renewable`, `non_renewable`, atau `other`.
10. Menambahkan kolom turunan seperti `provinsi` dan `nama_normalized`.
11. Menghapus duplikasi berdasarkan nama terstandar, koordinat, dan jenis energi.
12. Memuat boundary kabupaten/kota dari `frontend/public/geo/raw`.
13. Melakukan point-in-polygon fasilitas pembangkit ke boundary kabupaten/kota.
14. Memuat dataset potensi utama dan layer hidro GeoESDM, lalu mengagregasikan jumlah titik potensi dan kapasitas potensi per kabupaten/kota.
15. Menulis output ke file olahan dan ringkasan agregat resmi.

## Output
- `backend/processed/pembangkit_kaltim_cleaned.csv`
- `backend/processed/kabupaten_energy_summary.csv`
- `frontend/src/data/kabupaten_energy_summary.csv`

## Catatan Penting
- `kabupaten_energy_summary.csv` sekarang menjadi artefak resmi untuk analisis wilayah, sehingga frontend cukup melakukan join summary ke boundary GeoJSON.
- Ringkasan wilayah mencakup `total_facilities`, `renewable_facilities`, `non_renewable_facilities`, `renewable_share`, `dominant_energy_type`, `no_data_status`, `potential_site_count`, dan `potential_capacity_mw`.
- Inventory boundary repo saat ini masih memuat 9 wilayah aktif; `Mahakam Ulu` perlu ditambahkan jika ingin cakupan kabupaten/kota Kaltim lengkap di peta.
- Jika nanti fase modeling dimulai, pipeline ini bisa diperluas lagi untuk menghasilkan suitability score atau ranking prioritas wilayah.

## Re-run
Jalankan dari folder `backend`:

```powershell
.\.venv\Scripts\python.exe .\process_datasets.py
```

## Verifikasi Baseline per 24 April 2026
- frontend production build berhasil dengan `npm run build`
- backend merespons `GET /` dan `GET /api/pembangkit`
- endpoint `GET /api/pembangkit` mengembalikan `total_data=617` pada environment lokal saat verifikasi
- summary kabupaten resmi diekspor ke `backend/processed/kabupaten_energy_summary.csv` melalui `backend/process_datasets.py`
