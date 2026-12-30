"""Diagnóstico accionable cuando el flujo de punta a punta se abstiene (#1300).

El ingeniero no debe adivinar por ensayo y error qué cambiar. Para cada causa de abstención se devuelve:

- un **cálculo cerrado** del valor mínimo que la resuelve, con su numeral: columna mínima para el cortante del nudo
  (C.21.7.4.1), para el anclaje con gancho de la viga en el nudo exterior (C.21.7.5.1: hc ≥ ℓdh + recubrimiento), f'c que
  resolvería el nudo con la columna actual, barra máxima cuyo traslapo cabe en la mitad central (C.21.6.3.2), altura de
  cimentación que desarrolla el arranque. Cuando el cálculo mantiene fijo algo que en realidad cambiaría (p. ej. la
  viga al crecer la columna), se marca `verificado = False`;
- una **búsqueda verificada**: se amplía la biblioteca por encima de la pedida y se evalúa el pórtico completo (análisis
  matricial y diseño de cada piso) hasta encontrar una sección uniforme que cumple. Ésa sí va con `verificado = True`.
  La búsqueda tiene un presupuesto fijo de evaluaciones (determinista, #1246).
"""
from __future__ import annotations

import dataclasses
import importlib
import math
import time
from dataclasses import dataclass
from typing import Optional

from . import constructibilidad as _obra
from . import diseno_integral as _di
from . import diseno_por_pisos as pp
from . import diseno_portico as _dp
from . import segundo_orden as _so
from . import cartilla_portico as cart
from .diseno_inverso import FC_MPA_POR_CALIDAD

_viga = importlib.import_module("motor_concreto.viga")
_fig = importlib.import_module("motor_concreto.figuras_acero")
_nudo = _di._nudo
_dv = _dp._dv
PASO_MM = 50.0
C_MAX_MM, B_MAX_MM, H_MAX_MM = 1200.0, 800.0, 1200.0      # los topes de la biblioteca de la API
LIMITE_S = 20.0                                          # freno de reloj: el flujo entero debe caber en la Lambda (120 s)
EVALUACIONES_MAX = 9                                     # presupuesto de la búsqueda verificada
CRECE_MAX = 1.25                                         # cada paso crece a lo sumo un 25 %
EVALUACIONES_LAZO = 30                                   # y de la que crece según lo que mide, si la malla no halla nada
_VER = "vea la sugerencia verificada"


@dataclass(frozen=True)
class Remedio:
    fase: str
    causa: str
    piso: Optional[int]
    parametro: str
    unidad: str
    valor_actual: Optional[float]
    valor_sugerido: Optional[float]
    verificado: bool
    numeral: str
    mensaje: str
    seccion_mm: Optional[tuple[float, float, float]] = None     # (columna, b de viga, h de viga) si se verificó


def _arriba(x: float, paso: float = PASO_MM) -> float:
    return math.ceil(x / paso - 1e-9) * paso


def _contexto(p):
    cap, info = _dp._capacidad(p)
    ctx = _dp._ctx_sismico(p, cap, info)
    fc = FC_MPA_POR_CALIDAD[p.calidad_concreto]
    return cap, ctx, _viga.Materiales(fc=fc, fy=p.fy_mpa, fyt=p.fy_mpa)


def _viga_mas_barata(p, asign, j, cap, mat, a):
    """La viga que el diseño del piso j probaría primero (misma demanda y mismo orden que `evaluar_asignacion`)."""
    s = asign[j]
    c_eff = min(s.c, asign[j + 1].c) if j + 1 < len(asign) else s.c
    pj = dataclasses.replace(p, columna_mm=(c_eff, c_eff))
    ds = _so.delta_nudo(pp.q_pisos(p, asign, a), j + 1)
    if not math.isfinite(ds):
        return None, []
    dem, _g = _dp._demanda(pj, a["modelo"], a["vigas_p"][j], a["res"], a["w_pp"][j], s.h, ds)
    dis = _dv.disenar(s.b, s.h, dem, cap, mat, recubrimiento=p.recubrimiento_mm, columna_c1=c_eff, columna_c2=c_eff)
    if not dis:
        return None, []
    orden = sorted(dis, key=lambda x: _dp._costo_nivel(pj, x))
    return orden[0], orden


