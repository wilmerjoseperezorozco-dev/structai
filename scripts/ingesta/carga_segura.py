"""Lo común de los cargadores de `scripts/ingesta/` (#1380): raíz del repositorio, simulación por defecto y reemplazo seguro.

Por qué existe. Al mover los cargadores a `scripts/ingesta/<dominio>/`, 31 quedaron calculando la raíz con un número fijo de
padres y apuntando a `scripts/ingesta/packages/…`. Corregir solo la ruta los habría vuelto a armar tal como estaban: borraban lo
anterior ANTES de insertar, sin comparar qué quitaban, y si faltaba un archivo fuente borraban esa norma sin reponerla.

Reglas que impone `reemplazar`:
  1. Sin `--escribir` no se escribe nada: solo se lee y se muestra el plan.
  2. Se revisan todas las normas antes de tocar la primera. Una norma esperada sin filas nuevas detiene la carga.
  3. No se quitan filas de otra norma ni filas vinculadas al registro que las nuevas no conserven.
  4. Quedar con menos filas que antes exige `--permitir-reduccion`.
  5. Primero se inserta y solo después se borran, por id, las filas viejas: un fallo a mitad no deja la norma vacía.
"""
from __future__ import annotations

import argparse
import os
from collections import defaultdict
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional

MARCADORES = ("apps/api/main.py", "packages/structai")
MODELO = "paraphrase-multilingual-MiniLM-L12-v2"
ETIQUETA = {"motor_chunks": "norma_ref", "ntc_chunks": "norma", "nsr10_chunks": "capitulo"}
TABLAS_CON_ID_PROPIO = {"nsr10_chunks"}         # el id lo pone el cargador (upsert); en las demás lo genera la base
PAGINA, LOTE, LOTE_BORRADO = 1000, 50, 200


class CargaRechazada(RuntimeError):
    """El reemplazo quitaría algo que no corresponde; no se escribió nada."""


def raiz_repo(desde: str) -> Path:
    """Primera carpeta hacia arriba que contiene los marcadores del repositorio, sin contar niveles."""
    for carpeta in Path(desde).resolve().parents:
        if all((carpeta / m).exists() for m in MARCADORES):
            return carpeta
    raise RuntimeError(f"No se encontró la raíz del repositorio desde {desde} (se buscó {', '.join(MARCADORES)})")


def exigir_fuentes(rutas: Iterable[Path]) -> None:
    faltan = [str(r) for r in rutas if not r.exists()]
    if faltan:
        raise SystemExit("Faltan archivos fuente (no viajan con el repositorio); no se toca nada:\n  " + "\n  ".join(faltan))


def argumentos(descripcion: str, argv: Optional[List[str]] = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=descripcion)
    ap.add_argument("--escribir", action="store_true", help="escribe en Supabase; sin esto solo muestra el plan")
    ap.add_argument("--permitir-reduccion", action="store_true", help="acepta que la norma quede con menos filas que hoy")
    return ap.parse_args(argv)


def conectar():
    from supabase import create_client
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])


def titulo_y_contenido(fila: dict) -> str:
    return f"{fila['titulo']}. {fila['contenido']}"


def _vectorizar(textos: List[str]) -> List[List[float]]:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from sentence_transformers import SentenceTransformer
    modelo = SentenceTransformer(MODELO)
    return [v.tolist() for v in modelo.encode(textos, normalize_embeddings=True, show_progress_bar=True, batch_size=64)]


def _existentes(sb, tabla: str, columna: str, valor) -> List[dict]:
    filas: List[dict] = []
    while True:
        r = (sb.table(tabla).select(f"id,norma_id,{ETIQUETA[tabla]}").eq(columna, valor).order("id")
             .range(len(filas), len(filas) + PAGINA - 1).execute().data)
        filas += r
        if not r:
            return filas


def _ids_ajenos(sb, tabla: str, columna: str, filas: List[dict], esperados: List[object]) -> List[str]:
    """Ids entrantes repetidos o que hoy son de otra norma: el upsert los sobrescribiría (#1380)."""
    ids = [f["id"] for f in filas]
    p = [f"{len(ids) - len(set(ids))} ids repetidos en las filas nuevas"] if len(set(ids)) != len(ids) else []
    ajenos = []
    for i in range(0, len(ids), LOTE_BORRADO):
        r = sb.table(tabla).select(f"id,{columna}").in_("id", ids[i:i + LOTE_BORRADO]).execute().data
        ajenos += [f["id"] for f in r if f.get(columna) not in esperados]
    return p + ([f"sobrescribiría {len(ajenos)} filas de otra norma: {sorted(map(str, ajenos))[:5]}"] if ajenos else [])


