"""Avalúo de cargas por m² de entrepiso o cubierta: NSR-10 B.3 (muerta) y B.4 (viva) (#444).

Peso propio de la losa con la densidad del concreto reforzado de la Tabla B.3.2-1 por g = 9,8 m/s² (B.3.2):
  - maciza: h · γ;
  - aligerada en una dirección: (t_sup + t_inf + h_n · b / s) · γ + aligerante;
  - aligerada en dos direcciones (reticular): (t_sup + t_inf + h_n · b · (2s − b) / s²) · γ + aligerante.
Elementos no estructurales: tablas B.3.4.1 (horizontales, por m² en planta) y B.3.4.2 (verticales, por m² de
superficie, repartidos sobre el área en planta), o los mínimos alternativos de B.3.4.3-1 si la altura entre pisos
terminados es menor de 3 m.
Carga viva: Tabla B.4.2.1-1 (mínimo), reducción por área de influencia (B.4.5.1) y coeficientes por número de pisos
(B.4.5.2). Cubierta: Tabla B.4.2.1-2 con su Nota 1.
"""
from __future__ import annotations

from . import tablas as T
from .schemas_salida import (CatalogoCargas, CoeficientePiso, Combinaciones, ItemCatalogo, Partida,
                             ReduccionCargaViva, ResultadoAvaluo, ValorAvaluo)

from contrato_motor import exigir  # noqa: E402  (schemas_salida agrega contrato-motor al path)
from .solicitudes import (ElementoDeclarado, ElementoTabla, ElementoVertical, LosaAligerada, LosaDeclarada,
                          LosaMaciza, NoEstructuralesDetallado, NoEstructuralesMinimos, SolicitudAvaluo)

GAMMA_CONCRETO_KN_M3 = T.DENSIDAD_KG_M3["concreto_reforzado"] * T.G_M_S2 / 1000.0   # 23,52 kN/m³
_REF_LOSA = "NSR-10 B.3.2 y Tabla B.3.2-1 (concreto reforzado 2 400 kg/m³ × 9,8 m/s²)"


def _r(x: float) -> float:
    return round(x, 6)


# ── Carga muerta ────────────────────────────────────────────────────────────

def peso_propio_losa(losa) -> tuple[float, list[Partida]]:
    if isinstance(losa, LosaMaciza):
        w = losa.espesor_mm / 1000 * GAMMA_CONCRETO_KN_M3
        return w, [Partida(concepto=f"Losa maciza de {losa.espesor_mm:g} mm", carga_kn_m2=_r(w),
                           referencia=_REF_LOSA, origen="calculado")]
    if isinstance(losa, LosaAligerada):
        s, b, h = losa.separacion_nervios_mm, losa.ancho_nervio_mm, losa.alto_nervio_mm
        nervios = h * b / s if losa.direcciones == 1 else h * b * (2 * s - b) / s ** 2
        t_eq = losa.loseta_superior_mm + losa.loseta_inferior_mm + nervios
        w_c = t_eq / 1000 * GAMMA_CONCRETO_KN_M3
        partidas = [Partida(concepto=(f"Concreto de la losa aligerada en {losa.direcciones} "
                                      f"dirección{'es' if losa.direcciones == 2 else ''} (espesor equivalente "
                                      f"{t_eq:.1f} mm)"),
                            carga_kn_m2=_r(w_c), referencia=_REF_LOSA, origen="calculado")]
        if losa.aligerante_kn_m2 > 0:
            partidas.append(Partida(concepto="Aligerante", carga_kn_m2=_r(losa.aligerante_kn_m2),
                                    referencia=losa.fuente_aligerante, origen="declarado"))
        return w_c + losa.aligerante_kn_m2, partidas
    assert isinstance(losa, LosaDeclarada)
    return losa.peso_kn_m2, [Partida(concepto="Peso propio de la losa (declarado)", carga_kn_m2=_r(losa.peso_kn_m2),
                                     referencia=losa.fuente, origen="declarado")]


