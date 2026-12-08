"""
Irigasi Tanaman Otomatis - Fuzzy Sugeno (orde nol) + IoT
=========================================================
Masukan : kelembapan tanah (0-100 %) dan suhu (0-40 C)
Keluaran: durasi penyiraman / pompa menyala (detik)

Logika fuzzy di sini IDENTIK dengan firmware ESP32 (src/main.cpp), sehingga hasil
simulasi di PC sama dengan perilaku alat.

Cara pakai:
    python main.py                 -> menu interaktif
    python main.py hitung 35 30    -> hitung durasi untuk tanah 35 %, suhu 30 C
    python main.py tabel           -> tabel uji
    python main.py grafik          -> grafik fungsi keanggotaan + permukaan kontrol
    python main.py simulasi        -> simulasi 3 hari: Fuzzy vs On-Off vs Tanpa irigasi
    python main.py thingspeak      -> baca data terakhir dari ThingSpeak (IoT)

Kebutuhan: Python 3.9+. Untuk grafik/simulasi: pip install numpy matplotlib
Semua keluaran (CSV, PNG) disimpan di folder "output" di samping main.py.

CATATAN: data hasil simulasi berasal dari model sederhana, BUKAN pengukuran sensor
nyata. Cantumkan sebagai "hasil simulasi" pada laporan.
"""
import argparse
import csv
import json
import math
import os
import random
import sys
import urllib.request

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

# ====== ISI JIKA INGIN MEMBACA DATA DARI THINGSPEAK ======
TS_CHANNEL_ID = "ID_CHANNEL"
TS_READ_API_KEY = ""          # kosongkan jika channel publik

DURASI_MAKS = 40.0            # batas pengaman pompa (detik), sama dengan firmware


# ---------------------------------------------------------------------------
# 1. Fungsi keanggotaan
# ---------------------------------------------------------------------------
def trap(x, a, b, c, d):
    """Trapesium. a==b atau c==d membentuk bahu (derajat 1 di sisi itu)."""
    kiri = (x - a) / (b - a) if b > a else 1.0
    kanan = (d - x) / (d - c) if d > c else 1.0
    return max(0.0, min(1.0, kiri, kanan))


def tri(x, a, b, c):
    return trap(x, a, b, b, c)


def himpunan_tanah(k):
    return {"Kering": trap(k, 0, 0, 30, 50),
            "Lembab": tri(k, 30, 50, 70),
            "Basah": trap(k, 50, 70, 100, 100)}


def himpunan_suhu(t):
    return {"Dingin": trap(t, 0, 0, 22, 28),
            "Normal": tri(t, 22, 28, 34),
            "Panas": trap(t, 28, 34, 40, 40)}


# ---------------------------------------------------------------------------
# 2. Basis aturan Sugeno orde nol: (tanah, suhu) -> z (detik)
# ---------------------------------------------------------------------------
ATURAN = {
    ("Kering", "Dingin"): 20, ("Kering", "Normal"): 30, ("Kering", "Panas"): 40,
    ("Lembab", "Dingin"): 0,  ("Lembab", "Normal"): 10, ("Lembab", "Panas"): 20,
    ("Basah", "Dingin"): 0,   ("Basah", "Normal"): 0,   ("Basah", "Panas"): 0,
}


def sugeno(k, t, tampil=False):
    """Durasi penyiraman (detik) = sum(alpha*z) / sum(alpha), AND = min."""
    k = max(0.0, min(100.0, k))
    t = max(0.0, min(40.0, t))
    mk, ms = himpunan_tanah(k), himpunan_suhu(t)
    sum_a = sum_az = 0.0
    for (a, b), z in ATURAN.items():
        alpha = min(mk[a], ms[b])
        if tampil and alpha > 0:
            print(f"  JIKA tanah {a:6s} DAN suhu {b:6s}: alpha={alpha:.3f}  z={z} detik")
        sum_a += alpha
        sum_az += alpha * z
    return sum_az / sum_a if sum_a > 0 else 0.0


# ---------------------------------------------------------------------------
# 3. Perintah
# ---------------------------------------------------------------------------
def cmd_hitung(k=None, t=None):
    if k is None:
        k = float(input("Kelembapan tanah (0-100 %): "))
        t = float(input("Suhu udara (0-40 C)      : "))
    print(f"\nTanah = {k:.1f} %, Suhu = {t:.1f} C")
    print("Derajat keanggotaan :", {n: round(v, 3) for n, v in himpunan_tanah(k).items()},
          {n: round(v, 3) for n, v in himpunan_suhu(t).items()})
    print("Aturan aktif:")
    z = min(sugeno(k, t, tampil=True), DURASI_MAKS)
    print(f"\n=> Durasi penyiraman = {z:.2f} detik"
          + ("  (pompa tidak menyala)" if z < 1.0 else ""))


