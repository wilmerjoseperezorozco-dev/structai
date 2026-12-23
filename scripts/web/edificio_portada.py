"""Edificio que se dibuja en 3D en la portada (#210): lo diseña el motor y aquí se guarda lo que la web necesita.

La portada no calcula nada ni trae cifras escritas a mano. Este script llama al mismo contrato que atiende
`POST /orquestador/edificio-3d/diseno` y guarda secciones, refuerzo, verificaciones y desplazamientos sísmicos en
`apps/web/src/data/edificio_portada.json`. La prueba `packages/orquestador/tests/test_edificio_portada_210.py` falla si el
motor cambia y el archivo no se regenera.

    python scripts/web/edificio_portada.py [--verificar]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "apps" / "web" / "src" / "data" / "edificio_portada.json"

# Barranquilla: Aa = Av = 0,10 (Apéndice A-4), amenaza baja → DMI; V = 36 m/s (región 5, Fig. B.6.4-1).
SOLICITUD = {
    "nombre": "Ejemplo de la portada", "divipola": "08001", "uso": "residencial", "grupo_uso": "I",
    "luces_x_m": [6.0, 6.0, 6.0], "luces_y_m": [5.0, 5.0], "alturas_piso_m": [3.5, 3.0, 3.0, 3.0, 3.0],
    "columnas_mm": [500.0, 500.0, 450.0, 450.0, 400.0], "vigas_mm": [[350.0, 500.0]] * 5,
    "carga_muerta_kpa": 6.0, "carga_viva_kpa": 1.8, "aa": 0.10, "av": 0.10, "perfil_suelo": "D", "capacidad": "DMI",
    "fc_mpa": 28.0, "fy_mpa": 420.0, "recubrimiento_mm": 40.0, "viento": {"v_m_s": 36.0, "exposicion": "C"},
}

# Verificaciones de resistencia que se muestran, por el comienzo de su nombre en el motor. La utilización de la figura es la
# mayor de estas; las de detallado (cuantías, separaciones, εt) se cuentan aparte porque ahí «cerca de 1» no es exigencia.
DE_COLUMNA = {"Cortante": "Cortante"}
DE_VIGA = {"Flexión superior": "Flexión en el apoyo", "Flexión inferior": "Flexión en el vano", "Cortante": "Cortante"}


def _motores():
    ruta = str(RAIZ / "packages" / "orquestador")
    if ruta not in sys.path:
        sys.path.insert(0, ruta)
    from src import contrato_edificio_3d, diseno_edificio_3d
    return contrato_edificio_3d, diseno_edificio_3d


def _r(x: float, n: int = 3) -> float:
    return round(float(x), n) + 0.0


def _resistencia(verificaciones, cuales: dict[str, str]) -> list[dict]:
    out = []
    for comienzo, etiqueta in cuales.items():
        hallada = [v for v in verificaciones if v.nombre.startswith(comienzo)]
        if not hallada:
            raise ValueError(f"El motor ya no informa la verificación «{comienzo}»")
        v = max(hallada, key=lambda v: v.demanda / v.capacidad)
        out.append({"nombre": etiqueta, "demanda": _r(v.demanda, 1), "capacidad": _r(v.capacidad, 1), "unidad": v.unidad,
                    "norma": v.norma, "u": _r(v.demanda / v.capacidad)})
    return out


def _desplazamientos(ce, de, solicitud) -> dict:
    """Desplazamiento de cada nivel (centro de masa, mm) y giro medio de sus nudos (mrad), con las fuerzas de deriva: el
    cortante sísmico sin dividir por R (A.6.2.1), más la torsión accidental."""
    p = solicitud.proyecto()
    m = de.construir_modelo(p)
    sis = de.analisis_sismico(p, m)
    valor = ce.disenar_edificio_3d_contrato(solicitud).valor
    casos = de._s3._casos(m.pisos, sis["x"]["Fs_deriva_kn"], sis["y"]["Fs_deriva_kn"], valor.deriva.Ax)
    por_nivel = len(m.xs) * len(m.ys)
    out = {}
    for nombre, _direccion, caso in casos:
        if nombre not in ("Ex+e", "Ey+e"):
            continue
        r = m.portico.resolver(caso)
        niveles = [{"ux": 0.0, "uy": 0.0, "rz": 0.0, "dux": 0.0, "duy": 0.0}]
        for nv in range(1, len(p.alturas_piso_m) + 1):
            ux, uy, rz = r.maestros[f"P{nv}"]
            giros = r.u[nv * por_nivel:(nv + 1) * por_nivel]
            niveles.append({"ux": _r(ux * 1e3), "uy": _r(uy * 1e3), "rz": _r(rz * 1e3, 4),
                            "dux": _r(giros[:, 4].mean() * 1e3), "duy": _r(-giros[:, 3].mean() * 1e3)})
        out[nombre[1]] = niveles
    return {"centros": [[_r(x), _r(y)] for x, y in m.cm], "casos": out}


def generar() -> dict:
    ce, de = _motores()
    s = ce.SolicitudDisenoEdificio3D(**SOLICITUD)
    r = ce.disenar_edificio_3d_contrato(s)
    v = r.valor
    if not v.cumple:
        raise ValueError(f"El edificio de la portada no cumple: {v.fallas}")

    columnas = []
    for c in v.columnas:
        d = c.diseno
        checks = [{"nombre": "Carga axial y flexión biaxial", "demanda": _r(c.biaxial, 2), "capacidad": 1.0, "unidad": "",
                   "norma": "C.10.3", "u": _r(c.biaxial)}] + _resistencia(d.verificaciones, DE_COLUMNA)
        columnas.append({"piso": c.piso, "cantidad": c.n, "cx": c.c, "cy": c.c_y or c.c, "barras": d.n_barras,
                         "por_cara": d.n_por_cara, "barra": d.barra, "estribo": d.estribo, "s_extremos": _r(d.s_confinamiento_mm, 0),
                         "s_centro": _r(d.s_fuera_mm, 0), "lo": _r(d.lo_mm, 0), "p_max": _r(c.demanda.P_max_kn, 0),
                         "verificaciones": checks, "comprobadas": len(d.verificaciones) + 1, "u": max(k["u"] for k in checks)})
    vigas = []
    for c in v.vigas:
        d = c.diseno
        checks = _resistencia(d.verificaciones, DE_VIGA)
        vigas.append({"nivel": c.nivel, "cantidad": c.n, "b": c.b, "h": c.h, "superiores": d.n_superior, "inferiores": d.n_inferior,
                      "barra": d.barra, "estribo": d.estribo, "s_extremos": _r(d.s_confinamiento_mm, 0),
                      "s_centro": _r(d.s_centro_mm, 0), "verificaciones": checks, "comprobadas": len(d.verificaciones),
                      "u": max(k["u"] for k in checks)})
    despl = _desplazamientos(ce, de, s)
    q = v.cantidades
    return {
        "_nota": "Generado por scripts/web/edificio_portada.py con el motor; no editar a mano.",
        "entrada": SOLICITUD,
        "columnas": columnas, "vigas": vigas,
        "sismo": {**despl, "cubierta_mm": {k: _r(math.hypot(n[-1]["ux"], n[-1]["uy"]), 1) for k, n in despl["casos"].items()},
                  "deriva_uso": _r(v.deriva.uso_max)},
        "cantidades": {"concreto_m3": _r(q.concreto_m3, 1), "acero_kg": _r(q.acero_kg, 0), "area_m2": _r(q.area_construida_m2, 0)},
    }


def diferencias(a, b, ruta: str = "") -> list[str]:
    """Rutas donde difieren dos salidas; los números con tolerancia, para que el redondeo de otra máquina no cuente."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in sorted(set(a) | set(b)) for x in diferencias(a.get(k), b.get(k), f"{ruta}/{k}")]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [x for i, (p, q) in enumerate(zip(a, b)) for x in diferencias(p, q, f"{ruta}/{i}")]
    if all(isinstance(z, (int, float)) and not isinstance(z, bool) for z in (a, b)):
        return [] if abs(a - b) <= 2e-3 * max(1.0, abs(a), abs(b)) else [f"{ruta}: {a} ≠ {b}"]
    return [] if a == b else [f"{ruta}: {a!r} ≠ {b!r}"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verificar", action="store_true")
    verificar = ap.parse_args().verificar
    nuevo = generar()
    if verificar:
        malas = diferencias(json.loads(SALIDA.read_text(encoding="utf-8")), nuevo)
        print("\n".join(malas[:20]) or "Edificio de la portada al día")
        return 1 if malas else 0
    SALIDA.write_text(json.dumps(nuevo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