def avisos_geometria(losa) -> list[str]:
    """Medidas de una aligerada fuera de NSR-10 C.8.13: el peso sale igual, pero la losa no se podría diseñar como nervada."""
    if not isinstance(losa, LosaAligerada):
        return []
    s, b, hn, t = losa.separacion_nervios_mm, losa.ancho_nervio_mm, losa.alto_nervio_mm, losa.loseta_superior_mm
    veces, tope = (2.5, 1200.0) if losa.direcciones == 1 else (3.5, 1500.0)
    sep_max = min(veces * (t + hn), tope)
    fallas = []
    if b < 100:
        fallas.append(f"nervio de {b:g} mm, mínimo 100 (C.8.13.2)")
    if hn > 5 * b:
        fallas.append(f"nervio de {hn:g} mm de alto, máximo 5 veces su ancho (C.8.13.2)")
    if s > sep_max:
        fallas.append(f"nervios cada {s:g} mm, máximo {sep_max:g} (C.8.13.3)")
    if t < 50:
        fallas.append(f"loseta de {t:g} mm, mínimo 50 como diafragma sísmico (C.21.11.6)")
    elif t < (s - b) / 12:
        fallas.append(f"loseta de {t:g} mm, mínimo {(s - b) / 12:.0f} si el aligerante no es arcilla o concreto (C.8.13.6.1)")
    return [f"El peso es correcto, pero la geometría no cumple la norma: {'; '.join(fallas)}."] if fallas else []


def _por_tabla(valor: float, por_mm: bool, espesor_mm, clave: str, ref: str) -> float:
    if por_mm:
        if espesor_mm is None:
            raise ValueError(f"'{clave}' se da por mm de espesor ({ref}): falta espesor_mm.")
        return valor * espesor_mm
    if espesor_mm is not None:
        raise ValueError(f"'{clave}' ya trae su espesor en la {ref.replace('NSR-10 ', '')}: no lleva espesor_mm.")
    return valor


def _horizontal(e) -> Partida:
    if isinstance(e, ElementoDeclarado):
        return Partida(concepto=e.descripcion, carga_kn_m2=_r(e.carga_kn_m2), referencia=e.fuente, origen="declarado")
    assert isinstance(e, ElementoTabla)
    valor, por_mm, ref = exigir(e.componente, T.ELEMENTOS_HORIZONTALES, "NSR-10 Tablas B.3.4.1-1 a B.3.4.1-4",
                                "Elemento horizontal")
    w = _por_tabla(valor, por_mm, e.espesor_mm, e.componente, ref)
    nombre = e.componente + (f" ({e.espesor_mm:g} mm)" if por_mm else "")
    return Partida(concepto=nombre, carga_kn_m2=_r(w), referencia=ref, origen="tabla")


def _vertical_kn_m2(v: ElementoVertical) -> tuple[float, str]:
    """Carga por m² de superficie vertical del elemento y su referencia."""
    if v.componente in T.MUROS_POR_ESPESOR:
        if v.espesor_mm is None:
            raise ValueError(f"'{v.componente}' requiere espesor_mm ({T.REF_MUROS}).")
        tabla = T.MUROS_POR_ESPESOR[v.componente]
        w = exigir(v.espesor_mm, tabla, T.REF_MUROS, f"Espesor (mm) de '{v.componente}'")
        if v.caras != 1:
            raise ValueError("Los muros de la Tabla B.3.4.2-4 ya incluyen sus caras: caras debe ser 1.")
        return w, T.REF_MUROS
    valor, por_mm, ref = exigir(v.componente, T.ELEMENTOS_VERTICALES, "NSR-10 Tablas B.3.4.2-1 a B.3.4.2-5",
                                "Elemento vertical")
    return _por_tabla(valor, por_mm, v.espesor_mm, v.componente, ref) * v.caras, ref


REPITE_AFINADO = "podrían contarse dos veces"


