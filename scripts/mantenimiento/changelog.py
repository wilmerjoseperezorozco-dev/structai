"""Apoyo para CHANGELOG.md y releases: borrador desde los commits, notas por versión y verificación previa a publicar.

No inventa el contenido del changelog: el borrador agrupa los asuntos de los commits por tipo (`feat`, `fix`, …) para que una persona
lo redacte como lo hace CHANGELOG.md (periodo, agregado, corregido, limitaciones). Lo que sí verifica de forma mecánica es la
coherencia al publicar: la versión del tag, la sección del CHANGELOG y `API_VERSION` de la API.

Uso:
    python scripts/mantenimiento/changelog.py --borrador [--desde REF]        # imprime un borrador agrupado por tipo
    python scripts/mantenimiento/changelog.py --notas 1.16.0                  # imprime la sección de esa versión
    python scripts/mantenimiento/changelog.py --verificar-release v1.16.0     # falla si tag, CHANGELOG, API_VERSION, CITATION.cff y .zenodo.json no coinciden
    python scripts/mantenimiento/changelog.py --siguiente                     # sugiere la siguiente versión según los commits
    python scripts/mantenimiento/changelog.py --fijar-version 1.17.0          # escribe la versión en API_VERSION, CITATION.cff y .zenodo.json
Sin --desde, el borrador y la sugerencia parten del último tag vX.Y.Z.

Fuente única de versión (#360): `API_VERSION` en apps/api/main.py. CITATION.cff se escribe desde ella con --fijar-version y
--verificar-release falla si no coinciden. Los package.json de los workspaces no se versionan con el monorepo.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

RAIZ = Path(__file__).resolve().parents[2]
CHANGELOG = RAIZ / "CHANGELOG.md"
MAIN = RAIZ / "apps" / "api" / "main.py"
CITATION = RAIZ / "CITATION.cff"
ZENODO = RAIZ / ".zenodo.json"
_TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
_ASUNTO = re.compile(r"^(?P<tipo>[a-z]+)(?:\((?P<scope>[^)]+)\))?(?P<rompe>!)?:\s*(?P<desc>.+)$")
_TIPOS = {"feat": "Agregado", "fix": "Corregido", "perf": "Cambiado", "refactor": "Cambiado", "revert": "Cambiado",
          "research": "Investigación", "eval": "Investigación", "datos": "Datos",
          "docs": "Documentación", "test": "Mantenimiento", "chore": "Mantenimiento", "ci": "Mantenimiento",
          "build": "Mantenimiento", "deps": "Mantenimiento", "style": "Mantenimiento"}
TIPOS_VALIDOS = tuple(_TIPOS)  # los que acepta el título de un PR (titulo_pr.py)
_ORDEN = ["Agregado", "Corregido", "Cambiado", "Investigación", "Datos", "Documentación", "Mantenimiento",
          "Sin clasificar"]


def clasificar(asunto: str) -> Tuple[str, str]:
    """(sección, descripción) a partir del asunto de un commit convencional; lo demás va a «Sin clasificar»."""
    m = _ASUNTO.match(asunto.strip())
    if not m or m["tipo"] not in _TIPOS:
        return "Sin clasificar", asunto.strip()
    desc = m["desc"].strip()
    if m["scope"]:
        desc = f"`{m['scope']}`: {desc}"
    return _TIPOS[m["tipo"]], desc


def agrupar(commits: List[Tuple[str, str]]) -> Dict[str, List[str]]:
    grupos: Dict[str, List[str]] = {}
    for corto, asunto in commits:
        if asunto.startswith("Merge "):
            continue
        seccion, desc = clasificar(asunto)
        grupos.setdefault(seccion, []).append(f"{desc} ({corto})")
    return {k: grupos[k] for k in _ORDEN if k in grupos}


def renderizar_borrador(grupos: Dict[str, List[str]], desde: str) -> str:
    lineas = [f"## [Sin publicar]", "", f"<!-- Borrador generado desde {desde}: redactar a mano antes de publicar (periodo, limitaciones). -->", ""]
    for seccion, items in grupos.items():
        lineas += [f"### {seccion}"] + [f"- {i}" for i in items] + [""]
    return "\n".join(lineas)


def seccion(texto: str, version: str) -> Optional[Tuple[str, str]]:
    """(título, cuerpo) de la sección «## [version] — título» del changelog, o None si no existe."""
    m = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n", texto, re.M)
    if not m:
        return None
    resto = texto[m.end():]
    fin = re.search(r"^## \[", resto, re.M)
    cuerpo = (resto[:fin.start()] if fin else resto).strip()
    return m.group(0).strip(), cuerpo


