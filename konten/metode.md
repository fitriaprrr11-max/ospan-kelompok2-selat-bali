### Domain dan periode
- Domain pengolahan: 113,5–116,0° BT; 7,5–10,5° LS. Domain inti: 114–115,5° BT; 8–10° LS.
- Periode: 2019–2023 (memuat IOD positif 2019 & 2023, IOD negatif 2022). Waktu dalam UTC.

### Alur pengolahan
Semua skrip ada di folder `scripts/` repo.

| PJ | Skrip | Isi |
|---|---|---|
| A | 01_download_D10_dmi.py | Unduh indeks DMI (D10) |
| A | 02_process_D8_batnas.py | Gabung dan potong batimetri BATNAS (D8) |
| A | 05_download_D5_chla.py | Unduh klorofil-a (D5) |
| A | 06_download_process_D1_tide.py | Unduh dan QC pasut Benoa (D1) |
| A | 07_download_D6_glorys.py | Unduh GLORYS (D6) |
| A | 08_download_process_D2_eot20.py | Unduh pasut model EOT20 (D2) |
| B | 03_harmonik.py | Harmonik UTide, Formzahl |
| B | 04_hu3.py | Arus FES2014, peta h/U³, front purnama–perbani |
| B | 05_fase_m2.py | Beda fase dan amplitudo M₂ utara–selatan |
| B | 12_prediksi_pasut.py | Prediksi pasut Benoa untuk residu |
| C | common.py | Fungsi bersama skrip C |
| C | 06_ekman.py | Tegangan angin, transpor Ekman |
| C | 07_termoklin.py | Kedalaman termoklin D20 dari GLORYS |
| C | 08_komposit_iod.py | Kelas tahun IOD dari DMI dan komposit C |
| D | 09_anomali.ipynb | Klimatologi dan anomali SST dan log₁₀ klorofil |
| D | 10_spektrum.ipynb | Spektrum, Lomb–Scargle, partisi varians |
| D | 11_komposit.py | Komposit purnama–perbani dan IOD |
| D | app_dashboard.py, peta_leaflet.py | Dashboard ini |

### Keterbatasan
- Arus pasut U adalah setengah sumbu panjang elips arus barotropik FES2014 (grid 1/16°), diinterpolasi ke batimetri BATNAS. Bagian selat yang sempit tidak terwakili penuh oleh grid ini, dan B hanya menyimpan h/U³ saat purnama dan perbani (tanpa rata-rata).
- Piksel klorofil (≈ 4–5 km) lebih besar dari lebar selat bagian utara; titik "utara" adalah sel laut valid terdekat.
- Klorofil harian L3 banyak celah karena awan; spektrum memakai Lomb–Scargle tanpa mengisi celah.
- Klimatologi dari 5 tahun saja; komposit IOD hanya beberapa tahun sehingga bersifat indikatif.
- Sinyal ≈ 14,8 hari pada data satelit harian bisa sebagian semu (aliasing M₂): pengamatan sekali sehari pada jam lintasan yang hampir tetap mencuplik pasut M₂ (12,42 jam) dan menghasilkan periode semu sekitar 14,8 hari, sama dengan siklus purnama–perbani.
- Klasifikasi IOD 2022: rata-rata DMI Jun–Nov −0,34 °C, sedikit di atas ambang −0,4 °C, tetapi BoM (Bureau of Meteorology, 2022) menyatakan peristiwa IOD negatif berlangsung pada 2022. Dashboard memakai kelas acuan (2022 = IOD negatif); hasil dengan 2022 = netral ada di catatan Uji klaim.
- Garis front di dekat pantai Bali, Nusa Penida, dan Lombok sebagian adalah efek perairan dangkal di tepi grid (h < 20 m), bukan front pasut terbuka.
- Ambang front log₁₀(h/U³) = 2,0 adalah pilihan kelompok untuk kriteria Simpson & Hunter (1974); nilai kritis di literatur bergantung pada definisi U (Tomczak, 1996, memberi ≈ 2,5 untuk arus puncak di permukaan). Ambang bisa diubah di panel pengaturan.

### Pustaka
- Bureau of Meteorology (2022). Wet outlook continues with a negative Indian Ocean Dipole event underway (rilis media, 2 Agustus 2022). https://media.bom.gov.au/releases/1050/wet-outlook-continues-with-a-negative-indian-ocean-dipole-event-underway
- Simpson, J. H. & Hunter, J. R. (1974). Fronts in the Irish Sea. *Nature*, 250, 404–406. https://doi.org/10.1038/250404a0
- Tomczak, M. (1996). *Shelf and Coastal Oceanography*, Fig. 9.11. https://incois.gov.in/Tutor/ShelfCoast/notes/figures/fig9a11.html

### Pembagian kerja
| Anggota | Peran |
|---|---|
| A — Shyabilla Sefti Eldrida (12923036) | Data, repositori, reprodusibilitas |
| B — Tasya Nadya Putri (12923031) | Pasut dan mixing pasut |
| C — Septi Dwi Saputri (12923038) | Angin, Ekman, termoklin, IOD |
| D — Fitri Apriliani Dwi Astuti (12923079) | SST, klorofil, spektrum, dashboard, ringkasan awam |
| E — Neng Nabila Salamah (12923072) | Analisis dokumen |
