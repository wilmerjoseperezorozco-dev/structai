"""Versión del código con que calcula cada grupo de motores (#1588).

La web la guarda junto a cada cálculo; si después cambia, avisa que ese resultado viene de una versión anterior. Es la huella del
código y de sus datos, no un número que haya que acordarse de subir: un cambio que no altera resultados también la mueve, y
por eso el aviso dice que el resultado puede haber cambiado, no que esté mal.
"""
import hashlib
import sys
from functools import lru_cache
from pathlib import Path

PAQUETES = Path(__file__).resolve().parents[2] / "packages"
if str(PAQUETES / "dag-proyecto") not in sys.path:
    sys.path.append(str(PAQUETES / "dag-proyecto"))

# Solo los que se guardan en Proyectos. Todos suman contrato-motor, del que importan.
GRUPOS = {"aquai": ("motor-aquai",), "geopot": ("motor-geopot",), "vias": ("motor-vias",), "gerencia": ("motor-gerencia",),
          "concreto": ("motor-concreto",), "pilotes": ("motor-pilotes", "motor-geotecnia")}
# Datos que un motor lee fuera de su paquete: cambiar un factor de emisión cambia el resultado (#957).
DATOS_EXTERNOS = {"concreto": ("factores_emision", "precios_elementos")}


@lru_cache(maxsize=1)
def versiones() -> dict[str, str]:
    """12 cifras de la huella por grupo. Se calcula una vez por proceso."""
    from dag_proyecto.flujo import huella_de_archivos
    salida = {}
    for grupo, paquetes in GRUPOS.items():
        contrato = PAQUETES / "contrato-motor" / "contrato_motor"
        codigo = huella_de_archivos(*(PAQUETES / p / "src" for p in paquetes), contrato)
        datos = [PAQUETES / p / d for p in paquetes for d in ("data", "src") if (PAQUETES / p / d).is_dir()]
        datos += [contrato, *(PAQUETES.parent / "data" / d for d in DATOS_EXTERNOS.get(grupo, ()))]
        # Las 12 cifras salen de código y datos juntos: antes solo 4 eran de los datos y dos juegos distintos podían coincidir.
        todo = codigo + "".join(huella_de_archivos(*datos, patron=x) for x in ("*.json", "*.csv"))
        salida[grupo] = hashlib.sha256(todo.encode()).hexdigest()[:12]
    return salida
