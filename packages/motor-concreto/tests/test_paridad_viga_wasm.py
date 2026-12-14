"""La calculadora de la portada (apps/web/wasm/viga.cpp, compilada a WebAssembly) es una traducción de verificar().

Esta prueba falla si el motor Python cambia y la tabla de paridad no: entonces hay que actualizar viga.cpp,
recompilar (apps/web/wasm/compilar.sh) y regenerar la tabla (apps/web/wasm/generar_paridad.py). La otra mitad, que el
WebAssembly da la misma tabla, la comprueba apps/web/wasm/paridad.test.mjs en el CI de la web.
"""
import importlib.util
import json
import math
from pathlib import Path

WASM = Path(__file__).resolve().parents[3] / "apps" / "web" / "wasm"


def _generador():
    spec = importlib.util.spec_from_file_location("generar_paridad", WASM / "generar_paridad.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _igual(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_igual(x, y) for x, y in zip(a, b))
    return a == b


def test_el_motor_python_sigue_dando_la_tabla_de_paridad():
    guardada = json.loads((WASM / "paridad_viga.json").read_text(encoding="utf-8"))
    actual = _generador().generar()
    assert len(actual) == len(guardada["casos"])
    for i, (a, g) in enumerate(zip(actual, guardada["casos"])):
        for clave in ("entrada", "wu", "Mu", "Vu", "cumple", "verificaciones"):
            assert _igual(a[clave], g[clave]), (
                f"caso {i}, {clave}: el motor Python cambió. Actualiza apps/web/wasm/viga.cpp, recompila con "
                f"compilar.sh y regenera la tabla con generar_paridad.py")


def test_la_tabla_cubre_cumple_y_no_cumple_y_av_minimo_ausente():
    casos = json.loads((WASM / "paridad_viga.json").read_text(encoding="utf-8"))["casos"]
    assert {c["cumple"] for c in casos} == {True, False}
    assert any(c["verificaciones"][7] is None for c in casos)          # Vu ≤ φVc/2: sin Av,mín
    assert any(c["verificaciones"][3][1] is None for c in casos)       # una sola barra: separación libre infinita


def test_tabla_cubre_las_fronteras_de_la_auditoria_f0():
    """Casos que pidió la auditoría de Codex sobre F0 (#210): Av,mín a ambos lados de Vu = φVc/2, un caso que falla
    solo por estribo mínimo y el de flexión que falla por 0,011 kN·m (parecía empatar al redondear)."""
    casos = json.loads((WASM / "paridad_viga.json").read_text(encoding="utf-8"))["casos"]
    av = [c["verificaciones"][7] for c in casos]
    assert any(v is None for v in av) and any(v is not None and v[2] for v in av)
    assert any(c["verificaciones"][7] is not None and not c["verificaciones"][7][2]
               and all(v is None or v[2] for k, v in enumerate(c["verificaciones"]) if k != 7) for c in casos)
    casi = [c for c in casos if c["entrada"][11:] == [3, 5, 7.9]]
    assert casi and not casi[0]["verificaciones"][0][2]
    assert 0 < casi[0]["verificaciones"][0][0] - casi[0]["verificaciones"][0][1] < 0.05
