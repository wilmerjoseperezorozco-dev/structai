"""#1380: ningún cargador vuelve a calcular mal la raíz ni a borrar antes de insertar. Sin red ni credenciales."""
import argparse
import ast
import importlib.util
import sys
import types
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import carga_segura as cs  # noqa: E402

REPO = AQUI.parents[1]
SCRIPTS = sorted(p for p in AQUI.rglob("*.py") if "raw" not in p.parts)
MIGRADOS = [p for p in SCRIPTS if p.parent != AQUI and "from carga_segura import" in p.read_text(encoding="utf-8")]
RAICES = {"packages", "apps", "docs", "infra", "scripts"}


def _id(p):
    return p.relative_to(AQUI).as_posix()


# ------------------------------------------------------------------ raíz del repositorio

def _raices_por_conteo(arbol):
    """(nombre, niveles) de cada `X = Path(__file__).resolve().parents[N]` cuyo X se usa como raíz: `X / "packages"`…"""
    usados = {n.left.id for n in ast.walk(arbol) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div)
              and isinstance(n.left, ast.Name) and isinstance(n.right, ast.Constant) and n.right.value in RAICES}
    for n in arbol.body:
        if (isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in usados
                and isinstance(n.value, ast.Subscript) and ast.unparse(n.value.value) == "Path(__file__).resolve().parents"):
            yield n.targets[0].id, n.value.slice.value


def test_toda_raiz_contada_a_mano_apunta_al_repositorio():
    malas = [f"{_id(p)}: {nombre} = parents[{n}]" for p in SCRIPTS
             for nombre, n in _raices_por_conteo(ast.parse(p.read_text(encoding="utf-8"))) if p.parents[n] != REPO]
    assert malas == []


def test_el_detector_de_raices_reconoce_el_defecto():
    malo = 'ROOT = Path(__file__).resolve().parents[1]\nX = ROOT / "packages" / "structai"\n'
    assert list(_raices_por_conteo(ast.parse(malo))) == [("ROOT", 1)]


def test_raiz_repo_no_depende_de_la_profundidad(tmp_path):
    assert cs.raiz_repo(__file__) == REPO == cs.raiz_repo(str(AQUI / "pot" / "x" / "y.py"))
    with pytest.raises(RuntimeError, match="raíz"):
        cs.raiz_repo(str(tmp_path / "x.py"))


def test_los_cargadores_del_issue_estan_migrados():
    assert len(MIGRADOS) == 28          # 31 del issue menos 3 archivados


