"""Voz a texto para el chat y la bitácora de obra. El audio va a Groq (Whisper) y no se guarda ni se registra aquí.

El límite de tamaño es el de una petición a la Function URL de Lambda: 6 MB, y lo binario viaja en base64 (un tercio más).
"""
import logging
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

log = logging.getLogger("structai.voz")

MODELO = "whisper-large-v3-turbo"
MAX_BYTES = 4 * 1024 * 1024
TIMEOUT_S = 40.0
# Whisper usa esto como contexto de vocabulario; no es una instrucción.
VOCABULARIO = ("Bitácora de obra en Colombia: zapata, viga, columna, losa, estribos, formaleta, vaciado, concreto de 21 MPa, "
               "28 MPa, 3000 psi, varilla número 5, asentamiento, cilindros, SPT, NSR-10, interventoría, residente, eje B.")


class SinVoz(ValueError):
    """El audio no trae voz: Whisper inventa frases sobre el silencio, así que no se devuelve texto."""


class Transcripcion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    texto: str = Field(description="Lo dictado, sin corregir. Los números deben confirmarse antes de usarlos")
    duracion_s: float = Field(description="Duración del audio en segundos")


def extension(datos: bytes) -> str | None:
    """Formato según los primeros bytes: el tipo que declara el navegador no es confiable."""
    if datos[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    if datos[:4] == b"OggS":
        return "ogg"
    if datos[4:8] == b"ftyp":
        return "mp4"
    if datos[:4] == b"RIFF" and datos[8:12] == b"WAVE":
        return "wav"
    return None


def _campo(x: Any, nombre: str) -> Any:
    return x.get(nombre) if isinstance(x, dict) else getattr(x, nombre, None)


def transcribir(cliente: Any, datos: bytes, ext: str) -> Transcripcion:
    r = cliente.with_options(timeout=TIMEOUT_S).audio.transcriptions.create(
        model=MODELO, file=(f"nota.{ext}", datos), language="es", temperature=0, response_format="verbose_json", prompt=VOCABULARIO)
    # Los tramos en los que el modelo mismo cree que no hay voz se descartan.
    tramos = [t for t in (_campo(r, "segments") or []) if (_campo(t, "no_speech_prob") or 0) < 0.6]
    texto = " ".join(str(_campo(t, "text") or "").strip() for t in tramos).strip()
    if not texto:
        raise SinVoz
    return Transcripcion(texto=texto, duracion_s=round(float(_campo(r, "duration") or 0), 1))
