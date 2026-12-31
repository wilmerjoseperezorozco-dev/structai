"""
AquaAI — Módulo dotación y caudales de diseño
Referencia: Resolución 0330 de 2017, Arts. 43-44 (dotación), 47 (factores K1/K2)
            y 70 (caudal contra incendio)

Caudales calculados:
  Qp   — Caudal promedio diario (L/s)
  Qmd  — Caudal máximo diario   (L/s)  = Qp × fmd (K1)
  Qmh  — Caudal máximo horario  (L/s)  = Qmd × fmh (K2)
  Qci  — Caudal mínimo contra incendio (L/s) — Art. 70. No es adicional a Qmh:
         la red debe poder entregarlo durante el período de diseño.

Ningún valor se pide a un LLM. Toda la lógica es determinística.
"""

from .schemas import CaudalesRequest, CaudalesResponse
from .ras2000_tablas import (
    dotacion_neta_maxima,
    factores_consumo_maximos,
    caudal_incendio_minimo,
)

# Conversión: L/hab/día  →  L/s  para N habitantes
# Q [L/s] = (dotacion [L/hab/día] × N [hab]) / 86400 [s/día]
_SEG_POR_DIA = 86_400


def calcular_caudales(req: CaudalesRequest) -> CaudalesResponse:
    # 1. Dotación neta (tope legal por altura, Art. 43 Tabla 1, o valor manual)
    advertencias: list[str] = []
    tope = dotacion_neta_maxima(req.altura_msnm)
    if req.dotacion_manual is not None:
        dot_neta = req.dotacion_manual
        origen = "dato_del_usuario"
        norma_ref = (
            "Res. 0330-2017 Art. 43 — Dotación ingresada manualmente por el "
            "usuario (debe sustentarse en datos históricos reales de consumo)"
        )
        if dot_neta > tope:                    # #691: «en todos los casos» el valor no puede superar la Tabla 1
            advertencias.append(
                f"NO APTO PARA DISEÑO: la dotación neta ingresada ({dot_neta:g} L/hab·día) supera el máximo del Art. 43, Tabla 1, para "
                f"{req.altura_msnm:g} m s.n.m. ({tope:g} L/hab·día), que rige en todos los casos. Los caudales son solo un escenario.")
    else:
        dot_neta = tope
        origen = "tope_normativo"
        # Decisión de diseño (#435, 2026-12-09): sin consumo histórico se usa el tope, pero se dice explícitamente.
        advertencias.append(
            f"Se usó el TOPE de la Tabla 1 del Art. 43 ({dot_neta:.0f} L/hab·día) porque no se ingresó una dotación. "
            "El Art. 43 de la Res. 0330 de 2017 pide determinar la dotación neta con consumos históricos consistentes "
            "del prestador o del SUI: el tope es el máximo permitido, no el valor de diseño. Con el tope, los caudales "
            "(Qp, Qmd, Qmh) y lo que se dimensiona con ellos quedan en el límite superior. Ingrese la dotación histórica "
            "en `dotacion_manual` si la tiene.")
        norma_ref = (
            f"Res. 0330-2017 Art. 43, Tabla 1 — Altura {req.altura_msnm:.0f} "
            f"m s.n.m.: dotación neta máxima {dot_neta:.0f} L/hab/día "
            f"(tope legal; use datos históricos reales del SUI o del "
            f"prestador cuando estén disponibles)"
        )

    # 2. Dotación bruta (incluye pérdidas)
    perdidas = req.perdidas_pct / 100.0
    dot_bruta = dot_neta / (1 - perdidas)

    # 3. Caudal promedio diario
    Qp = (dot_bruta * req.poblacion_diseno) / _SEG_POR_DIA

    # 4. Factores de mayoración K1/K2 y caudales máximos (Art. 47, Parágrafo 2)
    tope_k1, tope_k2 = factores_consumo_maximos(req.poblacion_diseno)
    if req.factor_k1 is None:
        fmd, fmh, origen_k = tope_k1, tope_k2, "tope_normativo"
        advertencias.append(
            f"ESCENARIO PRELIMINAR: se usaron los TOPES K1 = {tope_k1:g} y K2 = {tope_k2:g} porque no se declararon factores. "
            "El Art. 47 (parágrafo 2) de la Res. 0330 de 2017 pide calcularlos con registros de macromedición o, si no "
            "existen, justificar el valor. Declárelos en `factor_k1` y `factor_k2` con su respaldo.")
    else:
        fmd, fmh, origen_k = req.factor_k1, req.factor_k2, req.origen_factores
        for nombre, v, tope in (("K1", fmd, tope_k1), ("K2", fmh, tope_k2)):
            if v > tope:
                advertencias.append(
                    f"{nombre} = {v:g} supera el máximo de {tope:g} del Art. 47 (parágrafo 2) para {req.poblacion_diseno} "
                    "habitantes («en ningún caso»): NO APTO PARA DISEÑO. Revise la macromedición o el valor adoptado.")
    cumple_k = fmd <= tope_k1 and fmh <= tope_k2
    Qmd = Qp * fmd
    Qmh = Qmd * fmh

    # 5. Caudal mínimo contra incendio (Art. 70)
    Qci = caudal_incendio_minimo(req.poblacion_diseno, req.zona_incendio.value)
    if "zona_incendio" not in req.model_fields_set:
        densa = max(caudal_incendio_minimo(req.poblacion_diseno, z.value) for z in type(req.zona_incendio))
        if densa > Qci:
            advertencias.append(f"No se declaró el tipo de zona: el caudal de incendio de {Qci:g} L/s supone vivienda unifamiliar. En zona "
                                f"densa, multifamiliar, comercial o industrial serían {densa:g} L/s (Art. 70). Declárelo en `zona_incendio`.")

    return CaudalesResponse(
        dotacion_lhd=round(dot_neta, 2),
        dotacion_bruta_lhd=round(dot_bruta, 2),
        dotacion_maxima_lhd=tope,
        cumple_dotacion_maxima=dot_neta <= tope,
        cumple_factores_maximos=cumple_k,
        apto_para_diseno=dot_neta <= tope and cumple_k,
        Qp_ls=round(Qp, 4),
        Qmd_ls=round(Qmd, 4),
        Qmh_ls=round(Qmh, 4),
        Qci_ls=Qci,
        fmd=fmd,
        fmh=fmh,
        origen_factores=origen_k,
        respaldo_factores=req.respaldo_factores,
        norma_ref=norma_ref,
        origen_dotacion=origen,
        advertencias=advertencias,
    )
