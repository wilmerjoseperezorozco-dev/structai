"""#1381: los factores de CO₂ salen del registro, y cada resultado dice con cuáles se calculó."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from src import economia_concreto as ec
from src import factores_emision as fe
from src.cantidades_costo import Cantidades, costo_co2, sensibilidad_cemento

RAIZ = Path(__file__).resolve().parents[3]


def _registro(tmp_path, cambio):
    d = json.loads(fe.RUTA.read_text(encoding="utf-8"))
    cambio(d, {f["material"]: f for f in d["factores"]})
    r = tmp_path / "factores.json"
    r.write_text(json.dumps(d), encoding="utf-8")
    return r


def test_cambiar_un_factor_del_registro_cambia_el_calculo(tmp_path):
    ruta = _registro(tmp_path, lambda d, f: f["acero_largo_colombia"].update(valor=2.0))
    codigo = ("import sys; from pathlib import Path; from src import factores_emision as fe; fe.RUTA = Path(sys.argv[1]);"
              "fe.leer.__defaults__ = (fe.RUTA,);"
              "from src.cantidades_costo import Cantidades, costo_co2; print(costo_co2(Cantidades(0.0, 100.0, 0.0), 21.0)[1])")
    r = subprocess.run([sys.executable, "-c", codigo, str(ruta)], cwd=RAIZ / "packages" / "motor-concreto", capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert float(r.stdout) == pytest.approx(200.0)
    assert costo_co2(Cantidades(0.0, 100.0, 0.0), 21.0)[1] == pytest.approx(132.2)
    assert fe.leer(ruta).huella != fe.registro().huella


def test_un_factor_no_verificado_no_se_entrega_sin_aceptarlo():
    with pytest.raises(fe.FactorNoVerificado, match="barra_corrugada_paz_del_rio"):
        fe.registro().factor("barra_corrugada_paz_del_rio")
    assert fe.registro().factor("barra_corrugada_paz_del_rio", aceptar_no_verificado=True).valor == 0.85
    p = ec.Economia(fe_acero=0.85).procedencia_co2()
    assert any("NO VERIFICADA" in a for a in p["advertencias"])


def test_la_procedencia_identifica_cada_factor_y_la_edicion():
    p = ec.Economia().procedencia_co2()
    filas = {f["rol"]: f for f in p["factores"]}
    assert p["edicion"] == "2026-11-08" and re.fullmatch(r"[0-9a-f]{64}", p["huella"]) and p["frontera"] == "A1-A3"
    assert filas["cemento"]["nivel"] == "PRIMARIA_VERIFICADA" and "EPD 857" in filas["cemento"]["fuente"]
    assert filas["acero"]["material"] == "acero_largo_colombia" and p["advertencias"] == [] and "ceniza" not in filas
    assert "ceniza" in {f["rol"] for f in ec.Economia().procedencia_co2(0.2)["factores"]}
    propio = ec.Economia(fe_cemento=0.7).procedencia_co2()
    assert propio["factores"][0]["material"] is None and "no sale del registro" in propio["advertencias"][0]


@pytest.mark.parametrize("cambio", [
    lambda d, f: f["agua"].update(valor=-1), lambda d, f: f["agua"].update(valor="0.1"), lambda d, f: f["agua"].update(nivel="OK"),
    lambda d, f: f["agua"].update(fuente=" "), lambda d, f: f["agua"].update(material="ceniza_volante"),
    lambda d, f: d.update(unidad="kg CO2e/t"), lambda d, f: d.update(frontera="A1-A5")])
def test_un_registro_incoherente_se_rechaza(tmp_path, cambio):
    with pytest.raises(fe.RegistroInvalido):
        fe.leer(_registro(tmp_path, cambio))


def test_la_sensibilidad_reproduce_el_calculo_con_cada_factor():
    q = Cantidades(10.0, 900.0, 50.0)
    base = costo_co2(q, 28.0, ceniza=0.15)[1]
    s = sensibilidad_cemento(base, q.volumen_m3, 28.0, ec.FE_CEMENTO, 0.15)
    for k, v in ec.FE_CEM.items():
        assert s[k] == pytest.approx(costo_co2(q, 28.0, ec.Economia(fe_cemento=v), 0.15)[1])


def test_ningun_modulo_vuelve_a_escribir_un_factor_a_mano():
    """Los scripts de surrogate_* quedan fuera: declaran rangos de muestreo de conjuntos ya generados, no factores."""
    valores = {f"{f.valor:g}" for f in fe.registro().factores.values() if f.valor > 0.5}
    patron = re.compile(r"(?i)\bfe_?(?:cem\w*|acero)?\b[^\n#]*[=:]\s*[^\n#]*?(?<![\d.])(" + "|".join(re.escape(v) + "0*" for v in valores) + r")(?!\d)")
    assert patron.search('FE = {"acero": 1.322}') and patron.search("fe_cemento: float = 1.010")
    archivos = [*(RAIZ / "packages").glob("*/src/**/*.py"), *(RAIZ / "scripts" / "experimentos").glob("*.py")]
    malos = [f"{a.relative_to(RAIZ)}:{i}" for a in archivos for i, l in enumerate(a.read_text(encoding="utf-8").splitlines(), 1) if patron.search(l)]
    assert malos == []
