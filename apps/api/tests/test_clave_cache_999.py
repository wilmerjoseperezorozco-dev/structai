"""#999: la clave de la caché de respuestas no puede ser la misma para dos consultas distintas."""
import main


def test_el_separador_no_mezcla_pregunta_y_norma():
    assert main._clave_cache_ask("x|y", "z", 5) != main._clave_cache_ask("x", "y|z", 5)


def test_la_misma_consulta_da_la_misma_clave():
    assert main._clave_cache_ask("Cuantía mínima", " NSR-10 ", 5) == main._clave_cache_ask("Cuantía mínima", "nsr-10", 5)
    assert main._clave_cache_ask("x", None, 5) == main._clave_cache_ask("x", "", 5) != main._clave_cache_ask("x", "", 6)
