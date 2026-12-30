import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalogo_motores as cm  # noqa: E402
import metricas_publicas as mp  # noqa: E402


def test_aviso_solo_si_hay_commits_y_pasaron_los_dias():
    tag = dt.date(2026, 11, 7)
    assert mp.aviso_version(tag, 290, dt.date(2026, 12, 2)) is None          # 25 días
    assert "commits sin publicar" in mp.aviso_version(tag, 290, dt.date(2027, 1, 5))
    assert mp.aviso_version(tag, 0, dt.date(2027, 1, 5)) is None             # nada que publicar


def test_metricas_salen_del_repo():
    m = mp.metricas()
    assert m["motores"] >= 20
    assert 0 < m["endpoints_tipados"] <= m["endpoints"]
    assert m["motores_con_contrato"] <= m["motores"]


def test_readme_usa_las_mismas_cifras_que_el_resumen_mensual():
    """#1220/#1138: los badges del README salen de la misma cuenta que el resumen mensual y se verifican en el CI."""
    import json
    m = mp.metricas()
    cat = [x for x in json.loads(cm.CATALOGO.read_text(encoding="utf-8"))["motores"]
           if x["paquete"] in set(cm.paquetes_motor())]
    v = cm.metricas(cat)
    assert int(v["motores"]) == m["motores"]
    assert v["pruebas_badge"].endswith("%2B") and int(v["pruebas_badge"][:-3].replace("%20", "")) == m["pruebas_motores"] // 100 * 100
    readme = cm.README_RAIZ.read_text(encoding="utf-8")
    assert cm.aplicar_metricas(readme, v) == readme


def test_una_metrica_sin_su_patron_falla_en_vez_de_quedar_vieja():
    import pytest
    with pytest.raises(SystemExit, match="aparece 0 veces"):
        cm.aplicar_metricas("README sin badges", {"motores": "1", "pruebas_badge": "1", "hipotesis": "1", "reglas": "1", "resto": "1"})


def test_los_veredictos_del_readme_suman_el_total():
    """#1138: la lista nombra todas las categorías; antes las exploratorias y no evaluables quedaban sin nombrar."""
    import json
    import re
    t = cm.README_RAIZ.read_text(encoding="utf-8")
    total = int(re.search(r"que lleva (\d+) hipótesis", t).group(1))
    principales = [int(re.search(rf"\n- (\d+) {x}", t).group(1)) for x in ("confirmadas", "no confirmadas", "con evidencia")]
    resto, detalle = re.search(r"\n- las demás (\d+): ([^\n]*)\.", t).groups()
    assert sum(principales) + int(resto) == total == len(json.loads(cm.HIPOTESIS.read_text(encoding="utf-8"))["hipotesis"])
    assert sum(map(int, re.findall(r"\d+", detalle))) == int(resto)


def test_un_veredicto_nuevo_sin_nombre_falla():
    import pytest
    with pytest.raises(SystemExit, match="sin nombre"):
        cm.resto_veredictos([{"veredicto": "OTRO"}])