def no_estructurales(ne, avisos: list[str], hay_piso_en_elementos: bool) -> list[Partida]:
    if ne is None:
        return []
    if isinstance(ne, NoEstructuralesMinimos):
        fachada, afinado = exigir(ne.ocupacion, T.MINIMOS_ALTERNATIVOS, "NSR-10 Tabla B.3.4.3-1", "Ocupación")
        if ne.altura_entre_pisos_m >= T.ALTURA_MAX_MINIMOS_M:
            raise ValueError("Los mínimos alternativos de la Tabla B.3.4.3-1 solo valen con altura entre pisos "
                             f"terminados menor de 3 m (B.3.4.3); se declaró {ne.altura_entre_pisos_m:g} m. "
                             "Use el modo 'detallado'.")
        if hay_piso_en_elementos:
            avisos.append("La Tabla B.3.4.3-1 ya incluye el afinado de piso y cubierta; los elementos 'piso.' o "
                          f"'relleno.' declarados aparte {REPITE_AFINADO}: quítelos si son ese mismo afinado.")
        ref = "NSR-10 Tabla B.3.4.3-1 (B.3.4.3)"
        return [Partida(concepto=f"Fachada y particiones, mínimo alternativo ({ne.ocupacion})", carga_kn_m2=fachada,
                        referencia=ref, origen="tabla"),
                Partida(concepto=f"Afinado de piso y cubierta, mínimo alternativo ({ne.ocupacion})",
                        carga_kn_m2=afinado, referencia=ref, origen="tabla")]
    assert isinstance(ne, NoEstructuralesDetallado)
    partidas = []
    for v in ne.verticales:
        w, ref = _vertical_kn_m2(v)
        total_kn = w * v.longitud_m * v.altura_m
        partidas.append(Partida(
            concepto=(f"{v.componente}{f' {v.espesor_mm} mm' if v.espesor_mm else ''}: {w:g} kN/m² × "
                      f"{v.longitud_m:g} m × {v.altura_m:g} m / {ne.area_planta_m2:g} m²"),
            carga_kn_m2=_r(total_kn / ne.area_planta_m2), referencia=ref, origen="tabla"))
    return partidas


# ── Carga viva ──────────────────────────────────────────────────────────────

def reduccion_por_area(l0: float, area_m2: float, pisos: int) -> ReduccionCargaViva:
    tope = T.TOPE_UN_PISO if pisos == 1 else T.TOPE_VARIOS_PISOS
    base = dict(area_influencia_m2=area_m2, pisos_soportados=pisos, tope_inferior=tope)
    if area_m2 < T.REDUCCION_AREA_MIN_M2:
        return ReduccionCargaViva(aplica=False, motivo=f"Aᵢ = {area_m2:g} m² < 35 m² (B.4.5.1)", factor=1.0,
                                  carga_kn_m2=l0, **base)
    if not (T.REDUCCION_L_MIN < l0 < T.REDUCCION_L_MAX):
        return ReduccionCargaViva(aplica=False, motivo=(f"L₀ = {l0:g} kN/m² fuera del rango 1,80 < L₀ < 3,00 "
                                                        "(B.4.5.1)"), factor=1.0, carga_kn_m2=l0, **base)
    factor = 0.25 + 4.6 / area_m2 ** 0.5
    if factor >= 1.0:
        return ReduccionCargaViva(aplica=False, motivo="La ecuación B.4.5-1 da un factor ≥ 1: no reduce",
                                  factor=1.0, carga_kn_m2=l0, **base)
    motivo = "Ecuación B.4.5-1"
    if factor < tope:
        factor = tope
        motivo += f"; rige el tope de B.4.5.1.1 ({int(tope * 100)} % de L₀)"
    return ReduccionCargaViva(aplica=True, motivo=motivo, factor=_r(factor), carga_kn_m2=_r(l0 * factor), **base)


def coeficientes_por_pisos(n: int) -> list[CoeficientePiso]:
    """B.4.5.2: r = 1 en los cinco pisos superiores; 1 + 0,10(i − n + 4) de n−5 a n−8; 0,5 de n−9 hacia abajo."""
    if n < T.PISOS_MIN_REDUCCION_POR_PISOS:
        raise ValueError("La reducción por número de pisos (B.4.5.2) aplica a edificios de cinco pisos o más.")
    salida = []
    for i in range(n, 0, -1):
        if i >= n - 4:
            r = 1.0
        elif i >= n - 8:
            r = 1.0 + 0.10 * (i - n + 4)
        else:
            r = 0.5
        salida.append(CoeficientePiso(piso=i, r=_r(r)))
    return salida


