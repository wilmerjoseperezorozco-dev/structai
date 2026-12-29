"""#1395: el aviso de arranque describe la cadena real (Groq -> OpenAI) y no nombra proveedores retirados."""
import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "structai"))

import rag_multi_norma as r  # noqa: E402


def test_el_aviso_nombra_solo_los_proveedores_que_el_codigo_llama():
    cadena = inspect.getsource(r._llamar_llm_con_respaldo)
    assert cadena.index("_llamar_groq(") < cadena.index("openai_client.chat")
    assert "groq_client.chat" in inspect.getsource(r._llamar_groq)
    assert "Groq -> OpenAI" in r.AVISO_SIN_RESPALDO and "tercer" not in r.AVISO_SIN_RESPALDO
    assert "nvidia" not in (r.AVISO_SIN_RESPALDO + cadena).lower()
