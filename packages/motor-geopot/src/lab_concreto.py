"""
MÓDULO: Laboratorio de Concreto
Normas: NTC 673 (compresión), NTC 396 (asentamiento), NSR-10
Ensayos: resistencia a compresión, slump, curva de maduración, conformidad.
"""

from __future__ import annotations
import math
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional


# ─── f'c mínimo NSR-10 por sistema, no por zona (#1008) ────────────────────────
# Leído en el PDF oficial (dev/descargas/nsr10) el 2026-12-15:
#   C.5.1.1      f'c ≥ 17 MPa (mínimo general).
#   C.21.1.4.2   f'c ≥ 21 MPa en estructuras DMO y DES (C.21.1.1.5/6 las remiten a C.21.1.2–C.21.1.8); se exime a las
#                estructuras hasta de tres pisos cuyo sistema de resistencia sísmica sean muros de carga.
#   Tabla A.3-3  pórticos de concreto: DMI solo en zona baja; DMO en intermedia y baja (no en alta); DES en todas.
# La zona fija la capacidad MÍNIMA del sistema de concreto; el diseñador puede elegir una mayor en zona baja.
FC_MIN_GENERAL_MPA = 17.0            # C.5.1.1 (#524 F0: antes 17,5)
FC_MIN_DMO_DES_MPA = 21.0            # C.21.1.4.2
ZONAS_SISMICAS = ("BAJA", "INTERMEDIA", "ALTA")
_CAPACIDADES = ("DMI", "DMO", "DES")
_CAPACIDAD_MINIMA_POR_ZONA = {"BAJA": "DMI", "INTERMEDIA": "DMO", "ALTA": "DES"}


def fc_minimo_nsr10(zona_sismica: str, capacidad_disipacion: Optional[str] = None,
                    muros_carga_hasta_3_pisos: bool = False) -> dict:
    """f'c mínimo con la cláusula que lo fija. Sin capacidad declarada se usa la mínima que la zona permite al concreto
    (Tabla A.3-3) y se declara; con capacidad, se valida que la zona la permita."""
    zona = str(zona_sismica).upper()
    if zona not in ZONAS_SISMICAS:
        raise ValueError(f"Zona sísmica '{zona_sismica}' no reconocida: NSR-10 Título A (A.2.3) define amenaza "
                         f"{', '.join(ZONAS_SISMICAS)}.")
    minima = _CAPACIDAD_MINIMA_POR_ZONA[zona]
    if capacidad_disipacion is None:
        capacidad, declarada = minima, False
    else:
        capacidad, declarada = str(capacidad_disipacion).upper(), True
        if capacidad not in _CAPACIDADES:
            raise ValueError(f"Capacidad de disipación '{capacidad_disipacion}' no reconocida: {', '.join(_CAPACIDADES)}.")
        if _CAPACIDADES.index(capacidad) < _CAPACIDADES.index(minima):
            raise ValueError(f"Un sistema de concreto {capacidad} no se permite en zona {zona.lower()} (NSR-10 Tabla "
                             f"A.3-3): la capacidad mínima es {minima}.")
    origen = "declarada" if declarada else f"la mínima que permite la zona {zona.lower()} (Tabla A.3-3)"
    if capacidad == "DMI":
        valor, numeral = FC_MIN_GENERAL_MPA, "C.5.1.1"
        motivo = f"Capacidad DMI ({origen}): rige el mínimo general."
        if not declarada:
            motivo += " Si el sistema es DMO o DES, el mínimo es 21 MPa (C.21.1.4.2): declare la capacidad."
    elif muros_carga_hasta_3_pisos:
        valor, numeral = FC_MIN_GENERAL_MPA, "C.5.1.1 (excepción de C.21.1.4.2)"
        motivo = (f"Capacidad {capacidad} ({origen}), pero estructura hasta de tres pisos con muros de carga: exenta "
                  "del mínimo de 21 MPa de C.21.1.4.2; rige el mínimo general.")
    else:
        valor, numeral = FC_MIN_DMO_DES_MPA, "C.21.1.4.2"
        motivo = f"Capacidad {capacidad} ({origen}): f'c ≥ 21 MPa."
    # #1162: sin capacidad declarada en zona baja el mínimo depende de un dato que falta (17 MPa si DMI, 21 si DMO/DES).
    depende = not declarada and capacidad == "DMI" and not muros_carga_hasta_3_pisos
    return {"fc_min_MPa": valor, "numeral": numeral, "capacidad_disipacion": capacidad,
            "capacidad_declarada": declarada, "motivo": motivo, "depende_de_capacidad": depende,
            "excepcion_muros_declarada_por_usuario": bool(muros_carga_hasta_3_pisos)}


