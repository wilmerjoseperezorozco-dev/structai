"""Salida con contrato uniforme de motor-redes (#138): red mallada en estado permanente (método del gradiente)."""
import math
import sys
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from .gradiente import resolver_red  # noqa: E402

_MARGEN_BORDE = 0.10           # a menos de 10 % de un límite declarado, el veredicto es sensible a la incertidumbre
_FRAC_CURVA_BOMBA = 0.8        # sobre el 80 % del caudal de carga nula la parábola es una extrapolación poco fiable
_D_MIN_HW_M = 0.05             # Hazen-Williams: diámetros < 50 mm fuera de validez
_V_MIN_HW_MS = 0.1             # a muy baja velocidad Hazen-Williams subestima la pérdida
_C_HW_RANGO = (60.0, 160.0)    # rango práctico de Hazen-Williams; fuera de él el coeficiente es sospechoso


class NudoRed(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, strict=True, extra="forbid")
    id: str = Field(..., min_length=1, max_length=40)
    cota_m: float = Field(..., ge=-500, le=6000, allow_inf_nan=False)
    demanda_m3s: float = Field(default=0.0, ge=0, le=100, allow_inf_nan=False)
    carga_fija_m: Optional[float] = Field(default=None, ge=-500, le=7000, allow_inf_nan=False,
                                          description="Carga total (cota piezométrica) de un embalse o tanque de nivel constante")


class TramoRed(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, strict=True, extra="forbid")
    id: str = Field(..., min_length=1, max_length=40)
    desde: str = Field(..., min_length=1, max_length=40)
    hasta: str = Field(..., min_length=1, max_length=40)
    longitud_m: float = Field(..., ge=1e-2, le=200000, allow_inf_nan=False)
    diametro_m: float = Field(..., ge=1e-3, le=5, allow_inf_nan=False)
    c_hw: float = Field(..., ge=10, le=200, allow_inf_nan=False, description="Coeficiente de Hazen-Williams")


class BombaRed(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, strict=True, extra="forbid")
    id: str = Field(..., min_length=1, max_length=40)
    desde: str = Field(..., min_length=1, max_length=40)
    hasta: str = Field(..., min_length=1, max_length=40)
    h0_m: float = Field(..., gt=0, le=2000, allow_inf_nan=False, description="Carga de cierre (Q = 0) de la curva H = h0 − a·Q²")
    a_s2m5: float = Field(..., gt=0, le=1e9, allow_inf_nan=False, description="Coeficiente de la curva, en s²/m⁵")


class ValvulaRed(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, strict=True, extra="forbid")
    id: str = Field(..., min_length=1, max_length=40)
    desde: str = Field(..., min_length=1, max_length=40)
    hasta: str = Field(..., min_length=1, max_length=40)
    diametro_m: float = Field(..., ge=1e-3, le=5, allow_inf_nan=False)
    k: float = Field(..., ge=1e-3, le=1e6, allow_inf_nan=False, description="Coeficiente de pérdida local, h = K·v²/2g")


class SolicitudRed(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, strict=True, extra="forbid")
    nodos: list[NudoRed] = Field(..., min_length=2, max_length=2000)
    tramos: list[TramoRed] = Field(..., min_length=1, max_length=4000)
    bombas: list[BombaRed] = Field(default_factory=list, max_length=200)
    valvulas: list[ValvulaRed] = Field(default_factory=list, max_length=500)
    presion_min_m: Optional[float] = Field(default=None, ge=0, le=500, allow_inf_nan=False,
                                           description="Presión mínima de servicio exigida (m.c.a.); null = no se verifica")
    presion_max_m: Optional[float] = Field(default=None, gt=0, le=500, allow_inf_nan=False)
    velocidad_max_ms: Optional[float] = Field(default=None, gt=0, le=20, allow_inf_nan=False)

    @model_validator(mode="after")
    def _limites_de_presion(self):
        if self.presion_min_m is not None and self.presion_max_m is not None and self.presion_min_m > self.presion_max_m:
            raise ValueError(f"presion_min_m ({self.presion_min_m:g}) es mayor que presion_max_m ({self.presion_max_m:g}): "
                             "ningún nudo puede cumplir los dos (#1086)")
        return self


def limites_evaluados(s: SolicitudRed) -> tuple[bool, list[str]]:
    """Si algún límite declarado tuvo dónde medirse, y el aviso del que no (#138). La presión se mide en nudos libres: con solo
    embalses, declarar una presión mínima no verificaba nada y aun así salía «cumple»."""
    presion = s.presion_min_m is not None or s.presion_max_m is not None
    libres = any(n.carga_fija_m is None for n in s.nodos)
    aviso = ["Se declaró un límite de presión, pero la red no tiene nudos libres: ese límite no se verificó."] \
        if presion and not libres else []
    return s.velocidad_max_ms is not None or (presion and libres), aviso