def _cerrados_piso(p, asign, j, motivo, cap, mat, a) -> list[Remedio]:
    out: list[Remedio] = []
    s = asign[j]
    k = j + 1
    dv, todas = _viga_mas_barata(p, asign, j, cap, mat, a)
    if dv is None:
        return out
    nx = len(p.luces_m) + 1
    rec = p.recubrimiento_mm
    if pp.RECHAZO_ANCLAJE in motivo:
        an = _nudo.anclaje_gancho_nudo(nivel=cap, dia=dv.dia, fy=mat.fy, fc=mat.fc, hc=s.c, recubrimiento=rec)
        c_min = _arriba(an.ldh_mm + rec)
        out.append(Remedio("diseno_por_pisos", "anclaje de la viga en el nudo exterior", k, "columna_mm", "mm", s.c, c_min,
                           True, "C.21.7.5.1" if cap == "DES" else "C.12.5",
                           f"La barra #{dv.dia} de la viga exige ℓdh = {an.ldh_mm:.0f} mm con gancho de 90° y la columna de "
                           f"{s.c:.0f} mm deja {an.disponible_mm:.0f} mm: con una columna de {c_min:.0f} mm el anclaje cabe."))
        menores = [x for x in todas if _nudo.anclaje_gancho_nudo(nivel=cap, dia=x.dia, fy=mat.fy, fc=mat.fc, hc=s.c,
                                                                  recubrimiento=rec).cumple]
        if menores:
            out.append(Remedio("diseno_por_pisos", "anclaje de la viga en el nudo exterior", k, "barra_viga", "#", float(dv.dia),
                               float(menores[0].dia), False, "C.21.7.5.1",
                               f"O usar barras #{menores[0].dia} en la viga ({menores[0].n_sup} arriba, {menores[0].n_inf} "
                               f"abajo), cuyo gancho cabe en la columna de {s.c:.0f} mm. Verifique el resto del piso."))
    if pp.RECHAZO_TRASLAPO in motivo:
        hp = p.alturas_piso_m[min(j + 1, len(p.alturas_piso_m) - 1)] * 1000.0
        out.append(Remedio("diseno_por_pisos", "traslapo de la columna fuera de la mitad central", k, "empalme", "-", None,
                           None, False, "C.21.6.3.2, C.21.1.6",
                           f"Ningún armado de la columna de {s.c:.0f} mm del piso {k} tiene un traslapo que quepa en la mitad "
                           f"central (hp/2 = {hp / 2:.0f} mm). Repita con empalmes_mecanicos = true (tipo 2, C.21.1.6), use una "
                           "altura de piso mayor o una columna con más barras de menor diámetro."))
    if pp.RECHAZO_NUDO_CORTANTE in motivo and cap == "DES":
        hmax = max(p.alturas_piso_m)
        peor = max(_di.chequeos_nudo_des(dv, s.c, mat, hmax, nx, p.recubrimiento_mm), key=lambda t: t[2].utilizacion)
        tipo, _conf, r = peor
        c = s.c + PASO_MM
        while c <= C_MAX_MM and _di.nudos_des(dv, c, mat, hmax, nx, p.recubrimiento_mm) > 1.0:
            c += PASO_MM
        nombre = "exterior" if tipo == "ext" else "interior"
        if c <= C_MAX_MM:
            out.append(Remedio("diseno_por_pisos", f"cortante del nudo {nombre}", k, "columna_mm", "mm", s.c, c, False,
                               "C.21.7.4.1",
                               f"Nudo {nombre} del piso {k}: Vu = {r.vu_n / 1000:.0f} kN contra φVn = {r.phi_vn_n / 1000:.0f} kN "
                               f"(γ = {r.gamma:g}, Aj = {r.aj_mm2:.0f} mm²). Con la misma viga, una columna de {c:.0f} mm lo "
                               "resuelve; al crecer la columna cambian la rigidez y la demanda: vea la sugerencia verificada."))
        if tipo == "int" and r.gamma == 1.0:
            # C.21.7.4.1: con vigas en dos caras opuestas que cubren ≥ ¾ de la cara, γ = 1,2. Se recalcula el nudo con la
            # viga ensanchada (cambia también su Mpr), no se escala φVn
            b_req = _arriba(_nudo.FRACCION_CARA_CONFINADA * s.c)
            if b_req <= B_MAX_MM:
                dv2 = dataclasses.replace(dv, b=b_req)
                u2 = _di.nudos_des(dv2, s.c, mat, hmax, nx, p.recubrimiento_mm)
                out.append(Remedio("diseno_por_pisos", f"cortante del nudo {nombre}", k, "viga_b_mm", "mm", dv.b, b_req, False,
                                   "C.21.7.4.1",
                                   f"La viga de {dv.b:.0f} mm no cubre ¾ de la cara de la columna ({0.75 * s.c:.0f} mm): el nudo "
                                   f"interior queda con γ = 1,0. Con una viga de {b_req:.0f} mm y el mismo refuerzo, γ = 1,2 y la "
                                   f"utilización del nudo pasa de {r.utilizacion:.2f} a {u2:.2f}"
                                   + (" (cumple)." if u2 <= 1.0 else " (no basta sola: combínela con la columna).")))
        fc_req = (r.vu_n / (0.85 * r.gamma * r.aj_mm2)) ** 2
        out.append(Remedio("diseno_por_pisos", f"cortante del nudo {nombre}", k, "fc_mpa", "MPa", mat.fc, math.ceil(fc_req * 10) / 10,
                           False, "C.21.7.4.1",
                           f"Con la columna de {s.c:.0f} mm, el nudo pide f'c ≥ {fc_req:.1f} MPa (φVn = 0,85·γ·√f'c·Aj ≥ Vu)."
                           + ("" if fc_req <= max(FC_MPA_POR_CALIDAD.values()) else
                              " Está por encima de la mayor calidad que acepta la solicitud "
                              f"({max(FC_MPA_POR_CALIDAD.values()):g} MPa, 4000 psi).")))
    return out