def siguiente_version(actual: str, asuntos: List[str]) -> Optional[str]:
    """SemVer desde los commits convencionales: `!` o «BREAKING CHANGE» sube X, un `feat` sube Y, lo demás sube Z.

    Es una sugerencia: docs/VERSIONES.md reserva X para una ruptura real, y una persona decide. None si no hay commits."""
    if not asuntos:
        return None
    x, y, z = (int(n) for n in actual.lstrip("v").split("."))
    tipos = [_ASUNTO.match(a.strip()) for a in asuntos]
    if any(m and m["rompe"] for m in tipos) or any("BREAKING CHANGE" in a for a in asuntos):
        return f"{x + 1}.0.0"
    if any(m and m["tipo"] == "feat" for m in tipos):
        return f"{x}.{y + 1}.0"
    return f"{x}.{y}.{z + 1}"


def version_citation(texto_cff: str) -> Optional[str]:
    m = re.search(r'^version:\s*"?([^"\n]+?)"?\s*$', texto_cff, re.M)
    return m.group(1) if m else None


def fijar_version(version: str, fecha: str, texto_main: str, texto_cff: str) -> Tuple[str, str]:
    """(main.py, CITATION.cff) con la versión nueva; CITATION.cff lleva además la fecha de publicación."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"«{version}» no tiene la forma X.Y.Z")
    main, n = re.subn(r'^API_VERSION\s*=\s*"[^"]+"', f'API_VERSION = "{version}"', texto_main, count=1, flags=re.M)
    if n != 1:
        raise ValueError("apps/api/main.py no tiene API_VERSION")
    cff, n1 = re.subn(r'^version:.*$', f'version: "{version}"', texto_cff, count=1, flags=re.M)
    cff, n2 = re.subn(r'^date-released:.*$', f'date-released: "{fecha}"', cff, count=1, flags=re.M)
    if n1 != 1 or n2 != 1:
        raise ValueError("CITATION.cff no tiene version y date-released")
    return main, cff


def version_zenodo(texto_zenodo: str) -> Optional[str]:
    m = re.search(r'^\s*"version":\s*"([^"]+)"', texto_zenodo, re.M)
    return m.group(1) if m else None


def fijar_version_zenodo(version: str, texto_zenodo: str) -> str:
    """.zenodo.json con la versión nueva. Zenodo toma de aquí la versión del archivo; estuvo fija en «0.1.0» de julio a diciembre de 2026."""
    nuevo, n = re.subn(r'^(\s*"version":\s*)"[^"]+"', rf'\g<1>"{version}"', texto_zenodo, count=1, flags=re.M)
    if n != 1:
        raise ValueError(".zenodo.json no tiene el campo version")
    return nuevo


def version_api(texto_main: str) -> Optional[str]:
    m = re.search(r'^API_VERSION\s*=\s*"([^"]+)"', texto_main, re.M)
    return m.group(1) if m else None


def verificar_release(tag: str, texto_changelog: str, texto_main: str, texto_cff: Optional[str] = None,
                      texto_zenodo: Optional[str] = None) -> List[str]:
    """Problemas que impiden publicar; lista vacía si tag, CHANGELOG, API_VERSION y CITATION.cff coinciden."""
    m = _TAG.match(tag)
    if not m:
        return [f"el tag «{tag}» no tiene la forma vX.Y.Z"]
    version = ".".join(m.groups())
    problemas = []
    sec = seccion(texto_changelog, version)
    if sec is None:
        problemas.append(f"CHANGELOG.md no tiene la sección «## [{version}]»")
    elif len(sec[1]) < 40:
        problemas.append(f"la sección [{version}] del CHANGELOG está vacía o casi vacía")
    api = version_api(texto_main)
    if api != version:
        problemas.append(f"API_VERSION es «{api}» y el tag es {version}: actualizar apps/api/main.py")
    if texto_cff is not None and version_citation(texto_cff) != version:
        problemas.append(f"CITATION.cff dice «{version_citation(texto_cff)}» y el tag es {version}: "
                         f"corre `changelog.py --fijar-version {version}`")
    if texto_zenodo is not None and version_zenodo(texto_zenodo) != version:
        problemas.append(f".zenodo.json dice «{version_zenodo(texto_zenodo)}» y el tag es {version}: "
                         f"corre `changelog.py --fijar-version {version}`")
    return problemas


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, check=True, encoding="utf-8").stdout


def ultimo_tag() -> str:
    tags = [t for t in _git("tag", "--sort=-v:refname", "--merged", "HEAD").split() if _TAG.match(t)]
    if not tags:
        raise SystemExit("no hay ningún tag vX.Y.Z alcanzable desde HEAD; indique --desde")
    return tags[0]


def commits_desde(ref: str) -> List[Tuple[str, str]]:
    salida = _git("log", f"{ref}..HEAD", "--no-merges", "--format=%h%x1f%s")
    return [tuple(l.split("\x1f", 1)) for l in salida.splitlines() if "\x1f" in l]  # type: ignore[misc]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--borrador", action="store_true")
    g.add_argument("--notas", metavar="X.Y.Z")
    g.add_argument("--verificar-release", metavar="vX.Y.Z")
    g.add_argument("--siguiente", action="store_true")
    g.add_argument("--fijar-version", metavar="X.Y.Z")
    ap.add_argument("--desde", help="commit o tag de partida del borrador")
    ap.add_argument("--fecha", help="fecha de publicación para CITATION.cff (AAAA-MM-DD; por defecto, hoy)")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    texto = CHANGELOG.read_text(encoding="utf-8")
    if args.borrador:
        desde = args.desde or ultimo_tag()
        print(renderizar_borrador(agrupar(commits_desde(desde)), desde))
        return 0
    if args.siguiente:
        desde = args.desde or ultimo_tag()
        sig = siguiente_version(desde, [a for _, a in commits_desde(desde) if not a.startswith("Merge ")])
        print(sig or f"sin commits desde {desde}")
        return 0
    if args.fijar_version:
        import datetime as _dt
        fecha = args.fecha or _dt.date.today().isoformat()
        main_n, cff_n = fijar_version(args.fijar_version, fecha, MAIN.read_text(encoding="utf-8"),
                                      CITATION.read_text(encoding="utf-8"))
        MAIN.write_text(main_n, encoding="utf-8", newline="\n")
        CITATION.write_text(cff_n, encoding="utf-8", newline="\n")
        if ZENODO.exists():
            ZENODO.write_text(fijar_version_zenodo(args.fijar_version, ZENODO.read_text(encoding="utf-8")),
                              encoding="utf-8", newline="\n")
        print(f"API_VERSION, CITATION.cff y .zenodo.json en {args.fijar_version} ({fecha})")
        return 0
    if args.notas:
        sec = seccion(texto, args.notas)
        if sec is None:
            print(f"CHANGELOG.md no tiene la sección [{args.notas}]", file=sys.stderr)
            return 1
        print(sec[1])
        return 0
    problemas = verificar_release(args.verificar_release, texto, MAIN.read_text(encoding="utf-8"),
                                  CITATION.read_text(encoding="utf-8"),
                                  ZENODO.read_text(encoding="utf-8") if ZENODO.exists() else None)
    for p in problemas:
        print("X " + p, file=sys.stderr)
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
