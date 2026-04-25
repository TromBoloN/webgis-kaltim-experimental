# Methodology Notes

Dokumen ini menyimpan keputusan metodologis fase awal agar arah proyek tetap konsisten saat masuk ke penelitian akademik.

## Posisi Fase 0
Fase 0 berfokus pada stabilisasi baseline repo:
- memastikan frontend bisa dibuild
- memastikan backend berjalan
- memastikan mode `Wilayah` memakai boundary yang konsisten
- mendokumentasikan data dan preprocessing

## Framing Akademik yang Disepakati
Baseline proyek ini lebih tepat diposisikan sebagai:

`WebGIS Decision Support untuk Prioritas Pengembangan Energi Terbarukan di Kalimantan Timur`

dan belum perlu mengklaim supervised machine learning sebagai metode utama.

## Alasan Tidak Langsung Memakai ML Prediktif
- data pembangkit eksisting belum tentu merepresentasikan lokasi ideal
- label training untuk "lokasi terbaik" belum tersedia
- faktor kebijakan, investasi, jaringan, dan sejarah pembangunan belum terwakili penuh pada data baseline

## Baseline Metode yang Direkomendasikan
Pendekatan utama fase riset berikutnya:
- multi-criteria spatial suitability analysis
- weighted overlay / suitability scoring
- agregasi hasil ke level kabupaten/kota untuk ranking prioritas

Pendekatan lanjutan yang masih masuk akal:
- clustering wilayah untuk profiling energi
- machine learning sebagai pembanding, bukan fondasi utama

## Kandidat Output Fase Berikutnya
- `suitability_plts.geojson`
- `district_priority_summary.csv`
- mode `Rekomendasi` di frontend
- penjelasan skor per faktor untuk tiap wilayah

## Gap Baseline yang Sudah Terlihat
- URL backend frontend sebelumnya hardcoded; pada Fase 0 diganti menjadi berbasis `VITE_API_BASE_URL` dengan fallback lokal
- belum ada automated test frontend/backend
- agregasi wilayah resmi kini dipindahkan ke `backend/process_datasets.py`, tetapi cakupan boundary frontend masih perlu dilengkapi agar semua kabupaten/kota Kaltim bisa terwakili
- chunk frontend hasil build masih besar dan menghasilkan peringatan Vite

## Catatan Verifikasi per 24 April 2026
- `npm run build` sukses
- FastAPI merespons root endpoint dan `/api/pembangkit`
- 9 file boundary kabupaten/kota Kalimantan Timur terdeteksi dan memiliki atribut administrasi yang dibutuhkan frontend

## Fase 1.1 yang Disepakati
Fase 1.1 memfokuskan persiapan awal suitability PLTS dengan prinsip berikut:
- energi yang dianalisis pertama adalah `PLTS`
- unit analisis awal adalah `kabupaten/kota`
- hasil pipeline harus tetap bisa dijalankan meskipun data kriteria belum lengkap
- `suitability_score` hanya dihitung penuh jika seluruh kriteria wajib sudah tersedia

## Artefak Fase 1.1
- `backend/spatial_analysis/criteria_config.json`
- `backend/spatial_analysis/generate_plts_suitability.py`
- `backend/data/spatial/plts_criteria/*.template.csv`
- `backend/processed/district_priority_summary.csv`
- `backend/processed/suitability_plts.geojson`
- `backend/processed/suitability_plts_metadata.json`
- `kabupaten_energy_summary.csv` sekarang dapat direproduksi dari preprocessing dan dipakai frontend sebagai sumber resmi angka wilayah
