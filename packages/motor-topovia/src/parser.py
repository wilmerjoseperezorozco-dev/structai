"""
══════════════════════════════════════════════════════════════
MOTOR TOPOVÍA — PARSER DE ARCHIVOS DE CAMPO
Lee archivos de estaciones totales (CSV, GSI Leica, RAW Topcon)
y los convierte a objetos Punto/Vertice normalizados.
══════════════════════════════════════════════════════════════
"""
import csv
import io
import math
import re
from pathlib import Path
from typing import Optional
from .models import Punto, Vertice


def detectar_formato(ruta: Path) -> str:
    """Detecta el formato del archivo de campo."""
    ext = ruta.suffix.lower()
    if ext == ".gsi":
        return "gsi"
    if ext == ".raw":
        return "raw"
    if ext in (".csv", ".txt"):
        with open(ruta, "r", encoding="utf-8-sig") as f:
            primera = f.readline()
        if "," in primera or ";" in primera:
            return "csv"
        if "*" in primera:
            return "gsi"
    return "csv"


def _numero(texto: str, que: str, coma_decimal: bool = False) -> float:
    t = texto.strip()
    if not t:
        raise ValueError(f"falta {que}")
    try:
        v = float(t.replace(",", ".") if coma_decimal else t)
    except ValueError:
        raise ValueError(f"{que} «{t}» no es un número") from None
    if not math.isfinite(v):
        raise ValueError(f"{que} «{t}» no es finito")
    return v


def _es_numero(texto: str) -> bool:
    try:
        float(texto)
    except ValueError:
        return False
    return True


def _exigir_filas(ruta: Path, malas: list[str]) -> None:
    """Un punto que no se pudo leer detiene la importación: perderlo en silencio cambia el levantamiento (#443)."""
    if malas:
        resto = f" y {len(malas) - 10} más" if len(malas) > 10 else ""
        raise ValueError(f"{Path(ruta).name}: {len(malas)} fila(s) sin leer. " + "; ".join(malas[:10]) + resto)


_COL_NORTE = re.compile(r"^(n|norte|nort[a-z]*|north[a-z]*|y|lat[a-z]*|(coord[a-z]*[ ._]*)(n|norte|y))(_m)?\b", re.I)
_COL_ESTE = re.compile(r"^(e|este|east[a-z]*|x|lon[a-z]*|(coord[a-z]*[ ._]*)(e|este|x))(_m)?\b", re.I)


def _es_encabezado(campos: list[str]) -> bool:
    """La segunda y la tercera columna traen los NOMBRES de las coordenadas. Que no tengan dígitos no basta: un primer punto con las
    coordenadas dañadas se tomaba por encabezado y se perdía sin aviso (#443)."""
    if len(campos) < 3:
        return False
    a, b = campos[1].strip(), campos[2].strip()
    if (_COL_ESTE.match(a) and _COL_NORTE.match(b)) and not {a.lower()[:1], b.lower()[:1]} <= {"x", "y"}:
        raise ValueError(f"el encabezado trae «{a}» antes que «{b}» y el orden es ID, Norte, Este, Cota: cambie las columnas")
    return bool((_COL_NORTE.match(a) and _COL_ESTE.match(b)) or (_COL_ESTE.match(a) and _COL_NORTE.match(b)))


def leer_csv(ruta: Path, cota_si_falta: Optional[float] = None) -> list[Punto]:
    """
    Lee CSV con columnas: ID, Norte, Este, Cota[, Descripción]
    Detecta el separador (coma o punto y coma); con punto y coma acepta coma decimal.

    Una cota vacía es un error salvo que se dé `cota_si_falta`: 0 m es una cota real, no «sin dato» (#443).
    """
    with open(ruta, "r", encoding="utf-8-sig", newline="") as f:
        contenido = f.read()
    sep = ";" if ";" in contenido.split("\n")[0] else ","
    lector = csv.reader(io.StringIO(contenido), delimiter=sep)
    puntos: list[Punto] = []
    malas: list[str] = []
    primera = True
    for campos in lector:
        if not any(c.strip() for c in campos):
            continue
        if primera:
            primera = False
            if _es_encabezado(campos):
                continue
        try:
            if len(campos) < 3:
                raise ValueError("tiene menos de 3 columnas")
            sin_cota = len(campos) < 4 or not campos[3].strip()
            puntos.append(Punto(
                id=campos[0].strip(), norte=_numero(campos[1], "Norte", sep == ";"), este=_numero(campos[2], "Este", sep == ";"),
                cota=cota_si_falta if sin_cota and cota_si_falta is not None else _numero("" if sin_cota else campos[3], "la cota", sep == ";"),
                descripcion=campos[4].strip() if len(campos) > 4 else ""))
        except ValueError as e:
            malas.append(f"línea {lector.line_num}: {e}")
    _exigir_filas(ruta, malas)
    return puntos


