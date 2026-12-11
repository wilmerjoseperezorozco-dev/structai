"""Pruebas del sandbox Docker de ejecutar_python (#648). Requieren Docker y la imagen structai-sandbox648:1.

  python -m pytest scripts/evaluacion/experimento_648/test_sandbox.py
Se saltan si Docker o la imagen no están (por ejemplo en el CI).
"""
import ast
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arnes  # noqa: E402


def _imagen_disponible() -> bool:
    if not shutil.which("docker"):
        return False
    r = subprocess.run(["docker", "image", "inspect", arnes.IMAGEN_SANDBOX], capture_output=True)
    return r.returncode == 0


pytestmark = pytest.mark.skipif(not _imagen_disponible(), reason="sin Docker o sin la imagen del sandbox")

# La evasión que reportó la auditoría: armar el nombre del módulo para pasar la lista negra de texto.
EVASION = "import importlib\nm = importlib.import_module('o' + 's')\n"


def test_calculo_normal():
    assert arnes.python_sandbox("import math\nprint(round(math.sqrt(2), 6))") == "1.414214\n"


def test_lista_negra_igual_que_antes():
    assert arnes.python_sandbox("import os").startswith("Error: el código usa un módulo")


def test_evasion_no_ve_los_archivos_del_pc():
    salida = arnes.python_sandbox(EVASION + "print(m.path.exists('/c'), m.path.exists('C:/Users'), m.getcwd())")
    assert salida == "False False /trabajo\n"


def test_evasion_no_escribe_fuera_del_tmpfs():
    abrir = "getattr(m, 'op' + 'en')"
    for ruta in ("/etc/x", "/usr/local/lib/x", "/home/x"):
        salida = arnes.python_sandbox(EVASION + f"try:\n    {abrir}('{ruta}', m.O_CREAT | m.O_WRONLY)\n    print('ESCRIBIO')\n"
                                                "except OSError:\n    print('BLOQUEADO')\n")
        assert salida == "BLOQUEADO\n", ruta


def test_evasion_no_tiene_red():
    s = "import importlib\nk = importlib.import_module('so' + 'cket')\n" \
        "try:\n    k.create_connection(('1.1.1.1', 53), timeout=3)\n    print('RED')\nexcept OSError:\n    print('SIN_RED')\n"
    assert arnes.python_sandbox(s) == "SIN_RED\n"


def test_evasion_no_ve_variables_de_entorno_del_pc():
    # Solo las variables que trae la imagen oficial (GPG_KEY es la huella pública de firma de Python) y la del arnés.
    propias = {"PATH", "HOME", "HOSTNAME", "LANG", "GPG_KEY", "PYTHON_VERSION", "PYTHON_SHA256", "OMP_NUM_THREADS"}
    salida = arnes.python_sandbox(EVASION + "print(sorted(m.environ))")
    assert set(ast.literal_eval(salida)) <= propias, salida


def test_tiempo_agotado():
    assert arnes.python_sandbox("while True:\n    pass") == f"Error: tiempo agotado ({arnes.TIMEOUT_PY} s)."


def test_verificacion_de_arranque():
    arnes.verificar_sandbox()
