"""#1268: la API y la imagen de Lambda fijan OpenBLAS en un hilo antes de importar numpy.

Con los sistemas pequeños de los pórticos, OpenBLAS multihilo hacía cada solve unas 50 veces más lento
(0,19 s frente a 0,004 s por sistema de ~70 GDL), y el optimizador por pisos agotaba su tiempo sin buscar."""
from pathlib import Path

API = Path(__file__).resolve().parents[1]


def test_main_fija_openblas_antes_de_importar_numpy():
    texto = (API / "main.py").read_text(encoding="utf-8")
    i_fija = texto.index('os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")')
    for modulo in ("import numpy", "from fastapi", "from dotenv"):
        if modulo in texto:
            assert i_fija < texto.index(modulo), f"OPENBLAS_NUM_THREADS debe fijarse antes de «{modulo}»"


def test_imagenes_docker_fijan_openblas_en_un_hilo():
    for nombre in ("Dockerfile", "Dockerfile.lambda"):
        assert "OPENBLAS_NUM_THREADS=1" in (API / nombre).read_text(encoding="utf-8"), nombre
