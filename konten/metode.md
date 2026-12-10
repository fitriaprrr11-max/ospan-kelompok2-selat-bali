### Domain dan periode
- Domain pengolahan: 113,5–116,0° BT; 7,5–10,5° LS. Domain inti: 114–115,5° BT; 8–10° LS.
- Periode: 2019–2023 (memuat IOD positif 2019 & 2023, IOD negatif 2022). Waktu dalam UTC.

### Alur pengolahan (skrip di `scripts/`)
| Skrip | PJ | Isi |
|---|---|---|
| 03_harmonik.py | B | QC D1, harmonik UTide, Formzahl |
| 04_hU3.py | B | U ≈ η√(g/h), peta h/U³, front spring–neap |
| 05_fase_M2.py | B | Beda fase & amplitudo M2 utara–selatan |
| 06_ekman.py | C | Tegangan angin, transpor Ekman |
| 07_termoklin.py | C | Kedalaman D20 dari GLORYS |
| 08_komposit_iod.py | C | Klasifikasi tahun IOD dari DMI |
| 09_anomali.py | D | Klimatologi & anomali SST dan log₁₀ klorofil |
| 10_spektrum.py | D | Spektrum SST, Lomb–Scargle klorofil, partisi varians |
| 11_komposit.py | D | Komposit spring–neap dan IOD |
| app_dashboard.py | D | Dashboard ini |

### Keterbatasan
- Arus pasut U dihitung dengan pendekatan barotropik orde pertama U ≈ η√(g/h) dari elevasi EOT20 (grid ≈ 0,125°), bukan arus model TPXO9/FES. Kasar di selat yang menyempit.
- Piksel klorofil (≈ 4–5 km) lebih besar dari lebar selat bagian utara; titik "utara" adalah sel laut valid terdekat.
- Klorofil harian L3 banyak celah karena awan; spektrum memakai Lomb–Scargle tanpa mengisi celah.
- Klimatologi dari 5 tahun saja; komposit IOD hanya beberapa tahun sehingga bersifat indikatif.
- *(tambahkan)*

### Pembagian kerja
| Anggota | Peran |
|---|---|
| A — (nama) | Data, repositori, reprodusibilitas |
| B — (nama) | Pasut dan mixing pasut |
| C — (nama) | Angin, Ekman, termoklin, IOD |
| D — (nama) | SST, klorofil, spektrum, dashboard, ringkasan awam |
