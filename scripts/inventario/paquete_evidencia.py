"""Paquetes de evidencia de los motores (#613): verifica hashes y coherencia, o los recalcula.

Uso:
  python scripts/inventario/paquete_evidencia.py --verificar          # CI: falla si algo no coincide
  python scripts/inventario/paquete_evidencia.py --actualizar RUTA    # recalcula hashes de un paquete BORRADOR o CANDIDATA

Reglas que verifica:
  1. Esquema PaqueteEvidencia (extra="forbid"); VIGENTE exige revisión humana enlazada.
  2. sha256 de código, datos, informe y configuración publicada coinciden con el repositorio. Si no coinciden en un
     paquete VIGENTE, SUSPENDIDA o RETIRADA, hace falta una versión nueva (no se reescribe la evidencia de una versión
     ya revisada).
  3. La hipótesis existe en el registro con destino MOTOR (salvo en una versión RETIRADA, que ya no es motor).
  4. sustituye / sustituido_por apuntan a paquetes existentes, sin ciclos; a lo sumo un paquete VIGENTE por motor.
Los hashes de texto se calculan con finales de línea normalizados a LF (iguales en Windows y Linux).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DIR = RAIZ / "docs" / "evidencia"
sys.path.insert(0, str(RAIZ / "packages" / "contrato-motor"))

from contrato_motor.evidencia import PaqueteEvidencia  # noqa: E402

_TEXTO = {".py", ".md", ".json", ".csv", ".txt", ".yml", ".yaml"}


def _leer(ruta: str, ref: str | None) -> bytes:
    if ref is None:
        return (RAIZ / ruta).read_bytes()
    return subprocess.run(["git", "show", f"{ref}:{ruta}"], cwd=RAIZ, capture_output=True, check=True).stdout


def _ref_disponible(ref: str) -> bool:
    return subprocess.run(["git", "cat-file", "-e", f"{ref}^{{commit}}"], cwd=RAIZ, capture_output=True).returncode == 0


def sha_archivo(ruta: str, ref: str | None = None) -> str:
    p = RAIZ / ruta
    b = _leer(ruta, ref)
    if p.suffix.lower() in _TEXTO:
        b = b.replace(b"\r\n", b"\n")
    return hashlib.sha256(b).hexdigest()


def _canonico(v):
    if isinstance(v, dict):
        return {str(k): _canonico(x) for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))}
    if isinstance(v, (list, tuple)):
        return [_canonico(x) for x in v]
    if isinstance(v, float):
        return repr(v)
    return v


def _cargar_modulo(archivo: Path):
    """Carga el archivo como submódulo de su carpeta (admite imports relativos como `from .spt import`)."""
    paquete = "_evid_" + hashlib.md5(str(archivo.parent).encode()).hexdigest()[:8]
    if paquete not in sys.modules:
        spec = importlib.util.spec_from_file_location(paquete, archivo.parent / "__init__.py",
                                                      submodule_search_locations=[str(archivo.parent)])
        mod = importlib.util.module_from_spec(spec)
        sys.modules[paquete] = mod
        if (archivo.parent / "__init__.py").exists():
            spec.loader.exec_module(mod)
    nombre = f"{paquete}.{archivo.stem}"
    if nombre in sys.modules:
        return sys.modules[nombre]
    spec = importlib.util.spec_from_file_location(nombre, archivo)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = mod
    spec.loader.exec_module(mod)
    return mod


def sha_config(objeto: str) -> str:
    ruta, atributo = objeto.split(":")
    valor = getattr(_cargar_modulo(RAIZ / ruta), atributo)
    return hashlib.sha256(json.dumps(_canonico(valor), ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def paquetes() -> dict[Path, PaqueteEvidencia]:
    return {p: PaqueteEvidencia(**json.loads(p.read_text(encoding="utf-8"))) for p in sorted(DIR.rglob("*.json"))}


def _clave(p: PaqueteEvidencia) -> str:
    return f"{p.motor}@{p.version}"


def errores_de_hash(p: PaqueteEvidencia) -> list[str]:
    if p.git_ref:                                     # evidencia congelada en un commit (versiones retiradas)
        if not _ref_disponible(p.git_ref):
            return []                                 # clon superficial (CI): se verifica en local con el historial
        errs = []
        for a in [*p.codigo, *p.datos, p.evaluacion.informe]:
            try:
                if sha_archivo(a.ruta, p.git_ref) != a.sha256:
                    errs.append(f"cambió {a.ruta} en {p.git_ref}")
            except subprocess.CalledProcessError:
                errs.append(f"no existe {a.ruta} en {p.git_ref}")
        return errs
    errs = []
    for a in [*p.codigo, *p.datos, p.evaluacion.informe]:
        if not (RAIZ / a.ruta).exists():
            errs.append(f"no existe {a.ruta}")
        elif sha_archivo(a.ruta) != a.sha256:
            errs.append(f"cambió {a.ruta}")
    for c in p.config:
        try:
            if sha_config(c.objeto) != c.sha256:
                errs.append(f"cambió la configuración publicada {c.objeto}")
        except Exception as e:  # noqa: BLE001 — se reporta como error de verificación
            errs.append(f"no se pudo leer {c.objeto}: {e}")
    return errs


def motor_coincide(motor_paquete: str, motor_hipotesis: str | None) -> bool:
    """«motor-licuacion/spt» y «packages/motor-licuacion/src/…» son del mismo paquete."""
    return f"packages/{motor_paquete.split('/')[0]}/" in f"{motor_hipotesis or ''}/"


def verificar() -> list[str]:
    registro = {h["id"]: h for h in json.loads((RAIZ / "docs/hipotesis/registro_hipotesis.json").read_text(encoding="utf-8"))["hipotesis"]}
    todos = paquetes()
    por_clave = {_clave(p): p for p in todos.values()}
    errs: list[str] = []
    rutas: dict[str, Path] = {}
    for ruta, p in todos.items():                             # una clave repetida ocultaría un paquete en el índice (#613)
        if _clave(p) in rutas:
            errs.append(f"{_clave(p)} está en dos archivos: {rutas[_clave(p)].name} y {ruta.relative_to(RAIZ).as_posix()}")
        rutas.setdefault(_clave(p), ruta)
    vigentes: dict[str, str] = {}
    for ruta, p in todos.items():
        rel = ruta.relative_to(RAIZ).as_posix()
        for e in errores_de_hash(p):
            accion = ("versión nueva necesaria: la evidencia de una versión revisada no se reescribe"
                      if p.estado in ("VIGENTE", "SUSPENDIDA", "RETIRADA") else "recalcula con --actualizar")
            errs.append(f"{rel}: {e} ({accion})")
        h = registro.get(p.hipotesis)
        if h is None:
            errs.append(f"{rel}: la hipótesis {p.hipotesis} no está en el registro")
        elif h.get("destino") != "MOTOR" and p.estado != "RETIRADA":        # una versión retirada ya no es motor
            errs.append(f"{rel}: la hipótesis {p.hipotesis} no tiene destino MOTOR")
        elif p.estado != "RETIRADA" and not motor_coincide(p.motor, h.get("motor")):
            errs.append(f"{rel}: la hipótesis {p.hipotesis} es de {h.get('motor')}, no de {p.motor}")
        for campo in ("sustituye", "sustituido_por"):
            ref = getattr(p, campo)
            if ref and ref not in por_clave:
                errs.append(f"{rel}: {campo} apunta a {ref}, que no tiene paquete")
        if p.sustituido_por and p.estado == "VIGENTE":
            errs.append(f"{rel}: un paquete sustituido no puede seguir VIGENTE")
        if p.estado == "VIGENTE":
            if p.motor in vigentes:
                errs.append(f"{rel}: hay dos versiones VIGENTES de {p.motor} ({vigentes[p.motor]})")
            vigentes[p.motor] = p.version
    for p in todos.values():                                  # ciclos en la cadena de sustitución
        visto, k = set(), _clave(p)
        while k and k in por_clave:
            if k in visto:
                errs.append(f"ciclo de sustitución en {k}")
                break
            visto.add(k)
            k = por_clave[k].sustituido_por
    return errs


def actualizar(ruta: Path, forzar_congelado: bool = False) -> None:
    d = json.loads(ruta.read_text(encoding="utf-8"))
    if d["estado"] not in ("BORRADOR", "CANDIDATA") and not forzar_congelado:
        sys.exit(f"{ruta}: estado {d['estado']}: no se recalculan hashes de una versión revisada; crea una versión nueva")
    ref = d.get("git_ref")
    for a in [*d["codigo"], *d.get("datos", []), d["evaluacion"]["informe"]]:
        a["sha256"] = sha_archivo(a["ruta"], ref)
    if ref and d.get("config"):
        sys.exit("un paquete congelado en git_ref no publica config (no se puede importar un commit viejo)")
    for c in d.get("config", []):
        c["sha256"] = sha_config(c["objeto"])
    PaqueteEvidencia(**d)
    ruta.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"actualizado {ruta.relative_to(RAIZ).as_posix()}")


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--verificar", action="store_true")
    g.add_argument("--actualizar", type=Path)
    ap.add_argument("--congelar", action="store_true",
                    help="solo al CREAR un paquete RETIRADA: calcula sus hashes en git_ref (nunca para reescribir uno existente)")
    a = ap.parse_args()
    if a.actualizar:
        actualizar(a.actualizar.resolve(), forzar_congelado=a.congelar)
        return
    errs = verificar()
    for e in errs:
        print("ERROR:", e)
    n = len(paquetes())
    print(f"{n} paquetes de evidencia; {len(errs)} errores")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
