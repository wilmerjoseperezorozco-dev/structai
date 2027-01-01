"""
PROYECTO ROUTER — DAG estructural ([cargas de piso →] diseño integral → análisis → zapata) con artefactos versionados y hash (#150).
Datos faltantes, sin solución o fuera de dominio responden 422 (regla 1 de docs/REGLAS_MOTORES_DE_CALCULO.md).
"""
# Sin "from __future__ import annotations" a propósito: ver la nota de routers/vias.py (slowapi + FastAPI).

import logging
import os
import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]

import importlib.util as _ilu
_init = ROOT / "packages" / "dag-proyecto" / "dag_proyecto" / "__init__.py"
if "dag_proyecto" not in sys.modules:
    _spec = _ilu.spec_from_file_location("dag_proyecto", _init, submodule_search_locations=[str(_init.parent)])
    _mod = _ilu.module_from_spec(_spec)
    sys.modules["dag_proyecto"] = _mod
    _spec.loader.exec_module(_mod)

from dag_proyecto import Almacen, Orquestador  # noqa: E402
from dag_proyecto.supabase_almacen import AlmacenSupabase  # noqa: E402
from dag_proyecto.motores import SolicitudProyectoEstructural, nodos_estructurales  # noqa: E402

NORMA_VERSION = "NSR-10 (Decreto 926 de 2010)"
log = logging.getLogger("proyecto")


def _cliente_supabase():
    """Cliente con clave de servicio (mismo patrón que el registro de uso en main.py); None si no hay credenciales."""
    try:
        from supabase import create_client
        return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    except Exception as e:
        log.warning(f"proyecto: sin cliente Supabase, no se persistirán artefactos: {e}")
        return None


class _FalloAlmacen(Exception):
    """El almacén no respondió; se distingue de un error de cálculo, que no se debe tapar repitiendo la cuenta (#150)."""


class _AlmacenVigilado(Almacen):
    """Traduce los errores del cliente. Un artefacto alterado (ValueError) sigue siendo un rechazo, no un fallo de conexión."""

    def __init__(self, interno: Almacen) -> None:
        super().__init__()
        self._interno = interno

    def _llamar(self, metodo: str, *args):
        try:
            return getattr(self._interno, metodo)(*args)
        except ValueError:
            raise
        except Exception as e:
            raise _FalloAlmacen(f"{type(e).__name__}: {e}") from e

    def obtener(self, id_):
        return self._llamar("obtener", id_)

    def guardar(self, a):
        return self._llamar("guardar", a)

    def marcar_obsoleto(self, id_):
        return self._llamar("marcar_obsoleto", id_)


def _ejecutar(solicitud: dict, user_id: str):
    """Corre el DAG persistiendo por usuario; si la persistencia falla se recalcula en memoria y se declara."""
    nodos = nodos_estructurales(con_cargas_piso=solicitud.get("cargas_piso") is not None)
    sb = _cliente_supabase()
    if sb is not None:
        try:
            arts = Orquestador(nodos, NORMA_VERSION, _AlmacenVigilado(AlmacenSupabase(sb, user_id))).ejecutar(solicitud)
            return arts, True
        except _FalloAlmacen as e:
            log.warning(f"proyecto: fallo de persistencia, se calcula sin guardar: {e}")
    return Orquestador(nodos, NORMA_VERSION, Almacen()).ejecutar(solicitud), False

router = APIRouter(prefix="/proyecto", tags=["Proyecto (DAG)"])


@router.get("/salud")
def salud():
    return {"estado": "ok", "motor": "DAG de proyecto", "nodos": [n.nombre for n in nodos_estructurales()]}


@router.post("/estructural", summary="[Cargas de piso →] diseño integral → análisis → zapata con artefactos versionados")
@limiter.limit("5/minute")
def endpoint_estructural(request: Request, req: SolicitudProyectoEstructural, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        arts, persistido = _ejecutar(req.model_dump(), user.id)
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"norma_version": NORMA_VERSION, "persistido": persistido,
            "artefactos": {k: a.a_dict() for k, a in arts.items()}}