def _agrupar(remedios: list[Remedio]) -> list[Remedio]:
    """Un remedio por (causa, parámetro): el del piso que más pide; los demás pisos se nombran en el mensaje."""
    grupos: dict[tuple[str, str], list[Remedio]] = {}
    for r in remedios:
        grupos.setdefault((r.causa, r.parametro), []).append(r)
    out = []
    for rs in grupos.values():
        peor = max(rs, key=lambda r: (r.valor_sugerido is not None, r.valor_sugerido or 0.0))
        otros = sorted({r.piso for r in rs if r.piso is not None and r.piso != peor.piso})
        if otros:
            peor = dataclasses.replace(peor, mensaje=peor.mensaje + f" Aplica también a los pisos {', '.join(map(str, otros))}.")
        out.append(peor)
    return out


def _uniforme_verificado(p, cap, ctx, mat, bases, alturas, c_desde: float, t0: float) -> Optional[Remedio]:
    """Malla de 3×3 alrededor de la estimación (columna c_desde, +50, +100, con c_desde = estimación − 50; viga h, +100, +200), evaluada con el pórtico
    completo; devuelve la más barata que cumple."""
    n = len(p.alturas_piso_m)
    b0, h0 = max(bases), max(alturas)
    cs = [c for c in (c_desde, c_desde + PASO_MM, c_desde + 2 * PASO_MM) if c <= C_MAX_MM]
    hs = [h for h in (h0, h0 + 100.0, h0 + 200.0) if h <= H_MAX_MM]
    mejor, evaluadas, truncada = None, 0, False
    for c, h in [(c, h) for c in cs for h in hs][:EVALUACIONES_MAX]:
        if time.perf_counter() - t0 > LIMITE_S:
            truncada = True
            break
        evaluadas += 1
        ev = pp.evaluar_asignacion(p, (pp.Seccion(c, b0, h),) * n, cap, ctx, mat)
        if ev.factible and (mejor is None or ev.costo < mejor[0]):
            mejor = (ev.costo, c, h)
    if mejor is None:
        return None
    costo, c, h = mejor
    return Remedio("diseno_por_pisos", "ninguna sección de la biblioteca cumple", None, "seccion_uniforme", "mm", None, c, True,
                   "A.6.4, C.21", seccion_mm=(c, b0, h), mensaje=
                   f"Verificado: con columnas de {c:.0f} mm y vigas de {b0:.0f}×{h:.0f} mm en todos los pisos el pórtico "
                   f"cumple (deriva, vigas, columnas y nudos), costo {costo:,.0f} COP; es la más barata de "
                   f"{evaluadas} combinaciones evaluadas" + (f" (búsqueda cortada a los {LIMITE_S:.0f} s)" if truncada else "")
                   + f". Agregue {c:.0f} a columnas_mm y {h:.0f} a alturas_viga_mm "
                   "para que el diseño por pisos la tenga en cuenta (y pueda variarla por piso).")


