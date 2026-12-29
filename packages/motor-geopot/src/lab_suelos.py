"""
MÓDULO: Laboratorio de Suelos
Normas: INV E-125/126 (Atterberg), INV E-141/142 (Proctor), INV E-148 (CBR),
        INV E-123 (granulometría), ASTM D2487 (USCS), AASHTO M145
"""

from __future__ import annotations
import math
from dataclasses import dataclass, field
from typing import Optional


# ─── CLASIFICACIÓN USCS ───────────────────────────────────────────────────────

class DatosInsuficientes(ValueError):
    """La norma necesita un dato que no llegó: se responde 422 diciendo cuál, nunca se adivina."""


def _sobre_linea_a(ll: float, ip: float) -> bool:
    """Carta de plasticidad de Casagrande: línea A, IP = 0,73·(LL − 20)."""
    return ip >= 0.73 * (ll - 20)


def _finos_plasticidad(ll: float, ip: float) -> str:
    """Tipo de finos en un suelo grueso (ASTM D2487): «M», «C» o «C-M» (zona CL-ML)."""
    if ip < 4 or not _sobre_linea_a(ll, ip):
        return "M"
    if ip <= 7:
        return "C-M"
    return "C"


_NOMBRES = {"W": "bien gradada", "P": "mal gradada", "M": "limosa", "C": "arcillosa", "C-M": "limo-arcillosa"}


