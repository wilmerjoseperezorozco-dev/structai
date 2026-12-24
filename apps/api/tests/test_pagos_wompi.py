"""Pagos con Wompi (#210): firmas contra los ejemplos oficiales, avisos falsos, y vencimiento del plan. Sin red: el cliente de
Supabase es un doble. La función SQL se prueba aparte, en infra/supabase/pruebas/pagos_wompi.sql."""
import copy
import hashlib
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret-solo-para-pytest-no-es-real")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
from auth import AuthenticatedUser  # noqa: E402
import pagos  # noqa: E402

RAIZ = Path(__file__).resolve().parents[3]
LLAVES = {"WOMPI_LLAVE_PUBLICA": "pub_test_x", "WOMPI_LLAVE_PRIVADA": "prv_test_x",
          "WOMPI_SECRETO_INTEGRIDAD": "test_integrity_x", "WOMPI_SECRETO_EVENTOS": "test_events_x"}
cliente = TestClient(main.app)


@pytest.fixture
def llaves(monkeypatch):
    monkeypatch.setattr(pagos, "COBROS_ACTIVOS", True)
    for k, v in LLAVES.items():
        monkeypatch.setenv(k, v)


@pytest.fixture
def sb(monkeypatch):
    pagos.limiter.reset()  # 10 cobros por minuto: sin esto, una prueba agota el cupo de la siguiente
    doble = MagicMock()
    monkeypatch.setattr(pagos, "_supabase", lambda: doble)
    monkeypatch.setattr(pagos, "get_current_user", lambda r: AuthenticatedUser(id="u1", email=None))
    perfil(doble, {"plan": "free", "plan_vence": None, "role": "admin"})
    doble.wompi = {"id": "1-2-3", "status": "APPROVED", "amount_in_cents": 5990000, "currency": "COP", "reference": "structai-a"}

    def get(url, headers, timeout):
        assert url == "https://sandbox.wompi.co/v1/transactions/1-2-3" and headers == {"Authorization": "Bearer prv_test_x"}
        return httpx.Response(200 if doble.wompi else 404, json={"data": doble.wompi}, request=httpx.Request("GET", url))
    monkeypatch.setattr(pagos.httpx, "get", get)
    doble.rpc.return_value.execute.return_value.data = "aplicado"
    return doble


def perfil(doble, datos):
    doble.table.return_value.select.return_value.eq.return_value.maybe_single.return_value.execute.return_value.data = datos


def firmar(evento, secreto=LLAVES["WOMPI_SECRETO_EVENTOS"]):
    t = evento["data"]["transaction"]
    valores = "".join(str(t[p.split(".")[1]]) for p in evento["signature"]["properties"])
    evento["signature"]["checksum"] = hashlib.sha256(f"{valores}{evento['timestamp']}{secreto}".encode()).hexdigest().upper()
    return evento


def aviso(**cambios):
    t = {"id": "1-2-3", "status": "APPROVED", "amount_in_cents": 5990000, "currency": "COP", "reference": "structai-a", **cambios}
    return firmar({"event": "transaction.updated", "environment": "test", "timestamp": 1790000000, "data": {"transaction": t},
                   "signature": {"properties": ["transaction.id", "transaction.status", "transaction.amount_in_cents"]}})


def test_firma_de_integridad_con_el_ejemplo_de_wompi():
    assert pagos.firma_integridad("sk8-438k4-xmxm392-sn2m", 2490000, "COP", "", "prod_integrity_Z5mMke9x0k8gpErbDqwrJXMqsI6SFli6") == \
        "37c8407747e595535433ef8f6a811d853cd943046624a0ec04662b17bbf33bf5"


def test_firma_de_evento_con_la_cadena_que_documenta_wompi():
    """La cadena es la del ejemplo oficial. Su hash publicado (3476DDA5…) no es el SHA-256 de esa cadena, comprobado el
    2026-12-22; aquí va el que sí lo es. Falta confirmarlo con un aviso real del ambiente de prueba."""
    evento = {"data": {"transaction": {"id": "1234-1610641025-49201", "status": "APPROVED", "amount_in_cents": 4490000}},
              "signature": {"properties": ["transaction.id", "transaction.status", "transaction.amount_in_cents"],
                            "checksum": "5A18EC5E8FDB7DF463E9F94774CBA8F583BA21BD04A09CEFF2EA68A4BC0AEFBE"}, "timestamp": 1530291411}
    secreto = "prod_events_OcHnIzeBl5socpwByQ4hA52Em3USQ93Z"
    assert pagos.firma_evento_valida(evento, secreto)
    evento["data"]["transaction"]["amount_in_cents"] = 4490001
    assert not pagos.firma_evento_valida(evento, secreto)


def test_la_pausa_es_la_misma_en_la_web_y_en_la_api():
    ts = (RAIZ / "apps/web/src/lib/freemium.ts").read_text(encoding="utf-8")
    assert re.search(r"COBROS_ACTIVOS: boolean = (\w+)", ts).group(1) == str(pagos.COBROS_ACTIVOS).lower()


