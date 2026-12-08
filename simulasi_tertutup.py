"""Simulasi loop tertutup 3 hari: Fuzzy Sugeno vs On-Off vs tanpa irigasi.
DATA INI HASIL SIMULASI (model sederhana), BUKAN pengukuran sensor nyata."""
import numpy as np, csv, os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from simulasi_fuzzy_sugeno import sugeno

rng = np.random.default_rng(42)
MENIT = 3 * 24 * 60
KONTROL = 10            # evaluasi tiap 10 menit
LAJU_POMPA = 0.35       # % kelembapan naik per detik pompa menyala
K_AWAL = 45.0

def suhu(menit):        # pola harian 23-33 C, puncak sekitar pukul 15.00
    return 28 + 5 * np.sin(2 * np.pi * (menit / 60 - 9) / 24)

def jalankan(mode):
    k, log, air = K_AWAL, [], 0.0
    for m in range(MENIT):
        t = suhu(m)
        k -= 0.0012 * (t - 10)                      # penguapan, makin cepat saat panas
        durasi = 0.0
        if m % KONTROL == 0:
            k_ukur = float(np.clip(k + rng.normal(0, 0.5), 0, 100))   # derau sensor
            t_ukur = t + rng.normal(0, 0.3)
            if mode == "fuzzy":
                durasi = min(sugeno(k_ukur, t_ukur), 40)
            elif mode == "onoff":
                durasi = 20.0 if k_ukur < 40 else 0.0
            k += LAJU_POMPA * durasi
            air += durasi
            k = float(np.clip(k, 0, 100))
            log.append((m, round(m / 60, 2), round(t, 2), round(k, 2), round(durasi, 1)))
    return log, air

hasil = {mode: jalankan(mode) for mode in ("fuzzy", "onoff", "tanpa")}

os.makedirs("../data", exist_ok=True)
with open("../data/data_simulasi_fuzzy.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["menit", "jam", "suhu_C", "kelembapan_tanah_persen", "durasi_pompa_detik"])
    w.writerows(hasil["fuzzy"][0])

print("Ringkasan simulasi 3 hari (data simulasi):")
for mode, nama in (("fuzzy", "Fuzzy Sugeno"), ("onoff", "On-Off (ambang 40%)"), ("tanpa", "Tanpa irigasi")):
    log, air = hasil[mode]
    ks = np.array([r[3] for r in log])
    print(f"  {nama:20s} total pompa = {air:6.0f} detik | kelembapan rata2 = {ks.mean():5.1f}% | min = {ks.min():5.1f}% | maks = {ks.max():5.1f}%")

fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
for mode, nama in (("fuzzy", "Fuzzy Sugeno"), ("onoff", "On-Off"), ("tanpa", "Tanpa irigasi")):
    log = hasil[mode][0]
    ax[0].plot([r[1] for r in log], [r[3] for r in log], label=nama)
ax[0].set(ylabel="Kelembapan tanah (%)", title="Simulasi 3 hari (data simulasi)"); ax[0].legend()
ax[1].plot([r[1] for r in hasil["fuzzy"][0]], [r[2] for r in hasil["fuzzy"][0]], color="tab:red")
ax[1].set(xlabel="Waktu (jam)", ylabel="Suhu (\u00b0C)")
plt.tight_layout(); plt.savefig("../data/grafik_simulasi.png", dpi=150)