class ClasificadorUSCS:
    """
    Sistema Unificado de Clasificación de Suelos (ASTM D2487) y clasificación
    AASHTO M145. Si la norma necesita un dato que no se dio, lanza
    DatosInsuficientes en vez de suponer una clase.
    """

    @staticmethod
    def clasificar(
        pasa_200_pct: float,       # % que pasa tamiz #200
        pasa_4_pct: float,         # % que pasa tamiz #4
        d10: Optional[float],      # mm — diámetro efectivo
        d30: Optional[float],      # mm
        d60: Optional[float],      # mm
        ll: Optional[float],       # Límite Líquido (%)
        ip: Optional[float],       # Índice de Plasticidad (%)
        ll_secado_horno: Optional[float] = None,  # LL tras secado al horno (%), solo para orgánicos
    ) -> dict:
        finos = pasa_200_pct
        if pasa_4_pct < finos:
            raise ValueError("El % que pasa el tamiz N.º 4 no puede ser menor que el que pasa el N.º 200.")
        tiene_limites = ll is not None and ip is not None
        if tiene_limites and ip > ll:
            raise ValueError("El índice de plasticidad no puede ser mayor que el límite líquido.")

        # ── SUELOS GRUESOS (< 50 % pasa el N.º 200) ─────────────────────────
        if finos < 50:
            gravas = 100 - pasa_4_pct
            arenas = pasa_4_pct - finos
            es_grava = gravas > arenas
            letra = "G" if es_grava else "S"
            base = "Grava" if es_grava else "Arena"
            cu = cc = None
            if d10 and d30 and d60:
                cu = d60 / d10                      # sin redondear: 3,996 no alcanza el mínimo de 4 (#790)
                cc = (d30 ** 2) / (d60 * d10)

            def gradacion() -> str:
                if cu is None:
                    raise DatosInsuficientes(
                        f"Con {finos:g} % de finos, ASTM D2487 distingue bien gradada (W) de mal gradada (P) "
                        "con Cu y Cc: indique D10, D30 y D60.")
                cu_min = 4 if es_grava else 6
                return "W" if cu >= cu_min and 1 <= cc <= 3 else "P"

            def finos_tipo() -> str:
                if not tiene_limites:
                    raise DatosInsuficientes(
                        f"Con {finos:g} % de finos, ASTM D2487 distingue finos limosos (M) de arcillosos (C) "
                        "con los límites de Atterberg: indique LL e IP.")
                return _finos_plasticidad(ll, ip)

            if finos < 5:
                g = gradacion()
                simbolo, nombre = f"{letra}{g}", f"{base} {_NOMBRES[g]}"
            elif finos > 12:
                f = finos_tipo()
                simbolo = f"{letra}C-{letra}M" if f == "C-M" else f"{letra}{f}"
                nombre = f"{base} {_NOMBRES[f]}"
            else:
                # 5–12 % de finos: símbolo doble, gradación + finos (en la zona CL-ML se usa C).
                g = gradacion()
                f = finos_tipo()
                f = "C" if f == "C-M" else f
                simbolo = f"{letra}{g}-{letra}{f}"
                tipo_finos = "limosos" if f == "M" else "arcillosos"
                nombre = f"{base} {_NOMBRES[g]} con finos {tipo_finos}"
            return {
                "tipo": "SUELO GRUESO", "simbolo_uscs": simbolo, "nombre": nombre,
                "finos_pct": round(finos, 1), "gravas_pct": round(gravas, 1), "arenas_pct": round(arenas, 1),
                "cu": None if cu is None else round(cu, 2), "cc": None if cc is None else round(cc, 2),
                "ll": ll, "ip": ip, "norma": "ASTM D2487",
            }

        # ── SUELOS FINOS (≥ 50 % pasa el N.º 200) ───────────────────────────
        if not tiene_limites:
            raise DatosInsuficientes(
                "Un suelo fino (≥ 50 % pasa el N.º 200) se clasifica con la carta de plasticidad: "
                "ASTM D2487 necesita LL e IP.")
        sobre_a = _sobre_linea_a(ll, ip)
        if ll < 50:
            if ip > 7 and sobre_a:
                simbolo, nombre = "CL", "Arcilla de baja plasticidad"
            elif ip >= 4 and sobre_a:
                simbolo, nombre = "CL-ML", "Arcilla limosa de baja plasticidad"
            else:
                simbolo, nombre = "ML", "Limo de baja plasticidad"
        elif sobre_a:
            simbolo, nombre = "CH", "Arcilla de alta plasticidad"
        else:
            simbolo, nombre = "MH", "Limo de alta plasticidad"

        organico = None
        advertencias = []
        if ll_secado_horno is not None and ll > 0:
            organico = ll_secado_horno / ll < 0.75
            if organico:
                simbolo = "OL" if ll < 50 else "OH"
                nombre = "Suelo orgánico de " + ("baja" if ll < 50 else "alta") + " plasticidad"
        else:
            advertencias.append("No se evaluó si el suelo es orgánico: ASTM D2487 lo decide con el LL "
                                "secado al horno (OL/OH si LL_horno / LL < 0,75).")
        return {
            "tipo": "SUELO FINO", "simbolo_uscs": simbolo, "nombre": nombre,
            "finos_pct": round(finos, 1), "ll": ll, "lp": round(ll - ip, 1), "ip": ip,
            "organico": organico, "advertencias": advertencias, "norma": "ASTM D2487",
        }

    @staticmethod
    def aashto(ll: float, ip: float, pasa_200_pct: float,
               pasa_10_pct: Optional[float] = None, pasa_40_pct: Optional[float] = None) -> dict:
        """
        Clasificación AASHTO M145 por eliminación de izquierda a derecha, con el
        índice de grupo redondeado al entero. A-1 y A-3 solo se pueden descartar
        sin los tamices N.º 10 y N.º 40 cuando los finos o el IP los excluyen.
        """
        f = pasa_200_pct
        if ip > ll:
            raise ValueError("El índice de plasticidad no puede ser mayor que el límite líquido.")
        if pasa_40_pct is not None and pasa_40_pct < f:
            raise ValueError("El % que pasa el N.º 40 no puede ser menor que el que pasa el N.º 200.")
        if pasa_10_pct is not None and pasa_40_pct is not None and pasa_10_pct < pasa_40_pct:
            raise ValueError("El % que pasa el N.º 10 no puede ser menor que el que pasa el N.º 40.")

        if f <= 35:
            posible_a1 = ip <= 6 and f <= 25
            posible_a3 = ip == 0 and f <= 10
            if (posible_a1 or posible_a3) and pasa_40_pct is None:
                raise DatosInsuficientes(
                    f"Con {f:g} % de finos e IP = {ip:g} el suelo puede ser A-1 o A-3: AASHTO M145 necesita "
                    "el % que pasa el tamiz N.º 40 (y el N.º 10 para A-1-a).")
            if posible_a1 and pasa_40_pct <= 50:
                if f <= 15 and pasa_40_pct <= 30:
                    if pasa_10_pct is None:
                        raise DatosInsuficientes(
                            "El suelo puede ser A-1-a o A-1-b: AASHTO M145 necesita el % que pasa el tamiz N.º 10.")
                    grupo = "A-1-a" if pasa_10_pct <= 50 else "A-1-b"
                else:
                    grupo = "A-1-b"
            elif posible_a3 and pasa_40_pct >= 51:
                grupo = "A-3"
            else:
                grupo = {(False, False): "A-2-4", (True, False): "A-2-5",
                         (False, True): "A-2-6", (True, True): "A-2-7"}[(ll > 40, ip > 10)]
        elif ll <= 40:
            grupo = "A-4" if ip <= 10 else "A-6"
        elif ip <= 10:
            grupo = "A-5"
        else:
            grupo = "A-7-5" if ip <= ll - 30 else "A-7-6"

        if grupo in ("A-1-a", "A-1-b", "A-3", "A-2-4", "A-2-5"):
            ig = 0.0
        elif grupo in ("A-2-6", "A-2-7"):
            ig = 0.01 * (f - 15) * (ip - 10)
        else:
            ig = (f - 35) * (0.2 + 0.005 * (ll - 40)) + 0.01 * (f - 15) * (ip - 10)
        ig = int(max(0.0, ig) + 0.5)  # al entero más cercano; el empate sube (round() de Python iría al par)
        granular = grupo.startswith(("A-1", "A-2", "A-3"))
        return {
            "grupo": grupo,
            "indice_grupo": ig,
            "grupo_aashto": f"{grupo} (IG={ig})",
            "aptitud_subrasante": "Excelente a buena" if granular else "Regular a mala",
            "norma": "AASHTO M145",
        }