def test_en_pausa_no_se_crea_el_cobro_pero_el_aviso_se_aplica(llaves, sb, monkeypatch):
    monkeypatch.setattr(pagos, "COBROS_ACTIVOS", False)
    r = cliente.post("/pagos/checkout", json={"periodo": "mensual"})
    assert r.status_code == 503 and "en pausa" in r.json()["detail"]
    sb.table.return_value.insert.assert_not_called()
    assert cliente.post("/pagos/wompi/eventos", json=aviso()).json() == {"resultado": "aplicado"}


def test_los_precios_son_los_que_muestra_la_web():
    ts = (RAIZ / "apps/web/src/lib/freemium.ts").read_text(encoding="utf-8")
    pro = ts[ts.index("pro: {"):]
    for campo, periodo in (("precio_mes", "mensual"), ("precio_anual", "anual")):
        assert int(re.search(rf"{campo}: (\d+)", pro).group(1)) * 100 == pagos.PERIODOS[periodo]["centavos"]


def test_los_cupos_son_los_que_muestra_la_web():
    ts = (RAIZ / "apps/web/src/lib/freemium.ts").read_text(encoding="utf-8")
    for recurso, campo in (("apu", "apu_por_mes"), ("chat", "consultas_por_mes")):
        for plan, limite in main.LIMITES_MES[recurso].items():
            visto = re.search(rf"{campo}: (\w+)", ts[ts.index(f"  {plan}: {{"):]).group(1)
            assert visto == ("Infinity" if limite is None else str(limite)), (recurso, plan)


@pytest.mark.parametrize("plan,limite", [("free", 10), ("pro", 300), ("enterprise", None)])
def test_cupo_de_chat_por_plan(plan, limite):
    doble = MagicMock()
    perfil(doble, {"plan": plan})
    doble.rpc.return_value.execute.return_value.data = 1
    with patch.object(main, "_uso_sb", doble):
        otorgado = main._reservar_cupo_estricto("u1", "chat", 1)
    if limite is None:
        assert otorgado is None and not doble.rpc.called
    else:
        assert otorgado == 1 and doble.rpc.call_args.args[1]["p_limite"] == limite


def test_el_cobro_lleva_el_monto_del_servidor_y_su_firma(llaves, sb):
    r = cliente.post("/pagos/checkout", json={"periodo": "anual"})
    assert r.status_code == 200, r.text
    q = {k: v[0] for k, v in parse_qs(urlparse(r.json()["url"]).query).items()}
    assert q["amount-in-cents"] == "59900000" and r.json()["es_prueba"] is True
    assert q["signature:integrity"] == pagos.firma_integridad(q["reference"], 59900000, "COP", q["expiration-time"], LLAVES["WOMPI_SECRETO_INTEGRIDAD"])
    fila = sb.table.return_value.insert.call_args.args[0]
    assert (fila["user_id"], fila["referencia"], fila["monto_centavos"], fila["dias"], fila["ambiente"]) == ("u1", q["reference"], 59900000, 365, "test")


def test_no_se_puede_enviar_el_monto(llaves, sb):
    assert cliente.post("/pagos/checkout", json={"periodo": "mensual", "monto": 1}).status_code == 422


@pytest.mark.parametrize("datos", [
    {"plan": "enterprise", "plan_vence": None, "role": "admin"}, {"plan": "pro", "plan_vence": None, "role": "admin"},
    {"plan": "free", "plan_vence": None, "role": "admin", "falta": True}])
def test_no_cobra_a_quien_no_le_serviria(llaves, sb, monkeypatch, datos):
    if datos.pop("falta", False):
        datos = None  # sin perfil: con llaves de producción, porque en prueba ya lo detiene el rol
        for k, v in LLAVES.items():
            monkeypatch.setenv(k, v.replace("test", "prod"))
    perfil(sb, datos)
    assert cliente.post("/pagos/checkout", json={"periodo": "mensual"}).status_code == 409
    sb.table.return_value.insert.assert_not_called()


def test_si_la_base_falla_no_hay_cobro(llaves, sb):
    sb.table.return_value.insert.return_value.execute.side_effect = RuntimeError("caída")
    assert cliente.post("/pagos/checkout", json={"periodo": "mensual"}).status_code == 503


@pytest.mark.parametrize("cambio", [{}, {**LLAVES, "WOMPI_SECRETO_EVENTOS": "prod_events_x"}, {**LLAVES, "WOMPI_LLAVE_PUBLICA": "pub_prod_x"}])
def test_sin_llaves_o_mezcladas_el_pago_esta_apagado(monkeypatch, sb, cambio):
    for k in LLAVES:
        monkeypatch.setenv(k, cambio.get(k) or "")
    assert cliente.post("/pagos/checkout", json={"periodo": "mensual"}).status_code == 503
    assert cliente.post("/pagos/wompi/eventos", json=aviso()).status_code == 503


