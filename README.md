# Rekap Kehadiran Pegawai — Django App

## Setup & Jalankan

```bash
# 1. Install dependencies
pip install django openpyxl

# 2. Setup database
python manage.py migrate

# 3. Jalankan server
python manage.py runserver
```

Buka browser → **http://localhost:8000**

## Alur Penggunaan
1. Halaman utama: **upload file Excel** kehadiran
2. Setelah upload → **dashboard** dengan statistik, leaderboard, tabel pegawai
3. Klik "Detail →" untuk melihat kalender + log harian per pegawai

## Halaman
| URL | Deskripsi |
|-----|-----------|
| `/` | Upload file Excel |
| `/dashboard/` | Dashboard rekap semua pegawai |
| `/pegawai/<nip>/` | Detail per pegawai |
| `/api/employees/` | JSON semua pegawai |
| `/api/employees/<nip>/` | JSON satu pegawai |

## Kode Status
| Kode | Keterangan |
|------|-----------|
| HN | Hadir Normal |
| TM1 | Terlambat Masuk |
| TMM | Terlambat Malam |
| PC1 | Pulang Cepat |
| PCM | Pulang Cepat & Terlambat |
| TK | Tidak Hadir |
| DL | Dinas Luar |
| CM | Cuti |
