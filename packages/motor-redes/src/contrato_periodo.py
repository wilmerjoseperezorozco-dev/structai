"""Salida con contrato uniforme de motor-redes (#138): periodo extendido con tanques de nivel variable."""
import sys
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from .contrato_api import (PRESION_NEGATIVA, SolicitudRed, aviso_fuera_de_curva, banderas, bombas_fuera_de_curva, limites_detalle,
                           limites_evaluados, notas_banderas, unir_banderas)
from .periodo import simular_periodo

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

_TOL_COTA_M = 0.01              # cota del nudo contra cota de fondo del tanque
_MARGEN_NIVEL = 0.10            # a menos de 10 % del recorrido útil de un límite, el veredicto es sensible


class TanqueRed(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, strict=True, extra="forbid")
    id: str = Field(..., min_length=1, max_length=40, description="Debe ser un nudo libre y sin demanda")
    cota_fondo_m: float = Field(..., ge=-500, le=6000, allow_inf_nan=False)
    area_m2: float = Field(..., gt=0, le=1e6, allow_inf_nan=False, description="Tanque cilíndrico: área constante")
    nivel_inicial_m: float = Field(..., ge=0, le=200, allow_inf_nan=False)
    nivel_min_m: float = Field(..., ge=0, le=200, allow_inf_nan=False)
    nivel_max_m: float = Field(..., gt=0, le=200, allow_inf_nan=False)


class SolicitudPeriodo(SolicitudRed):
    model_config = ConfigDict(allow_inf_nan=False)
    tanques: list[TanqueRed] = Field(..., min_length=1, max_length=50)
    paso_s: float = Field(..., gt=0, le=86400, allow_inf_nan=False)
    n_pasos: int = Field(..., ge=1, le=2000)
    patron_demanda: Optional[list[float]] = Field(default=None, min_length=1, max_length=2000,
                                                  description="Factores multiplicadores de la demanda, repetidos cíclicamente")


