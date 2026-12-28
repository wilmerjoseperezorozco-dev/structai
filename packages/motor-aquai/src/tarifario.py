"""
AquaAI — Motor tarifario CRA

  Cargo fijo        = CMA                [$/suscriptor/mes]
  Cargo por consumo = CMI + CMO + CMT    [$/m³ facturado]

El CMA va solo en el cargo fijo (Concepto CRA 131521 de 2025); sumarlo también al consumo lo cobraba dos veces (#1616).

Rangos de consumo por altitud promedio del municipio (Res. CRA 750/2016, art. 3), en m³ por suscriptor al mes:
  más de 2.000 m s. n. m.: básico 11, complementario hasta 22
  1.000 a 2.000          : básico 13, complementario hasta 26
  menos de 1.000         : básico 16, complementario hasta 32

Subsidios y aportes: los fija el concejo municipal dentro de los límites de la Ley 1450/2011, art. 125. El subsidio cubre el cargo
fijo y el consumo básico (Decreto 1077/2015, art. 2.3.4.1.1.3, según el Concepto CRA 71611 de 2023); el estrato 4 ni recibe ni aporta.
"""

from .schemas_tarifario import (
    TarifaRequest, TarifaResponse, TipoPrestador,
    ComponenteTarifa, TarifaEstrato,
)

# clima → (básico, tope del complementario)
RANGOS_CONSUMO: dict[str, tuple[float, float]] = {"frio": (11.0, 22.0), "templado": (13.0, 26.0), "calido": (16.0, 32.0)}

# Límites de la Ley 1450/2011, art. 125: tope del subsidio (+) y mínimo del aporte (−)
LIMITES_LEGALES: dict[str, float] = {"1": 0.70, "2": 0.40, "3": 0.15, "4": 0.0, "5": -0.50, "6": -0.60,
                                     "comercial": -0.50, "industrial": -0.30, "oficial": 0.0}

NORMA_REF: dict[str, str] = {
    "grande":  "Res. CRA 688/2014 — Prestadores de más de 5.000 suscriptores",
    "pequeno": "Res. CRA 825/2017 — Pequeños prestadores (≤ 5.000 suscriptores)",
    "rural":   "Res. CRA 844/2018 — Esquemas diferenciales en zona rural",
}


def clima_por_altitud(altitud_msnm: float) -> str:
    return "frio" if altitud_msnm > 2000 else "templado" if altitud_msnm >= 1000 else "calido"


# ─── Motor de cálculo ─────────────────────────────────────────────────────────