def limites_detalle(res: dict, s: SolicitudRed):
    """Incumplimientos como (clave, exceso relativo, mensaje) y marca de cercanía a un límite. Verifica presión en nudos libres
    y velocidad en tuberías y válvulas."""
    items, borde = [], False
    libres = [n.id for n in s.nodos if n.carga_fija_m is None]
    for nid in libres:
        p = res["nodos"][nid]["presion_m"]
        if s.presion_min_m is not None:
            if p < s.presion_min_m:
                items.append((f"nudo {nid} min", (s.presion_min_m - p) / max(s.presion_min_m, 1e-9),
                              f"nudo {nid}: presión {p:.2f} m < mínima {s.presion_min_m:g} m"))
            elif p < s.presion_min_m * (1 + _MARGEN_BORDE):
                borde = True
        if s.presion_max_m is not None:
            if p > s.presion_max_m:
                items.append((f"nudo {nid} max", (p - s.presion_max_m) / s.presion_max_m,
                              f"nudo {nid}: presión {p:.2f} m > máxima {s.presion_max_m:g} m"))
            elif p > s.presion_max_m * (1 - _MARGEN_BORDE):
                borde = True
    if s.velocidad_max_ms is not None:
        for etiqueta, grupo in (("tramo", res["tramos"]), ("válvula", res.get("valvulas", {}))):
            for eid, v in grupo.items():
                vel = v["velocidad_ms"]
                if vel > s.velocidad_max_ms:
                    items.append((f"{etiqueta} {eid} vel", (vel - s.velocidad_max_ms) / s.velocidad_max_ms,
                                  f"{etiqueta} {eid}: velocidad {vel:.2f} m/s > máxima {s.velocidad_max_ms:g} m/s"))
                elif vel > s.velocidad_max_ms * (1 - _MARGEN_BORDE):
                    borde = True
    return items, borde


def bombas_fuera_de_curva(res: dict) -> list[str]:
    """Bombas cuyo caudal pasa el de carga nula: la parábola da carga ≤ 0, o sea que la bomba frenaría el agua en vez de empujarla
    (#138). Ahí la curva no describe la bomba, así que no se puede dar un veredicto de cumplimiento."""
    return [bid for bid, v in res.get("bombas", {}).items() if v["carga_m"] <= 0]


def aviso_fuera_de_curva(ids: list) -> list[str]:
    return [f"Las bombas {ids} trabajan más allá del caudal de carga nula de su curva (carga ≤ 0 m): la parábola no representa ese punto "
            "y no se da veredicto de cumplimiento. Revise la curva, o si la red necesita esa bomba."] if ids else []


def _verificar_limites(res: dict, s: SolicitudRed):
    items, borde = limites_detalle(res, s)
    return [m for _, _, m in items], borde


def banderas(s: SolicitudRed, res: dict, excluir_nudos=()) -> dict:
    """Condiciones de validez/cercanía comunes al estado permanente y al periodo extendido."""
    return {
        "fuera_c": [t.id for t in s.tramos if not (_C_HW_RANGO[0] <= t.c_hw <= _C_HW_RANGO[1])],
        "presiones_neg": [nid for nid, v in res["nodos"].items() if v["presion_m"] < 0 and nid not in excluir_nudos],
        "finos": [t.id for t in s.tramos if t.diametro_m < _D_MIN_HW_M],
        "lentos": [tid for tid, v in res["tramos"].items() if v["velocidad_ms"] < _V_MIN_HW_MS],
        "lejos": [b.id for b in s.bombas if res["bombas"][b.id]["caudal_m3s"] > _FRAC_CURVA_BOMBA * math.sqrt(b.h0_m / b.a_s2m5)],
    }


# #992: por debajo de la atmosférica no es lo mismo que en la presión de vapor; la cavitación se evalúa en contrato_ariete.
PRESION_NEGATIVA = ("la red no puede entregar esas demandas con esa presión (el cálculo las impone fijas). Revise cotas, "
                    "fuente, diámetros y demandas. No indica por sí sola cavitación: eso exige la presión absoluta y la de vapor")


def unir_banderas(lista: list) -> dict:
    claves = ("fuera_c", "presiones_neg", "finos", "lentos", "lejos")
    return {k: sorted({x for b in lista for x in b[k]}) for k in claves}


