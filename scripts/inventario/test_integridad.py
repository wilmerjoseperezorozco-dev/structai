"""Pruebas de scripts/inventario/integridad.py (#658). Casos construidos a mano: cada uno dice qué debe detectar."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import integridad as i  # noqa: E402

API = {("POST", "/concreto/zapata"), ("GET", "/salud")}


def _h(id_, destino="MOTOR", endpoints=None, regla=None):
    h = {"id": id_, "destino": destino, "regla": regla}
    if endpoints is not None:
        h["endpoints"] = endpoints
    return h


def test_r12_motor_sin_endpoint_se_cuenta_y_el_declarado_se_acepta():
    reg = {"hipotesis": [_h("A", endpoints=["POST /concreto/zapata"]), _h("B"), _h("C", destino="LIMITE")]}
    sin, err = i.hipotesis_sin_endpoint(reg, API)
    assert sin == ["B"] and err == []                     # C no es MOTOR: no cuenta


def test_r12_endpoint_inexistente_o_mal_escrito_es_error_duro():
    reg = {"hipotesis": [_h("A", endpoints=["POST /concreto/zapatas"]), _h("B", endpoints=["/concreto/zapata"])]}
    sin, err = i.hipotesis_sin_endpoint(reg, API)
    assert sin == [] and len(err) == 2


def test_r13_regla_consumida_solo_si_el_tema_aparece_entre_comillas():
    regla = {"cuando": {"tema": ["licuacion"]}}
    reg = {"hipotesis": [_h("A", "ABSTENCION", regla=regla)]}
    assert i.reglas_sin_consumidor(reg, {"x.py": 'advertencias({"tema": "licuacion"})'}) == []
    assert i.reglas_sin_consumidor(reg, {"x.py": "# hablamos de licuacion_v2"}) == ["A"]


def test_r13_solo_registro_no_cuenta_y_sin_tema_ni_uso_si():
    reg = {"hipotesis": [_h("A", "ABSTENCION", regla={"cuando": {"tema": ["x"]}, "solo_registro": "sin endpoint posible"}),
                         _h("B", "ABSTENCION", regla={"cuando": {"region": ["caribe"]}})]}
    assert i.reglas_sin_consumidor(reg, {}) == ["B"]


def test_r13_uso_tambien_activa():
    reg = {"hipotesis": [_h("A", "CANDIDATA_MOTOR", regla={"cuando": {"uso": ["priorizar"], "indicador": ["Aa"]}})]}
    assert i.reglas_sin_consumidor(reg, {"p.py": "debe_abstenerse({'uso': 'priorizar'})"}) == []


def test_r14_rutas_de_router_con_prefijo():
    texto = 'router = APIRouter(prefix="/escombros", tags=["x"])\n@router.post("/volumen")\n@router.get("/salud")\n'
    assert i.rutas_de_router(texto) == ("/escombros", ["/escombros/volumen", "/escombros/salud"])


def test_trinquete_no_sube_y_obliga_a_bajar():
    assert i._trinquete("x", [1, 2, 3], 2, "MAX") != []       # subió
    assert "Baje MAX a 1" in i._trinquete("x", [1], 2, "MAX")[0]
    assert i._trinquete("x", [1, 2], 2, "MAX") == []


def test_repositorio_actual_pasa():
    assert i.verificar(i.medir()) == []


def test_r16_cierre_por_nombre_sigue_llamadas_y_deja_fuera_lo_que_nadie_nombra():
    defs = {("m", "a", "calcular"): (3, "def calcular():\n    return ayuda()"),
            ("m", "a", "ayuda"): (2, "def ayuda():\n    return Tabla()"),
            ("m", "b", "Tabla"): (2, "class Tabla: pass"),
            ("m", "c", "perdida"): (10, "def perdida():\n    return 1"),
            ("m", "c", "_privada"): (4, "def _privada(): pass")}
    sin = i.definiciones_sin_api(defs, "from a import calcular\ncalcular()")
    assert sin == [("m", "c", "perdida", 10)]             # la privada no cuenta; la cadena calcular→ayuda→Tabla sí llega


def test_r16_un_nombre_dentro_de_otra_palabra_no_cuenta_como_llamada():
    defs = {("m", "a", "viga"): (2, "def viga(): pass")}
    assert i.definiciones_sin_api(defs, "diseno_viga()") == [("m", "a", "viga", 2)]