def validar_fc(nombre: str, fc) -> float:
    """#710: f'c debe ser un número finito y > 0. Cero o negativo es una entrada inválida, no un f'c "bajo el mínimo"
    que se eleva."""
    if isinstance(fc, bool) or not isinstance(fc, (int, float)) or not math.isfinite(fc) or fc <= 0:
        raise ValueError(f"{nombre} debe ser un número finito y > 0 MPa; se recibió {fc!r}")
    return float(fc)


def estado_minimo_nsr10(fc_MPa: float, criterio: dict) -> str:
    """'cumple' | 'no_cumple' | 'no_evaluable' del mínimo de f'c (#1162). Con la capacidad sin declarar en zona baja,
    solo se concluye si el resultado no depende de ella: f'c ≥ 21 MPa cumple con cualquier sistema y f'c < 17 MPa no
    cumple con ninguno; entre ambos el mínimo NO es evaluable."""
    if criterio.get("depende_de_capacidad"):
        if fc_MPa >= FC_MIN_DMO_DES_MPA:
            return "cumple"
        if fc_MPa < FC_MIN_GENERAL_MPA:
            return "no_cumple"
        return "no_evaluable"
    return "cumple" if fc_MPa >= criterio["fc_min_MPa"] else "no_cumple"


NOTA_MINIMO_NO_EVALUABLE = ("Mínimo NSR-10 de f'c NO EVALUABLE: sin capacidad de disipación declarada, en zona baja rige "
                            "17 MPa (C.5.1.1) si el sistema es DMI y 21 MPa (C.21.1.4.2) si es DMO o DES. Declare la "
                            "capacidad.")

# ─── Dataclasses ──────────────────────────────────────────────────────────────

@dataclass
class CilindroConcreto:
    """Representa un cilindro de concreto ensayado a compresión (NTC 673)."""
    id_cilindro:   str
    edad_dias:     int          # 3, 7, 14 ó 28 días
    diametro_mm:   float        # mm
    carga_kN:      float        # kN aplicados al fallo
    fecha_colada:  date
    fecha_ensayo:  date
    observaciones: str = ""
    muestra:       Optional[str] = None   # muestra de concreto (C.5.6.2.4); None = se agrupa por fecha_colada
    secuencia:     Optional[int] = None   # orden de toma de la muestra dentro del día (#524)

    def __post_init__(self) -> None:
        # #1007: con solo fechas, un día de más o de menos cubre la tolerancia en horas del ensayo; más no
        dias = (self.fecha_ensayo - self.fecha_colada).days
        if abs(dias - self.edad_dias) > 1:
            raise ValueError(f"cilindro {self.id_cilindro}: la edad declarada es {self.edad_dias} días, pero entre la colada "
                             f"({self.fecha_colada}) y el ensayo ({self.fecha_ensayo}) hay {dias}. Corrija la edad o las fechas.")

    @property
    def area_mm2(self) -> float:
        return math.pi * (self.diametro_mm / 2) ** 2

    @property
    def resistencia_MPa(self) -> float:
        """f'c real = Carga (N) / Área (mm²)"""
        return (self.carga_kN * 1000) / self.area_mm2

    @property
    def resistencia_kgcm2(self) -> float:
        return self.resistencia_MPa * 10.197

    def resumen(self) -> dict:
        return {
            "id": self.id_cilindro,
            "edad_dias": self.edad_dias,
            "diametro_mm": self.diametro_mm,
            "area_mm2": round(self.area_mm2, 2),
            "carga_kN": self.carga_kN,
            "fc_MPa": round(self.resistencia_MPa, 2),
            "fc_kgcm2": round(self.resistencia_kgcm2, 2),
        }


