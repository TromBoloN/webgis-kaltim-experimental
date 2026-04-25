# PLTS Criteria Templates

Folder ini menyiapkan input untuk fase suitability PLTS.

## Format Umum
Setiap file template memakai kolom berikut:

```txt
area_id,area_name,value,normalized_score,source,notes
```

## Aturan Pengisian
- `area_id`: kode wilayah yang mengikuti `CC_2` dari boundary kabupaten/kota
- `area_name`: nama wilayah untuk memudahkan inspeksi manual
- `value`: nilai mentah kriteria
- `normalized_score`: nilai yang sudah dinormalisasi ke rentang `0.0` sampai `1.0`
- `source`: sumber data atau langkah pengolahan
- `notes`: catatan tambahan

## Template yang Disiapkan
- `solar_pvout_district.template.csv`
- `slope_district.template.csv`
- `road_access_district.template.csv`
- `land_cover_exclusion_district.template.csv`
- `demand_proxy_district.template.csv`

Semua file ini sengaja masih kosong agar fase 1.1 tetap jujur sebagai scaffold pipeline.