# ─── LÍMITES DE ATTERBERG ─────────────────────────────────────────────────────

@dataclass
class LimitesAtterberg:
    """INV E-125 (Límite Líquido) e INV E-126 (Límite Plástico)."""
    id_muestra:   str
    ll:           float    # Límite Líquido (%)
    lp:           float    # Límite Plástico (%)
    profundidad_m: float = 0.0

    @property
    def ip(self) -> float:
        return round(self.ll - self.lp, 1)

    @property
    def actividad(self) -> str:
        """Índice de actividad (Skempton) — requiere % arcilla."""
        return "Calcular con % fracción arcilla"

    @property
    def clasificacion_ip(self) -> str:
        if self.ip < 7:   return "No plástico / Muy baja plasticidad"
        if self.ip < 15:  return "Baja plasticidad"
        if self.ip < 30:  return "Media plasticidad"
        if self.ip < 50:  return "Alta plasticidad"
        return "Muy alta plasticidad"

    def resumen(self) -> dict:
        return {
            "id": self.id_muestra,
            "prof_m": self.profundidad_m,
            "LL_%": self.ll,
            "LP_%": self.lp,
            "IP_%": self.ip,
            "plasticidad": self.clasificacion_ip,
        }


# ─── PROCTOR ──────────────────────────────────────────────────────────────────

_ADV_SIN_MAXIMO = ("Los puntos no encierran un máximo: la densidad máxima real puede ser mayor que la observada. Ensaye más humedades "
                   "a ambos lados del óptimo.")


