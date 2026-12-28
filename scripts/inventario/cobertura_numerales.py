"""Matriz de cobertura de numerales NSR-10 por elemento (#473).

Cada `docs/cobertura/numerales_<elemento>.json` lista los numerales que aplican a un elemento, con número, página y una etiqueta
propia (nunca el texto de la norma), y les asigna un solo estado:

- implementado: `test` = "ruta/test_x.py::nombre"; el test debe existir y mencionar el numeral (C.21.5.1.4 o c_21_5_1_4).
- fuera_de_alcance: `razon`; si `seguridad` es true, además `declarado_en` = {archivo, texto}, y el texto debe estar en el
  archivo (los supuestos que ve el usuario).
- no_aplica: `razon` (p. ej. concreto liviano o preesfuerzo).
- pendiente: `issue` con el número del issue abierto.
- encabezado: numeral que solo titula una sección.

Uso:
    python scripts/inventario/cobertura_numerales.py              # regenera docs/cobertura/README.md
    python scripts/inventario/cobertura_numerales.py --verificar  # CI: matriz coherente y README al día
    python scripts/inventario/cobertura_numerales.py --inventario <pdf NSR-10>   # local: numerales del PDF sin clasificar
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DIR = RAIZ / "docs" / "cobertura"
README = DIR / "README.md"
ESTADOS = ("implementado", "fuera_de_alcance", "no_aplica", "pendiente", "encabezado")
PAT_NUMERAL = re.compile(r"^C\.\d+(\.\d+)+$")


def _matrices() -> list[tuple[Path, dict]]:
    return [(p, json.loads(p.read_text(encoding="utf-8"))) for p in sorted(DIR.glob("numerales_*.json"))]


def _fuente_test(ref: str) -> str | None:
    archivo, _, nombre = ref.partition("::")
    ruta = RAIZ / archivo
    if not ruta.is_file() or not nombre:
        return None
    t = ruta.read_text(encoding="utf-8")
    m = re.search(rf"^def {re.escape(nombre)}\(", t, re.M)
    if not m:
        return None
    fin = re.search(r"^(def |class |@)", t[m.end():], re.M)
    return t[m.start(): m.end() + fin.start()] if fin else t[m.start():]


def errores() -> list[str]:
    err: list[str] = []
    for ruta, doc in _matrices():
        vistos = set()
        for f in doc.get("numerales", []):
            n, e = f.get("numeral", ""), f.get("estado")
            pref = f"{ruta.name} {n}"
            if not PAT_NUMERAL.match(n):
                err.append(f"{pref}: numeral mal formado")
            if n in vistos:
                err.append(f"{pref}: repetido")
            vistos.add(n)
            if e not in ESTADOS:
                err.append(f"{pref}: estado '{e}' no válido")
            if not isinstance(f.get("pagina"), int) or not f.get("etiqueta"):
                err.append(f"{pref}: falta página o etiqueta")
            if e == "implementado":
                src = _fuente_test(f.get("test", ""))
                if src is None:
                    err.append(f"{pref}: el test {f.get('test')!r} no existe")
                elif n not in src and n.lower().replace(".", "_") not in src:
                    err.append(f"{pref}: el test {f['test']} no menciona el numeral")
            elif e in ("fuera_de_alcance", "no_aplica") and not f.get("razon"):
                err.append(f"{pref}: falta la razón")
            elif e == "pendiente" and not isinstance(f.get("issue"), int):
                err.append(f"{pref}: pendiente sin número de issue")
            if e == "fuera_de_alcance" and f.get("seguridad"):
                d = f.get("declarado_en") or {}
                arch = RAIZ / d.get("archivo", "-")
                if not arch.is_file() or not d.get("texto") or d["texto"] not in arch.read_text(encoding="utf-8"):
                    err.append(f"{pref}: con consecuencia en la seguridad y no declarado en los supuestos ({d or 'sin declarado_en'})")
                elif arch.suffix == ".json":
                    err.append(f"{pref}: la declaración debe estar en el código que ve el usuario, no en la matriz")
    return err


def readme() -> str:
    filas = ["# Cobertura de numerales NSR-10 por elemento", "",
             "Generado por `scripts/inventario/cobertura_numerales.py` (#473); no editar a mano. Cada numeral que aplica al elemento "
             "tiene un solo estado; los de consecuencia en la seguridad que no están implementados deben estar declarados en los "
             "supuestos que ve el usuario o tener un issue abierto.", "",
             "| Elemento | Numerales | Implementados | Fuera de alcance (declarados) | No aplica | Pendientes | Encabezados |",
             "|---|---|---|---|---|---|---|"]
    detalle: list[str] = []
    for ruta, doc in _matrices():
        c = Counter(f["estado"] for f in doc["numerales"])
        filas.append(f"| [{doc['elemento']}]({ruta.name}) | {len(doc['numerales'])} | {c['implementado']} | {c['fuera_de_alcance']} | "
                     f"{c['no_aplica']} | {c['pendiente']} | {c['encabezado']} |")
        pend = [f for f in doc["numerales"] if f["estado"] == "pendiente"]
        if pend:
            detalle += ["", f"## Pendientes: {doc['elemento']}", ""]
            detalle += [f"- {f['numeral']} (pág. {f['pagina']}): {f['etiqueta']} — #{f['issue']}" for f in pend]
    return "\n".join(filas + detalle) + "\n"


def inventario(pdf: str) -> None:
    import fitz  # solo en local, con el PDF oficial
    pat = re.compile(r"^(C\.\d+\.\d+(?:\.\d+)*)\s*[—–-]", re.M)
    en_pdf: dict[str, int] = {}
    for i, p in enumerate(fitz.open(pdf)):
        if i > 30:
            for m in pat.finditer(p.get_text()):
                en_pdf.setdefault(m.group(1), i + 1)
    for ruta, doc in _matrices():
        prefijos = {".".join(f["numeral"].split(".")[:3]) for f in doc["numerales"]}
        clasificados = {f["numeral"] for f in doc["numerales"]}
        faltan = sorted(n for n in en_pdf if ".".join(n.split(".")[:3]) in prefijos and n not in clasificados)
        print(f"{ruta.name}: {len(faltan)} numerales del PDF sin clasificar en sus secciones" + (f": {', '.join(faltan)}" if faltan else ""))


def main() -> int:
    if len(sys.argv) > 2 and sys.argv[1] == "--inventario":
        inventario(sys.argv[2])
        return 0
    if "--verificar" in sys.argv:
        err = errores()
        if README.read_text(encoding="utf-8") != readme() if README.exists() else True:
            err.append(f"{README.relative_to(RAIZ)} está desactualizado: ejecute scripts/inventario/cobertura_numerales.py")
        for e in err:
            print(e)
        return 1 if err else 0
    README.write_text(readme(), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