def periodo_extendido_contrato(s: SolicitudPeriodo) -> ResultadoMotor:
    sim = simular_periodo(
        [n.model_dump() for n in s.nodos], [t.model_dump() for t in s.tramos],
        tanques=[t.model_dump() for t in s.tanques], paso_s=s.paso_s, n_pasos=s.n_pasos, patron_demanda=s.patron_demanda,
        bombas=[b.model_dump() for b in s.bombas], valvulas=[v.model_dump() for v in s.valvulas])
    pasos = sim["pasos"]
    ids_tanque = {t.id for t in s.tanques}
    series = {tid: [p["tanques"][tid]["nivel_m"] for p in pasos] for tid in ids_tanque}
    extremos = {}
    for nid in pasos[0]["nodos"]:
        if nid in ids_tanque:
            continue                        # la «presión» del nudo de un tanque es su nivel, que ya va en niveles_tanque_m
        pres = [p["nodos"][nid]["presion_m"] for p in pasos]
        extremos[nid] = {"presion_min_m": min(pres), "presion_max_m": max(pres)}
    elementos = {}
    for grupo in ("tramos", "bombas", "valvulas"):
        for eid in pasos[0].get(grupo, {}):
            qs = [abs(p[grupo][eid]["caudal_m3s"]) for p in pasos]
            fila = {"caudal_max_abs_m3s": max(qs)}
            if "velocidad_ms" in pasos[0][grupo][eid]:
                fila["velocidad_max_ms"] = max(p[grupo][eid]["velocidad_ms"] for p in pasos)
            elementos[eid] = fila

    # Para verificar límites, los nudos de tanque se marcan con carga fija: su «presión» es el nivel, no una presión de servicio.
    sin_tanques = s.model_copy(update={"nodos": [n.model_copy(update={"carga_fija_m": 0.0}) if n.id in ids_tanque else n
                                                 for n in s.nodos]})
    peor: dict = {}
    borde_lim = False
    lista_banderas = []
    fuera: set = set()
    for p in pasos:
        res = {"nodos": p["nodos"], "tramos": p["tramos"], "bombas": p["bombas"], "valvulas": p["valvulas"]}
        items, b = limites_detalle(res, sin_tanques)
        borde_lim = borde_lim or b
        for clave, exceso, msg in items:
            if clave not in peor or exceso > peor[clave][0]:
                peor[clave] = (exceso, f"t = {p['t_s']:g} s, {msg}")
        fuera.update(bombas_fuera_de_curva(res))
        lista_banderas.append(banderas(s, res, excluir_nudos=ids_tanque))
    incumple = [m for _, m in peor.values()]
    bd = unir_banderas(lista_banderas)
    hay_borde_validez, notas_validez = notas_banderas(bd)
    incumple.extend(f"nudo {nid}: presión manométrica negativa en algún paso; {PRESION_NEGATIVA}" for nid in bd["presiones_neg"])

    afinada = sim["subpasos_por_paso"] > 1
    borde = afinada or bool(sim["pasos_divididos_s"]) or borde_lim or hay_borde_validez or bool(fuera) or not sim["completo"]
    for t in s.tanques:
        recorrido = max(t.nivel_max_m - t.nivel_min_m, 1e-9)
        for nivel in series[t.id]:
            if nivel - t.nivel_min_m < _MARGEN_NIVEL * recorrido or t.nivel_max_m - nivel < _MARGEN_NIVEL * recorrido:
                borde = True
    hay_limites, sin_medir = limites_evaluados(sin_tanques)
    # #967: un incumplimiento basta para negar todo el horizonte; que no lo haya solo vale para los pasos simulados.
    # #138: con una bomba fuera de su curva en algún paso no se puede afirmar que cumple.
    cumple_tramo = False if incumple else (True if hay_limites and not fuera else None)
    cumple = None if (cumple_tramo and not sim["completo"]) else cumple_tramo
    supuestos = [
        "Secuencia de estados permanentes: en cada paso se resuelve la red con Hazen-Williams y las demandas del paso; "
        "no hay transitorio hidráulico (inercia del agua) entre pasos.",
        "El nivel de cada tanque se actualiza por Euler explícito con el caudal neto al inicio del paso (como EPANET): el error crece "
        "con el paso de tiempo y un paso demasiado grande produce oscilación, que el motor detecta y rechaza; reduzca el paso hasta "
        "que el resultado deje de cambiar.",
        "Tanques cilíndricos (área constante); sin rebose, sin válvulas de control por nivel ni controles simples o por reglas.",
        "Si un tanque cruzaría su nivel mínimo o máximo, o una bomba (sin válvula de retención modelada) dejaría de vencer la carga "
        "estática, la simulación se detiene y se reporta el evento: no se simula el cierre de tuberías ni la inversión de flujo posterior.",
        "El patrón de demanda multiplica todas las demandas y se repite cíclicamente cada paso; no hay patrones por nudo.",
        "Las bombas se modelan con la parábola H = h0 − a·Q²; las válvulas son de pérdida local (K constante). Sin pérdidas menores en tuberías.",
        "Los límites de presión y velocidad los fija quien consulta; el motor no asume valores de norma (verificar en la Res. 0330/2017, arts. 61 y 62, y sus modificaciones; derogó el RAS 2000). "
        "Se reporta el peor paso de cada incumplimiento.",
    ] + notas_validez
    advertencias = list(sin_medir) + aviso_fuera_de_curva(sorted(fuera))
    if afinada:
        advertencias.append(f"Con el paso de {s.paso_s:g} s la simulación se detenía en un evento por error acumulado del método. Se repitió desde el "
                            f"inicio con {sim['subpasos_por_paso']} subpasos por paso y se entrega ese resultado; reduzca paso_s.")
    if sim["pasos_divididos_s"]:
        ts = sim["pasos_divididos_s"]
        advertencias.append(f"El paso de {s.paso_s:g} s es demasiado grande desde t = {ts[0]:g} s ({len(ts)} paso(s)): con él un tanque cruzaría un "
                            "límite de nivel que al dividir el paso en 64 no cruza. Se usó el paso dividido; reduzca paso_s.")
    cota_nudo = {n.id: n.cota_m for n in s.nodos}
    for t in s.tanques:
        dif = cota_nudo[t.id] - t.cota_fondo_m
        if abs(dif) > _TOL_COTA_M:
            advertencias.append(f"Tanque {t.id}: su nudo está a cota {cota_nudo[t.id]:g} m y el fondo a {t.cota_fondo_m:g} m. La red usa fondo + nivel; "
                                + ("la conexión queda por encima del nivel mínimo, así que el tanque no alcanzaría a vaciarse hasta él. "
                                   if dif > t.nivel_min_m else "") + "Revise que las dos cotas tengan el mismo origen.")
    if not hay_limites and not sin_medir:
        supuestos.append("No se declaró ningún límite de servicio: no se verificó cumplimiento.")
    if not sim["completo"]:
        supuestos.append("La simulación terminó antes de lo pedido: " + "; ".join(sim["eventos"]))
        advertencias.append(f"Se simularon {pasos[-1]['t_s']:g} s de los {s.paso_s * s.n_pasos:g} s pedidos. 'cumple' no afirma "
                            "cumplimiento del periodo completo; 'cumple_tramo_simulado' se refiere solo a los pasos calculados.")
    return ResultadoMotor(
        valor={"tiempos_s": [p["t_s"] for p in pasos], "niveles_tanque_m": series, "extremos_nodos": extremos,
               "extremos_elementos": elementos, "eventos": sim["eventos"], "completo": sim["completo"],
               "incumplimientos": incumple, "limites_verificados": hay_limites,
               "cumple": cumple, "cumple_tramo_simulado": cumple_tramo},
        unidad_si="Tiempo en s; nivel, carga y presión en m; caudal en m³/s; velocidad en m/s",
        ecuacion="Σ Q_nudo = demanda·patrón en cada paso (gradiente, Hazen-Williams); A·dh/dt = Q_entrada del tanque (Euler explícito)",
        referencia_normativa="Todini y Pilati (1988) · Rossman (EPANET) · Res. 0330/2017 (límites a cargo del usuario)",
        supuestos=supuestos,
        advertencias=advertencias,
        en_borde_dominio=bool(borde),
    )