@dataclass
class EnsayoProctor:
    """
    Compactación Proctor Estándar (INV E-141) o Modificado (INV E-142).
    Entrada: lista de puntos (humedad_%, densidad_seca_g/cm³)
    """
    id_muestra:   str
    tipo:         str                          # "ESTANDAR" o "MODIFICADO"
    puntos:       list[tuple[float, float]]    # [(w%, ρd g/cm³), ...]

    @property
    def optimo(self) -> dict:
        """Óptimo redondeado para el informe; los veredictos usan `_optimo_exacto`."""
        o = self._optimo_exacto()
        return o if "error" in o else {**o, "wopt_%": round(o["wopt_%"], 1), "rdmax_gcm3": round(o["rdmax_gcm3"], 3)}

    def _optimo_exacto(self) -> dict:
        """
        Encuentra el punto de densidad máxima seca por interpolación cuadrática.
        """
        if len(self.puntos) < 3:
            return {"error": "Se necesitan al menos 3 puntos para ajuste"}

        ws = [p[0] for p in self.puntos]
        rds = [p[1] for p in self.puntos]

        # Ajuste cuadrático simple
        n = len(ws)
        sx  = sum(ws);       sx2 = sum(x**2 for x in ws)
        sx3 = sum(x**3 for x in ws); sx4 = sum(x**4 for x in ws)
        sy  = sum(rds);      sxy = sum(ws[i]*rds[i] for i in range(n))
        sx2y= sum(ws[i]**2*rds[i] for i in range(n))

        # Sistema Ax = b (mínimos cuadrados)
        try:
            import numpy as np
            coef = np.polyfit(ws, rds, 2)
            a, b, c = (float(v) for v in coef)  # numpy.float64 no es JSON-serializable por FastAPI
            if a >= 0:
                # No hay máximo real — tomar el máximo observado
                idx_max = rds.index(max(rds))
                return {
                    "wopt_%": ws[idx_max],
                    "rdmax_gcm3": rds[idx_max],
                    "metodo": "Valor observado (sin máximo cuadrático)",
                    "maximo_definido": False,
                    "advertencia": _ADV_SIN_MAXIMO,
                }
            wopt = -b / (2 * a)
            if not min(ws) <= wopt <= max(ws):          # #789: el vértice extrapolado no es un óptimo ensayado
                idx_max = rds.index(max(rds))
                return {
                    "wopt_%": ws[idx_max],
                    "rdmax_gcm3": rds[idx_max],
                    "metodo": "Valor observado (el máximo cuadrático cae fuera de las humedades ensayadas)",
                    "maximo_definido": False,
                    "advertencia": _ADV_SIN_MAXIMO,
                }
            rdmax = a * wopt**2 + b * wopt + c
            return {
                "wopt_%": wopt,
                "rdmax_gcm3": rdmax,
                "metodo": "Ajuste cuadrático",
                "maximo_definido": True,
            }
        except ImportError:
            idx_max = rds.index(max(rds))
            return {
                "wopt_%": ws[idx_max],
                "rdmax_gcm3": rds[idx_max],
                "metodo": "Valor observado (numpy no disponible)"
            }

    def verificar_compactacion(self, densidad_campo_gcm3: float, porcentaje_minimo: Optional[float] = None) -> dict:
        opt = self._optimo_exacto()
        if "error" in opt:
            return opt
        exacto = densidad_campo_gcm3 / opt["rdmax_gcm3"] * 100      # se decide con este; 94,96 % no llega a 95 % (#559)
        rdmax, pct = round(opt["rdmax_gcm3"], 3), round(exacto, 2)
        llega = porcentaje_minimo is not None and exacto >= porcentaje_minimo - 1e-9
        if porcentaje_minimo is None:      # el porcentaje lo fija la especificación del proyecto, no el motor (#1460)
            return {"densidad_campo_gcm3": densidad_campo_gcm3, "densidad_max_gcm3": rdmax, "compactacion_pct": pct,
                    "minimo_requerido_pct": None, "cumple": None,
                    "veredicto": "SIN EVALUAR — falta el porcentaje que exige la especificación del proyecto"}
        return {
            "densidad_campo_gcm3": densidad_campo_gcm3,
            "densidad_max_gcm3": rdmax,
            "compactacion_pct": pct,
            "minimo_requerido_pct": porcentaje_minimo,
            # Sin máximo definido la densidad máxima real es mayor o igual que la observada: no llegar ya es NO CONFORME, pero
            # llegar no demuestra conformidad (#789).
            "cumple": llega if opt.get("maximo_definido", True) or not llega else None,
            "veredicto": ("SIN EVALUAR — el ensayo no define la densidad máxima" if not opt.get("maximo_definido", True)
                          and llega else "CONFORME") if llega else f"NO CONFORME — Falta {round(porcentaje_minimo - exacto, 2)}% de compactación",
        }

    def resumen(self) -> dict:
        return {
            "id": self.id_muestra,
            "tipo": self.tipo,
            "puntos_ensayo": self.puntos,
            "optimo": self.optimo,
        }


