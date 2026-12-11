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