def notas_banderas(b: dict):
    """(hay_borde, supuestos) a partir de las banderas."""
    notas = []
    if b["fuera_c"]:
        notas.append(f"Coeficiente C fuera de {_C_HW_RANGO[0]:g}–{_C_HW_RANGO[1]:g} en los tramos {b['fuera_c']}: revisar material y edad de la tubería.")
    if b["presiones_neg"]:
        notas.append(f"Presión manométrica negativa en {b['presiones_neg']}: {PRESION_NEGATIVA}.")
    if b["lejos"]:
        notas.append(f"Bombas {b['lejos']} operan sobre el {_FRAC_CURVA_BOMBA * 100:g} % del caudal de carga nula de su parábola: ajuste poco fiable.")
    if b["finos"]:
        notas.append(f"Diámetro < {_D_MIN_HW_M * 1000:g} mm en los tramos {b['finos']}: fuera del dominio de validez de Hazen-Williams.")
    if b["lentos"]:
        notas.append(f"Velocidad < {_V_MIN_HW_MS:g} m/s en los tramos {b['lentos']}: Hazen-Williams subestima la pérdida a velocidades muy bajas.")
    return bool(notas), notas


def red_permanente_contrato(s: SolicitudRed) -> ResultadoMotor:
    res = resolver_red([n.model_dump() for n in s.nodos], [t.model_dump() for t in s.tramos],
                       bombas=[b.model_dump() for b in s.bombas],
                       valvulas=[v.model_dump() for v in s.valvulas])
    incumple, borde = _verificar_limites(res, s)
    bd = banderas(s, res)
    incumple.extend(f"nudo {nid}: presión manométrica negativa ({res['nodos'][nid]['presion_m']:.2f} m); {PRESION_NEGATIVA}"
                    for nid in bd["presiones_neg"])
    hay_borde, notas = notas_banderas(bd)
    borde = borde or hay_borde
    hay_limites, sin_medir = limites_evaluados(s)
    fuera = bombas_fuera_de_curva(res)
    supuestos = [
        "Estado permanente con demandas constantes en los nudos; sin tanques de nivel variable ni periodo extendido.",
        "Pérdidas por fricción de Hazen-Williams en SI (h = 10,67·L·Q^1,852/(C^1,852·D^4,871)); sin pérdidas menores (accesorios).",
        "Hazen-Williams es válido para agua a temperatura ambiente en flujo turbulento y diámetros ≥ 50 mm; a velocidades muy bajas subestima la pérdida.",
        "Los nudos con carga fija son embalses o tanques de nivel constante: el caudal que entregan sale de la solución, no es dato.",
        "El caudal es positivo de «desde» hacia «hasta»; el signo no es un error si el sentido real es inverso.",
        "Las presiones son carga de presión (carga total − cota); presión negativa indica nudo por encima de la línea piezométrica.",
        "Límites de presión y velocidad: los fija quien consulta; el motor no asume valores de norma (verificar en la Res. 0330/2017, arts. 61 y 62, y sus modificaciones; derogó el RAS 2000).",
        "Las bombas se modelan con la curva parabólica H = h0 − a·Q² (Q ≥ 0), sin curva de eficiencia, NPSH, velocidad variable ni válvula "
        "de retención: la curva real del fabricante puede diferir lejos del punto de ajuste.",
        "Las válvulas son de pérdida local (h = K·v²/2g, K constante): no se modelan reductoras de presión, de retención ni de control "
        "por consigna, y K no varía con la apertura ni con el número de Reynolds.",
        "Resolución numérica: caudales cuya pérdida de carga queda bajo ~1e-12 m (redondeo de una carga de decenas de metros) no se distinguen de cero.",
        "Método del gradiente (Todini y Pilati, 1988) con Newton-Raphson y reducción de paso; si no converge falla con error.",
    ]
    if not hay_limites and not sin_medir:
        supuestos.append("No se declaró ningún límite de servicio: no se verificó cumplimiento.")
    supuestos.extend(notas)
    return ResultadoMotor(
        valor={**res, "incumplimientos": incumple, "limites_verificados": hay_limites,
               "cumple": False if incumple else (True if hay_limites and not fuera else None)},
        unidad_si="Caudal en m³/s; carga y presión en m; velocidad en m/s",
        ecuacion="h = r·Q·|Q|^0,852, r = 10,67·L/(C^1,852·D^4,871); continuidad ΣQ = demanda en cada nudo libre; Σh = 0 en cada malla",
        referencia_normativa="Todini y Pilati (1988) · Hazen-Williams · Res. 0330/2017 (límites a cargo del usuario)",
        supuestos=supuestos,
        advertencias=sin_medir + aviso_fuera_de_curva(fuera),
        en_borde_dominio=bool(borde or fuera),
    )
