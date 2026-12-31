"""Modelo económico-ambiental del concreto (HIPÓTESIS de investigación; supuestos sin verificar marcados).

Mezcla: Abrams f_cm = 90/9^(a/c_ef), f_cm = f'c + 8.5 MPa, agua 190 kg/m3, ligante efectivo = cemento + 0.4·ceniza (k de EN 206), resistencia a 28 d.
Costo: ancla APU Barranquilla (consulta 2026-11-08) a ceniza = 0 + delta de cemento + ceniza (precio SUPUESTO, el APU no la tiene); el precio de 35 MPa
está extrapolado linealmente. CO2 (A1-A3): leído del registro data/factores_emision con factores_emision.py (cemento EPD 857 Argos Cartagena; Pardo 2022 el resto).
"""
from __future__ import annotations

import math

from . import factores_emision as _fe

PRECIO_ANCLA = {21.0: 688_796.0, 28.0: 822_510.0, 35.0: 822_510.0 + (822_510.0 - 688_796.0)}  # 35 extrapolado linealmente (SUPUESTO)
PRECIO_CEMENTO = 223.5; PRECIO_ACERO = 4_151.0; PRECIO_ENC = 23_500.0   # COP/kg, COP/kg, COP/m2 (encofrado solo material, punto medio 20-27 mil)
PRECIO_CENIZA = {"ceniza_150": 150.0, "ceniza_300": 300.0}                # COP/kg SUPUESTOS (sin dato)
FE = {rol: _fe.registro().factor(m).valor for rol, m in (_fe.MEZCLA | {"acero": _fe.ACERO}).items()}
FE_CEMENTO, FE_CEMENTO_BAJO = (_fe.registro().factor(m).valor for m in (_fe.CEMENTO, _fe.CEMENTO_BAJO))
FE_CEM = {f"{v:.3f}": v for v in (FE_CEMENTO_BAJO, FE_CEMENTO)}
AGUA, ADITIVO_FRAC = 190.0, 0.008


def mezcla(fc: float, x: float) -> dict:
    wc = math.log(90.0 / (fc + 8.5)) / math.log(9.0)
    b = AGUA / (wc * (1 - 0.6 * x))
    cem, ash = (1 - x) * b, x * b
    vol_agg = 1000.0 - cem / 3.15 - ash / 2.2 - AGUA - 20.0
    agg = vol_agg * 2.65
    return {"cem": cem, "ash": ash, "gru": 0.55 * agg, "fin": 0.45 * agg, "ref_cem": AGUA / wc, "wc": wc}


def ancla(fc: float) -> float:
    """Precio base del concreto a ceniza = 0, interpolado/extrapolado linealmente entre los anclajes del APU (21 y 28 MPa)."""
    return PRECIO_ANCLA[21.0] + (fc - 21.0) * (PRECIO_ANCLA[28.0] - PRECIO_ANCLA[21.0]) / 7.0


def costo_m3(fc, x, p_ash, mult=1.0):
    m = mezcla(fc, x)
    return mult * ancla(fc) + (m["cem"] - m["ref_cem"]) * PRECIO_CEMENTO + m["ash"] * p_ash


def co2_m3(fc, x, fe_cem=FE_CEMENTO):
    m = mezcla(fc, x)
    return m["cem"] * fe_cem + m["ash"] * FE["ceniza"] + m["gru"] * FE["grueso"] + m["fin"] * FE["fino"] + AGUA * FE["agua"] + (m["cem"] + m["ash"]) * ADITIVO_FRAC * FE["aditivo"]


from dataclasses import dataclass  # noqa: E402


@dataclass(frozen=True)
class Economia:
    """Precios (COP) y factores (kgCO2e/kg) del proyecto. Los valores por defecto son los de la línea base 2026-11."""
    mult_concreto: float = 1.0          # multiplica el precio ancla del APU del concreto
    p_acero: float = PRECIO_ACERO       # COP/kg
    p_encofrado: float = PRECIO_ENC     # COP/m2 (solo material)
    p_ceniza: float = 150.0             # COP/kg SUPUESTO
    fe_cemento: float = FE_CEMENTO      # EPD 857 Argos Cartagena
    fe_acero: float = FE["acero"]       # Pardo 2022
    lam_co2: float = 0.0                # COP por kg CO2e (precio sombra) para el objetivo mixto
    # INVIAS APU 2026-1, Atlántico Norte (0802): actividad 623,1 = 549.776 COP/m con 5,53 kg/m de torón a 10.790 COP/kg
    # -> parte sin torón 549.776 - 5,53 x 10.790 = 490.100 COP/m. El anclaje de la receta es en ROCA: en suelo es una cota de referencia.
    p_perforacion_m: float = 490_100.0  # COP por metro de tirante perforado, inyectado y tensado, sin el cordón
    p_cabeza_anclaje: float = 114_571.0  # COP por cabezal de tensionamiento de 12 torones (INVIAS B0033264)
    factor_precio_cordon: float = 2.6   # torón 10.790 COP/kg (INVIAS B0015150) / p_acero 4.151 = 2,6
    fecha_precios: str | None = None    # AAAA-MM a la que están expresados los precios; None = no declarada (no se puede indexar)
    sin_indexar: tuple[str, ...] = ()   # insumos que siguen en su fecha de origen después de `indexar_a` (#113)

    def procedencia_co2(self, x_ceniza: float = 0.0) -> dict:
        """Edición del registro, material y nivel de verificación de los factores con que esta economía calcula el CO₂e (#1381)."""
        return _fe.procedencia(self.fe_cemento, self.fe_acero, ceniza=x_ceniza > 0)

    def indexar_a(self, fecha: str, dominio: str = "Barranquilla AM", ruta=None) -> "Economia":
        """Copia con los precios llevados de `fecha_precios` a `fecha` (AAAA-MM) con el ICOCED del DANE por grupo de insumos.

        acero -> Acero corrugado; concreto (mult_concreto) -> Concreto común; encofrado -> Formaleta y accesorios;
        perforación -> Servicios de preliminares y cimentación; cabeza de anclaje -> Elementos metálicos. La ceniza no tiene serie y no cambia,
        ni el ajuste por cemento de `costo_m3` (PRECIO_CEMENTO): quedan en la fecha de origen y salen en `sin_indexar` (#113).
        El cordón sigue a p_acero por factor_precio_cordon. La base INVIAS 2026-1 está en julio de 2025 (encabezado FR-APU-1).
        """
        from dataclasses import replace

        from .indices_icoced import factor
        if self.fecha_precios is None:
            raise ValueError("Economia.fecha_precios no está declarada: no se sabe desde qué fecha indexar")
        d = self.fecha_precios

        def f(insumo: str) -> float:
            return factor(insumo, d, fecha, dominio, ruta)
        return replace(self, p_acero=self.p_acero * f("Acero corrugado"), mult_concreto=self.mult_concreto * f("Concreto común"),
                       p_encofrado=self.p_encofrado * f("Formaleta y accesorios"),
                       p_perforacion_m=self.p_perforacion_m * f("Servicios de preliminares y cimentación"),
                       p_cabeza_anclaje=self.p_cabeza_anclaje * f("Elementos metálicos"), fecha_precios=fecha,
                       sin_indexar=("ceniza", "ajuste por cemento de la mezcla") if fecha != d or self.sin_indexar else ())
