# RunTrack — Aplikasi Pencatatan Aktivitas Lari dan Target Olahraga Berbasis Web

**RunTrack** adalah aplikasi web berbasis **Docker** dengan desain **Modern Sporty Dashboard** (hijau, putih, dan abu-abu muda) untuk mencatat aktivitas olahraga (Lari, Jalan Kaki, Bersepeda), memantau perkembangan latihan melalui grafik statistik, mengelola target harian/mingguan dengan progress bar otomatis, serta mencetak dan mengunduh laporan latihan dalam format PDF.

---

## Fitur Utama

1. **Autentikasi Pengguna & Keamanan Data**
   - Halaman **Login** dan **Registrasi** akun mandiri.
   - Password dienkripsi menggunakan hashing (`Werkzeug PBKDF2`).
   - Proteksi CSRF pada seluruh form POST, validasi seluruh input sisi server & klien, serta isolasi data per pengguna (`user_id`).
2. **Dashboard Modern Sporty**
   - Ringkasan **Total Jarak Lari**, **Jumlah Aktivitas**, **Total Durasi Olahraga**, dan **Rata-rata Kecepatan**.
   - Grafik aktivitas 7 hari terakhir, **Target Mingguan** dengan progress bar otomatis, serta daftar **Aktivitas Terbaru**.
3. **Aktivitas Olahraga (CRUD + Detail)**
   - Tambah, edit, lihat detail (termasuk perhitungan otomatis kecepatan km/jam & pace menit/km), dan hapus aktivitas.
   - Data meliputi nama aktivitas, jenis olahraga (`Lari`, `Jalan Kaki`, `Bersepeda`), tanggal, jarak tempuh (KM), durasi (menit), dan catatan.
4. **Target Olahraga**
   - Pembuatan target **Harian** dan **Mingguan** berdasarkan **Jarak**, **Jumlah Aktivitas**, atau **Durasi**.
   - Perhitungan otomatis persentase pencapaian dan visualisasi progress bar.
5. **Riwayat Aktivitas**
   - Tabel seluruh catatan olahraga dengan fitur **pencarian** (nama/catatan) dan **filter tanggal serta jenis olahraga**.
6. **Statistik dan Laporan**
   - Grafik perkembangan **mingguan** (7 hari terakhir), **bulanan** (6 bulan terakhir), dan distribusi jenis olahraga menggunakan Chart.js.
   - Ringkasan total jarak, total durasi, jumlah aktivitas, dan rata-rata jarak.
   - Fitur **Cetak Laporan** (`window.print()`) dan **Unduh PDF** (dibuat langsung oleh backend menggunakan `ReportLab`).
7. **Profil Saya & Logout**
   - Melihat statistik ringkas profil serta mengubah **nama**, **email**, dan **password**.

---

## Teknologi yang Digunakan

- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5.3, Bootstrap Icons, Chart.js 4
- **Backend:** Python 3.11, Flask 3.0, Gunicorn, ReportLab
- **Database:** MySQL 8.0 (`users`, `activities`, `goals` dengan relasi `FOREIGN KEY`)
- **Containerization:** Docker & Docker Compose

---

## Struktur Folder Proyek

```text
RunTrack/
├── app/
│   ├── __init__.py              # App factory, CSRF guard, health endpoint
│   ├── config.py                # Konfigurasi environment variables
│   ├── db.py                    # Koneksi MySQL & inisialisasi skema
│   ├── utils.py                 # Validator, kalkulasi statistik/target, generator PDF
│   ├── routes/
│   │   ├── auth.py              # Login, Register, Logout
│   │   ├── main.py              # Dashboard, Statistik & Laporan, Export PDF, Profil Saya
│   │   ├── activities.py        # CRUD Aktivitas & Riwayat Aktivitas
│   │   └── goals.py             # Target Olahraga & progress otomatis
│   ├── static/
│   │   ├── css/style.css        # Tema Modern Sporty Dashboard & @media print
│   │   ├── js/app.js            # Interaksi modal & sidebar responsif
│   │   └── img/logo.svg         # Logo RunTrack
│   └── templates/               # Template HTML Jinja2 + Bootstrap 5
├── database/
│   └── init.sql                 # Skema SQL tabel users, activities, goals
├── tests/
│   └── test_app.py              # Pengujian integrasi end-to-end
├── .env.example                 # Contoh environment variables
├── .gitignore
├── Dockerfile                   # Image aplikasi Python Flask
├── docker-compose.yml           # Orkestrasi container web & db + volume + healthcheck
├── requirements.txt             # Dependensi Python
└── run.py                       # Entry point aplikasi
```

