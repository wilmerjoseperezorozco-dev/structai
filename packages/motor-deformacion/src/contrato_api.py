"""Salida con contrato uniforme de motor-deformacion (#357).

Se agrega a la respuesta de /deform como campo `resultados` sin quitar los campos de siempre, para no romper la web.

Lo que el contrato deja escrito y la respuesta vieja no decía:
  - la deflexión es elástica con la inercia bruta: en concreto no considera fisuración (Ie de NSR-10 C.9.5.2.3) ni
    flujo plástico, así que subestima la deflexión real;
  - en concreto, el «esfuerzo de flexión» se compara contra f'c de una sección homogénea sin refuerzo. Eso no es una
    verificación de resistencia del Título C (que exige el diseño a flexión con el acero), así que no se reporta
    «cumple» de esfuerzo para concreto;
  - las dimensiones y el material salen de una plantilla de catálogo según la clase detectada, salvo la luz si se da.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Optional

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from .clasificador import elemento_desde_deteccion  # noqa: E402
from .engine import MotorDeformacion  # noqa: E402
from .models import CargaAplicada, ElementoEstructural, ResultadoDeformacion, TipoElemento  # noqa: E402

_REF_VIGA = "Euler-Bernoulli (viga elástica prismática); límite de servicio L/360 (NSR-10 Tabla C.9.5(b), cargas vivas inmediatas)"
_REF_PANDEO = "Pandeo de Euler y parábola de Johnson (mecánica de materiales)"


def _es_concreto(e: ElementoEstructural) -> bool:
    return "concreto" in e.material.nombre.lower()


def _finito(x: Optional[float]) -> Optional[float]:
    return x if x is not None and math.isfinite(x) else None


def analizar_con_contrato(clase: str, cargas: list[CargaAplicada], longitud: Optional[float] = None,
                          run_montecarlo: bool = True
                          ) -> tuple[Optional[ResultadoDeformacion], Optional[dict[str, ResultadoMotor]]]:
    """Devuelve (resultado de siempre, resultados con contrato). (None, None) si la clase no es analizable."""
    elemento = elemento_desde_deteccion(clase, longitud=longitud)
    if elemento is None:
        return None, None
    r = MotorDeformacion().analizar_elemento(elemento, cargas, run_montecarlo)
    return r, resultados_con_contrato(r, elemento, clase, longitud is None, run_montecarlo)


def resultados_con_contrato(r: ResultadoDeformacion, e: ElementoEstructural, clase: str, luz_de_plantilla: bool,
                            run_montecarlo: bool) -> dict[str, ResultadoMotor]:
    concreto = _es_concreto(e)
    base = [f"clase detectada «{clase}» → {e.tipo_elemento.value}, {e.material.nombre}",
            f"sección rectangular de plantilla; luz {e.longitud:g} m" + (" (de plantilla)" if luz_de_plantilla else " (dato)"),
            f"apoyo {e.condicion_apoyo.value}",
            "material elástico-lineal e isótropo"]
    adv_plantilla = ["Las dimensiones salen de una plantilla de catálogo, no del elemento real: mida la sección."]
    mc = (["Incertidumbre por Monte Carlo (N = 5000) sobre E, fy, dimensiones y cargas"]
          + ([r.supuesto_dependencia_cargas] if r.supuesto_dependencia_cargas else []) if run_montecarlo
          else ["Sin Monte Carlo"])
    out: dict[str, ResultadoMotor] = {}

    if e.tipo_elemento == TipoElemento.COLUMNA:
        pcr = _finito(r.carga_critica_pandeo)
        base.append("todas las cargas dadas actúan a la vez: las axiales se suman y los momentos también; para combinaciones "
                    "alternativas, un cálculo por cada una")
        adv = list(adv_plantilla)
        if concreto:
            adv.append("En concreto la carga de pandeo elástica no reemplaza la verificación de columnas esbeltas de "
                       "NSR-10 C.10.10 (EI efectiva, magnificación de momentos).")
        out["carga_critica_pandeo"] = ResultadoMotor(
            valor=round(pcr / 1e3, 2) if pcr is not None else None, unidad_si="kN",
            ecuacion="Pcr = π²·E·I/(K·L)² (Euler) o parábola de Johnson si λ < λc",
            referencia_normativa=_REF_PANDEO, supuestos=base + [f"K = {e.K:g}"] + mc,
            en_borde_dominio=pcr is None, advertencias=adv)
        fs = _finito(r.factor_seguridad)
        out["factor_seguridad_pandeo"] = ResultadoMotor(
            valor=round(fs, 3) if fs is not None else None, unidad_si="adimensional",
            ecuacion="FS = Pcr / P", referencia_normativa=_REF_PANDEO, supuestos=base + mc,
            en_borde_dominio=fs is None or fs < 1.0,
            advertencias=adv + (["P ≥ Pcr: la columna es inestable con esta carga."] if fs is not None and fs < 1 else []))
        return out

    flecha = r.deflexion_max * 1000
    adm = r.deflexion_admisible * 1000
    adv_def = list(adv_plantilla)
    if concreto:
        adv_def.append("Inercia bruta sin fisuración (Ie, NSR-10 C.9.5.2.3) ni flujo plástico: la deflexión real del "
                       "concreto es mayor.")
    out["deflexion_maxima"] = ResultadoMotor(
        valor={"deflexion_mm": round(flecha, 3), "admisible_mm": round(adm, 3),
               "cumple": bool(r.cumple_deflexion) and not concreto,
               **({"p05_mm": round(r.deflexion_p05 * 1000, 3), "p95_mm": round(r.deflexion_p95 * 1000, 3)}
                  if run_montecarlo else {})},
        unidad_si="mm", ecuacion="EI·v'''' = w(x), superposición de cargas; admisible = L/360",
        referencia_normativa=_REF_VIGA, supuestos=base + mc,
        en_borde_dominio=bool(adm > 0 and 0.9 <= flecha / adm <= 1.1),
        advertencias=adv_def + (["En concreto «cumple» se deja en falso: la deflexión con Ig no basta para "
                                 "aceptar el elemento."] if concreto else []))
    out["momento_maximo"] = ResultadoMotor(
        valor=round(r.momento_max / 1e3, 3), unidad_si="kN·m", ecuacion="M(x) por equilibrio y superposición",
        referencia_normativa="Estática de vigas", supuestos=base, en_borde_dominio=False)
    out["cortante_maximo"] = ResultadoMotor(
        valor=round(r.cortante_max / 1e3, 3), unidad_si="kN", ecuacion="V(x) = dM/dx",
        referencia_normativa="Estática de vigas", supuestos=base, en_borde_dominio=False)
    sigma = _finito(r.esfuerzo_flexion_max)
    out["esfuerzo_flexion"] = ResultadoMotor(
        valor={"esfuerzo_mpa": round(sigma / 1e6, 3) if sigma is not None else None,
               "referencia_mpa": round(e.material.fy / 1e6, 1),
               "cumple": None if concreto else bool(r.cumple_esfuerzo)},
        unidad_si="MPa", ecuacion="σ = M / S (sección homogénea); referencia = fy (o f'c en concreto)",
        referencia_normativa="Flexión elástica (Navier)", supuestos=base + mc, en_borde_dominio=sigma is None,
        advertencias=(["Concreto: σ = M/S de sección homogénea sin refuerzo comparada con f'c no es la verificación a "
                       "flexión del Título C de la NSR-10; «cumple» queda en null."] if concreto else []))
    return out