@dataclass
class EnsayoSlump:
    """Asentamiento del cono de Abrams — NTC 396."""
    id_muestra:    str
    slump_mm:      float
    temperatura_C: float
    hora_toma:     str
    observaciones: str = ""

    # EN 206 tabla 3, con la lectura redondeada a 10 mm. La NTC 396 mide el asentamiento, no define clases (#1009).
    CLASIFICACION = [
        (10,  40,  "S1"),
        (50,  90,  "S2"),
        (100, 150, "S3"),
        (160, 210, "S4"),
    ]

    @property
    def clasificacion(self) -> str:
        lectura = math.floor(self.slump_mm / 10 + 0.5) * 10
        if lectura < 10:
            return "Menor que S1 (EN 206, informativa)"
        clase = next((n for lo, hi, n in self.CLASIFICACION if lo <= lectura <= hi), "S5")
        return f"{clase} (EN 206, informativa)"

    def resumen(self) -> dict:
        alerta = ""
        if self.slump_mm > 200:
            alerta = "⚠️ Asentamiento alto: puede venir de un aditivo o de exceso de agua"
        if self.temperatura_C > 32:
            alerta += " ⚠️ Temperatura alta — riesgo de fraguado acelerado"
        return {
            "id": self.id_muestra,
            "slump_mm": self.slump_mm,
            "clasificacion": self.clasificacion,
            "temperatura_C": self.temperatura_C,
            "hora": self.hora_toma,
            "alerta": (alerta.strip() + " " if alerta else "") + "Compare con el asentamiento especificado de la mezcla: aquí no se verifica.",
        }


# ─── Motor de análisis ────────────────────────────────────────────────────────

