import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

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
