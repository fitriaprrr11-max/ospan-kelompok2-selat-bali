# Dashboard Kelompok 2 · Selat Bali

## Struktur repo
```
repo/
├── requirements.txt
├── scripts/
│   ├── app_dashboard.py        ← dashboard
│   ├── buat_data_contoh.py     ← data sintetis untuk uji tampilan (hapus sebelum H14)
│   └── 03_…11_*.py             ← skrip olah B, C, D
├── data_derived/               ← berkas hasil kecil (< 50 MB per berkas)
└── konten/                     ← teks yang ditulis tim (ringkasan, klaim, metode, prediksi H3)
```

## Menjalankan
```bash
pip install -r requirements.txt
python scripts/buat_data_contoh.py      # opsional: data sintetis ke data_contoh/
streamlit run scripts/app_dashboard.py  # jalankan dari root repo
```
Centang "Pakai DATA CONTOH" di sidebar untuk melihat tampilan dengan data sintetis.

## Online (tanpa login): Streamlit Community Cloud
1. Repo harus publik dan berisi `requirements.txt` di root.
2. share.streamlit.io → *Create app* → pilih repo, branch, dan *Main file path* `scripts/app_dashboard.py`.
3. Aplikasi tidur jika lama tidak dibuka. Buka beberapa menit sebelum presentasi.

## Kontrak berkas (nama yang dibaca dashboard)
Jika nama berbeda, ubah `FILES` / `VAR` di bagian KONFIGURASI `app_dashboard.py`.

| Berkas di data_derived/ | PJ | Isi yang diharapkan |
|---|---|---|
| hasil_D_sst_bulanan.nc | D | `sst`, `sst_anom` (°C); dims time, lat, lon; bulanan |
| hasil_D_chl_bulanan.nc | D | `log10_chl`, `log10_chl_anom`; dims time, lat, lon; bulanan |
| hasil_D_zona_harian.csv | D | time, zona, sst_anom, log10_chl_anom |
| hasil_D_spektrum.csv | D | zona, variabel, periode_hari, daya, ambang95 |
| hasil_D_varians.csv | D | zona, variabel, pita, persen |
| hasil_D_komposit_spring_neap.csv | D | zona, variabel, kelompok (spring/neap), rata2, n |
| hasil_D_komposit_iod.csv | D | zona, variabel, kelompok (positif/negatif/netral), rata2, n |
| hasil_B_mixing_hU3.nc | B | `log10_hU3`, `log10_hU3_spring`, `log10_hU3_neap`, `U` (m/s), `h` (m); dims lat, lon |
| hasil_B_harmonik.csv | B | Name, A, g (keluaran UTide) |
| hasil_B_spring_neap.csv | B | time, indeks |
| hasil_B_fase_M2.csv | B | selisih_fase_deg **(tambahan: minta B menyimpan ini untuk P4)** |
| hasil_B_prediksi_pasut.csv | B | time, pred_m **(tambahan, opsional: untuk residu panel 3)** |
| hasil_C_ekman.nc | C | `M_E` (m²/s), `U10` (m/s); dims time, lat, lon |
| hasil_C_termoklin.nc | C | `D20` (m); dims time, lat, lon |
| hasil_C_komposit_iod.csv | C | year, dmi_jjason, kelompok |
| D1_pasut_benoa_2019_2023.csv | A | time, sea_level_m |
| data_log.csv | A | catatan produk, versi, domain, periode, tanggal unduh |

Catatan: anomali SST harian penuh (~550 MB) tetap di Google Drive. Ke repo hanya versi bulanan dan deret per zona.

## Yang wajib diisi tim di konten/
- `ringkasan.md` (≤ 300 kata; dashboard menghitung jumlah kata)
- `klaim.md` (baris pertama `PUTUSAN: …`)
- `prediksi_H3.csv` kolom `penjelasan` (nilai prediksi jangan diubah)
- `skenario_H8.md`, `metode.md` (nama anggota, keterbatasan)
- `REPO_URL`, koordinat `ZONA`, dan `AMBANG_FRONT_BAWAAN` (dari literatur, oleh B) di `app_dashboard.py`