# ─── CBR ──────────────────────────────────────────────────────────────────────

@dataclass
class EnsayoCBR:
    """
    CBR de laboratorio — INV E-148.
    El CBR se lee a penetración 2.54 mm (0.1") como porcentaje de la carga patrón.
    Carga patrón a 2.54 mm: 13.34 kN (3000 lbf)
    Carga patrón a 5.08 mm: 20.01 kN (4500 lbf)
    """
    id_muestra:       str
    carga_254_kN:     float    # Carga a 2.54 mm de penetración
    carga_508_kN:     float    # Carga a 5.08 mm de penetración
    densidad_seca:    float    # g/cm³
    humedad_pct:      float    # %
    condicion:        str = "SATURADO"    # o "SIN SATURAR"
    # #791: ensayo repetido (INV E-148-13 §9.2), solo si el CBR a 5,08 mm salió mayor que a 2,54 mm
    carga_254_repeticion_kN: Optional[float] = None
    carga_508_repeticion_kN: Optional[float] = None

    PATRON_254 = 13.34   # kN
    PATRON_508 = 20.01   # kN

    def __post_init__(self) -> None:
        cargas = {"carga_254_kN": self.carga_254_kN, "carga_508_kN": self.carga_508_kN}
        rep = (self.carga_254_repeticion_kN, self.carga_508_repeticion_kN)
        if (rep[0] is None) != (rep[1] is None):
            raise ValueError("ensayo repetido: dé las dos cargas (2,54 y 5,08 mm) o ninguna")
        if rep[0] is not None:
            cargas.update(carga_254_repeticion_kN=rep[0], carga_508_repeticion_kN=rep[1])
        for nombre, v in cargas.items():
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
                raise ValueError(f"{nombre} debe ser un número finito > 0 (kN, carga corregida); se recibió {v!r}")

    # Los valores sin redondear deciden; los redondeados a 0,1 son para el informe (#791)
    @property
    def _exacto_254(self) -> float:
        return self.carga_254_kN / self.PATRON_254 * 100

    @property
    def _exacto_508(self) -> float:
        return self.carga_508_kN / self.PATRON_508 * 100

    @property
    def cbr_254(self) -> float:
        return round(self._exacto_254, 1)

    @property
    def cbr_508(self) -> float:
        return round(self._exacto_508, 1)

    @property
    def criterio_cbr(self) -> str:
        """#791, INV E-148-13 §9.2: se reporta el CBR a 2,54 mm; si el de 5,08 mm es mayor se REPITE el ensayo y solo si
        la repetición da un resultado similar se adopta el de 5,08 mm. La norma no fija una tolerancia numérica: aquí
        «similar» se toma como que la repetición vuelve a dar CBR(5,08) > CBR(2,54) (la misma conclusión), sin inventar un %."""
        if self._exacto_508 <= self._exacto_254 + 1e-9:
            return "2.54mm"
        if self.carga_254_repeticion_kN is None:
            return "2.54mm_requiere_repeticion"
        r254 = self.carga_254_repeticion_kN / self.PATRON_254
        r508 = self.carga_508_repeticion_kN / self.PATRON_508
        return "5.08mm_confirmado_por_repeticion" if r508 > r254 else "2.54mm_repeticion_no_confirma"

    @property
    def cbr_diseno(self) -> float:
        """CBR de diseño (INV E-148-13 §9.2): 2,54 mm salvo que una repetición confirme que el de 5,08 mm es mayor.
        Antes se tomaba el máximo de las dos lecturas de un único espécimen (#791)."""
        return self.cbr_508 if self.criterio_cbr == "5.08mm_confirmado_por_repeticion" else self.cbr_254

    @property
    def clasificacion_subrasante(self) -> str:
        cbr = self._exacto_508 if self.criterio_cbr == "5.08mm_confirmado_por_repeticion" else self._exacto_254
        cbr += 1e-9
        if cbr < 3:   return "S0 — SUBRASANTE MUY MALA (reemplazar material)"
        if cbr < 6:   return "S1 — SUBRASANTE MALA"
        if cbr < 10:  return "S2 — SUBRASANTE REGULAR"
        if cbr < 20:  return "S3 — SUBRASANTE BUENA"
        if cbr < 30:  return "S4 — SUBRASANTE MUY BUENA"
        return "S5 — SUBRASANTE EXCELENTE"

    def resumen(self) -> dict:
        return {
            "id": self.id_muestra,
            "cbr_2.54mm_%": self.cbr_254,
            "cbr_5.08mm_%": self.cbr_508,
            "cbr_diseno_%": self.cbr_diseno,
            "criterio_cbr": self.criterio_cbr,
            "requiere_repeticion": self.criterio_cbr == "2.54mm_requiere_repeticion",
            "clasificacion": self.clasificacion_subrasante,
            "densidad_seca": self.densidad_seca,
            "humedad_%": self.humedad_pct,
            "condicion": self.condicion,
        }


