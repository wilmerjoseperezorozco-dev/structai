"""
Cupos mensuales del plan Gratis (APU y chat), reservados de forma atómica en Postgres (reservar_cupo /
liberar_cupo, migración 20261214120000_cupos_mensuales_atomicos.sql). No golpea Supabase real: mockea main._uso_sb
con la forma de respuesta de supabase-py (.data en maybe_single y en rpc).

Antes se contaban las filas del mes, se calculaba y se registraba al final, así que dos peticiones simultáneas
gastaban el mismo saldo. Aquí se comprueba el contrato de la API con la función: qué pide, qué hace con lo otorgado
y cuándo devuelve lo reservado.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret-solo-para-pytest-no-es-real")
API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))

import main as main_module  # noqa: E402


def _mock_uso_sb(plan: str, otorgado: int | None = 1) -> MagicMock:
    """Perfil con `plan`; la RPC reservar_cupo devuelve `otorgado` unidades."""
    mock = MagicMock()
    perfil = MagicMock()
    perfil.data = {"plan": plan}
    mock.table.return_value.select.return_value.eq.return_value.maybe_single.return_value.execute.return_value = perfil
    respuesta_rpc = MagicMock()
    respuesta_rpc.data = otorgado
    mock.rpc.return_value.execute.return_value = respuesta_rpc
    return mock


def _llamadas_rpc(mock: MagicMock, nombre: str) -> list[dict]:
    return [c.args[1] for c in mock.rpc.call_args_list if c.args[0] == nombre]


def test_free_con_cupo_reserva_una_unidad_con_el_limite_del_plan():
    sb = _mock_uso_sb("free", 1)
    with patch.object(main_module, "_uso_sb", sb):
        assert main_module.verificar_limite_apu_mes("user-1") is True
    (args,) = _llamadas_rpc(sb, "reservar_cupo")
    assert args == {"p_user": "user-1", "p_recurso": "apu", "p_limite": main_module.LIMITE_APU_MES_FREE, "p_cantidad": 1}


def test_free_sin_cupo_bloquea_con_402():
    with patch.object(main_module, "_uso_sb", _mock_uso_sb("free", 0)):
        with pytest.raises(HTTPException) as exc_info:
            main_module.verificar_limite_apu_mes("user-2")
    assert exc_info.value.status_code == 402


def test_chat_usa_su_propio_recurso_y_limite():
    sb = _mock_uso_sb("free", 0)
    with patch.object(main_module, "_uso_sb", sb):
        with pytest.raises(HTTPException) as exc_info:
            main_module.verificar_limite_chat_mes("user-3")
    assert exc_info.value.status_code == 402
    (args,) = _llamadas_rpc(sb, "reservar_cupo")
    assert args["p_recurso"] == "chat" and args["p_limite"] == main_module.LIMITE_CHAT_MES_FREE


def test_pro_no_reserva_ni_bloquea():
    sb = _mock_uso_sb("pro")
    with patch.object(main_module, "_uso_sb", sb):
        assert main_module.verificar_limite_apu_mes("user-4") is False
    assert _llamadas_rpc(sb, "reservar_cupo") == []


def test_sin_uso_sb_disponible_no_bloquea_fail_open():
    with patch.object(main_module, "_uso_sb", None):
        assert main_module.verificar_limite_apu_mes("user-5") is False


def _supabase_caido():
    sb = _mock_uso_sb("free")
    sb.rpc.side_effect = RuntimeError("Supabase caído")
    return sb


def test_si_la_rpc_falla_los_calculos_siguen():
    with patch.object(main_module, "_uso_sb", _supabase_caido()):
        assert main_module.verificar_limite_apu_mes("user-6") is False


@pytest.mark.parametrize("cliente", [None, "caido"])
def test_sin_contador_el_chat_se_pausa_con_503(cliente):
    """#1378: el chat paga por token; sin poder contar no se responde."""
    with patch.object(main_module, "_uso_sb", None if cliente is None else _supabase_caido()):
        with pytest.raises(HTTPException) as exc_info:
            main_module.verificar_limite_chat_mes("user-6")
    assert exc_info.value.status_code == 503 and "cálculos siguen" in exc_info.value.detail


def test_lote_pide_todas_las_filas_y_devuelve_las_no_calculadas():
    sb = _mock_uso_sb("free", 3)
    with patch.object(main_module, "_uso_sb", sb):
        assert main_module.reservar_cupo("user-7", "apu", 10) == 3
        main_module.liberar_cupo("user-7", "apu", 3 - 1)
    assert _llamadas_rpc(sb, "reservar_cupo")[0]["p_cantidad"] == 10
    assert _llamadas_rpc(sb, "liberar_cupo") == [{"p_user": "user-7", "p_recurso": "apu", "p_cantidad": 2}]


def test_devolver_cupo_solo_libera_si_hubo_reserva():
    sb = _mock_uso_sb("free")
    with patch.object(main_module, "_uso_sb", sb):
        main_module._devolver_cupo(False, "user-8", "chat")
        main_module._devolver_cupo(True, "user-8", "chat")
    assert _llamadas_rpc(sb, "liberar_cupo") == [{"p_user": "user-8", "p_recurso": "chat", "p_cantidad": 1}]
