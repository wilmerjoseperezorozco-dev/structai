"""HC1 (#1398): ¿el reporte de emergencias tiene un piso más alto donde hay menos capacidad? Preregistro en el issue.

    python scripts/satelite/hc1_piso_reporte.py [--env apps/api/.env]     -> hc1_piso_reporte_resultados.json
    python scripts/satelite/hc1_piso_reporte.py --probar                  -> estimadores contra datos simulados

Solo lee dos tablas públicas de Supabase. Estimadores propios con scipy (el entorno no trae statsmodels): logística con
errores agrupados y binomial negativa NB2 por máxima verosimilitud con errores robustos.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import digamma, expit, gammaln

ROOT = Path(__file__).resolve().parents[2]
SALIDA = Path(__file__).with_name("hc1_piso_reporte_resultados.json")
TIPOS = ("INUNDACI", "CRECIENTE", "VENDAVAL", "MOVIMIENTO EN MASA")
UMBRAL = 0.90


def logistica(X, y, grupo):
    b = np.zeros(X.shape[1])
    for _ in range(100):
        p = expit(X @ b)
        H = X.T @ (X * (p * (1 - p))[:, None])
        paso = np.linalg.solve(H, X.T @ (y - p))
        b += paso
        if np.abs(paso).max() < 1e-10:
            break
    else:
        raise RuntimeError("la logística no convergió")
    p = expit(X @ b)
    S = X * (y - p)[:, None]
    _, g = np.unique(grupo, return_inverse=True)
    G = g.max() + 1
    Sg = np.zeros((G, X.shape[1]))
    np.add.at(Sg, g, S)
    Hi = np.linalg.inv(X.T @ (X * (p * (1 - p))[:, None]))
    return b, np.sqrt(np.diag(Hi @ (Sg.T @ Sg) @ Hi) * G / (G - 1))


def binomial_negativa(X, y, log_exp):
    k = X.shape[1]

    def f(t):
        eta = np.clip(X @ t[:k] + log_exp, -30, 30)
        mu, a = np.exp(eta), np.exp(t[k])
        r = 1 / a
        ll = gammaln(y + r) - gammaln(r) - gammaln(y + 1) + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu))
        s_eta = r * (y - mu) / (r + mu)
        s_r = digamma(y + r) - digamma(r) + np.log(r / (r + mu)) + 1 - (r + y) / (r + mu)
        return -ll.sum(), np.column_stack([X * s_eta[:, None], -r * s_r])

    t0 = np.zeros(k + 1)
    t0[0] = np.log(y.sum() / np.exp(log_exp).sum())
    m = minimize(lambda t: (f(t)[0], -f(t)[1].sum(0)), t0, jac=True, method="BFGS", options={"gtol": 1e-5, "maxiter": 2000})
    S = f(m.x)[1]
    if np.abs(S.sum(0)).max() > 1e-2:
        raise RuntimeError(f"la binomial negativa no convergió: gradiente {np.abs(S.sum(0)).max():.2g}")
    H, h = np.zeros((k + 1, k + 1)), 1e-5
    for j in range(k + 1):
        e = np.zeros(k + 1)
        e[j] = h
        H[:, j] = -(f(m.x + e)[1].sum(0) - f(m.x - e)[1].sum(0)) / (2 * h)
    Hi = np.linalg.inv((H + H.T) / 2)
    return m.x[:k], np.sqrt(np.diag(Hi @ (S.T @ S) @ Hi))[:k], float(np.exp(m.x[k]))


def dummies(v):
    niveles = [n for n, _ in Counter(v).most_common()]            # la referencia es la categoría más frecuente
    return np.column_stack([[x == n for x in v] for n in niveles[1:]]).astype(float) if len(niveles) > 1 else np.zeros((len(v), 0))


def razon(b, se):
    return {"razon": float(np.exp(b)), "ic95": [float(np.exp(b - 1.96 * se)), float(np.exp(b + 1.96 * se))]}


def cumple(r):
    return r["razon"] <= UMBRAL and r["ic95"][1] < 1


def hc1a(eventos, muni, z):
    filas = []
    for e in eventos:
        nombre, c = (e["evento"] or "").upper(), e["codigo_municipio"]
        tipo = next((t for t in TIPOS if t in nombre), None)
        if tipo and c in muni and (e["familias"] or 0) >= 1 and e["fecha"]:
            filas.append((c, tipo, e["fecha"][:4], c[:2], e["familias"] <= 5))
    y = np.array([f[4] for f in filas], float)
    dep = [f[3] for f in filas]
    mezcla = {d for d in set(dep) if 0 < sum(y[i] for i in range(len(y)) if dep[i] == d) < dep.count(d)}
    ok = np.array([d in mezcla for d in dep])                      # un departamento sin variación no aporta y no converge
    filas, y = [f for f, k in zip(filas, ok) if k], y[ok]
    X = np.column_stack([np.ones(len(y)), [z[f[0]] for f in filas], [np.log(muni[f[0]]["n"]) for f in filas],
                         dummies([f[1] for f in filas]), dummies([f[2] for f in filas]), dummies([f[3] for f in filas])])
    b, se = logistica(X, y, [f[0] for f in filas])
    return {"n_eventos": len(y), "n_municipios": len({f[0] for f in filas}), "proporcion_pequenos": float(y.mean()),
            "departamentos_sin_variacion": int(len(set(dep)) - len(mezcla)), **razon(b[1], se[1])}


def hc1b(eventos, muni, z):
    n = Counter(e["codigo_municipio"] for e in eventos if "INCENDIO ESTRUCTURAL" in (e["evento"] or "").upper())
    cods = sorted(muni)
    por_dep = Counter()
    for c in cods:
        por_dep[c[:2]] += n[c]
    cods = [c for c in cods if por_dep[c[:2]] > 0]                 # sin ningún incendio el efecto del departamento es -inf
    y = np.array([n[c] for c in cods], float)
    X = np.column_stack([np.ones(len(cods)), [z[c] for c in cods], dummies([c[:2] for c in cods])])
    b, se, a = binomial_negativa(X, y, np.log([muni[c]["n"] for c in cods]))
    return {"n_municipios": len(cods), "n_incendios": int(y.sum()), "municipios_con_cero": int((y == 0).sum()), "alfa": a,
            "departamentos_sin_incendios": sum(v == 0 for v in por_dep.values()), **razon(b[1], se[1])}


def leer(archivo_env, tabla, columnas, orden):
    import httpx
    from dotenv import dotenv_values
    env = dotenv_values(archivo_env)
    clave = env["SUPABASE_SERVICE_KEY"]
    filas = []
    with httpx.Client(headers={"apikey": clave, "Authorization": f"Bearer {clave}"}, timeout=60) as cli:
        while True:
            r = cli.get(f"{env['SUPABASE_URL'].rstrip('/')}/rest/v1/{tabla}",
                        params={"select": columnas, "order": orden, "offset": len(filas), "limit": 1000})
            r.raise_for_status()
            filas += r.json()
            if len(r.json()) < 1000:
                return filas


def probar():
    rng = np.random.default_rng(1)
    n = 20000
    X = np.column_stack([np.ones(n), rng.normal(size=n)])
    b, se = logistica(X, (rng.random(n) < expit(X @ [0.3, -0.5])).astype(float), np.arange(n) // 4)
    assert abs(b[1] + 0.5) < 4 * se[1] and 0.01 < se[1] < 0.03
    ex = rng.normal(5, 1, n)
    mu = np.exp(X @ [-4, 0.4] + ex)
    b, se, a = binomial_negativa(X, rng.poisson(mu * rng.gamma(1 / 0.7, 0.7, n)).astype(float), ex)
    assert abs(b[1] - 0.4) < 4 * se[1] and abs(a - 0.7) < 0.05, (b, se, a)
    cubre = 0
    for _ in range(200):
        x = np.column_stack([np.ones(600), rng.normal(size=600)])
        yy = rng.poisson(np.exp(x @ [0.5, 0.2]) * rng.gamma(1, 1, 600)).astype(float)
        bb, ss, _ = binomial_negativa(x, yy, np.zeros(600))
        cubre += abs(bb[1] - 0.2) < 1.96 * ss[1]
    assert 0.90 <= cubre / 200 <= 0.99, cubre
    print(f"estimadores correctos; cobertura del IC 95 % de la NB: {cubre / 2:.1f} %")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default=str(ROOT / "apps" / "api" / ".env"))
    ap.add_argument("--probar", action="store_true")
    a = ap.parse_args()
    if a.probar:
        return probar()
    eventos = leer(a.env, "ungrd_emergencias", "fecha,evento,codigo_municipio,familias", "id.asc")
    sisben = leer(a.env, "sisben_vulnerabilidad_vivienda_municipio", "codigo_municipio,n_viviendas_muestra,pct_material_vulnerable",
                  "codigo_municipio.asc")
    muni = {s["codigo_municipio"]: {"n": s["n_viviendas_muestra"], "x": s["pct_material_vulnerable"]} for s in sisben
            if s["n_viviendas_muestra"] and s["pct_material_vulnerable"] is not None}
    x = np.array([m["x"] for m in muni.values()])
    z = {c: (m["x"] - x.mean()) / x.std() for c, m in muni.items()}
    r = {"issue": 1398, "eventos_leidos": len(eventos), "sin_codigo_municipio": sum(not e["codigo_municipio"] for e in eventos),
         "municipios_sisben": len(muni), "HC1a": hc1a(eventos, muni, z), "HC1b": hc1b(eventos, muni, z)}
    r["HC1a"]["cumple"], r["HC1b"]["cumple"] = cumple(r["HC1a"]), cumple(r["HC1b"])
    r["HC1"] = "CONFIRMADA" if r["HC1a"]["cumple"] and r["HC1b"]["cumple"] else "NO_CONFIRMADA"
    SALIDA.write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(r, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