def calcular_tarifa(req: TarifaRequest) -> TarifaResponse:
    clima   = req.clima.lower()
    advertencias: list[str] = []

    if clima not in RANGOS_CONSUMO:
        raise ValueError(f"Clima '{clima}' no reconocido. Use: frio | templado | calido")
    if req.altitud_msnm is not None and clima_por_altitud(req.altitud_msnm) != clima:
        raise ValueError(f"A {req.altitud_msnm:g} m s. n. m. corresponde el rango «{clima_por_altitud(req.altitud_msnm)}» y se pidió «{clima}» "
                         "(Res. CRA 750/2016, art. 3)")
    cb, cc_lim = RANGOS_CONSUMO[clima]

    factor_perdidas = 1 / (1 - req.factor_perdidas) if req.base_costos == "m3_producido" else 1.0
    cargo_fijo = req.costo_medio_administracion_cma
    cc = (req.costo_medio_inversion_cmi + req.costo_medio_operacion_cmo) * factor_perdidas + req.costo_medio_tasas_cmt

    tarifa_base = ComponenteTarifa(
        cargo_fijo_mes=round(cargo_fijo, 2),
        cargo_consumo_basico_m3=round(cc, 2),
        cargo_consumo_compl_m3=round(cc, 2),
        cargo_consumo_suntuario_m3=round(cc, 2),
        consumo_basico_limite_m3=cb,
        consumo_complementario_limite_m3=cc_lim,
    )

    norma = NORMA_REF[req.tipo_prestador.value]
    fm = req.factores_municipales
    factores = dict(LIMITES_LEGALES)
    if fm is not None:
        factores.update({"1": fm.subsidio_estrato_1, "2": fm.subsidio_estrato_2, "3": fm.subsidio_estrato_3,
                         "5": -fm.aporte_estrato_5, "6": -fm.aporte_estrato_6, "comercial": -fm.aporte_comercial,
                         "industrial": -fm.aporte_industrial})
    tarifas_estrato = [
        TarifaEstrato(
            estrato=estrato,
            cargo_fijo_aplicado=round(cargo_fijo * (1 - f), 2),
            cargo_consumo_basico_aplicado=round(cc * (1 - f), 2),
            cargo_consumo_no_basico_aplicado=round(cc * (1 - min(f, 0.0)), 2),
            factor_subsidio_contribucion=f,
            tipo="subsidio" if f > 0 else "contribucion" if f < 0 else "equilibrio",
            norma_ref=norma,
        ) for estrato, f in factores.items()]

    # ── 5. Advertencias ────────────────────────────────────────────────────
    if req.altitud_msnm is None:
        advertencias.append(f"El rango de consumo ({cb:g} y {cc_lim:g} m³) sale de «{clima}», sin comprobar con la altitud del municipio.")
    if fm is None:
        advertencias.append(
            "TARIFAS POR ESTRATO ILUSTRATIVAS: usan el subsidio máximo y el aporte mínimo de la Ley 1450/2011, art. 125. Los que rigen los fija "
            "el concejo municipal; dé el acuerdo en `factores_municipales`."
        )
    else:
        advertencias.append(f"Subsidios y aportes de «{fm.acuerdo}» ({fm.vigencia}), declarados por el usuario: StructAI no los comprobó.")
    if req.base_costos == "m3_producido" and req.factor_perdidas > 0:
        advertencias.append(
            f"CMI y CMO se dividieron por {1 - req.factor_perdidas:.2f} para pasarlos de m³ producido a m³ facturado. Si sus costos ya vienen por m³ "
            "facturado, use base_costos = m3_facturado o las pérdidas quedan contadas dos veces. La CRA limita las pérdidas que se pueden "
            "trasladar a la tarifa, y aquí se trasladan todas las que se declararon."
        )
    perdidas = req.factor_perdidas
    if perdidas > 0.30:
        advertencias.append(
            f"IANC {perdidas*100:.0f}% supera el 30% — Superservicios puede iniciar investigación. "
            "Implementar PUEAA (Ley 373/1997) de inmediato."
        )
    if req.tipo_prestador == TipoPrestador.PEQUENO and cc > 8000:
        advertencias.append(
            "Cargo por consumo de más de $8.000/m³: es alto para un pequeño prestador. "
            "Verificar si los costos de inversión están correctamente amortizados."
        )
    if req.tipo_prestador == TipoPrestador.RURAL:
        advertencias.append(
            "Prestador en zona rural: revise si le aplican los esquemas diferenciales de la Res. CRA 844/2018. "
            "Los municipios pueden aportar subsidios directos adicionales vía transferencias del SGP."
        )

    advertencias.append(
        f"Costos y tarifas en pesos de {req.anio_calculo}, el año declarado: el cálculo no los indexa por inflación "
        "ni elige la resolución por el año."
    )

    # ── 6. Ejemplo de factura (estrato 4: sin subsidio ni aporte) ─────────
    consumo_ej = req.consumo_medio_facturado_m3
    ejemplo = {
        "estrato":          4,
        "consumo_m3":       consumo_ej,
        "cargo_fijo_cop":   round(cargo_fijo, 0),
        "cargo_consumo_cop": round(consumo_ej * cc, 0),
        "total_factura_cop": round(cargo_fijo + consumo_ej * cc, 0),
        "nota": f"{consumo_ej:g} m³ al mes. Estrato 4: sin subsidio ni aporte solidario.",
    }

    return TarifaResponse(
        tarifa_base=tarifa_base,
        tarifas_por_estrato=tarifas_estrato,
        cmlp_m3=round(cc, 2),
        costo_medio_total_m3=round(cc + cargo_fijo / consumo_ej, 2),
        altitud_msnm=req.altitud_msnm,
        estado_factores="ILUSTRATIVO" if fm is None else "ACUERDO_DECLARADO",
        metodologia_aplicada=norma,
        norma_ref=norma,
        advertencias=advertencias,
        ejemplo_factura=ejemplo,
    )
