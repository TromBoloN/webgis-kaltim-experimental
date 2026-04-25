# Dataset Metadata

Dokumen ini merangkum metadata dataset yang dipakai atau dihasilkan oleh baseline proyek `webgis-kaltim` agar alur data lebih mudah diaudit, disitasi, dan direproduksi.

## Source Metadata

| Dataset | Source | Year / Access Date | Spatial Level | Columns Used | Limitations |
| --- | --- | --- | --- | --- | --- |
| Existing power plants | Dataset pembangkit ESDM yang disimpan di `backend/data/pembangkit_listrik_kalimantan.csv` | Accessed April 25, 2026 | Point | `objectid_1`, `namobj`, `jnspls`, `thnopr`, `regpln`, `longitude`, `latitude` | Bisa tidak mencakup fasilitas nonaktif/tidak terdaftar; koordinat perlu validasi jika dipakai untuk analisis presisi tinggi |
| Curated potential dataset | Kompilasi manual jurnal, berita, laporan instansi, dan repository akademik di `frontend/src/data/potensi.json` | Accessed April 25, 2026 | Point / text-geocoded evidence | `id`, `nama`, `jenis`, `region`, `lokasi`, `latitude`, `longitude`, `prediksi_mw`, `tahun`, `source` | Tidak semua klaim berbasis koordinat presisi; kualitas bukti antar-sumber tidak seragam |
| Hydro potential layer | GeoESDM-derived layer di `frontend/src/data/potensi_hidro_layer.csv` | Accessed April 25, 2026 | Point proxy dari lokasi kecamatan / polygon-derived context | `dataset_id`, `nama`, `jenis`, `lokasi`, `kecamatan`, `region`, `pot_mw`, `latitude`, `longitude`, `coord_note` | Banyak titik adalah representasi pusat kecamatan/approximate center, bukan lokasi fisik final; masih perlu validasi dengan literatur primer |
| Kabupaten/Kota boundary | Open boundary source `indonesia-geojson` yang disimpan di `frontend/public/geo/raw/*.geojson` | Accessed April 25, 2026 | Polygon | `NAME_2`, `TYPE_2`, `CC_2`, `geometry` | Versi boundary harus dibekukan; inventory repo saat ini baru memuat 9 boundary sehingga `Mahakam Ulu` belum bisa di-join di frontend |
| Province boundary | Open boundary source `indonesia-geojson` di `frontend/public/geo/provinsi_indonesia.geojson` | Accessed April 25, 2026 | Polygon | `Propinsi`, `geometry` | Dipakai untuk clip level provinsi, bukan agregasi kabupaten penuh; perubahan versi boundary dapat memengaruhi hasil filtering |
| District energy summary | Derived preprocessing output `backend/processed/kabupaten_energy_summary.csv` dan mirror `frontend/src/data/kabupaten_energy_summary.csv` | Generated April 25, 2026 | Kabupaten/Kota summary table | `area_id`, `kabupaten_kota`, `area_type`, `total_facilities`, `renewable_facilities`, `non_renewable_facilities`, `renewable_share`, `dominant_energy_type`, `no_data_status`, `potential_site_count`, `potential_capacity_mw` | Ringkasan hanya sekuat kualitas source datasets dan inventory boundary; wilayah tanpa boundary tidak bisa dimasukkan ke join peta |
| Weather service | Open-Meteo runtime API | Accessed April 25, 2026 | Point-based runtime response | `latitude`, `longitude`, `current_weather` | Bukan dataset baseline yang dibekukan di repo; hasil bisa berubah antar-waktu dan tidak dipakai untuk summary preprocessing |

## Reproducibility Notes

- Klaim angka resmi per kabupaten/kota sekarang sebaiknya merujuk ke `backend/process_datasets.py` dan output `backend/processed/kabupaten_energy_summary.csv`.
- Frontend wilayah sebaiknya hanya melakukan join boundary GeoJSON dengan summary hasil preprocessing, bukan menghitung ulang agregasi dari titik secara dinamis.
- Access date di atas dibekukan sebagai `April 25, 2026` agar penyebutan pada naskah paper konsisten dan eksplisit.
- FAIR-aligned documentation akan lebih kuat jika tiap revisi dataset juga menambahkan versi file, checksum, atau commit hash yang menghasilkan output summary tersebut.