class AnalisisConcreto:
    """
    Analiza un lote de cilindros, verifica conformidad NSR-10
    y proyecta la resistencia a 28 días.
    """

    # Factores de maduración ACI 209 (aproximado, suelo tipo cemento portland)
    FACTORES_MADUREZ = {3: 0.40, 7: 0.65, 14: 0.88, 28: 1.00}

    def __init__(
        self,
        fc_diseno_MPa: float,
        zona_sismica: str = "ALTA",
        proyecto: str = "",
        elemento: str = "",
        capacidad_disipacion: Optional[str] = None,
        muros_carga_hasta_3_pisos: bool = False,
    ):
        self.fc_diseno = validar_fc("fc_diseno_MPa", fc_diseno_MPa)
        self.zona_sismica = zona_sismica.upper()
        self.fc_minimo = fc_minimo_nsr10(self.zona_sismica, capacidad_disipacion, muros_carga_hasta_3_pisos)  # #1008
        self.proyecto = proyecto
        self.elemento = elemento
        self.cilindros: list[CilindroConcreto] = []
        self.slumps: list[EnsayoSlump] = []

    def agregar_cilindro(self, cilindro: CilindroConcreto):
        # #524: un cilindro repetido contaba dos veces y completaba un ensayo que no existe
        clave = (cilindro.id_cilindro, cilindro.muestra, cilindro.fecha_colada)
        if any((c.id_cilindro, c.muestra, c.fecha_colada) == clave for c in self.cilindros):
            raise ValueError(f"cilindro {cilindro.id_cilindro} repetido en la misma muestra: cada cilindro se ensaya una sola vez")
        self.cilindros.append(cilindro)

    def agregar_slump(self, slump: EnsayoSlump):
        self.slumps.append(slump)

    # ── Estadísticas ──────────────────────────────────────────────────────────

    def _cilindros_edad(self, edad: int) -> list[CilindroConcreto]:
        return [c for c in self.cilindros if c.edad_dias == edad]

    def estadisticas_edad(self, edad: int) -> dict:
        cils = self._cilindros_edad(edad)
        if not cils:
            return {"edad_dias": edad, "n": 0}
        resistencias = [c.resistencia_MPa for c in cils]
        n = len(resistencias)
        prom = sum(resistencias) / n
        # #524: un solo cilindro no tiene dispersión; antes daba CV 0 y calidad «EXCELENTE»
        desv = math.sqrt(sum((r - prom) ** 2 for r in resistencias) / (n - 1)) if n > 1 else None
        cv = desv / prom * 100 if desv is not None and prom > 0 else None
        return {
            "edad_dias": edad,
            "n": n,
            "fc_promedio_MPa": round(prom, 2),
            "fc_min_MPa": round(min(resistencias), 2),
            "fc_max_MPa": round(max(resistencias), 2),
            "desv_std_MPa": None if desv is None else round(desv, 2),
            "cv_pct": None if cv is None else round(cv, 1),
            "calidad_control": "NO EVALUABLE — hace falta más de un cilindro" if cv is None else self._calidad_cv(cv),
        }

    @staticmethod
    def _calidad_cv(cv: float) -> str:
        if cv < 10: return "EXCELENTE"
        if cv < 15: return "BUENA"
        if cv < 20: return "REGULAR"
        return "DEFICIENTE — Revisar proceso"

    # ── Proyección a 28 días ──────────────────────────────────────────────────

    def proyectar_28_dias(self, edad: int) -> Optional[float]:
        """Proyecta fc@28d desde fc a edad temprana usando factores ACI 209."""
        cils = self._cilindros_edad(edad)
        if not cils:
            return None
        factor = self.FACTORES_MADUREZ.get(edad)
        if not factor:
            return None
        fc_edad = sum(c.resistencia_MPa for c in cils) / len(cils)
        return round(fc_edad / factor, 2)

    # ── Conformidad NSR-10 / ACI 318 ─────────────────────────────────────────

    @staticmethod
    def _formato(diametro_mm: float) -> Optional[str]:
        """C.5.6.3.2: cilindros de 150×300 o de 100×200 mm; otro diámetro no es formato válido."""
        if 140.0 <= diametro_mm <= 160.0:
            return "150x300"
        if 95.0 <= diametro_mm <= 110.0:
            return "100x200"
        return None

    def ensayos_resistencia(self, edad: int = 28) -> tuple[list[dict], list[str]]:
        """Ensayos de resistencia de C.5.6.2.4: promedio de al menos 2 cilindros de 150×300 o 3 de 100×200 de la misma
        muestra, en orden de colada. Devuelve (ensayos válidos, notas sobre grupos que no cuentan como ensayo)."""
        grupos: dict[str, list[CilindroConcreto]] = {}
        fechas: dict[str, set[date]] = {}
        for c in self._cilindros_edad(edad):
            fechas.setdefault(c.muestra or "", set()).add(c.fecha_colada)
        sin_muestra = False
        for c in self._cilindros_edad(edad):
            clave = c.muestra if c.muestra else f"colada {c.fecha_colada.isoformat()}"
            if c.muestra and len(fechas[c.muestra]) > 1:       # #524: «M1» de enero y «M1» de febrero son concretos distintos
                clave = f"{c.muestra} ({c.fecha_colada.isoformat()})"
            sin_muestra |= not c.muestra
            grupos.setdefault(clave, []).append(c)
        ensayos, notas = [], []
        if sin_muestra:
            notas.append("Cilindros sin 'muestra': se agruparon por fecha de colada (C.5.6.2.4 pide la misma muestra).")
        def puesto(cils):
            dadas = [c.secuencia for c in cils if c.secuencia is not None]
            return (min(c.fecha_colada for c in cils), min(dadas) if dadas else math.inf)
        for clave, cils in sorted(grupos.items(), key=lambda kv: puesto(kv[1])):
            formatos = {self._formato(c.diametro_mm) for c in cils}
            minimo = {"150x300": 2, "100x200": 3}.get(next(iter(formatos))) if len(formatos) == 1 else None
            if minimo is None or len(cils) < minimo:
                notas.append(f"{clave}: {len(cils)} cilindro(s) de formato {sorted(f or 'no válido' for f in formatos)} "
                             "no forman un ensayo (C.5.6.2.4: ≥2 de 150×300 o ≥3 de 100×200 de la misma muestra).")
                continue
            ensayos.append({"muestra": clave, "fecha_colada": min(c.fecha_colada for c in cils).isoformat(),
                            "n_cilindros": len(cils), "formato": next(iter(formatos)),
                            "secuencia": min((c.secuencia for c in cils if c.secuencia is not None), default=None),
                            "fc_MPa": sum(c.resistencia_MPa for c in cils) / len(cils)})
        return ensayos, notas

    @staticmethod
    def _extremos_ventanas(ensayos: list[dict]) -> list[tuple[float, float]]:
        """Menor y mayor promedio posible de cada terna consecutiva, si no se sabe el orden entre ensayos empatados (#524)."""
        turnos: dict[tuple, list[float]] = {}
        de = []
        incompletos = {e["fecha_colada"] for e in ensayos if e["secuencia"] is None}    # basta una sin orden para no saber el del día
        for e in ensayos:
            t = (e["fecha_colada"], None if e["fecha_colada"] in incompletos else e["secuencia"])
            turnos.setdefault(t, []).append(e["fc_MPa"])
            de.append(t)
        salida = []
        for i in range(len(ensayos) - 2):
            ventana = de[i:i + 3]
            bajo = alto = 0.0
            for t in dict.fromkeys(ventana):
                orden, k = sorted(turnos[t]), ventana.count(t)
                bajo += sum(orden[:k])
                alto += sum(orden[-k:])
            salida.append((bajo / 3, alto / 3))
        return salida

    def limite_ensayo_individual(self) -> float:
        """C.5.6.3.3(b): f'c − 3,5 MPa si f'c ≤ 35 MPa; 0,90·f'c si f'c > 35 MPa."""
        return self.fc_diseno - 3.5 if self.fc_diseno <= 35.0 else 0.90 * self.fc_diseno

    def verificar_conformidad(self) -> dict:
        """
        NSR-10 C.5.6.3.3 sobre ENSAYOS de resistencia (C.5.6.2.4), no sobre cilindros sueltos (#524 F0):
          (a) cada promedio de 3 ensayos consecutivos ≥ f'c (no evaluable con menos de 3 ensayos);
          (b) ningún ensayo < f'c − 3,5 MPa (f'c ≤ 35) o < 0,90·f'c (f'c > 35).
        """
        cils_28 = self._cilindros_edad(28)
        fc_min_nsr = self.fc_minimo["fc_min_MPa"]

        resultado = {
            "fc_diseno_MPa": self.fc_diseno,
            "fc_min_nsr10_MPa": fc_min_nsr,
            "criterio_fc_min": self.fc_minimo,
            "zona_sismica": self.zona_sismica,
            "cilindros_28d": len(cils_28),
            "ensayos": [],
            "criterio_1_ok": None,
            "criterio_2_ok": True,
            "fallas": [],
            "notas": [],
            "proyeccion_28d": {},
            "veredicto": "CONFORME",
        }

        if not cils_28:
            resultado["criterio_2_ok"] = None
            resultado["aceptacion_ensayos_c5633"] = "no_evaluable"
            resultado["estado_minimo_nsr10"] = estado_minimo_nsr10(self.fc_diseno, self.fc_minimo)
            resultado["veredicto"] = "SIN ENSAYOS A 28 DÍAS"
            # Proyectar desde edades tempranas
            for edad in [7, 14, 3]:
                proy = self.proyectar_28_dias(edad)
                if proy:
                    resultado["proyeccion_28d"] = {
                        "desde_edad": edad,
                        "fc_proyectado_MPa": proy,
                        "cumple_diseno": proy >= self.fc_diseno,
                        "cumple_nsr10": {"cumple": True, "no_cumple": False}.get(estado_minimo_nsr10(proy, self.fc_minimo)),
                    }
                    if proy < self.fc_diseno:
                        resultado["veredicto"] = "PROYECCION BAJO fc_DISENO — Monitorear"
                    break
            return resultado

        ensayos, notas = self.ensayos_resistencia(28)
        resultado["ensayos"] = [{**e, "fc_MPa": round(e["fc_MPa"], 2)} for e in ensayos]
        resultado["notas"] = notas
        fc = [e["fc_MPa"] for e in ensayos]

        # (a) promedios de 3 ensayos consecutivos (C.5.6.3.3(a))
        if len(fc) >= 3:
            resultado["criterio_1_ok"] = True
            exigido = self.fc_diseno - 1e-9
            dudosas = []
            for i, (bajo, alto) in enumerate(self._extremos_ventanas(ensayos)):
                if alto < exigido:                       # falla en cualquier orden
                    resultado["criterio_1_ok"] = False
                    rango = f"{alto:.3f}" if alto - bajo < 1e-9 else f"entre {bajo:.3f} y {alto:.3f}"
                    resultado["fallas"].append(
                        f"C.5.6.3.3(a): promedio de los ensayos {i+1}-{i+3} = {rango} MPa < f'c {self.fc_diseno} MPa")
                elif bajo < exigido:
                    dudosas.append(f"{i+1}-{i+3}")
            if dudosas:
                if resultado["criterio_1_ok"]:
                    resultado["criterio_1_ok"] = None
                resultado["notas"].append(
                    f"C.5.6.3.3(a): hay varias muestras del mismo día sin orden conocido, y según cuál fue primero la terna "
                    f"{', '.join(dudosas[:5])} cumple o no. Dé 'secuencia' (orden de toma en el día) en cada cilindro.")
        else:
            resultado["notas"].append(f"C.5.6.3.3(a) no evaluable: {len(fc)} ensayo(s); se necesitan 3 consecutivos.")
        if len(fc) < 5:
            resultado["notas"].append("C.5.6.2.2: cada clase de concreto debe tener al menos 5 ensayos de resistencia.")

        # (b) ningún ensayo por debajo del límite (C.5.6.3.3(b))
        limite = self.limite_ensayo_individual()
        if not fc:
            resultado["criterio_2_ok"] = None
        for e in ensayos:
            if e["fc_MPa"] < limite - 1e-9:
                resultado["criterio_2_ok"] = False
                resultado["fallas"].append(
                    f"C.5.6.3.3(b): ensayo {e['muestra']} = {e['fc_MPa']:.3f} MPa < {limite:.2f} MPa (ver C.5.6.5: núcleos)")

        # Aceptación de ENSAYOS (C.5.6.3.3) aparte del mínimo normativo de f'c (C.5.1.1 / C.21.1.4.2) (#1162)
        resultado["aceptacion_ensayos_c5633"] = (
            "no_cumple" if resultado["fallas"] else "no_evaluable" if not fc or resultado["criterio_1_ok"] is None
            else "cumple")
        estado_min = estado_minimo_nsr10(self.fc_diseno, self.fc_minimo)
        resultado["estado_minimo_nsr10"] = estado_min
        if estado_min == "no_cumple":
            resultado["fallas"].append(
                f"NSR-10: fc_diseño {self.fc_diseno} MPa < mínimo zona {self.zona_sismica} ({fc_min_nsr} MPa)"
            )
        elif estado_min == "no_evaluable":
            resultado["notas"].append(NOTA_MINIMO_NO_EVALUABLE)

        if resultado["fallas"]:
            resultado["veredicto"] = "NO CONFORME — Requiere acción correctiva"
        elif not fc:
            resultado["veredicto"] = "NO EVALUABLE — ningún grupo de cilindros forma un ensayo (C.5.6.2.4)"
        elif resultado["criterio_1_ok"] is None:
            resultado["veredicto"] = (f"SIN FALLAS EN (b), (a) NO EVALUABLE — {len(fc)} ensayo(s), "
                                      f"f'c promedio {sum(fc) / len(fc):.2f} MPa")
        elif estado_min == "no_evaluable":
            resultado["veredicto"] = (f"ENSAYOS CONFORMES C.5.6.3.3 — {len(fc)} ensayos, f'c promedio "
                                      f"{sum(fc) / len(fc):.2f} MPa; MÍNIMO NSR-10 NO EVALUABLE (declare la capacidad)")
        else:
            resultado["veredicto"] = f"CONFORME — {len(fc)} ensayos, f'c promedio {sum(fc) / len(fc):.2f} MPa"
        if estado_min == "no_evaluable" and not resultado["veredicto"].startswith(("NO CONFORME", "ENSAYOS CONFORMES")):
            resultado["veredicto"] += " | mínimo NSR-10 no evaluable (declare la capacidad)"

        return resultado

    def informe_completo(self) -> dict:
        """Genera el informe completo del lote de concreto."""
        return {
            "proyecto": self.proyecto,
            "elemento": self.elemento,
            "fc_diseno_MPa": self.fc_diseno,
            "zona_sismica": self.zona_sismica,
            "fecha_informe": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "estadisticas": {
                edad: self.estadisticas_edad(edad)
                for edad in [3, 7, 14, 28]
                if self._cilindros_edad(edad)
            },
            "cilindros": [c.resumen() for c in self.cilindros],
            "slumps": [s.resumen() for s in self.slumps],
            "conformidad": self.verificar_conformidad(),
        }