# ─── GRANULOMETRÍA ────────────────────────────────────────────────────────────

@dataclass
class GranulometriaAgregado:
    """
    Análisis granulométrico por tamizado — INV E-123 / NTC 77.
    tamices: lista de (abertura_mm, pasa_acumulado_pct)
    """
    id_muestra: str
    tamices:    list[tuple[float, float]]   # [(abertura_mm, % pasa), ...]

    def __post_init__(self) -> None:
        """#790: la curva debe ser físicamente válida antes de leer D10/D30/D60 (abertura > 0, % en [0, 100],
        aberturas distintas y % pasa no decreciente con la abertura)."""
        if len(self.tamices) < 2:
            raise ValueError("granulometría: se requieren al menos 2 tamices")
        for i, par in enumerate(self.tamices):
            if len(par) != 2:
                raise ValueError(f"tamices[{i}] debe ser (abertura_mm, % pasa)")
            d, pct = par
            for nombre, v in (("abertura_mm", d), ("% pasa", pct)):
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                    raise ValueError(f"tamices[{i}]: {nombre} debe ser un número finito (no booleano); se recibió {v!r}")
            if d <= 0:
                raise ValueError(f"tamices[{i}]: abertura_mm debe ser > 0; se recibió {d!r}")
            if not 0.0 <= pct <= 100.0:
                raise ValueError(f"tamices[{i}]: % pasa debe estar en [0, 100]; se recibió {pct!r}")
        orden = sorted(self.tamices, key=lambda x: x[0])
        for (d0, p0), (d1, p1) in zip(orden, orden[1:]):
            if d1 == d0:
                raise ValueError(f"granulometría: abertura {d0} mm repetida")
            if p1 < p0:
                raise ValueError(f"granulometría: el % pasa no puede bajar al crecer la abertura ({d0} mm: {p0} %, {d1} mm: {p1} %)")

    def _interpolar_d_exacto(self, objetivo_pct: float) -> Optional[float]:
        """D_x por interpolación lineal en log10(abertura) contra % pasa (#790: la curva granulométrica es
        semilogarítmica, ASTM D2487 / FHWA NHI-16-072). Sin redondeo; None si el % no queda encerrado por la curva.
        Si hay un tramo horizontal justo en el objetivo, se toma la abertura menor del tramo."""
        orden = sorted(self.tamices, key=lambda x: x[0])
        for (d0, p0), (d1, p1) in zip(orden, orden[1:]):
            if p0 <= objetivo_pct <= p1:
                if p1 == p0:
                    return float(d0)
                t = (objetivo_pct - p0) / (p1 - p0)
                return 10.0 ** (math.log10(d0) + t * (math.log10(d1) - math.log10(d0)))
        return None

    def _interpolar_d(self, objetivo_pct: float) -> Optional[float]:
        d = self._interpolar_d_exacto(objetivo_pct)
        return None if d is None else round(d, 4)

    @property
    def d10(self) -> Optional[float]: return self._interpolar_d(10)
    @property
    def d30(self) -> Optional[float]: return self._interpolar_d(30)
    @property
    def d60(self) -> Optional[float]: return self._interpolar_d(60)

    @property
    def cu(self) -> Optional[float]:
        # #790: Cu y Cc con los diámetros SIN redondear; se redondea solo el resultado.
        d10, d60 = self._interpolar_d_exacto(10), self._interpolar_d_exacto(60)
        return round(d60 / d10, 2) if d10 and d60 else None

    @property
    def cc(self) -> Optional[float]:
        d10, d30, d60 = (self._interpolar_d_exacto(x) for x in (10, 30, 60))
        if d10 and d30 and d60:
            return round((d30 ** 2) / (d60 * d10), 2)
        return None

    def _pasa_en(self, abertura_mm: float) -> Optional[float]:
        """% pasa del tamiz más cercano a la abertura nominal, con tolerancia relativa del 3 % (antes era absoluta:
        0,1 mm confundía el #200 de 0,075 mm con el #100 de 0,15 mm)."""
        cercano = min(self.tamices, key=lambda x: abs(x[0] - abertura_mm))
        return cercano[1] if abs(cercano[0] - abertura_mm) <= 0.03 * abertura_mm else None

    @property
    def pasa_200(self) -> Optional[float]:
        return self._pasa_en(0.075)

    @property
    def modulo_finura(self) -> Optional[float]:
        """
        Módulo de finura (NTC 77) — para arenas.
        Suma de % retenido acumulado en tamices: 9.5, 4.75, 2.36, 1.18, 0.6, 0.3, 0.15 mm
        """
        tamices_mf = [9.5, 4.75, 2.36, 1.18, 0.6, 0.3, 0.15]
        # Un tamiz ausente no es retenido 0: sumaba de menos y bajaba el módulo (#559). Solo se deduce cuando otro igual o
        # más fino ya deja pasar el 100 %.
        todo_pasa = min((a for a, p in self.tamices if p >= 100), default=math.inf)
        pasan = [p if (p := self._pasa_en(t)) is not None else 100.0 if t >= todo_pasa else None for t in tamices_mf]
        return None if None in pasan else round(sum(100 - p for p in pasan) / 100, 2)

    def resumen(self) -> dict:
        return {
            "id": self.id_muestra,
            "d10_mm": self.d10,
            "d30_mm": self.d30,
            "d60_mm": self.d60,
            "Cu": self.cu,
            "Cc": self.cc,
            "pasa_200_%": self.pasa_200,
            "modulo_finura": self.modulo_finura,
        }