def cmd_tabel():
    print("Tabel uji:")
    print("  tanah(%)  suhu(C)  durasi(detik)")
    for k, t in [(20, 35), (35, 30), (50, 28), (65, 25), (85, 32)]:
        print(f"  {k:8d}  {t:7d}  {sugeno(k, t):10.1f}")


def _plt():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        return plt, np
    except ImportError:
        sys.exit("Butuh numpy & matplotlib:  pip install numpy matplotlib")


def cmd_grafik():
    plt, np = _plt()
    os.makedirs(OUT_DIR, exist_ok=True)

    xk, xt = np.linspace(0, 100, 501), np.linspace(0, 40, 401)
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    for n in ("Kering", "Lembab", "Basah"):
        ax[0].plot(xk, [himpunan_tanah(v)[n] for v in xk], label=n)
    ax[0].set(title="Kelembapan tanah", xlabel="%", ylabel="derajat keanggotaan")
    ax[0].legend()
    for n in ("Dingin", "Normal", "Panas"):
        ax[1].plot(xt, [himpunan_suhu(v)[n] for v in xt], label=n)
    ax[1].set(title="Suhu", xlabel="°C")
    ax[1].legend()
    plt.tight_layout()
    p1 = os.path.join(OUT_DIR, "fungsi_keanggotaan.png")
    plt.savefig(p1, dpi=150)
    plt.close()

    K, T = np.meshgrid(np.linspace(0, 100, 51), np.linspace(0, 40, 41))
    Z = np.vectorize(lambda a, b: min(sugeno(a, b), DURASI_MAKS))(K, T)
    fig = plt.figure(figsize=(7, 5.5))
    a3 = fig.add_subplot(111, projection="3d")
    a3.plot_surface(K, T, Z, cmap="viridis")
    a3.set(xlabel="Kelembapan tanah (%)", ylabel="Suhu (°C)",
           zlabel="Durasi (detik)", title="Permukaan kontrol Fuzzy Sugeno")
    plt.tight_layout()
    p2 = os.path.join(OUT_DIR, "permukaan_kontrol.png")
    plt.savefig(p2, dpi=150)
    plt.close()
    print("Grafik tersimpan:\n ", p1, "\n ", p2)