@pytest.mark.parametrize("script", MIGRADOS, ids=_id)
def test_cada_script_migrado_se_importa_y_resuelve_sus_rutas_dentro_del_repositorio(script, monkeypatch):
    monkeypatch.setitem(sys.modules, "dotenv", types.SimpleNamespace(load_dotenv=lambda *_a, **_k: None))
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(sys.stdout, "reconfigure", lambda **_k: None, raising=False)
    spec = importlib.util.spec_from_file_location(f"_carga_{script.stem}", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.ROOT == REPO
    rutas = [v for k, v in vars(mod).items() if isinstance(v, Path) and k.isupper() and k != "ROOT"]
    assert all((v.relative_to(REPO).parts[0] in RAICES) and "ingesta" not in v.parts for v in rutas)


@pytest.mark.parametrize("script", MIGRADOS, ids=_id)
def test_ningun_script_migrado_escribe_por_su_cuenta(script):
    """Los chunks solo se escriben a través de `reemplazar`."""
    for n in ast.walk(ast.parse(script.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in {"delete", "upsert", "update", "insert"}:
            assert ast.unparse(n.func) in ("sys.path.insert", "sb.table('normas_registro').insert"), f"línea {n.lineno}"


# ------------------------------------------------------------------ reemplazo, contra una base en memoria

class Base:
    """Lo mínimo del cliente de Supabase que usa carga_segura; registra el orden de las escrituras."""

    def __init__(self, filas, fallar_en_lote=None):
        self.filas, self.escrituras, self.siguiente, self.fallar = {f["id"]: dict(f) for f in filas}, [], 1000, fallar_en_lote

    def table(self, _t):
        return Consulta(self)


class Consulta:
    def __init__(self, base):
        self.b, self.op, self.filtro, self.rango = base, "select", lambda f: True, None

    def select(self, _c):
        return self

    def eq(self, c, v):
        self.filtro = lambda f: f.get(c) == v
        return self

    def in_(self, c, vs):
        self.filtro = lambda f: f.get(c) in vs
        return self

    def order(self, _c):
        return self

    def range(self, a, b):
        self.rango = (a, b)
        return self

    def insert(self, lote):
        self.op, self.lote = "insert", lote
        return self

    def upsert(self, lote, on_conflict):
        assert on_conflict == "id"
        self.op, self.lote = "upsert", lote
        return self

    def delete(self):
        self.op = "delete"
        return self

    def execute(self):
        b = self.b
        if self.op == "select":
            r = [f for f in b.filas.values() if self.filtro(f)]
            return types.SimpleNamespace(data=r[self.rango[0]:self.rango[1] + 1] if self.rango else r)
        if self.op == "delete":
            r = [f for f in b.filas.values() if self.filtro(f)]
            for f in r:
                del b.filas[f["id"]]
        else:
            if b.fallar is not None and sum(e[0] != "delete" for e in b.escrituras) == b.fallar:
                raise ConnectionError("se cayó la red")
            r = []
            for f in self.lote:
                if "id" not in f:
                    b.siguiente += 1
                f = {"id": b.siguiente, **f}
                b.filas[f["id"]] = f
                r.append(f)
        b.escrituras.append((self.op, len(r)))
        return types.SimpleNamespace(data=r)


def _args(escribir=True, permitir_reduccion=False):
    return argparse.Namespace(escribir=escribir, permitir_reduccion=permitir_reduccion)


def _filas(n, norma="N1", ref="Norma 1", con_id=False):
    return [{**({"id": i} if con_id else {}), "norma_id": norma, "norma_ref": ref, "titulo": f"t{i}", "contenido": "c"} for i in range(n)]


def _cargar(base, filas, esperados=("N1",), tabla="motor_chunks", **kw):
    return cs.reemplazar(base, tabla, "norma_id", filas, _args(**kw), esperados=esperados,
                         vectorizar=lambda ts: [[0.0] for _ in ts])


def test_sin_escribir_solo_se_simula():
    b = Base(_filas(3, con_id=True))
    assert _cargar(b, _filas(3), escribir=False) is False
    assert b.escrituras == [] and len(b.filas) == 3
    assert cs.argumentos("x", []).escribir is False


def test_primero_inserta_y_despues_borra_y_no_toca_otras_normas():
    b = Base(_filas(1500, con_id=True) + [{**f, "id": f["id"] + 5000} for f in _filas(4, "N2", "Norma 2", con_id=True)])
    assert _cargar(b, _filas(1600)) is True
    ops = [o for o, _ in b.escrituras]
    assert ops.index("delete") > max(i for i, o in enumerate(ops) if o == "insert")
    assert sum(f["norma_id"] == "N1" for f in b.filas.values()) == 1600
    assert sum(f["norma_id"] == "N2" for f in b.filas.values()) == 4


def test_si_falta_la_fuente_de_una_norma_no_se_toca_ninguna():
    b = Base(_filas(3, con_id=True))
    with pytest.raises(cs.CargaRechazada, match="N2: ninguna fila nueva"):
        _cargar(b, _filas(3), esperados=("N1", "N2"))
    with pytest.raises(cs.CargaRechazada, match="ninguna norma"):
        _cargar(b, [], esperados=())
    with pytest.raises(cs.CargaRechazada, match="no se declaró"):
        _cargar(b, _filas(3) + _filas(1, "N3"))
    assert b.escrituras == []


def test_quedar_con_menos_filas_exige_permiso_explicito():
    b = Base(_filas(10, con_id=True))
    with pytest.raises(cs.CargaRechazada, match="quedarían 9 filas donde hoy hay 10"):
        _cargar(b, _filas(9))
    assert b.escrituras == []
    assert _cargar(b, _filas(9), permitir_reduccion=True) and len(b.filas) == 9


def test_no_quita_filas_de_otra_norma_ni_vinculadas_al_registro():
    """Los dos daños reales que evitaba solo la ruta rota: #871 (motor='aquai') y el Decreto 1072 por etiqueta."""
    b = Base(_filas(2, con_id=True) + [{"id": 90, "norma_id": "N1", "norma_ref": "Resolución 0330"}])
    with pytest.raises(cs.CargaRechazada, match="otra norma.*Resolución 0330"):
        _cargar(b, _filas(5), permitir_reduccion=True)
    d = Base([{"id": i, "norma": "Decreto 1072 de 2015", "norma_id": "REG"} for i in range(49)])
    nuevas = [{"norma": "Decreto 1072 de 2015", "titulo": "t", "contenido": "c"} for _ in range(60)]
    with pytest.raises(cs.CargaRechazada, match="49 filas vinculadas"):
        cs.reemplazar(d, "ntc_chunks", "norma", nuevas, _args(permitir_reduccion=True), esperados=["Decreto 1072 de 2015"])
    assert b.escrituras == d.escrituras == []


def test_un_fallo_a_mitad_conserva_lo_anterior():
    b = Base(_filas(100, con_id=True), fallar_en_lote=1)
    with pytest.raises(ConnectionError):
        _cargar(b, _filas(120))
    assert sorted(b.filas) == list(range(100))          # ni perdió las viejas ni dejó a medias las nuevas


def test_con_id_propio_no_borra_lo_que_acaba_de_actualizar():
    viejas = [{"id": f"G-{i}", "norma_id": "N1", "capitulo": "G"} for i in range(5)]
    b = Base(viejas)
    nuevas = [{"id": f"G-{i}", "norma_id": "N1", "capitulo": "G", "titulo": "t", "contenido": "c"} for i in range(2, 8)]
    assert _cargar(b, nuevas, tabla="nsr10_chunks")
    assert sorted(b.filas) == [f"G-{i}" for i in range(2, 8)]


def test_con_id_propio_no_pisa_filas_de_otra_norma_ni_acepta_ids_repetidos():
    b = Base([{"id": "1", "norma_id": "N1", "capitulo": "A"}, {"id": "2", "norma_id": "N2", "capitulo": "B"}])
    fila = {"norma_id": "N1", "capitulo": "A", "titulo": "t", "contenido": "c"}
    with pytest.raises(cs.CargaRechazada, match="1 filas de otra norma.*'2'"):
        _cargar(b, [{**fila, "id": "2"}], tabla="nsr10_chunks")
    with pytest.raises(cs.CargaRechazada, match="1 ids repetidos"):
        _cargar(b, [{**fila, "id": "1"}, {**fila, "id": "1"}], tabla="nsr10_chunks")
    assert b.escrituras == [] and len(b.filas) == 2


def test_fuentes_ausentes_detienen_antes_de_conectar(tmp_path):
    with pytest.raises(SystemExit, match="no se toca nada"):
        cs.exigir_fuentes([tmp_path / "no.txt"])
