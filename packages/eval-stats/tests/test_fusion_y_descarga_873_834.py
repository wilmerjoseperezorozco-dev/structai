"""La fusión de promovidos es repetible (#873) y el tope de descarga cuenta cada archivo una vez (#834)."""
import ast
import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, os.path.join(str(RAIZ), "scripts", "evaluacion"))
import fusionar_promovidos_qlora as f  # noqa: E402


def _fila(i):
    return {"messages": [{"role": "system", "content": "s"}, {"role": "user", "content": f"Pregunta {i}"}, {"role": "assistant", "content": "r"}]}


def test_fusionar_dos_veces_da_lo_mismo():
    promovidos = [_fila(i) for i in range(100, 140)]
    una = f.fusionar([_fila(1), _fila(2)], [_fila(3)], promovidos)
    assert (len(una[0]), len(una[1])) == (2 + 34, 1 + 6)            # 15 % de 40
    assert f.fusionar(*una, promovidos) == una
    assert not {f.pregunta(x) for x in una[0]} & {f.pregunta(x) for x in una[1]}


def test_una_pregunta_en_los_dos_archivos_detiene_la_fusion():
    with pytest.raises(ValueError):
        f.fusionar([_fila(1)], [_fila(1)], [])


def test_el_tope_cuenta_una_vez_el_archivo_a_medias(tmp_path):
    # Se toma solo la función: el módulo completo importa el cliente de red.
    arbol = ast.parse((RAIZ / "scripts/ingesta/secop_sgr/descargar.py").read_text(encoding="utf-8"))
    fn = next(n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name == "bytes_en_disco")
    ns = {"Path": Path, "RAW": tmp_path}
    exec(compile(ast.Module([fn], []), "descargar", "exec"), ns)
    (tmp_path / "completo.csv").write_bytes(b"x" * 100)
    (tmp_path / "a_medias.csv").write_bytes(b"x" * 60)
    (tmp_path / "completo.ok").write_bytes(b"1")
    assert ns["bytes_en_disco"](tmp_path) == 160