---

## Panduan Menjalankan Aplikasi Menggunakan Docker

### Prasyarat
- **Docker Desktop** sudah terinstal dan dalam keadaan berjalan (*Docker Engine running*).

### Langkah 1: Siapkan Environment Variables
Salin file `.env.example` menjadi `.env` (opsional, karena `docker-compose.yml` juga memiliki nilai default, namun disarankan untuk menyesuaikan `SECRET_KEY` dan kredensial):

```powershell
Copy-Item .env.example .env
```

### Langkah 2: Build dan Jalankan Container
Jalankan perintah berikut di folder root proyek (`RunTrack`):

```powershell
docker-compose up -d --build
```
*(Jika menggunakan Docker Compose plugin v2, dapat juga memakai `docker compose up -d --build`).*

Docker akan menjalankan 2 container terpisah:
1. `runtrack_mysql` (MySQL 8.0) dengan **volume persisten** `mysql_data` dan **healthcheck**.
2. `runtrack_web` (Flask + Gunicorn) yang menunggu sampai `runtrack_mysql` berstatus `healthy`.

### Langkah 3: Verifikasi Status Container
Pastikan kedua container berstatus `Up` dan `healthy`:

```powershell
docker-compose ps
```

### Langkah 4: Akses Aplikasi di Browser
Buka browser dan kunjungi:
- **URL Aplikasi:** [http://localhost:5000](http://localhost:5000)

Silakan klik **Daftar Gratis** untuk membuat akun baru, lalu login dan coba seluruh menu.

### Langkah 5: Menghentikan dan Menjalankan Kembali (Persistensi Data)
Untuk menghentikan container tanpa menghapus data database:
```powershell
docker-compose down
```
Saat dijalankan kembali dengan `docker-compose up -d`, seluruh akun, aktivitas, dan target olahraga Anda tetap tersimpan aman di Docker Volume `mysql_data`.

*(Catatan: Jangan tambahkan flag `-v` pada `down` jika ingin mempertahankan data database).*

---

## Panduan Pengujian Otomatis

Untuk menjalankan test integrasi end-to-end di dalam container `web` terhadap database `db`:

```powershell
docker-compose exec web python -m unittest tests/test_app.py -v
```

---

## Panduan Penjelasan Saat Presentasi UAS

1. **Arsitektur Multi-Container (`docker-compose.yml`):**
   - Jelaskan bahwa aplikasi dipisah menjadi dua layanan: `web` (Flask + Gunicorn) dan `db` (MySQL 8.0) pada bridge network `runtrack_net`.
   - Tunjukkan bagian `healthcheck` pada `db` dan `depends_on: condition: service_healthy` pada `web` agar aplikasi tidak error saat MySQL masih melakukan inisialisasi pertama.
   - Tunjukkan penggunaan **Docker Volume** (`mysql_data:/var/lib/mysql`) untuk membuktikan data tetap ada meski container di-restart/dihapus sementara.
2. **Skema Database Relasional (`database/init.sql`):**
   - Tunjukkan 3 tabel utama (`users`, `activities`, `goals`) dengan relasi `FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE`.
   - Jelaskan bahwa setiap query memfilter `user_id` dari sesi login aktif sehingga satu pengguna tidak bisa mengakses atau memodifikasi data pengguna lain.
3. **Demo Fitur Langsung:**
   - Registrasi akun baru -> Login -> Masuk ke Dashboard.
   - Tambah 2 aktivitas (misalnya Lari 5 km dan Jalan Kaki 3 km) -> Perhatikan angka Dashboard (Total Jarak Lari, Jumlah Aktivitas, Durasi, Kecepatan) langsung berubah secara real-time.
   - Buat Target Mingguan atau Harian -> Tunjukkan progress bar & persentase terhitung otomatis.
   - Buka **Riwayat Aktivitas** -> Demo pencarian dan filter jenis olahraga/tanggal.
   - Buka **Statistik dan Laporan** -> Tunjukkan grafik mingguan & bulanan, lalu klik **Cetak Laporan** dan **Unduh PDF**.
   - Buka **Profil Saya** -> Ubah nama atau password, lalu **Logout**.
