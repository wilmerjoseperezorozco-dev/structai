"""Figura de #1525. Uso: python figura_ritmo_sismico.py CARPETA_DE_DATOS SALIDA.png (después de ritmo_sismico.py; necesita matplotlib)."""
import json
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

AZUL, GRIS, TINTA, TENUE = "#257de0", "#c9c9c9", "#191919", "#666666"
d = Path(sys.argv[1])
z = np.load(d / "figura.npz")
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 11, "text.color": TINTA, "axes.labelcolor": TENUE, "xtick.color": TENUE, "ytick.color": TENUE})
f, (a, b) = plt.subplots(2, 1, figsize=(12, 9.3), height_ratios=[2.9, 1], dpi=130)

c = z["celdas"][z["zona"]]
a.scatter(c[:, 1], c[:, 0], s=2.2, marker="s", c="#b6d5f8", lw=0, zorder=1)
for p in sorted(d.glob("placas_*.json")):
    for g in json.loads(p.read_text(encoding="utf-8"))["features"]:
        lin = g["geometry"]["coordinates"]
        for ln in (lin if g["geometry"]["type"] == "MultiLineString" else [lin]):
            q = np.array(ln, float)[:, :2]
            for t in np.split(q, np.where(np.abs(np.diff(q[:, 0])) > 180)[0] + 1):
                a.plot(t[:, 0], t[:, 1], c="#8a8a8a", lw=.8, zorder=2)
m = z["mag"]
for lo, hi, s, e in ((5.5, 6, 9, "5,5 a 5,9"), (6, 7, 30, "6,0 a 6,9"), (7, 10, 120, "7 o más")):
    k = (m >= lo) & (m < hi)
    a.scatter(z["lon"][k], z["lat"][k], s=s, c=AZUL, ec="white", lw=.6, zorder=3, label=f"Magnitud {e}: {k.sum()}")
a.plot([], [], c="#8a8a8a", lw=1, label="Límite de placa")
a.scatter([], [], s=60, marker="s", c="#b6d5f8", label="10 % de la Tierra más activo en 1976–2025")
a.set(xlim=(-180, 180), ylim=(-72, 82), xticks=[], yticks=[])
a.set_aspect("equal")
a.set_title("Los sismos fuertes de 2026 cayeron donde siempre", loc="left", fontsize=17, fontweight="bold", pad=10)
a.legend(loc="upper center", bbox_to_anchor=(.5, -.01), ncols=3, frameon=False, fontsize=10.5)

n = z["anuales"]
x = np.arange(1976, 2027)
b.bar(x, n, width=.75, color=[GRIS] * 50 + [AZUL])
b.axhline(n[:50].mean(), c=TENUE, lw=1, ls=(0, (4, 3)))
b.text(2027.2, n[:50].mean(), f"media\n{n[:50].mean():.0f}".replace(".", ","), va="center", color=TENUE)
b.text(2026, n[50] + .5, str(n[50]), ha="center", fontweight="bold")
i = int(np.argmax(n))
b.text(x[i], n[i] + .5, str(n[i]), ha="center", color=TENUE)
b.set_title("Sismos de magnitud 7 o más por año en el mundo: 2026 está en lo normal", loc="left", fontsize=13, fontweight="bold")
b.set(xlim=(1975, 2027), ylim=(0, 28), yticks=[0, 10, 20], xticks=[1976, 1986, 1996, 2006, 2016, 2026])
for q in (a, b):
    q.spines[["top", "right", "left"]].set_visible(False)
a.spines["bottom"].set_visible(False)
b.tick_params(length=0)
f.text(.01, .005, "Datos: USGS (hasta el 24 de diciembre de 2026) y límites de placa de Bird (2003). Esto no predice sismos.", color=TENUE, fontsize=9.5)
f.tight_layout(rect=(0, .02, 1, 1))
f.savefig(sys.argv[2])
