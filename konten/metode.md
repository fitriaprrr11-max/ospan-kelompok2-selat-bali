### Domain dan periode
- Domain pengolahan: 113,5–116,0° BT; 7,5–10,5° LS. Domain inti: 114–115,5° BT; 8–10° LS.
- Periode: 2019–2023 (memuat IOD positif 2019 & 2023, IOD negatif 2022). Waktu dalam UTC.

### Alur pengolahan
**Unduh dan pra-olah data (A)**, nama skrip sesuai catatan dataset:

| Skrip | Data |
|---|---|
| 01_download_D10_dmi.py | D10 indeks DMI |
| 02_process_D8_batnas.py | D8 batimetri BATNAS |
| 03_download_process_D7_era5.py | D7 angin ERA5 |
| 04_download_process_D4_mur.py | D4 SST MUR |
| 05_download_process_D5_chla.py, 05b_process_D5_chla_daily.py | D5 klorofil-a |
| 06_download_process_D1_tide.py | D1 pasut Benoa |
| 07_download_D6_glorys.py | D6 GLORYS |
| 08_download_process_D2_eot20.py, 08b_download_process_D2_fes2014a.py, 08c_download_process_D2_fes2014_elev.py | D2 pasut model (EOT20, FES2014) |

**Analisis (B, C, D)**, berkas hasil di `data_derived/`:

| PJ | Hasil |
|---|---|
| B | `hasil_B_harmonik.csv`, `hasil_B_mixing_hU3.nc`, `hasil_B_spring_neap.csv`, `hasil_B_fase_M2.csv` |
| B | `scripts/12_prediksi_pasut.py` → `hasil_B_prediksi_pasut.csv` (prediksi UTide Benoa untuk residu; 68 konstituen, menjelaskan 94,6% varians, residu sb ≈ 5 cm) |
| C | `hasil_C_ekman.nc`, `hasil_C_termoklin.nc`, `hasil_C_komposit_iod.csv` |
| D | `hasil_D_*` (anomali, spektrum, varians, zona harian); `scripts/11_komposit.py` (komposit spring–neap dan IOD) |
| D | `scripts/app_dashboard.py`, `scripts/peta_leaflet.py` (dashboard ini) |

### Keterbatasan
- Arus pasut U adalah setengah sumbu panjang elips arus barotropik FES2014 (grid 1/16°), diinterpolasi ke batimetri BATNAS. Bagian selat yang sempit tidak terwakili penuh oleh grid ini, dan B hanya menyimpan h/U³ saat purnama dan perbani (tanpa rata-rata).
- Piksel klorofil (≈ 4–5 km) lebih besar dari lebar selat bagian utara; titik "utara" adalah sel laut valid terdekat.
- Klorofil harian L3 banyak celah karena awan; spektrum memakai Lomb–Scargle tanpa mengisi celah.
- Klimatologi dari 5 tahun saja; komposit IOD hanya beberapa tahun sehingga bersifat indikatif.
- Sinyal ≈ 14,8 hari pada data satelit harian bisa sebagian semu (aliasing M₂): pengamatan sekali sehari pada jam lintasan yang hampir tetap mencuplik pasut M₂ (12,42 jam) dan menghasilkan periode semu sekitar 14,8 hari, sama dengan siklus purnama–perbani.
- Klasifikasi IOD 2022: rata-rata DMI Jun–Nov −0,34 °C, sedikit di atas ambang −0,4 °C, tetapi BoM menyatakan peristiwa IOD negatif berlangsung pada 2022. Dashboard memakai kelas acuan (2022 = IOD negatif); hasil dengan 2022 = netral ada di catatan Uji klaim.
- Garis front di dekat pantai Bali, Nusa Penida, dan Lombok sebagian adalah efek perairan dangkal di tepi grid (h < 20 m), bukan front pasut terbuka.
- Ambang front log₁₀(h/U³) = 2,0 adalah pilihan kelompok untuk kriteria Simpson & Hunter (1974); nilai kritis di literatur bergantung pada definisi U (Tomczak, 1996, memberi ≈ 2,5 untuk arus puncak di permukaan). Ambang bisa diubah di panel pengaturan.

### Pustaka
- Simpson, J. H. & Hunter, J. R. (1974). Fronts in the Irish Sea. *Nature*, 250, 404–406. https://doi.org/10.1038/250404a0
- Tomczak, M. (1996). *Shelf and Coastal Oceanography*, Fig. 9.11. https://incois.gov.in/Tutor/ShelfCoast/notes/figures/fig9a11.html

### Pembagian kerja
| Anggota | Peran |
|---|---|
| A — Shyabilla Sefti Eldrida (12923036) | Data, repositori, reprodusibilitas |
| B — Tasya Nadya Putri (12923031) | Pasut dan mixing pasut |
| C — Septi Dwi Saputri (12923038) | Angin, Ekman, termoklin, IOD |
| D — Fitri Apriliani Dwi Astuti (12923079) | SST, klorofil, spektrum, dashboard, ringkasan awam |
