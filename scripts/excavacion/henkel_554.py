"""#554 F3b H4: carga total de la envolvente GEC 4 (Henkel / transición) frente a Peck con m = 1 y m = 0,4.
Descriptivo, preregistrado en #554. Su = Sub. Salida: data/excavacion/henkel_554.json"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "packages" / "motor-concreto"))
from src.pantalla_multinivel import envolvente_arcilla_blanda, envolvente_arcilla_blanda_gec4  # noqa: E402

G, H = 17.0, 10.0
filas = []
for k in range(12):
    ns = 4.5 + 0.5 * k
    su = G * H / ns
    p1 = envolvente_arcilla_blanda(H, G, su, 0.0, 1.0).fuerza_kn_por_m
    p04 = envolvente_arcilla_blanda(H, G, su, 0.0, 0.4).fuerza_kn_por_m
    for dh in (0.1, 0.25, 0.5, 1.0):
        g = envolvente_arcilla_blanda_gec4(H, G, su, su, dh * H).fuerza_kn_por_m
        filas.append({"ns": ns, "d_h": dh, "gec4_kn_m": round(g, 2), "peck_m1_kn_m": round(p1, 2),
                      "peck_m04_kn_m": round(p04, 2), "gec4_sobre_peck_m1": round(g / p1, 3),
                      "gec4_sobre_peck_m04": round(g / p04, 3)})
out = RAIZ / "data" / "excavacion" / "henkel_554.json"
out.write_text(json.dumps({"gamma": G, "altura_m": H, "filas": filas}, indent=1, ensure_ascii=False), encoding="utf-8")
print(f"{'Ns':>4} {'d/H':>5} {'GEC4/Peck m=1':>14} {'GEC4/Peck m=0,4':>16}")
for f in filas:
    print(f"{f['ns']:4.1f} {f['d_h']:5.2f} {f['gec4_sobre_peck_m1']:14.3f} {f['gec4_sobre_peck_m04']:16.3f}")