def test_aviso_aprobado_llega_a_la_funcion_atomica(llaves, sb):
    r = cliente.post("/pagos/wompi/eventos", json=aviso())
    assert (r.status_code, r.json()) == (200, {"resultado": "aplicado"})
    assert sb.rpc.call_args.args == ("aplicar_pago_wompi", {
        "p_referencia": "structai-a", "p_transaccion": "1-2-3", "p_estado": "APPROVED", "p_monto": 5990000, "p_moneda": "COP", "p_ambiente": "test"})


@pytest.mark.parametrize("datos", [{"plan": "free", "role": "user"}, {"plan": "free"}, None])
def test_con_llaves_de_prueba_solo_paga_el_administrador(llaves, sb, datos):
    perfil(sb, datos)
    assert cliente.post("/pagos/checkout", json={"periodo": "mensual"}).status_code == 503
    sb.table.return_value.insert.assert_not_called()


def test_la_referencia_y_el_estado_son_los_de_wompi_no_los_del_aviso(llaves, sb):
    sb.wompi.update(reference="structai-b", status="VOIDED")
    assert cliente.post("/pagos/wompi/eventos", json=aviso(reference="structai-de-otro")).status_code == 200
    enviado = sb.rpc.call_args.args[1]
    assert (enviado["p_referencia"], enviado["p_estado"]) == ("structai-b", "VOIDED")


@pytest.mark.parametrize("respuesta", [None, {"id": "otra"}, {"status": "RARO"}])
def test_si_wompi_no_confirma_no_se_aplica(llaves, sb, respuesta):
    sb.wompi = respuesta and {**sb.wompi, **respuesta}
    assert cliente.post("/pagos/wompi/eventos", json=aviso()).status_code == 503
    sb.rpc.assert_not_called()


def test_el_id_no_puede_cambiar_la_ruta_de_la_consulta(llaves, sb):
    assert cliente.post("/pagos/wompi/eventos", json=aviso(id="../merchants")).status_code == 503
    sb.rpc.assert_not_called()


@pytest.mark.parametrize("resultado,avisa", [("aplicado", False), ("repetido", False), ("desconocido", True), ("ignorado", True), ("sin_aplicar", True)])
def test_dinero_que_no_sumo_dias_queda_en_el_registro(llaves, sb, caplog, resultado, avisa):
    sb.rpc.return_value.execute.return_value.data = resultado
    with caplog.at_level("ERROR", logger="structai.pagos"):
        cliente.post("/pagos/wompi/eventos", json=aviso())
    assert ("por revisar a mano" in caplog.text) is avisa


def _alterar(f):
    e = copy.deepcopy(aviso())
    f(e)
    return e


@pytest.mark.parametrize("evento", [
    _alterar(lambda e: e["data"]["transaction"].update(status="DECLINED")),
    _alterar(lambda e: e["data"]["transaction"].update(amount_in_cents=1)),
    _alterar(lambda e: e.update(timestamp=1)),
    _alterar(lambda e: e.pop("signature")),
    _alterar(lambda e: e["signature"].update(checksum=None)),
    _alterar(lambda e: e["signature"].update(checksum="ñ")),
    _alterar(lambda e: e["signature"].update(properties=[])),
    _alterar(lambda e: e["signature"].update(properties=[1])),
    # Firmado de verdad, pero sin cubrir el monto.
    firmar(_alterar(lambda e: e["signature"].update(properties=["transaction.id", "transaction.status"]))),
    [], "x",
])
def test_aviso_sin_firma_valida_no_toca_la_base(llaves, sb, evento):
    assert cliente.post("/pagos/wompi/eventos", json=evento).status_code == 401
    sb.rpc.assert_not_called()


def test_avisos_que_no_se_aplican(llaves, sb):
    assert cliente.post("/pagos/wompi/eventos", content=b"{").status_code == 400
    assert cliente.post("/pagos/wompi/eventos", content=b" " * (pagos.MAX_BYTES_EVENTO + 1)).status_code == 413
    for cambio in ({"environment": "prod"}, {"event": "nequi_token.updated"}):
        r = cliente.post("/pagos/wompi/eventos", json={**aviso(), **cambio})
        assert (r.status_code, r.json()["resultado"]) == (200, "ignorado")
    sb.rpc.assert_not_called()


def test_si_la_base_falla_wompi_debe_reintentar(llaves, sb):
    sb.rpc.return_value.execute.side_effect = RuntimeError("caída")
    assert cliente.post("/pagos/wompi/eventos", json=aviso()).status_code == 503


@pytest.mark.parametrize("dias,plan", [(-1, "free"), (1, "pro"), (None, "pro")])
def test_un_periodo_vencido_cuenta_como_gratis(dias, plan):
    doble = MagicMock()
    vence = None if dias is None else (datetime.now(timezone.utc) + timedelta(days=dias)).isoformat()
    perfil(doble, {"plan": "pro", "plan_vence": vence})
    with patch.object(main, "_uso_sb", doble):
        assert main._plan_usuario("u1") == plan


def test_sin_la_migracion_el_plan_se_lee_igual():
    doble = MagicMock()
    perfil(doble, {"plan": "pro"})
    with patch.object(main, "_uso_sb", doble):
        assert main._plan_usuario("u1") == "pro"
