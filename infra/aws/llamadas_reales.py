"""Condición 4 de docs/REGLAS_MOTORES_DE_CALCULO.md: llamada real a la API desplegada (AWS Lambda; antes Cloud Run), comparada con un cálculo a
mano hecho aquí con aritmética independiente (no importa el código del motor).

Uso (lo llama infra/aws/desplegar.sh): python infra/aws/llamadas_reales.py URL
Lee el JWT de Supabase de la variable TOKEN_PRUEBA (nunca lo imprime). Código de salida 1 si algún motor falla.
"""
from __future__ import annotations

import json
import math
import os
import sys
import urllib.error
import urllib.request

TOL = 1e-9


def _post(url: str, ruta: str, cuerpo: dict, token: str) -> dict:
    req = urllib.request.Request(url.rstrip("/") + ruta, data=json.dumps(cuerpo).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise AssertionError(f"HTTP {e.code}: {e.read()[:300]!r}") from None


def _cerca(obtenido: float, esperado: float, nombre: str) -> None:
    assert abs(obtenido - esperado) <= TOL * max(1.0, abs(esperado)), f"{nombre}: {obtenido} ≠ {esperado}"


def redes(url: str, token: str) -> str:
    # Un tramo de 1 km, D=0,3 m, C=130, Q=0,1 m³/s desde un embalse a 100 m: pérdida de Hazen-Williams.
    j = _post(url, "/redes/permanente", {
        "nodos": [{"id": "R", "cota_m": 50.0, "carga_fija_m": 100.0}, {"id": "N", "cota_m": 40.0, "demanda_m3s": 0.1}],
        "tramos": [{"id": "p", "desde": "R", "hasta": "N", "longitud_m": 1000.0, "diametro_m": 0.3, "c_hw": 130.0}]}, token)
    h = 10.67 * 1000 / (130 ** 1.852 * 0.3 ** 4.871) * 0.1 ** 1.852
    _cerca(j["valor"]["nodos"]["N"]["carga_m"], 100 - h, "carga en N")
    return f"carga en N = {100 - h:.6f} m (Hazen-Williams)"


def geotecnia(url: str, token: str) -> str:
    # Zapata 2×3 m, q=150 kPa, método 2:1; arcilla normalmente consolidada de 4 m con centro a 4 m.
    estrato = dict(espesor_m=4.0, z_medio_m=4.0, sigma0_kpa=100.0, sigma_p_kpa=100.0, cc=0.3, cr=0.03, e0=1.0,
                   cv_m2_dia=0.002, hdr_m=2.0)
    j = _post(url, "/geotecnia/asentamiento", dict(q_kpa=150.0, B_m=2.0, L_m=3.0, estratos=[estrato], metodo="2a1",
                                                    tipo_cimentacion="aislada"), token)
    delta = 150.0 * 2.0 * 3.0 / ((2.0 + 4.0) * (3.0 + 4.0))
    s_mm = 0.3 * 4.0 / (1.0 + 1.0) * math.log10((100.0 + delta) / 100.0) * 1000.0
    _cerca(j["valor"]["estratos"][0]["delta_sigma_kpa"], delta, "Δσ 2:1")
    _cerca(j["valor"]["asentamiento_total_mm"], s_mm, "asentamiento")
    return f"Δσ = {delta:.4f} kPa, S = {s_mm:.4f} mm (Terzaghi, NC)"


def licuacion(url: str, token: str) -> str:
    # Perfil de 10 m, NF a 2 m, (N1)60=15, FC=3 %, amax=0,3 g, Mw=7,5. Primera subcapa (centro a 2,5 m).
    estrato = dict(z_top_m=0.0, z_base_m=10.0, gamma_kn_m3=18.0, gamma_sat_kn_m3=20.0, n1_60=15.0, finos_pct=3.0,
                   no_plastico=True)
    j = _post(url, "/licuacion/spt", dict(amax_g=0.3, mw=7.5, nivel_freatico_m=2.0, estratos=[estrato]), token)
    # Método por defecto en producción desde el 2026-12-07: v2 de Boulanger e Idriss (2014), #330/#600.
    assert j["valor"]["metodo"] == "v2_bi2014", j["valor"]["metodo"]
    c = j["valor"]["estratos"][0]["subcapas"][0]
    sv, sve, rd = 46.0, 46.0 - 9.81 * 0.5, 1.0 - 0.00765 * 2.5           # 2 m secos + 0,5 m saturados; z = 2,5 m
    csr = 0.65 * 0.3 * sv / sve * rd                                   # Seed e Idriss
    fc = 3.0 + 0.01
    n_cs = 15.0 + math.exp(1.63 + 9.7 / fc - (15.7 / fc) ** 2)        # ΔN por finos de B&I 2014 (≈ 2e-10 con FC 3 %)
    crr = 1 / (34 - n_cs) + n_cs / 135 + 50 / (10 * n_cs + 45) ** 2 - 1 / 200   # curva de Youd et al. (2001)
    msf_max = min(1.09 + (n_cs / 31.5) ** 2, 2.2)                      # B&I 2014, ec. 2.19
    msf = 1 + (msf_max - 1) * (8.64 * math.exp(-7.5 / 4) - 1.325)      # ≈ 0,99996 en Mw 7,5
    c_sigma = min(1 / (18.9 - 2.55 * math.sqrt(n_cs)), 0.3)
    k_sigma = min(1 - c_sigma * math.log(sve / 101.325), 1.0)          # σ'v < Pa: daría 1,10; el motor lo acota a 1
    fs = crr * msf * k_sigma / csr
    for k, v in (("csr", csr), ("crr", crr), ("msf", msf), ("k_sigma", k_sigma), ("fs", fs)):
        _cerca(c[k], v, k)
    return f"CSR = {csr:.6f}, CRR = {crr:.6f}, MSF = {msf:.6f}, Kσ = {k_sigma:.3f}, FS = {fs:.6f} (v2, Boulanger e Idriss 2014)"


def lagunas(url: str, token: str) -> str:
    # Q = 1000 m³/d, DBO5 300 mg/L, CF 1e7 → 1000 NMP/100 mL a 25 °C: anaerobia 3 m, facultativa 1,5 m, maduración 1 m.
    j = _post(url, "/aquai/saneamiento/lagunas", dict(
        caudal_medio_m3_dia=1000.0, poblacion_equivalente=5000, dbo5_afluente_mg_l=300.0,
        coliformes_afluente_nmp_100ml=1e7, coliformes_objetivo_nmp_100ml=1000.0, temperatura_agua_c=25.0,
        incluir_anaerobia=True, profundidad_anaerobia_m=3.0, profundidad_facultativa_m=1.5, profundidad_maduracion_m=1.0,
        borde_libre_m=0.4, alta_turbulencia_atmosferica=False, tasa_acumulacion_lodos_m3_hab_ano=0.04,
        area_disponible_m2=None, cuerpo_receptor="rio"), token)
    kt = 2.6 * 1.19 ** 5                               # Marais (1974) a 25 °C
    n_fac = 1e7 / ((1 + kt * 1.0) * (1 + kt * 5.0))    # θa = 1 d y θf = 5 d (mínimos de la Res. 0330, arts. 196 y 197)
    n_final = n_fac / (1 + kt * 3.0) ** 2              # 2 lagunas de maduración en el mínimo de 3 d (área mínima)
    _cerca(j["valor"]["coliformes_efluente_nmp_100ml"], n_final, "coliformes")
    assert j["valor"]["n_lagunas_maduracion"] == 2, j["valor"]["n_lagunas_maduracion"]
    return f"2 lagunas de maduración, CF = {n_final:.4f} NMP/100 mL (Marais, mezcla completa)"


MOTORES = {"redes": redes, "geotecnia": geotecnia, "licuacion": licuacion, "lagunas": lagunas}


def main() -> int:
    url, token = sys.argv[1], os.environ.get("TOKEN_PRUEBA", "")
    if not token:
        print("  AVISO: sin TOKEN_PRUEBA no se hicieron llamadas reales; la condición 4 NO queda verificada.")
        return 0
    fallos = 0
    for nombre, f in MOTORES.items():
        try:
            print(f"  llamada real {nombre}: correcta contra el cálculo a mano · {f(url, token)}")
        except Exception as e:  # noqa: BLE001
            fallos += 1
            print(f"  X llamada real {nombre}: {e}")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
