# Visualisasi Interaktif Distribusi Produksi Padi per Kecamatan di Kabupaten Jember

Aplikasi web (Flask) dengan semua gambar dirender memakai **Pycairo**. Jenis aplikasi: Visualisasi Interaktif.

## Menjalankan

```
pip install -r requirements.txt
python app.py
```
Buka http://127.0.0.1:5000. Perintah `python app.py --tree` mencetak pohon scene graph (untuk diagram di proposal).

## Interaksi
- Pilih tahun (2022-2025) dan tampilan (warna + simbol, hanya warna, hanya simbol).
- Geser untuk pan, scroll (200% per putaran, konstanta `WHEEL_ZOOM` di `templates/index.html`) atau tombol untuk zoom, hover untuk nilai, klik kecamatan untuk melihat produksi dan tren.
- Panel kanan: ringkasan, legenda kuantil, peringkat 8 teratas, grafik tren.

## Pemenuhan syarat RTM

| Syarat | Implementasi | File |
|---|---|---|
| Scene graph | `Root > View > Pan > Layer (Warna, Simbol, Sorot, Label) > Node per kecamatan > Simbol`; tiap node punya transformasi lokal yang diwariskan ke anak | `scene.py` |
| Procedural modeling | Ikon padi dibangkitkan dari parameter acak ber-seed; jumlah ikon sebanding nilai data; titik penempatan dari grid acak di dalam poligon; grafik batang dan tren dari data | `procedural.py`, `geo.py`, `renderer.py` |
| Transformasi 2D | translate (centroid kecamatan, pan), scale (zoom, label 1/zoom), rotate (ikon bergoyang) | `scene.py` |
| Color blending | Palet koropleth per komoditas dicampur linear (`mix`) menurut kelas kuantil | `procedural.py` |
| Clipping | Ikon di-clip ke poligon kecamatan; seluruh peta di-clip ke area peta saat zoom | `scene.py`, `renderer.py` |
| Compositing | Halo putih semi-transparan di bawah ikon, sorotan kecamatan terpilih, kotak skala transparan | `procedural.py`, `scene.py` |
| Pycairo | Seluruh render lewat `cairo.Context`, keluaran PNG | `renderer.py`, `scene.py` |

## Data

**Batas wilayah:** 31 kecamatan Jember asli dari GADM v4.0 (lewat arsip `fahadh4ilyas/indonesia-geojson-archive`), disimpan di `data/jember_kecamatan.geojson`. Resolusinya kasar (sekitar 45 titik per kecamatan) dan data GADM bebas dipakai untuk keperluan akademik, bukan komersial. Pulau kecil di barat daya adalah bagian Kecamatan Puger.

**Data produksi padi:** nilai per kecamatan dari tabel yang diberikan pengguna. Aplikasi hanya menyimpan dan menampilkan padi dalam ton; data jagung, kedelai, ubi kayu, ubi jalar, dan kacang tanah tidak dimasukkan. Karena tabel tidak menyertakan luas panen, metrik luas panen dan produktivitas tidak ditampilkan.

```
kecamatan,komoditas,tahun,produksi_ton
Ajung,padi,2024,49.49
```

Nilai dinormalisasi ke format angka CSV dengan titik desimal, lalu ditampilkan dengan format Indonesia (titik ribuan, koma desimal). Berdasarkan pilihan format yang dikonfirmasi, titik pada nilai 2022 dan 2025 dibaca sebagai pemisah ribuan, sedangkan koma pada nilai pecahan dibaca sebagai pemisah desimal. Nama kecamatan disamakan dengan nama pada `data/jember_kecamatan.geojson` (misalnya Gumukmas menjadi Gumuk Mas).

## Catatan
- Jumlah ikon dibatasi 12 per kecamatan dan oleh ruang di dalam poligon, sehingga kecamatan yang sangat kecil (mis. Kaliwates) menampilkan lebih sedikit ikon dari nilai sebenarnya. Warna koropleth tetap akurat untuk semua kecamatan.
- Kelas warna memakai kuantil (5 kelas, masing-masing sekitar 6 kecamatan).