def _problemas(etiqueta: str, viejas: List[dict], nuevas: List[dict], permitir_reduccion: bool) -> List[str]:
    p = []
    ajenas = {f[etiqueta] for f in viejas} - {f[etiqueta] for f in nuevas}
    if ajenas:
        p.append(f"quitaría filas de otra norma: {sorted(map(str, ajenas))[:5]}")
    vinculos = {f.get("norma_id") for f in viejas} - {None} - {f.get("norma_id") for f in nuevas}
    if vinculos:
        n = sum(f.get("norma_id") in vinculos for f in viejas)
        p.append(f"quitaría {n} filas vinculadas al registro de normas que las nuevas no conservan")
    if len(nuevas) < len(viejas) and not permitir_reduccion:
        p.append(f"quedarían {len(nuevas)} filas donde hoy hay {len(viejas)} (si es correcto: --permitir-reduccion)")
    return p


def reemplazar(sb, tabla: str, columna: str, filas: List[dict], args: argparse.Namespace, *, esperados: Iterable,
               texto: Callable[[dict], str] = titulo_y_contenido,
               vectorizar: Callable[[List[str]], List[List[float]]] = _vectorizar) -> bool:
    """Reemplaza en `tabla` las filas cuyo `columna` esté en `esperados`. True si escribió; False si solo simuló."""
    grupos: Dict[object, List[dict]] = defaultdict(list)
    for f in filas:
        grupos[f[columna]].append(f)
    esperados = list(dict.fromkeys(esperados))
    if not esperados:
        raise CargaRechazada("no hay ninguna norma que cargar")
    problemas = [f"{v}: ninguna fila nueva; se borraría sin reponer" for v in esperados if v not in grupos]
    problemas += [f"{v}: hay filas nuevas de una norma que no se declaró" for v in grupos if v not in esperados]
    viejas: Dict[object, List[dict]] = {}
    for v in (v for v in esperados if v in grupos):
        viejas[v] = _existentes(sb, tabla, columna, v)
        print(f"  {tabla} · {columna}={v}: hoy {len(viejas[v])} filas, nuevas {len(grupos[v])}")
        problemas += [f"{v}: {p}" for p in _problemas(ETIQUETA[tabla], viejas[v], grupos[v], args.permitir_reduccion)]
    propio = tabla in TABLAS_CON_ID_PROPIO
    if propio:
        problemas += _ids_ajenos(sb, tabla, columna, filas, esperados)
    if problemas:
        raise CargaRechazada("No se escribió nada:\n  " + "\n  ".join(problemas))
    if not args.escribir:
        print("[simulación] no se escribió nada; para cargar, repita con --escribir")
        return False

    for f, vector in zip(filas, vectorizar([texto(f) for f in filas]), strict=True):
        f["embedding"] = vector
    ids_nuevos: List[object] = []
    try:
        for i in range(0, len(filas), LOTE):
            lote, t = filas[i:i + LOTE], sb.table(tabla)
            r = (t.upsert(lote, on_conflict="id") if propio else t.insert(lote)).execute()
            ids_nuevos += [x["id"] for x in r.data]
        if len(set(ids_nuevos)) != len(filas):
            raise RuntimeError(f"la base confirmó {len(set(ids_nuevos))} filas de {len(filas)}")
    except Exception:
        if not propio:                          # con id propio pudo sobrescribir filas viejas: no se borra nada, se repite la carga
            _borrar(sb, tabla, ids_nuevos)
        print("La inserción falló: las filas anteriores no se borraron. Si se perdió la respuesta de un lote, la base pudo guardarlo: "
              "vuelva a simular y compare «hoy N filas» con lo que había antes de cargar.")
        raise
    nuevos = set(ids_nuevos)
    sobrantes = [f["id"] for v in viejas.values() for f in v if f["id"] not in nuevos]
    _borrar(sb, tabla, sobrantes)
    print(f"OK: {len(filas)} filas cargadas en {tabla}; {len(sobrantes)} anteriores retiradas")
    return True


def _borrar(sb, tabla: str, ids: List[object]) -> None:
    for i in range(0, len(ids), LOTE_BORRADO):
        sb.table(tabla).delete().in_("id", ids[i:i + LOTE_BORRADO]).execute()
