"""Tamiz EXPLORATORIO de relaciones municipales: suelos IGAC, vulnerabilidad SISBÉN y Aa (NSR-10) frente a la composición de emergencias UNGRD.

Reglas fijadas antes de calcular la primera asociación:
- resultado = proporción de cada tipo de evento dentro del municipio (no conteos: el número de reportes depende de quién reporta);
- municipios con 10 eventos o más; correlación de rangos centrada dentro del departamento;
- la mitad de los departamentos descubre (Benjamini-Hochberg q=0,05 y |rho| >= 0,15) y la otra mitad confirma (Holm y mismo signo).
El control por pendiente se añadió DESPUÉS de ver el tamiz: es post hoc.

Uso: python scripts/investigacion/tamiz_municipal.py CARPETA_PARQUET      (polars, numpy, scipy; cerca de 1 min)
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from scipy.stats import rankdata
from scipy.stats import t as t_student

if TYPE_CHECKING:
    import polars as pl

SEMILLA, N_MIN, Q, RHO_MIN, N_BOOT = 20261223, 10, 0.05, 0.15, 300
EVENTOS = {"masa": ["MOVIMIENTO EN MASA"], "inundacion": ["INUNDACION"], "vendaval": ["VENDAVAL"],
           "creciente": ["CRECIENTE SUBITA", "AVENIDA TORRENCIAL"], "colapso": ["COLAPSO ESTRUCTURAL"]}
FACTORES = ["arcillosa", "arenosa", "vertico", "andico", "mal_drenaje", "pend_fuerte", "inundable", "superficial", "sisben", "aa"]


def tabla(carpeta: Path) -> pl.DataFrame:
    import polars as pl                                    # aquí, para poder probar las cuentas sin polars

    suelos = pl.read_parquet(carpeta / "igac_suelos_ufh.parquet").filter(pl.col("clase_ufh") != "CA")
    area, tex, tax = pl.col("area_ha"), pl.col("textura").str.to_lowercase(), pl.col("taxonomia").str.to_uppercase()

    def fraccion(cond: pl.Expr, nombre: str) -> pl.Expr:
        return ((area * cond).sum() / area.sum()).alias(nombre)

    f = suelos.group_by("cod_dane_municipio").agg(
        fraccion(tex.str.starts_with("arcill"), "arcillosa"), fraccion(tex.str.contains("^aren"), "arenosa"),
        fraccion(tax.str.contains(r"ERTS\b|VERTIC|ERTIC"), "vertico"), fraccion(tax.str.contains("AND"), "andico"),
        fraccion(pl.col("drenaje").is_in(["Pobre", "Muy pobre", "Imperfecto"]), "mal_drenaje"),
        fraccion(pl.col("pendiente").is_in(["e", "f", "g"]), "pend_fuerte"),
        fraccion(pl.col("inund").is_in(["Cortas", "Largas", "Muy largas"]), "inundable"),
        fraccion(pl.col("profundi").is_in(["Superficiales", "Muy superficial"]), "superficial"),
        pl.col("departamento_norm").first().alias("dep")).rename({"cod_dane_municipio": "cod"})
    u = pl.read_parquet(carpeta / "ungrd_emergencias.parquet").with_columns(
        pl.col("codigo_municipio").cast(pl.String).str.zfill(5).alias("cod"))
    g = u.group_by("cod").agg(pl.len().alias("n"), *[(pl.col("evento").is_in(v).sum() / pl.len()).alias(k) for k, v in EVENTOS.items()],
                              (pl.col("vias_averiadas").cast(pl.Float64).sum() / pl.len()).alias("vias"))
    s = pl.read_parquet(carpeta / "sisben_vulnerabilidad_vivienda_municipio.parquet").select(
        pl.col("codigo_municipio").alias("cod"), pl.col("pct_material_vulnerable").cast(pl.Float64).alias("sisben"))
    z = pl.read_parquet(carpeta / "nsr10_apendice_a4_municipios.parquet").select(pl.col("codigo").alias("cod"), pl.col("aa").cast(pl.Float64))
    return f.join(g, on="cod").join(s, on="cod", how="left").join(z, on="cod", how="left").filter(pl.col("n") >= N_MIN).sort("cod")


def centrar(v: np.ndarray, grupo: np.ndarray) -> np.ndarray:
    _, i = np.unique(grupo, return_inverse=True)
    r = rankdata(v)
    return r - (np.bincount(i, r) / np.bincount(i))[i]


def rho(d: dict[str, np.ndarray], x: str, y: str, idx: np.ndarray, grupo: np.ndarray, control: str | None = None) -> tuple[float, float, int]:
    """(correlación, p, n usado). Si no se puede evaluar, correlación y p son nan."""
    vx, vy = d[x][idx], d[y][idx]
    ok = np.isfinite(vx) & np.isfinite(vy)
    if control:                                            # los faltantes del control también salen antes de ordenar (#1664)
        ok &= np.isfinite(d[control][idx])
    n = int(ok.sum())
    gl = n - len(np.unique(grupo[ok])) - 1 - bool(control)
    if gl < 1:
        return np.nan, np.nan, n
    a, b = centrar(vx[ok], grupo[ok]), centrar(vy[ok], grupo[ok])
    if control:
        c = centrar(d[control][idx][ok], grupo[ok])
        if c @ c < 1e-9:                                   # el control no varía dentro de ningún grupo: no hay nada que descontar
            return np.nan, np.nan, n
        a, b = a - c * (a @ c) / (c @ c), b - c * (b @ c) / (c @ c)
    if min(a @ a, b @ b) < 1e-9:
        return np.nan, np.nan, n
    r = float(np.clip(a @ b / np.sqrt((a @ a) * (b @ b)), -1, 1))
    return r, 0.0 if abs(r) == 1 else float(2 * t_student.sf(abs(r) * np.sqrt(gl / (1 - r * r)), gl)), n


def limites(v: list[float]) -> tuple[float, float, int]:
    """Percentiles 2,5 y 97,5 de las réplicas que se pudieron calcular, y cuántas no."""
    v = np.asarray(v, float)
    s = v[np.isfinite(v)]
    return (*(np.quantile(s, [0.025, 0.975]) if len(s) else (np.nan, np.nan)), len(v) - len(s))


def main(carpeta: str) -> None:
    import polars as pl

    t = tabla(Path(carpeta))
    dep = t["dep"].to_numpy()
    d = {c: t[c].cast(pl.Float64).fill_null(np.nan).to_numpy() for c in [*FACTORES, *EVENTOS, "vias"]}
    nombres = np.array(sorted(set(dep)))
    rg = np.random.default_rng(SEMILLA)
    rg.shuffle(nombres)
    descubre = np.isin(dep, nombres[:len(nombres) // 2])
    i_d, i_c = np.flatnonzero(descubre), np.flatnonzero(~descubre)
    pares = [(x, y) for x in FACTORES for y in [*EVENTOS, "vias"]]
    todos = [(q, rho(d, *q, i_d, dep[i_d])) for q in pares]
    for (x, y), (r, _, n) in todos:
        if np.isnan(r):
            print(f"{x} con {y}: no evaluable (n={n})")
    pares, r_d = [q for q, v in todos if np.isfinite(v[0])], [v for _, v in todos if np.isfinite(v[0])]
    orden = np.argsort([r[1] for r in r_d])
    p = np.array([r_d[i][1] for i in orden]) * len(pares) / np.arange(1, len(pares) + 1)
    bh = np.minimum.accumulate(p[::-1])[::-1]
    elegidos = [int(i) for i, q in zip(orden, bh) if q <= Q and abs(r_d[i][0]) >= RHO_MIN]
    conf = sorted((v for v in ((i, rho(d, *pares[i], i_c, dep[i_c])) for i in elegidos) if np.isfinite(v[1][0])), key=lambda v: v[1][1])
    print(f"municipios {len(dep)}, departamentos {len(nombres)}, pruebas {len(pares)}, pasan al segundo grupo {len(elegidos)}")
    bloques = [i_c[dep[i_c] == z] for z in np.unique(dep[i_c])]
    muestras = []
    for _ in range(N_BOOT):
        sel = rg.integers(len(bloques), size=len(bloques))
        muestras.append((np.concatenate([bloques[j] for j in sel]), np.concatenate([np.full(len(bloques[j]), k) for k, j in enumerate(sel)])))
    holm = 0.0
    for k, (i, (rc, pc, nc)) in enumerate(conf):
        x, y = pares[i]
        holm = max(holm, min(1.0, pc * (len(conf) - k)))
        lo, hi, malas = limites([rho(d, x, y, *m)[0] for m in muestras])
        fila = f"{x:<12}{y:<11} descubre {r_d[i][0]:+.2f}  confirma {rc:+.2f} [{lo:+.2f}; {hi:+.2f}] n={nc} Holm={holm:.3f} " \
               f"{'SI' if holm <= Q and rc * r_d[i][0] > 0 else 'NO'}"
        if x != "pend_fuerte":
            lo, hi, malas_c = limites([rho(d, x, y, *m, "pend_fuerte")[0] for m in muestras])
            malas += malas_c
            fila += f"  | sin pendiente {rho(d, x, y, i_c, dep[i_c], 'pend_fuerte')[0]:+.2f} [{lo:+.2f}; {hi:+.2f}]"
        print(fila + (f"  | réplicas sin evaluar: {malas}" if malas else ""))


if __name__ == "__main__":
    main(sys.argv[1])
