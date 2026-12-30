"""
══════════════════════════════════════════════════════════════
MOTOR DEFORMACIÓN — ENGINE
Orquesta geometría (geometry) + teoría de vigas (beam_theory) + teoría de
columnas (column_theory) + incertidumbre (uncertainty) sobre un
ElementoEstructural arbitrario. Diseñado para secciones/cargas que cambian
de un caso a otro (no depende de un catálogo fijo de perfiles).
══════════════════════════════════════════════════════════════
"""
from __future__ import annotations
from typing import Optional

from . import beam_theory, column_theory, uncertainty
from .clasificador import elemento_desde_deteccion
from .models import (
    CargaAplicada, CondicionApoyo, ElementoEstructural, ResultadoDeformacion, TipoCarga, TipoElemento,
)


class MotorDeformacion:
    """Motor de análisis de deformación y esfuerzo para elementos estructurales."""

    def _resolver_caso(self, elemento: ElementoEstructural, carga: CargaAplicada) -> beam_theory.ResultadoViga:
        EI = elemento.material.E * elemento.seccion.Ix
        L = elemento.longitud
        cond = elemento.condicion_apoyo

        usa_formula_cerrada = cond in (
            CondicionApoyo.CANTILEVER, CondicionApoyo.SIMPLE, CondicionApoyo.EMPOTRADA_EMPOTRADA,
        ) and carga.tipo in (TipoCarga.PUNTUAL, TipoCarga.DISTRIBUIDA_UNIFORME)

        if usa_formula_cerrada:
            a = (carga.posicion if carga.posicion is not None else 0.5) * L
            if cond == CondicionApoyo.CANTILEVER:
                if carga.tipo == TipoCarga.PUNTUAL:
                    return beam_theory.cantilever_puntual(carga.magnitud, a, L, EI)
                return beam_theory.cantilever_udl(carga.magnitud, L, EI)
            if cond == CondicionApoyo.SIMPLE:
                if carga.tipo == TipoCarga.PUNTUAL:
                    a = min(max(a, 1e-9), L - 1e-9)
                    return beam_theory.simple_puntual(carga.magnitud, a, L, EI)
                return beam_theory.simple_udl(carga.magnitud, L, EI)
            if carga.tipo == TipoCarga.PUNTUAL:
                # Fórmula cerrada empotrada-empotrada disponible solo para carga centrada;
                # otras posiciones se resuelven con el solver general.
                if carga.posicion is None or abs(carga.posicion - 0.5) < 1e-6:
                    return beam_theory.empotrada_empotrada_puntual(carga.magnitud, L, EI)
            else:
                return beam_theory.empotrada_empotrada_udl(carga.magnitud, L, EI)

        # Caso general: EMPOTRADA_APOYADA, carga distribuida arbitraria, o
        # carga puntual fuera de las posiciones con fórmula cerrada.
        if carga.tipo == TipoCarga.DISTRIBUIDA_GENERAL and carga.funcion is not None:
            w_func = carga.funcion
        elif carga.tipo == TipoCarga.PUNTUAL:
            # #972: carga puntual exacta (forma cerrada); antes se reemplazaba por un parche de ancho L/400 que no es dato
            a = (carga.posicion if carga.posicion is not None else 0.5) * L
            if cond == CondicionApoyo.EMPOTRADA_EMPOTRADA:
                return beam_theory.empotrada_empotrada_puntual_a(carga.magnitud, a, L, EI)
            if cond == CondicionApoyo.EMPOTRADA_APOYADA:
                return beam_theory.empotrada_apoyada_puntual(carga.magnitud, a, L, EI)
            raise ValueError(f"Carga puntual no soportada para la condición de apoyo {cond}")
        else:
            def w_func(x: float, _w=carga.magnitud) -> float:
                return _w

        return beam_theory.resolver_general(w_func, L, EI, cond)

    def analizar_viga(
        self, elemento: ElementoEstructural, cargas: list[CargaAplicada], run_montecarlo: bool = True,
    ) -> ResultadoDeformacion:
        """Análisis de flexión: deflexión, esfuerzo de flexión, esfuerzo cortante."""
        if not cargas:
            raise ValueError("Se requiere al menos una carga para analizar la viga")

        resultados = [(self._resolver_caso(elemento, c), c) for c in cargas]
        superpuesto = beam_theory.superponer([r for r, _ in resultados], elemento.longitud)
        x_star = superpuesto.x_deflexion_max

        # El punto de momento máximo NO coincide en general con el de deflexión
        # máxima (p.ej. en un voladizo: M_max está en el empotramiento, v_max en
        # la punta) — se ubica por separado escaneando el dominio.
        xs_scan = [elemento.longitud * i / 2000.0 for i in range(2001)]
        m_vals = [superpuesto.M(x) for x in xs_scan]
        idx_m = max(range(len(m_vals)), key=lambda i: abs(m_vals[i]))
        x_m_star = xs_scan[idx_m]

        seccion = elemento.seccion
        material = elemento.material
        S_det = min(seccion.modulo_seccion_sup, seccion.modulo_seccion_inf) if seccion.c_inf > 0 else seccion.modulo_seccion_sup

        M_det = superpuesto.momento_max
        V_det = superpuesto.cortante_max
        esfuerzo_flexion = M_det / S_det if S_det > 0 else float("inf")
        esfuerzo_cortante = 0.0
        if seccion.Q_max and seccion.ancho_alma:
            esfuerzo_cortante = V_det * seccion.Q_max / (seccion.Ix * seccion.ancho_alma)

        fs = material.fy / esfuerzo_flexion if esfuerzo_flexion > 0 else float("inf")
        deflexion_admisible = elemento.deflexion_admisible

        notas = [
            f"Punto crítico de deflexión x*={x_star:.3f} m · punto crítico de momento x_M*={x_m_star:.3f} m (de {elemento.longitud:.3f} m)",
            "M(x), V(x) no dependen de E ni I en vigas prismáticas con EI constante — "
            "solo la deflexión depende del material y la sección.",
        ]

        resultado = ResultadoDeformacion(
            elemento_id=elemento.id, tipo_analisis="flexion",
            deflexion_max=superpuesto.deflexion_max, momento_max=M_det, cortante_max=V_det,
            esfuerzo_flexion_max=esfuerzo_flexion, esfuerzo_cortante_max=esfuerzo_cortante,
            factor_seguridad=fs, deflexion_admisible=deflexion_admisible,
            cumple_deflexion=superpuesto.deflexion_max <= deflexion_admisible,
            cumple_esfuerzo=fs >= 1.0, notas=notas,
        )

        if run_montecarlo:
            contribuciones = [
                uncertainty.ContribucionCarga(
                    v_det=r.v(x_star), M_det=r.M(x_m_star), carga_mean=c.magnitud, cov_carga=c.cov_carga,
                    grupo=c.grupo_correlacion,
                )
                for r, c in resultados
            ]
            inc = uncertainty.propagar_flexion(
                contribuciones, S_det,
                material.E, material.cov_E, material.fy, material.cov_fy,
                deflexion_admisible, cov_dimension=seccion.cov_dimension,
            )
            resultado.deflexion_mean = inc.deflexion.mean
            resultado.deflexion_std = inc.deflexion.std
            resultado.deflexion_p05 = inc.deflexion.p05
            resultado.deflexion_p95 = inc.deflexion.p95
            resultado.esfuerzo_mean = inc.esfuerzo.mean
            resultado.esfuerzo_std = inc.esfuerzo.std
            resultado.esfuerzo_p05 = inc.esfuerzo.p05
            resultado.esfuerzo_p95 = inc.esfuerzo.p95
            resultado.indice_confiabilidad = inc.indice_confiabilidad_esfuerzo
            resultado.probabilidad_falla = inc.probabilidad_falla_esfuerzo
            resultado.indice_confiabilidad_deflexion = inc.indice_confiabilidad_deflexion
            resultado.probabilidad_falla_deflexion = inc.probabilidad_falla_deflexion
            resultado.notas.append(
                f"IC90% esfuerzo flexión: [{inc.esfuerzo.p05/1e6:.1f}, {inc.esfuerzo.p95/1e6:.1f}] MPa "
                f"· β={inc.indice_confiabilidad_esfuerzo:.2f} · Pf≈{inc.probabilidad_falla_esfuerzo:.2e}"
            )
            resultado.supuesto_dependencia_cargas = inc.supuesto_dependencia
            resultado.notas.append(inc.supuesto_dependencia)

        return resultado

    def analizar_columna(
        self, elemento: ElementoEstructural, carga_axial: CargaAplicada | list[CargaAplicada],
        momento_adicional: float = 0.0, run_montecarlo: bool = True,
    ) -> ResultadoDeformacion:
        """Análisis de pandeo (Euler/Johnson) + esfuerzo combinado axial+flexión.

        Las cargas axiales dadas son simultáneas y se suman (#1622); para alternativas, una llamada por combinación.
        """
        axiales = [carga_axial] if isinstance(carga_axial, CargaAplicada) else list(carga_axial)
        P = sum(c.magnitud for c in axiales)
        if not P > 0:
            raise ValueError(f"La carga axial neta de la columna es {P:g} N. El pandeo solo se verifica en compresión (magnitud positiva); "
                             "la tracción necesita otra verificación.")
        momento_adicional = abs(momento_adicional)      # el signo no alivia: la fibra más comprimida está de un lado o del otro
        material = elemento.material
        seccion = elemento.seccion

        # La columna se pandea por la dirección más débil, no siempre por el eje x (#1669).
        ejes = {eje: column_theory.analizar_columna(P, material.E, I, seccion.area, material.fy, K, L)
                for eje, (I, K, L) in elemento.pandeo_por_eje.items()}
        gobierna = min(ejes, key=lambda e: ejes[e].carga_critica)
        pandeo = ejes[gobierna]

        S_det = min(seccion.modulo_seccion_sup, seccion.modulo_seccion_inf) if seccion.c_inf > 0 else seccion.modulo_seccion_sup
        esfuerzo_comb, factor_amp = column_theory.esfuerzo_combinado_viga_columna(
            P, seccion.area, momento_adicional, S_det, ejes["x"].carga_critica,      # el momento dado gira alrededor de x
        )
        if P >= pandeo.carga_critica:
            esfuerzo_comb = factor_amp = float("inf")

        notas = [
            f"Régimen de pandeo: {pandeo.regimen} · esbeltez λ={pandeo.esbeltez:.1f} "
            f"(transición λc={pandeo.esbeltez_transicion:.1f})",
            f"Factor de amplificación P-Δ: {factor_amp:.3f}" if factor_amp != float("inf") else "P ≥ Pcr — columna inestable",
        ]
        if len({round(v.carga_critica, 3) for v in ejes.values()}) > 1:
            notas.append(f"Gobierna el pandeo alrededor del eje {gobierna}: " + "; ".join(
                f"{e}: Pcr = {v.carga_critica / 1e3:.1f} kN, λ = {v.esbeltez:.1f}, {v.regimen}" for e, v in ejes.items())
                + (". Sin dato de apoyo lateral en la otra dirección se usó la misma longitud."
                   if elemento.longitud_pandeo_y is None and elemento.k_pandeo_y is None else "."))
            notas.append("No se revisa el pandeo por torsión, que puede gobernar en ángulos, tes y canales.")
        if len(axiales) > 1:
            notas.append(f"Carga axial total: {P / 1e3:.1f} kN, suma de {len(axiales)} acciones simultáneas.")

        resultado = ResultadoDeformacion(
            elemento_id=elemento.id, tipo_analisis="pandeo",
            esfuerzo_flexion_max=esfuerzo_comb, carga_critica_pandeo=pandeo.carga_critica,
            factor_seguridad=pandeo.factor_seguridad,
            deflexion_admisible=elemento.deflexion_admisible,
            cumple_esfuerzo=(esfuerzo_comb < material.fy) if esfuerzo_comb != float("inf") else False,
            cumple_deflexion=True, notas=notas,
        )

        if run_montecarlo:
            inc = uncertainty.propagar_pandeo(
                pandeo.carga_critica, pandeo.esbeltez, pandeo.regimen,
                material.E, material.cov_E, material.fy, material.cov_fy,
                seccion.area, seccion.cov_dimension,
                [(c.magnitud, c.cov_carga, c.grupo_correlacion) for c in axiales],
            )
            resultado.deflexion_mean = inc.carga_critica.mean
            resultado.deflexion_std = inc.carga_critica.std
            resultado.deflexion_p05 = inc.carga_critica.p05
            resultado.deflexion_p95 = inc.carga_critica.p95
            resultado.indice_confiabilidad = inc.indice_confiabilidad
            resultado.probabilidad_falla = inc.probabilidad_falla
            resultado.notas.append(
                f"IC90% carga crítica pandeo: [{inc.carga_critica.p05/1e3:.1f}, {inc.carga_critica.p95/1e3:.1f}] kN "
                f"· β={inc.indice_confiabilidad:.2f} · Pf≈{inc.probabilidad_falla:.2e}"
            )
            if len(axiales) > 1:
                resultado.supuesto_dependencia_cargas = uncertainty.describir_dependencia(
                    [uncertainty.ContribucionCarga(0.0, 0.0, c.magnitud, c.cov_carga, c.grupo_correlacion) for c in axiales])
                resultado.notas.append(resultado.supuesto_dependencia_cargas)

        return resultado

    def analizar_elemento(
        self, elemento: ElementoEstructural, cargas: list[CargaAplicada], run_montecarlo: bool = True,
    ) -> ResultadoDeformacion:
        """Punto de entrada único: despacha a flexión o pandeo según tipo_elemento."""
        if elemento.tipo_elemento == TipoElemento.COLUMNA:
            if any(c.tipo != TipoCarga.PUNTUAL for c in cargas):
                raise ValueError("En una columna las cargas van como «puntual»: compresión axial en N o, con descripcion «momento», un momento en "
                                 "N·m. Una carga distribuida lateral no se verifica aquí.")
            def es_momento(c: CargaAplicada) -> bool:
                return c.descripcion.strip().lower() == "momento"

            momentos = [c for c in cargas if es_momento(c)]
            axiales = [c for c in cargas if not es_momento(c)]
            if not axiales:
                raise ValueError("La columna necesita al menos una carga axial de compresión")
            return self.analizar_columna(elemento, axiales, sum(c.magnitud for c in momentos), run_montecarlo)
        return self.analizar_viga(elemento, cargas, run_montecarlo)

    def analizar_desde_deteccion(
        self, clase_detectada: str, cargas: list[CargaAplicada],
        longitud: Optional[float] = None, run_montecarlo: bool = True,
    ) -> Optional[ResultadoDeformacion]:
        """
        Pipeline clasificación → deformación: toma la clase que devolvió el
        detector de visión (/detect) y arma un ElementoEstructural de partida
        con dimensiones típicas del catálogo de referencia para analizarlo de
        inmediato. Retorna None si la clase no es analizable estructuralmente.
        """
        elemento = elemento_desde_deteccion(clase_detectada, longitud=longitud)
        if elemento is None:
            return None
        return self.analizar_elemento(elemento, cargas, run_montecarlo)
