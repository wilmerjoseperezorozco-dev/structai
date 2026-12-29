"""Evaluación de una edificación existente, NSR-10 A.10.4 y A.10.9.2 (#549 F1).

El motor no califica la edificación: el ingeniero declara calidad y estado (A.10.2.2), la resistencia existente de
cada elemento (A.10.4.3.3) y las demandas de su análisis. El motor aplica lo que la norma fija con números:
φc y φe (Tabla A.10.4-1), R′ (A.10.4.2.4), E = Fs/R′ (A.10.4.2.8), los índices (A.10.4.3) y los límites según el uso
y la época (A.10.9.2).
"""
from __future__ import annotations

from datetime import date

from . import norma as N
from .schemas import SolicitudEvaluacionExistente


def epoca(fecha: date) -> str:
    """Época de A.10.9.2. El día exacto de cada cambio no está en ninguno de los dos textos («antes»/«después»): el
    1-dic-1984 se toma como Decreto 1400 (entró en vigencia ese día) y el 19-feb-1998 como NSR-98."""
    if fecha >= N.INICIO_NSR10:
        raise ValueError(f"Fecha {fecha.isoformat()} dentro de la vigencia de la NSR-10 (desde "
                         f"{N.INICIO_NSR10.isoformat()}): el Capítulo A.10 es para edificaciones construidas antes; "
                         "evalúe con los requisitos de una edificación nueva.")
    if fecha < N.INICIO_DECRETO_1400:
        return "antes_decreto_1400"
    if fecha < N.INICIO_NSR98:
        return "decreto_1400"
    return "nsr98"


def r_prima(s: SolicitudEvaluacionExistente) -> tuple[float, str]:
    if s.mamposteria_no_reforzada:
        return N.R_MAMPOSTERIA_NO_REFORZADA, "A.10.4.2.4 (d): mampostería no reforzada, R′ = 1"
    if s.informacion_diseno_original == "ninguna":
        r = max(N.FRACCION_R_SIN_INFORMACION * s.r_sistema_a3, N.R_MINIMO_SIN_INFORMACION)
        return r, (f"A.10.4.2.4 (c): sin información, R′ = 3/4 · {s.r_sistema_a3:g} = "
                   f"{N.FRACCION_R_SIN_INFORMACION * s.r_sistema_a3:g}" + (", llevado a 1" if r > N.FRACCION_R_SIN_INFORMACION * s.r_sistema_a3 else ""))
    letra = "a" if s.informacion_diseno_original == "buena" else "b"
    return s.r_prima_ingeniero, (f"A.10.4.2.4 ({letra}): R′ = {s.r_prima_ingeniero:g} asignado por el ingeniero, "
                                 f"≤ R de A.3 = {s.r_sistema_a3:g}")


def criterio_a10_9(ep: str, grupo: str, nivel: str, patrimonio: bool) -> dict:
    """Nivel permitido y límites de los índices según A.10.9.2.1–.5."""
    indispensable = grupo in ("III", "IV")
    if indispensable or ep == "nsr98":
        numeral = "A.10.9.2.1" if indispensable else "A.10.9.2.2"
        return dict(numeral=numeral, permitido=nivel == "equivalente_nueva", lim_is=1.0, lim_if=1.0, inclusivo=False,
                    memorial=False)
    if ep == "decreto_1400":
        if nivel == "equivalente_nueva":   # A.10.9.2.3 (a): IF hasta 1,5 sin exceder; IS no puede exceder la unidad
            return dict(numeral="A.10.9.2.3 (a)", permitido=True, lim_is=1.0, lim_if=N.IF_MAX_DECRETO_1400_NUEVA,
                        inclusivo=True, memorial=False)
        return dict(numeral="A.10.9.2.3 (b)", permitido=True, lim_is=1.0, lim_if=1.0, inclusivo=False, memorial=True)
    # antes del Decreto 1400: como mínimo seguridad limitada (A.10.9.2.4); la equivalente a nueva también cumple
    return dict(numeral="A.10.9.2.4", permitido=True, lim_is=1.0, lim_if=1.0, inclusivo=False,
                memorial=nivel == "limitada")


def _dentro(indice: float, limite: float, inclusivo: bool) -> bool:
    return indice <= limite + 1e-12 if inclusivo else indice < limite


def evaluar(s: SolicitudEvaluacionExistente) -> dict:
    ep = epoca(s.fecha_diseno_construccion)
    phi_c = N.PHI_CALIDAD[s.calidad_diseno_construccion]
    phi_e = N.PHI_ESTADO[s.estado_estructura]
    rp, criterio_r = r_prima(s)
    crit = criterio_a10_9(ep, s.grupo_uso, s.nivel_seguridad, s.patrimonio_historico)

    elementos = []
    for e in s.elementos:
        su = e.demanda_no_sismica + e.fuerza_sismica_fs / rp            # A.10.4.2.8: E = Fs / R′
        nef = phi_c * phi_e * e.resistencia_existente                    # Ec. A.10-1
        elementos.append(dict(id=e.id, efecto=e.efecto, unidad=e.unidad, solicitacion_equivalente=su,
                              resistencia_efectiva=nef, indice_sobreesfuerzo=su / nef,
                              critico_estabilidad=e.critico_estabilidad))
    criticos = [x for x in elementos if x["critico_estabilidad"]]
    gob = max(criticos, key=lambda x: x["indice_sobreesfuerzo"]) if criticos else None
    pisos = [dict(piso=p.piso, indice_flexibilidad=p.deriva_calculada / p.deriva_permitida) for p in s.pisos]
    defl = [dict(id=d.id, indice_flexibilidad=d.deflexion_calculada / d.deflexion_permitida) for d in s.deflexiones]
    if_der = max((p["indice_flexibilidad"] for p in pisos), default=None)
    if_def = max((d["indice_flexibilidad"] for d in defl), default=None)

    dentro = None
    patrimonio_menor = s.patrimonio_historico and s.grupo_uso in ("I", "II")   # A.10.9.2.5 excluye III y IV
    if crit["permitido"] and not patrimonio_menor and gob is not None and if_der is not None:
        flex = [v for v in (if_der, if_def) if v is not None]
        dentro = (_dentro(gob["indice_sobreesfuerzo"], crit["lim_is"], crit["inclusivo"])
                  and all(_dentro(v, crit["lim_if"], crit["inclusivo"]) for v in flex))
        if dentro and if_def is None:       # #1646: A.10.4.3.5 (b) pide evaluar deflexiones verticales y derivas
            dentro = None
    return dict(
        phi_c=phi_c, phi_e=phi_e, r_prima=rp, criterio_r_prima=criterio_r, epoca=ep, nivel_seguridad=s.nivel_seguridad,
        nivel_permitido=crit["permitido"], memorial_notarial_requerido=crit["memorial"] and crit["permitido"],
        limite_indice_sobreesfuerzo=crit["lim_is"], limite_indice_flexibilidad=crit["lim_if"],
        limite_flexibilidad_inclusivo=crit["inclusivo"], elementos=elementos,
        indice_sobreesfuerzo_estructura=gob["indice_sobreesfuerzo"] if gob else None,
        elemento_gobernante=f"{gob['id']} ({gob['efecto']})" if gob else None,
        pisos=pisos, indice_flexibilidad_derivas=if_der, deflexiones=defl, indice_flexibilidad_deflexiones=if_def,
        indices_dentro_del_limite=dentro, _numeral_criterio=crit["numeral"],
    )