# Código de unidad de una palabra GSI (sexto carácter) → metros por unidad del último dígito. Los códigos en pies no se leen.
_GSI_METROS = {"0": 1e-3, "6": 1e-4, "8": 1e-5}


def _gsi_metros(palabra: str, que: str) -> float:
    """Palabra GSI-8 o GSI-16: WI (2), información (4, el último es la unidad), signo (1) y dígitos."""
    if len(palabra) < 8 or palabra[6] not in "+-" or not palabra[7:].isdigit():
        raise ValueError(f"{que} «{palabra}» no es una palabra GSI válida")
    if palabra[5] not in _GSI_METROS:
        raise ValueError(f"{que}: unidad GSI «{palabra[5]}» no soportada (solo metros: 0, 6 y 8)")
    return int(palabra[6:]) * _GSI_METROS[palabra[5]]


def leer_gsi_leica(ruta: Path, cota_si_falta: Optional[float] = None) -> list[Punto]:
    """
    Lee GSI-8 y GSI-16 de Leica (GSI ONLINE for Leica TPS and DNA, formato de palabra y tabla de unidades).
    Campos: 11=ID, 81=Este, 82=Norte, 83=Cota. Respeta el signo y la unidad de cada palabra (#443).
    """
    puntos: list[Punto] = []
    malas: list[str] = []
    with open(ruta, "r", encoding="utf-8-sig") as f:
        for i, linea in enumerate(f, 1):
            datos = {c[:2]: c for c in (x.lstrip("*") for x in linea.split())}
            if "81" not in datos and "82" not in datos:
                continue                                          # observación sin coordenadas
            try:
                if "81" not in datos or "82" not in datos:
                    raise ValueError("trae una sola coordenada (81 o 82)")
                if "83" in datos:
                    cota = _gsi_metros(datos["83"], "la cota")
                elif cota_si_falta is not None:
                    cota = cota_si_falta
                else:
                    raise ValueError("falta la cota (83)")
                puntos.append(Punto(id=datos.get("11", "")[7:].lstrip("0") or "P", norte=_gsi_metros(datos["82"], "Norte"),
                                    este=_gsi_metros(datos["81"], "Este"), cota=cota))
            except ValueError as e:
                malas.append(f"línea {i}: {e}")
    _exigir_filas(ruta, malas)
    return puntos


def leer_raw_topcon(ruta: Path) -> list[Punto]:
    """
    Lee formato RAW de Topcon (GTS/GPT series).
    Líneas CO=comentario, SS/SD=observación, ST=estación.
    Busca coordenadas en líneas con formato: ID,N,E,Z

    Una línea con alguno de los tres campos numérico es un registro de coordenadas: si otro no se puede leer, la importación se
    detiene y dice cuál (#443). Sin ningún campo numérico es otro registro (observación, encabezado) y se salta.
    """
    puntos: list[Punto] = []
    malas: list[str] = []
    with open(ruta, "r", encoding="utf-8-sig") as f:
        for i, linea in enumerate(f, 1):
            linea = linea.strip()
            if linea.startswith("CO") or not linea:
                continue
            partes = linea.split(",")
            if len(partes) >= 5:
                if not any(_es_numero(x) for x in partes[2:5]):
                    continue
                try:
                    norte, este, cota = (_numero(x, que) for x, que in zip(partes[2:5], ("la norte", "la este", "la cota")))
                    puntos.append(Punto(id=partes[1].strip(), norte=norte, este=este, cota=cota))
                except ValueError as e:
                    malas.append(f"línea {i}: {e}")

    _exigir_filas(ruta, malas)
    return puntos


def importar_puntos(ruta: str | Path) -> list[Punto]:
    """
    Importa puntos de cualquier formato soportado.
    Detecta automáticamente el formato del archivo.
    """
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(f"Archivo no encontrado: {ruta}")

    formato = detectar_formato(ruta)

    if formato == "gsi":
        return leer_gsi_leica(ruta)
    elif formato == "raw":
        return leer_raw_topcon(ruta)
    else:
        return leer_csv(ruta)


def exportar_replanteo_csv(
    puntos: list[Punto],
    ruta: str | Path,
    separador: str = ",",
) -> None:
    """
    Exporta puntos en CSV para cargar en estación total.
    Formato: ID,Norte,Este,Cota,Descripción
    """
    ruta = Path(ruta)
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=separador)
        writer.writerow(["ID", "Norte", "Este", "Cota", "Descripcion"])
        for p in puntos:
            writer.writerow([p.id, f"{p.norte:.4f}", f"{p.este:.4f}", f"{p.cota:.3f}", p.descripcion])