def carga_viva_cubierta(tipo: str, usos_resto: list[str], cargas_usadas: tuple[float, ...] = ()) -> float:
    """Tabla B.4.2.1-2 (pág. 235). Nota 1: no menor que el máximo de las cargas vivas USADAS en el resto de la edificación.
    `cargas_usadas` lleva las adoptadas (p. ej. una carga esperada mayor que el mínimo); L2c-04 (#559).

    La tabla llama a la Nota 1 desde la fila de azoteas, pero su texto habla de «la cubierta» sin distinguir filas: se aplica
    también a jardines y reuniones, donde los 5,0 kN/m² son un piso (#796). Las livianas inclinadas quedan fuera porque su
    propia fila exige la imposibilidad física de recibir cargas mayores."""
    valor = exigir(tipo, T.CUBIERTA_VIVA, "NSR-10 Tabla B.4.2.1-2", "Tipo de cubierta")
    if valor is not None and tipo not in T.CUBIERTA_CON_NOTA_1:
        return valor
    return max([valor or 0.0] + [exigir(u, T.CARGA_VIVA, "NSR-10 Tabla B.4.2.1-1", "Uso") for u in usos_resto] + list(cargas_usadas))


# ── Avalúo completo ─────────────────────────────────────────────────────────

def avaluo(req: SolicitudAvaluo) -> ResultadoAvaluo:
    avisos: list[str] = avisos_geometria(req.losa)
    incompleto = bool(avisos) or req.no_estructurales is None         # #1634: geometría fuera de norma o sin muros (B.3.4.2)
    w_losa, partidas = peso_propio_losa(req.losa)
    horizontales = [_horizontal(e) for e in req.elementos]
    hay_piso = any(isinstance(e, ElementoTabla) and e.componente.startswith(("piso.", "relleno."))
                   for e in req.elementos)
    partidas += horizontales
    partidas += no_estructurales(req.no_estructurales, avisos, hay_piso)
    partidas += [Partida(concepto=f"Equipo fijo: {e.descripcion}", carga_kn_m2=_r(e.carga_kn_m2),
                         referencia=f"NSR-10 B.3.5; {e.fuente}", origen="declarado") for e in req.equipos_fijos]
    if req.no_estructurales is None:
        avisos.append("No se declararon muros ni particiones: B.3.4.2 exige prever carga para ellas aunque no "
                      "figuren en los planos arquitectónicos.")

    d = sum(p.carga_kn_m2 for p in partidas)
    l_min = exigir(req.uso, T.CARGA_VIVA, "NSR-10 Tabla B.4.2.1-1", "Uso")
    l0 = l_min
    if req.carga_viva_esperada_kn_m2 is not None:
        if req.carga_viva_esperada_kn_m2 < l_min:
            avisos.append(f"La carga viva esperada ({req.carga_viva_esperada_kn_m2:g} kN/m²) es menor que el mínimo "
                          f"de la Tabla B.4.2.1-1 ({l_min:g}); rige el mínimo (B.4.2.1).")
        l0 = max(l_min, req.carga_viva_esperada_kn_m2)

    valor = dict(g_m_s2=T.G_M_S2, partidas_muerta=partidas, peso_propio_losa_kn_m2=_r(w_losa),
                 sobreimpuesta_kn_m2=_r(d - w_losa), carga_muerta_kn_m2=_r(d), uso=req.uso,
                 carga_viva_minima_kn_m2=l_min, carga_viva_kn_m2=l0)
    if req.reduccion is not None:
        valor["reduccion"] = reduccion_por_area(l0, req.reduccion.area_influencia_m2, req.reduccion.pisos_soportados)
    if req.cubierta is not None:
        valor["carga_viva_cubierta_kn_m2"] = carga_viva_cubierta(req.cubierta.tipo, req.cubierta.usos_resto_edificacion,
                                                                 cargas_usadas=(l0,))
    if req.pisos_edificio is not None and req.pisos_edificio >= T.PISOS_MIN_REDUCCION_POR_PISOS:
        valor["coeficientes_reduccion_pisos"] = coeficientes_por_pisos(req.pisos_edificio)

    u1, u2 = 1.4 * d, 1.2 * d + 1.6 * l0
    valor["combinaciones"] = Combinaciones(servicio_d_mas_l_kn_m2=_r(d + l0), u_1_4d_kn_m2=_r(u1),
                                           u_1_2d_1_6l_kn_m2=_r(u2), gobierna="1.4D" if u1 > u2 else "1.2D+1.6L")

    declaradas = [p for p in partidas if p.origen == "declarado"]
    supuestos = [
        "Peso = densidad de masa × 9,8 m/s² (B.3.2); concreto reforzado 2 400 kg/m³ → 23,52 kN/m³.",
        "Valores de tabla = mínimos promedio de la NSR-10; el diseñador debe verificar los materiales reales (B.3.3).",
        "Muros y particiones repartidos como carga uniforme por m² (Nota de B.3.4.2): válido si el sistema de piso "
        "puede tomarlos así; si no, van como cargas lineales o concentradas.",
        "Las combinaciones son por m² con L₀ sin reducir (B.2.4); la reducción por área es por elemento.",
    ]
    if req.reduccion is not None and req.reduccion.pisos_soportados > 1:
        supuestos.append(f"Aᵢ = {req.reduccion.area_influencia_m2:g} m² se toma como la suma de los {req.reduccion.pisos_soportados} "
                         "pisos soportados (B.4.5.1.2); el motor no la multiplica.")
    if declaradas:
        avisos.append(f"{len(declaradas)} partida(s) usan valores declarados fuera de las tablas: verifique su fuente.")
    return ResultadoAvaluo(
        valor=ValorAvaluo(**valor), unidad_si="kN/m²",
        ecuacion="D = Σ partidas (B.3); L₀ = max(L_tabla B.4.2.1-1, L_esperada); L = L₀(0,25 + 4,6/√Aᵢ) (B.4.5-1)",
        referencia_normativa="NSR-10 Título B, capítulos B.2.4, B.3 y B.4",
        supuestos=supuestos, en_borde_dominio=bool(declaradas) or incompleto or any(REPITE_AFINADO in a for a in avisos), advertencias=avisos)