# ─── Demo ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json

    print("=== ENSAYO DE CONCRETO — NTC 673 ===\n")

    analisis = AnalisisConcreto(
        fc_diseno_MPa=21.0,
        zona_sismica="ALTA",
        proyecto="Edificio Res. Los Pinos",
        elemento="Columna C-1 Piso 3",
    )

    # Slump en obra
    analisis.agregar_slump(EnsayoSlump("S-01", slump_mm=95, temperatura_C=28, hora_toma="08:30"))

    # Cilindros de 7 días
    datos_7d = [("CIL-01", 152, 185.0), ("CIL-02", 152, 192.0), ("CIL-03", 152, 179.0)]
    for id_, d, carga in datos_7d:
        analisis.agregar_cilindro(CilindroConcreto(
            id_cilindro=id_, edad_dias=7, diametro_mm=d, carga_kN=carga,
            fecha_colada=date(2026, 6, 1), fecha_ensayo=date(2026, 6, 8)
        ))

    # Cilindros de 28 días
    datos_28d = [("CIL-04", 152, 260.0), ("CIL-05", 152, 268.0), ("CIL-06", 152, 255.0)]
    for id_, d, carga in datos_28d:
        analisis.agregar_cilindro(CilindroConcreto(
            id_cilindro=id_, edad_dias=28, diametro_mm=d, carga_kN=carga,
            fecha_colada=date(2026, 6, 1), fecha_ensayo=date(2026, 6, 29)
        ))

    informe = analisis.informe_completo()
    print(json.dumps(informe, ensure_ascii=False, indent=2))
