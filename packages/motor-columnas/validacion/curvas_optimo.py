"""Curvas de esbeltez óptima λ*(H) por familia y forma (#490 F1, H2).

Para cada H y nivel de carga, la sección de menor masa que resiste y sus indicadores:
  λ*        esbeltez de la sección óptima (medida de la norma de su familia)
  material  capacidad a la altura H / capacidad de la misma sección muy corta (cuánto del material se aprovecha)
  euler     capacidad / Pcr de Euler
Uso: python curvas_optimo.py <salida.json> <salida.md>
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import optimo as op  # noqa: E402

M = op.Materiales(fc_madera=10.0, e_min_madera=5000.0, densidad_madera=600.0,
                  fc_guadua=14.0, e05_guadua=7500.0, densidad_guadua=700.0)
CASOS = [("acero_laminado", "tubo_circular"), ("acero_laminado", "tubo_rectangular"), ("acero_laminado", "perfil_i"),
         ("cfst", "tubo_circular"), ("cfst", "tubo_rectangular"), ("concreto", "rectangular"),
         ("madera", "rectangular"), ("guadua", "culmos")]
CARGAS = {"liviana": (20.0, 10.0), "media": (150.0, 75.0), "pesada": (600.0, 300.0)}
ALTURAS = (2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0)

filas = []
for fam, forma in CASOS:
    cands = {c.seccion: c for c in op.candidatos(fam, forma, M)}
    for nombre, (d, l) in CARGAS.items():
        for h in ALTURAS:
            o = op.optimo(fam, forma, h, 1.0, d, l, M)
            f = {"familia": fam, "forma": forma, "carga": nombre, "H_m": h}
            if o is None:
                f["sin_seccion"] = True
            else:
                corta = cands[o.seccion].evaluar(1.0, 10.0).capacidad_kN
                f.update(seccion=o.seccion, masa_kg_m=round(o.masa_kg_m, 2), esbeltez=round(o.resultado.esbeltez, 1),
                         regimen=o.resultado.regimen, material=round(o.resultado.capacidad_kN / corta, 3),
                         euler=round(o.resultado.fraccion_euler, 3), utilizacion=round(o.utilizacion, 3),
                         eficiencia_forma=round(o.eficiencia_forma, 3), borde=o.en_borde_rejilla)
            filas.append(f)
            print(f, flush=True)
json.dump({"materiales": M.model_dump(), "k": 1.0, "cargas_D_L_kN": CARGAS, "filas": filas},
          open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)

L = ["# Curvas de esbeltez óptima λ*(H) — #490 F1", "",
     "Generado por `validacion/curvas_optimo.py`; no editar a mano. K = 1,0. Materiales de ejemplo (el ingeniero fija los "
     "suyos): acero Fy 350 MPa, concreto f'c 28 MPa, madera Fc* 10 MPa y E'min 5000 MPa, guadua F'c 14 MPa y E0,05 7500 MPa.",
     "", "Cargas de servicio (D, L) en kN: " + ", ".join(f"{k} {v}" for k, v in CARGAS.items()) + ".",
     "", "Cada celda: λ* / fracción del material aprovechada (capacidad a la altura H ÷ capacidad de la misma sección corta). "
     "«—» = ninguna sección de la rejilla resiste. ᵇ = el óptimo es la sección más liviana de la rejilla (λ* "
     "refleja el borde de la rejilla, no la mecánica). En acero y CFST no se proponen secciones con KL/r > 200 (F.2.5.2).", ""]
for nombre in CARGAS:
    L += [f"## Carga {nombre}", "", "| Familia / forma | " + " | ".join(f"H = {h:g} m" for h in ALTURAS) + " |",
          "|---|" + "---|" * len(ALTURAS)]
    for fam, forma in CASOS:
        celdas = []
        for h in ALTURAS:
            f = next(x for x in filas if (x["familia"], x["forma"], x["carga"], x["H_m"]) == (fam, forma, nombre, h))
            celdas.append("—" if f.get("sin_seccion") else
                          f"{f['esbeltez']:.0f} / {f['material']:.2f}{' ᵇ' if f['borde'] else ''}")
        L.append(f"| {fam} / {forma} | " + " | ".join(celdas) + " |")
    L.append("")
open(sys.argv[2], "w", encoding="utf-8", newline="\n").write("\n".join(L))
