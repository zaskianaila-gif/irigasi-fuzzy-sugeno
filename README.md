# Irigasi Tanaman Otomatis - Fuzzy Sugeno + IoT (ESP32)

Implementasi Artificial Intelligence dengan metode **Fuzzy Sugeno (orde nol)** pada sistem irigasi tanaman otomatis berbasis IoT.

Masukan: kelembapan tanah (0-100 %) dan suhu (0-40 C). Keluaran: durasi pompa menyala (detik).

## Struktur
| Berkas | Fungsi |
|---|---|
| `src/main.cpp` | Firmware ESP32 (fuzzy Sugeno, relay, ThingSpeak) |
| `platformio.ini` | Konfigurasi board dan library PlatformIO |
| `main.py` | Program Python di PC: hitung, tabel uji, grafik, simulasi, baca ThingSpeak |
| `notebooks/Irigasi_Fuzzy_Sugeno_Colab.ipynb` | Versi Google Colab |
| `simulasi/` | Skrip simulasi awal |
| `data/` | Keluaran simulasi (CSV, PNG) |

## Perangkat keras
ESP32, sensor kelembapan tanah kapasitif (GPIO34), DHT22 (GPIO4), relay + pompa air (GPIO26).

## Menjalankan
- **Python:** `pip install numpy matplotlib`, lalu `python main.py`
- **ESP32:** buka dengan PlatformIO di VS Code, isi WiFi dan API key ThingSpeak di `src/main.cpp`, lalu Build dan Upload.
- **Colab:** upload notebook di folder `notebooks/` ke colab.research.google.com.

## Catatan
Data di folder `data/` adalah **hasil simulasi** dari model sederhana, bukan pengukuran sensor nyata.
Jangan commit WiFi/API key asli ke GitHub.