# ─── Demo ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json

    print("=== CLASIFICACIÓN USCS ===")
    r = ClasificadorUSCS.clasificar(
        pasa_200_pct=65, pasa_4_pct=95,
        d10=None, d30=None, d60=None,
        ll=42, ip=18
    )
    print(json.dumps(r, ensure_ascii=False, indent=2))

    print("\n=== AASHTO ===")
    print(json.dumps(ClasificadorUSCS.aashto(ll=42, ip=18, pasa_200_pct=65), ensure_ascii=False, indent=2))  # A-7-6 (IG=10)

    print("\n=== PROCTOR MODIFICADO ===")
    proctor = EnsayoProctor(
        id_muestra="M-01",
        tipo="MODIFICADO",
        puntos=[(8.0, 1.82), (10.0, 1.93), (12.0, 1.97), (14.0, 1.94), (16.0, 1.88)]
    )
    print(json.dumps(proctor.resumen(), ensure_ascii=False, indent=2))
    print("Verificación campo:", json.dumps(
        proctor.verificar_compactacion(densidad_campo_gcm3=1.88, porcentaje_minimo=95),
        ensure_ascii=False, indent=2
    ))

    print("\n=== CBR ===")
    cbr = EnsayoCBR(
        id_muestra="CBR-01",
        carga_254_kN=5.2,
        carga_508_kN=7.8,
        densidad_seca=1.90,
        humedad_pct=11.5,
    )
    print(json.dumps(cbr.resumen(), ensure_ascii=False, indent=2))