def _crecer_hasta_cumplir(p, cap, ctx, mat, b: float, c: float, h: float, t0: float) -> Optional[Remedio]:
    """Lazo cerrado: evalúa el pórtico completo, mira qué falló y corrige eso. Si falla la deriva crece la menor de las dos,
    viga o columna: una viga mucho mayor que la columna incumple columna fuerte–viga débil y el nudo, y una columna muy sobrada no
    halla armado; si no cabe el traslapo, pasa a empalmes mecánicos; si falla otra cosa, crece la
    columna. Devuelve la primera sección que cumple, que no es necesariamente la más barata."""
    n = len(p.alturas_piso_m)
    mecanico = False
    for k in range(EVALUACIONES_LAZO):
        if time.perf_counter() - t0 > LIMITE_S:
            return None
        ev = pp.evaluar_asignacion(p, (pp.Seccion(c, b, h),) * n, cap, ctx, mat)
        if ev.factible:
            extra = " Hacen falta empalmes mecánicos tipo 2: repita con empalmes_mecanicos = true." if mecanico else ""
            return Remedio("diseno_por_pisos", "ninguna sección de la biblioteca cumple", None, "seccion_uniforme", "mm", None, c, True,
                           "A.6.4, C.21", seccion_mm=(c, b, h), mensaje=
                           f"Verificado: con columnas de {c:.0f} mm y vigas de {b:.0f}×{h:.0f} mm en todos los pisos el pórtico cumple "
                           f"(deriva, vigas, columnas y nudos), costo {ev.costo:,.0f} COP. Es la primera que cumple al crecer las secciones, "
                           f"no la más barata.{extra} Agregue {c:.0f} a columnas_mm y {h:.0f} a alturas_viga_mm.")
        antes = (c, h, mecanico)
        motivos = [x.motivo for x in ev.pisos if x.motivo]
        if not mecanico and any(pp.RECHAZO_TRASLAPO in m for m in motivos):
            p, mecanico = dataclasses.replace(p, empalme_mecanico_columnas=True), True
        if not ev.deriva_ok:
            exceso = max(x.deriva for x in ev.pisos) * p.factor_deriva_fisurada / _dp.DERIVA_MAX
            if h <= c or c >= C_MAX_MM:
                h = min(max(h + PASO_MM, _arriba(h * min(exceso ** (1 / 3), CRECE_MAX))), H_MAX_MM)     # I de la viga ~ h³
            else:
                c = min(max(c + PASO_MM, _arriba(c * min(exceso ** 0.25, CRECE_MAX))), C_MAX_MM)        # I de la columna ~ c⁴
        elif any(pp.RECHAZO_TRASLAPO not in m for m in motivos):
            c = min(c + PASO_MM, C_MAX_MM)
        if (c, h, mecanico) == antes:
            return None                                    # en los topes: no hay más que crecer
    return None


