# RuteKita

Aplikasi Flask untuk simulasi optimasi rute pengangkutan sampah Surabaya.

## Menjalankan di Windows
1. Ekstrak folder proyek.
2. Pastikan Python terpasang dan opsi **Add Python to PATH** aktif.
3. Klik dua kali `JALANKAN.bat`.
4. Buka `http://127.0.0.1:5000`.

## Isi proyek
- `app.py`: backend Flask.
- `algoritma.py`: perhitungan rute.
- `jalan.py`: jarak dan jalur jalan asli (OSRM), disimpan di file `cache_*`.
- `peta.py`: peta interaktif (Folium + JavaScript Leaflet).
- `geocoding.py`: pemuatan data TPS dan koordinat.
- `templates/index.html`: halaman web.
- `static/css/style.css`: desain halaman.
- Tiga file CSV: dataset lalu lintas, koordinat TPS, dan data pengangkutan.

Butuh internet. Proses pertama lebih lama (bisa 1–2 menit) karena mengambil data jalan; setelah itu dibaca dari cache.
