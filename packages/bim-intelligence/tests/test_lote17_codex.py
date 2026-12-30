"""Lote 17 (#1351): la derogación la decide el acto, no una mención en el título."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.normativa import estado_normativo  # noqa: E402


def test_mencionar_el_ras_2000_no_deroga_la_0330():
    p = dict(norm_type="RAS", norm_act="Resolución 0330", norm_year=2017, title="Comparación con RAS 2000")
    assert estado_normativo(p)["vigencia"].startswith("sin comprobar: Resolución 0330")
    assert estado_normativo(dict(norm_type="RAS", title="RAS 2000 Título B"))["vigencia"].startswith("no vigente")