def remediar_diseno(p, columnas, bases, alturas) -> list[Remedio]:
    t0 = time.perf_counter()
    cap, ctx, mat = _contexto(p)
    n = len(p.alturas_piso_m)
    sec = pp.Seccion(max(columnas), max(bases), max(alturas))
    asign = (sec,) * n
    ev = pp.evaluar_asignacion(p, asign, cap, ctx, mat)
    out: list[Remedio] = []
    a = None
    c_desde = sec.c + PASO_MM
    if not ev.deriva_ok:
        d = max(x.deriva for x in ev.pisos) * p.factor_deriva_fisurada
        # la rigidez lateral de un pórtico de columnas cuadradas crece ~ c⁴ (I = c⁴/12): estimación cerrada del lado
        c_est = _arriba(sec.c * (d / _dp.DERIVA_MAX) ** 0.25)
        c_desde = max(c_desde, c_est)
        out.append(Remedio("diseno_por_pisos", "deriva", None, "columna_mm", "mm", sec.c, c_est, False, "A.6.4.1",
                           f"Con la sección más rígida de la biblioteca (columna {sec.c:.0f} mm, viga {sec.b:.0f}×{sec.h:.0f}) "
                           f"la deriva es {100 * d:.2f} % de hp, por encima de {100 * _dp.DERIVA_MAX:.1f} % (Tabla A.6.4-1). "
                           f"Como la rigidez lateral crece con c⁴, una columna de {sec.c:.0f}·({d:.4f}/{_dp.DERIVA_MAX})^¼ "
                           f"≈ {c_est:.0f} mm la reduciría al límite si las vigas no gobiernan: vea la sugerencia verificada."))
    for x in ev.pisos:
        if x.factible or x.motivo == "deriva":
            continue
        if a is None:
            a = pp._analizar_asignacion(p, asign, ctx)
        out.extend(_cerrados_piso(p, asign, x.piso, x.motivo, cap, mat, a))
        if x.motivo.startswith("Q > 1/3"):
            out.append(Remedio("diseno_por_pisos", "estabilidad", x.piso + 1, "q_estabilidad", "-", x.q, 1 / 3, False,
                               "C.10.10.5.2", f"Índice de estabilidad Q = {x.q:.2f} > 1/3 en el piso {x.piso + 1}: hace falta "
                               "más rigidez lateral (columnas mayores); vea la sugerencia verificada."))
    out = _agrupar(out)
    for r in out:
        if r.parametro == "columna_mm" and r.valor_sugerido:
            c_desde = max(c_desde, r.valor_sugerido)
    v = _uniforme_verificado(p, cap, ctx, mat, bases, alturas,
                             min(max(sec.c + PASO_MM, c_desde - PASO_MM), C_MAX_MM), t0)    # malla centrada en la estimación
    if v is None:
        v = _crecer_hasta_cumplir(p, cap, ctx, mat, sec.b, sec.c, sec.h, t0)
    if v is None:                                          # no prometer una sugerencia que no existe
        out = [dataclasses.replace(r, mensaje=r.mensaje.replace(_VER, "la búsqueda no halló una sección uniforme que cumpla con columnas de hasta "
                                   f"{C_MAX_MM:.0f} mm y vigas de hasta {H_MAX_MM:.0f} mm: revise luces, cargas o sistema estructural"))
               for r in out]
    if v is not None:
        aviso = _obra.tamano_poco_usual(n, v.seccion_mm[0], v.seccion_mm[2], max(p.luces_m))
        out.append(dataclasses.replace(v, mensaje=f"{v.mensaje} {aviso}") if aviso else v)
    elif not out:
        out.append(Remedio("diseno_por_pisos", "ninguna sección de la biblioteca cumple", None, "seccion_uniforme", "mm",
                           None, None, False, "-", f"Ni ampliando la biblioteca hasta {EVALUACIONES_MAX} evaluaciones se halló un "
                           "pórtico que cumpla: revise cargas, luces y alturas, o cambie el sistema estructural."))
    return out


def remediar_cartilla(error: Exception, p, pisos, fc: float) -> list[Remedio]:
    if isinstance(error, cart.TraslapoNoCabe):
        e = error
        otras = [d for d in e.dias if d != e.dia]
        candidatas = [d for d in ("8", "7", "6", "5", "4") if int(d) < int(e.dia)
                      and cart._traslapo_mm((d, *otras), fc, p.fy_mpa) <= e.hp_mm / 2.0]
        out = [Remedio("cartilla", "traslapo fuera de la mitad central", e.piso, "empalme", "-", None, None, True, "C.21.1.6",
                       "Use empalmes mecánicos de tipo 2 (C.21.1.6) en las barras de la columna: no necesitan traslapo.")]
        if candidatas:
            d = candidatas[0]
            # la columna con la barra mayor: el piso de arriba (e.piso) o el de abajo
            cols = [pisos[i].columna for i in (e.piso - 1, e.piso - 2) if 0 <= i < len(pisos)]
            n_barras = next((c.n_barras for c in cols if getattr(c, "dia", e.dia) == e.dia), cols[0].n_barras)
            n_nuevo = math.ceil(n_barras * _viga.AREA_MM2[e.dia] / _viga.AREA_MM2[d])
            lap = cart._traslapo_mm((d, *otras), fc, p.fy_mpa)
            out.append(Remedio("cartilla", "traslapo fuera de la mitad central", e.piso, "barra_columna", "#", float(e.dia),
                               float(d), False, "C.21.6.3.2, C.12.15.3",
                               f"O cambiar las {n_barras} barras #{e.dia} por {n_nuevo} barras #{d} (misma área o más): el "
                               f"traslapo queda en {lap:.0f} mm y cabe en hp/2 = {e.hp_mm / 2:.0f} mm. Hay que volver a "
                               "verificar la columna con esas barras."))
        return out
    if isinstance(error, cart.ArranqueNoCabe):
        return [Remedio("cartilla", "arranque no desarrollado", 1, "altura_cimentacion_mm", "mm", error.altura_mm,
                        _arriba(error.minima_mm), True, "C.12.5, C.12.3.2, C.21.12.2.1",
                        f"Una cimentación de {_arriba(error.minima_mm):.0f} mm desarrolla el arranque #{error.dia} "
                        "(ℓdh en tracción y ℓdc en el tramo recto, más 75 mm de recubrimiento).")]
    return []