def cmd_simulasi(hari=3, seed=42):
    """Simulasi loop tertutup: Fuzzy vs On-Off (ambang 40 %) vs tanpa irigasi."""
    plt, np = _plt()
    rng = random.Random(seed)
    menit_total = hari * 24 * 60
    kontrol, laju_pompa, k_awal = 10, 0.35, 45.0   # tiap 10 mnt; %/detik pompa

    def suhu(m):  # pola harian 23-33 C, puncak sekitar pukul 15.00
        return 28 + 5 * math.sin(2 * math.pi * (m / 60 - 9) / 24)

    def jalan(mode):
        k, log, air = k_awal, [], 0.0
        for m in range(menit_total):
            t = suhu(m)
            k -= 0.0012 * (t - 10)                          # penguapan
            durasi = 0.0
            if m % kontrol == 0:
                k_ukur = max(0.0, min(100.0, k + rng.gauss(0, 0.5)))   # derau sensor
                t_ukur = t + rng.gauss(0, 0.3)
                if mode == "fuzzy":
                    durasi = min(sugeno(k_ukur, t_ukur), DURASI_MAKS)
                elif mode == "onoff":
                    durasi = 20.0 if k_ukur < 40 else 0.0
                k = max(0.0, min(100.0, k + laju_pompa * durasi))
                air += durasi
                log.append((m, round(m / 60, 2), round(t, 2), round(k, 2), round(durasi, 1)))
        return log, air

    hasil = {m: jalan(m) for m in ("fuzzy", "onoff", "tanpa")}
    os.makedirs(OUT_DIR, exist_ok=True)

    with open(os.path.join(OUT_DIR, "data_simulasi_fuzzy.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["menit", "jam", "suhu_C", "kelembapan_tanah_persen", "durasi_pompa_detik"])
        w.writerows(hasil["fuzzy"][0])

    nama = {"fuzzy": "Fuzzy Sugeno", "onoff": "On-Off (ambang 40%)", "tanpa": "Tanpa irigasi"}
    print(f"Ringkasan simulasi {hari} hari (DATA SIMULASI):")
    for m in ("fuzzy", "onoff", "tanpa"):
        log, air = hasil[m]
        ks = [r[3] for r in log]
        print(f"  {nama[m]:20s} pompa={air:6.0f} dtk | rata2={sum(ks)/len(ks):5.1f}% "
              f"| min={min(ks):5.1f}% | maks={max(ks):5.1f}%")

    fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    for m in ("fuzzy", "onoff", "tanpa"):
        log = hasil[m][0]
        ax[0].plot([r[1] for r in log], [r[3] for r in log], label=nama[m])
    ax[0].set(ylabel="Kelembapan tanah (%)", title=f"Simulasi {hari} hari (data simulasi)")
    ax[0].legend()
    ax[1].plot([r[1] for r in hasil["fuzzy"][0]], [r[2] for r in hasil["fuzzy"][0]], color="tab:red")
    ax[1].set(xlabel="Waktu (jam)", ylabel="Suhu (°C)")
    plt.tight_layout()
    p = os.path.join(OUT_DIR, "grafik_simulasi.png")
    plt.savefig(p, dpi=150)
    plt.close()
    print("Tersimpan di folder output: data_simulasi_fuzzy.csv, grafik_simulasi.png")


def cmd_thingspeak(jumlah=5):
    """Baca data terakhir yang dikirim ESP32 (field1=tanah, 2=suhu, 3=durasi, 4=pompa)."""
    if TS_CHANNEL_ID == "ID_CHANNEL":
        print("Isi TS_CHANNEL_ID (dan TS_READ_API_KEY bila channel privat) di bagian atas main.py.")
        return
    url = f"https://api.thingspeak.com/channels/{TS_CHANNEL_ID}/feeds.json?results={jumlah}"
    if TS_READ_API_KEY:
        url += f"&api_key={TS_READ_API_KEY}"
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            data = json.load(r)
    except Exception as e:
        print("Gagal mengambil data ThingSpeak:", e)
        return
    print(f"{jumlah} data terakhir dari ThingSpeak:")
    print("  waktu                  tanah(%)  suhu(C)  durasi(dtk)  pompa")
    for f in data.get("feeds", []):
        print(f"  {f['created_at']}  {f.get('field1') or '-':>8}  {f.get('field2') or '-':>7}  "
              f"{f.get('field3') or '-':>11}  {f.get('field4') or '-':>5}")
        try:
            rek = min(sugeno(float(f["field1"]), float(f["field2"])), DURASI_MAKS)
            print(f"      (rekomendasi fuzzy PC untuk data ini: {rek:.1f} detik)")
        except (TypeError, ValueError):
            pass


# ---------------------------------------------------------------------------
# 4. Menu / CLI
# ---------------------------------------------------------------------------
def menu():
    while True:
        print("\n=== Irigasi Otomatis Fuzzy Sugeno ===")
        print("1. Hitung durasi (input manual)")
        print("2. Tabel uji")
        print("3. Grafik fungsi keanggotaan & permukaan kontrol")
        print("4. Simulasi 3 hari (Fuzzy vs On-Off vs Tanpa irigasi)")
        print("5. Baca data ThingSpeak (IoT)")
        print("0. Keluar")
        pilih = input("Pilih: ").strip()
        try:
            if pilih == "1":
                cmd_hitung()
            elif pilih == "2":
                cmd_tabel()
            elif pilih == "3":
                cmd_grafik()
            elif pilih == "4":
                cmd_simulasi()
            elif pilih == "5":
                cmd_thingspeak()
            elif pilih == "0":
                break
            else:
                print("Pilihan tidak dikenal.")
        except ValueError:
            print("Input harus berupa angka.")


def main():
    p = argparse.ArgumentParser(description="Irigasi otomatis Fuzzy Sugeno + IoT")
    sub = p.add_subparsers(dest="cmd")
    h = sub.add_parser("hitung", help="hitung durasi penyiraman")
    h.add_argument("tanah", type=float)
    h.add_argument("suhu", type=float)
    sub.add_parser("tabel")
    sub.add_parser("grafik")
    s = sub.add_parser("simulasi")
    s.add_argument("--hari", type=int, default=3)
    sub.add_parser("thingspeak")
    a = p.parse_args()

    if a.cmd == "hitung":
        cmd_hitung(a.tanah, a.suhu)
    elif a.cmd == "tabel":
        cmd_tabel()
    elif a.cmd == "grafik":
        cmd_grafik()
    elif a.cmd == "simulasi":
        cmd_simulasi(a.hari)
    elif a.cmd == "thingspeak":
        cmd_thingspeak()
    else:
        menu()


if __name__ == "__main__":
    main()
