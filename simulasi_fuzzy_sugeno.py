"""Simulasi Fuzzy Sugeno (orde nol) - Irigasi Otomatis
Masukan : kelembapan tanah (0-100 %), suhu (0-40 C)
Keluaran: durasi penyiraman (detik)
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---------- fungsi keanggotaan ----------
def trap(x, a, b, c, d):
    """Trapesium; a=b atau c=d membentuk bahu."""
    x = np.asarray(x, dtype=float)
    kiri = np.where(b > a, (x - a) / (b - a + 1e-12), 1.0)
    kanan = np.where(d > c, (d - x) / (d - c + 1e-12), 1.0)
    return np.clip(np.minimum(kiri, kanan), 0, 1)

def tri(x, a, b, c):
    return trap(x, a, b, b, c)

def tanah(x):
    return {"Kering": trap(x, 0, 0, 30, 50),
            "Lembab": tri(x, 30, 50, 70),
            "Basah":  trap(x, 50, 70, 100, 100)}

def suhu(x):
    return {"Dingin": trap(x, 0, 0, 22, 28),
            "Normal": tri(x, 22, 28, 34),
            "Panas":  trap(x, 28, 34, 40, 40)}

# ---------- basis aturan: (tanah, suhu) -> z (detik) ----------
ATURAN = {("Kering", "Dingin"): 20, ("Kering", "Normal"): 30, ("Kering", "Panas"): 40,
          ("Lembab", "Dingin"): 0,  ("Lembab", "Normal"): 10, ("Lembab", "Panas"): 20,
          ("Basah", "Dingin"): 0,   ("Basah", "Normal"): 0,   ("Basah", "Panas"): 0}

def sugeno(k, t, tampil=False):
    mk, ms = tanah(k), suhu(t)
    sum_a = sum_az = 0.0
    for (a, b), z in ATURAN.items():
        alpha = min(float(mk[a]), float(ms[b]))      # AND = min
        if tampil and alpha > 0:
            print(f"  {a:6s} & {b:6s}: alpha={alpha:.3f}  z={z}")
        sum_a += alpha
        sum_az += alpha * z
    return sum_az / sum_a if sum_a > 0 else 0.0

if __name__ == "__main__":
    print("Contoh: kelembapan 35 %, suhu 30 C")
    z = sugeno(35, 30, tampil=True)
    print(f"Durasi penyiraman = {z:.2f} detik\n")

    print("Tabel uji:")
    for k, t in [(20, 35), (35, 30), (50, 28), (65, 25), (85, 32)]:
        print(f"  tanah={k:3d} %  suhu={t:2d} C  ->  {sugeno(k, t):5.1f} detik")

    # grafik fungsi keanggotaan
    xk, xt = np.linspace(0, 100, 501), np.linspace(0, 40, 401)
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    for n, y in tanah(xk).items(): ax[0].plot(xk, y, label=n)
    ax[0].set(title="Kelembapan tanah", xlabel="%", ylabel="derajat keanggotaan"); ax[0].legend()
    for n, y in suhu(xt).items(): ax[1].plot(xt, y, label=n)
    ax[1].set(title="Suhu", xlabel="\u00b0C"); ax[1].legend()
    plt.tight_layout(); plt.savefig("fungsi_keanggotaan.png", dpi=150); plt.close()

    # permukaan kontrol
    K, T = np.meshgrid(np.linspace(0, 100, 51), np.linspace(0, 40, 41))
    Z = np.vectorize(sugeno)(K, T)
    fig = plt.figure(figsize=(7, 5.5)); a3 = fig.add_subplot(111, projection="3d")
    a3.plot_surface(K, T, Z, cmap="viridis")
    a3.set(xlabel="Kelembapan tanah (%)", ylabel="Suhu (\u00b0C)", zlabel="Durasi (detik)",
           title="Permukaan kontrol Fuzzy Sugeno")
    plt.tight_layout(); plt.savefig("permukaan_kontrol.png", dpi=150); plt.close()
    print("\nGrafik tersimpan: fungsi_keanggotaan.png, permukaan_kontrol.png")