def catalogo() -> CatalogoCargas:
    def _item(valor, por_mm, ref):
        return ItemCatalogo(referencia=ref, unidad="kN/m² por mm de espesor" if por_mm else "kN/m²", valor=valor)

    verticales = {k: _item(*v) for k, v in T.ELEMENTOS_VERTICALES.items()}
    verticales.update({k: ItemCatalogo(referencia=T.REF_MUROS, unidad="kN/m² de superficie vertical",
                                       valores_por_espesor_mm={str(e): w for e, w in tabla.items()})
                       for k, tabla in T.MUROS_POR_ESPESOR.items()})
    cubiertas = {k: (ItemCatalogo(referencia="NSR-10 Tabla B.4.2.1-2", unidad="kN/m²", valor=v) if v is not None
                     else ItemCatalogo(referencia="NSR-10 Tabla B.4.2.1-2, Nota 1", unidad="kN/m²"))
                 for k, v in T.CUBIERTA_VIVA.items()}
    return CatalogoCargas(
        elementos_horizontales={k: _item(*v) for k, v in T.ELEMENTOS_HORIZONTALES.items()},
        elementos_verticales=verticales,
        minimos_alternativos={k: {"fachada_y_particiones_kn_m2": f, "afinado_piso_y_cubierta_kn_m2": a}
                              for k, (f, a) in T.MINIMOS_ALTERNATIVOS.items()},
        usos_carga_viva=dict(T.CARGA_VIVA), cubiertas=cubiertas)
