"""#603: catálogo de eventos de movimiento en masa del Caribe (pares municipio-día) para el rescate del umbral de lluvia.

Preregistro: comentario 7529936360 de #603 (2026-12-08).

- Calibración:
  - DesInventar Colombia, evento «Deslizamiento», 1998–2017;
  - UNGRD «MOVIMIENTO», 2019–2022.
- Held-out: UNGRD 2023–2024.
- Andina (control secundario): UNGRD 2019–2024, con la misma partición.

Uso (el zip es una descarga no confiable: se lee solo como texto, con `python -I`):
    python -I scripts/satelite/rescate_603_eventos.py RUTA/DI_export_col.zip
Salida: scripts/satelite/rescate_603_eventos.csv
Columnas: catalogo, region, conjunto, codigo_municipio, fecha. No hay víctimas, nombres ni descripciones.
"""
from __future__ import annotations

import csv
import re
import sys
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DESTINO = AQUI / "rescate_603_eventos.csv"
CARIBE = {"08", "13", "20", "23", "44", "47", "70"}
ANDINA = {"05", "11", "15", "17", "25", "41", "54", "63", "66", "68", "73"}   # mismas de umbrales_lluvia_movimientos.py
_FICHA = re.compile(rb"<TR><serial>[^<]*</serial>\s*<level0>(\d*)</level0>\s*<level1>(\d*)</level1>.*?<evento>([^<]*)</evento>"
                    rb".*?<fechano>(\d*)</fechano>\s*<fechames>(\d*)</fechames>\s*<fechadia>(\d*)</fechadia>", re.S)


def desinventar(zip_path: str) -> set[tuple[str, str]]:
    """Pares (municipio DIVIPOLA de 5 dígitos, fecha ISO) del Caribe, 1998–2017.

    El XML declara UTF-8 pero viene en Latin-1, así que se lee con expresiones regulares y no con un parser estricto.
    """
    out, buf = set(), b""
    with zipfile.ZipFile(zip_path) as z, z.open("DI_export_col.xml") as f:
        while True:
            ch = f.read(8_000_000)
            buf += ch
            k = buf.rfind(b"</TR>")
            parte, buf = (buf[:k + 5], buf[k + 5:]) if k >= 0 else (b"", buf)
            for m in _FICHA.finditer(parte):
                l0, l1, ev, a, me, d = (x.decode("latin-1") for x in m.groups())
                if not ev.lower().startswith("deslizamiento") or l0.zfill(2) not in CARIBE:
                    continue
                if not (a and me and d) or me == "0" or d == "0" or not 1998 <= int(a) <= 2017:
                    continue
                out.add((l1.zfill(5), f"{int(a):04d}-{int(me):02d}-{int(d):02d}"))
            if not ch:
                return out


def ungrd() -> list[tuple[str, str]]:
    """Pares (municipio, fecha) de UNGRD, de la tabla pública `ungrd_emergencias` (solo lectura)."""
    sys.path.insert(0, str(AQUI))
    import _datos_caribe as dc  # noqa: E402  (cliente de solo lectura del repo)
    sb, filas, ini = dc._sb(), [], 0
    while True:
        p = sb.table("ungrd_emergencias").select("fecha,codigo_municipio").ilike("evento", "%MOVIMIENTO%") \
            .range(ini, ini + 999).execute().data or []
        filas += p
        if len(p) < 1000:
            break
        ini += 1000
    return sorted({(str(f["codigo_municipio"]).zfill(5), str(f["fecha"])[:10]) for f in filas if f["fecha"]})


def main() -> None:
    di = desinventar(sys.argv[1])
    filas = [("desinventar", "Caribe", "calibracion", m, f) for m, f in sorted(di)]
    for m, f in ungrd():
        reg = "Caribe" if m[:2] in CARIBE else ("Andina" if m[:2] in ANDINA else None)
        if reg and "2019" <= f[:4] <= "2024":
            filas.append(("ungrd", reg, "calibracion" if f[:4] <= "2022" else "heldout", m, f))
    with DESTINO.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["catalogo", "region", "conjunto", "codigo_municipio", "fecha"])
        w.writerows(filas)
    from collections import Counter
    print(Counter((c, r, k) for c, r, k, _, _ in filas))


if __name__ == "__main__":
    main()
