"""Edificio 3D con diafragmas rígidos y fuerza horizontal equivalente, con contrato uniforme (#274, F1)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from .portico3d import Diafragma, Elemento3D, Nodo3D, Portico3D  # noqa: E402
from .sismo3d import Piso, analizar_fhe, ejes_sin_revisar  # noqa: E402

_COND_BORDE = 1e10
NODOS_MAX = 1000       # la rigidez se ensambla densa: 6 GDL por nodo → 6000² y el costo crece con el cubo
ELEMENTOS_MAX = 4000
TOL_ALTURA_M, TOL_ALTURA_REL = 0.05, 0.02   # altura de piso declarada contra coordenadas: 5 cm o 2 % (ejes frente a niveles)
_POS = dict(gt=0, allow_inf_nan=False)

# #1202: los modelos son estrictos (un "3" no pasa por 3.0, ni un 1 por True), pero un JSON no tiene tuplas ni claves
# enteras. Solo el contenedor se valida en modo laxo (lista → tupla, "0" → 0); cada elemento sigue estricto.
_Coord = Annotated[float, Field(strict=True, allow_inf_nan=False)]
_Bool = Annotated[bool, Field(strict=True)]
_Terna = Annotated[tuple[_Coord, _Coord, _Coord], Field(strict=False)]
_Apoyo = Annotated[tuple[_Bool, _Bool, _Bool, _Bool, _Bool, _Bool], Field(strict=False)]
_Indice = Annotated[int, Field(strict=False, ge=0)]


class Elemento3DIn(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    i: int = Field(..., ge=0)
    j: int = Field(..., ge=0)
    E: float = Field(..., le=1e9, description="kN/m²", **_POS)
    G: float = Field(..., le=1e9, description="kN/m²", **_POS)
    A: float = Field(..., le=1e3, description="m²", **_POS)
    Iy: float = Field(..., le=1e4, description="m⁴", **_POS)
    Iz: float = Field(..., le=1e4, description="m⁴", **_POS)
    J: float = Field(..., le=1e4, description="m⁴", **_POS)
    eje_ref: Optional[_Terna] = None


_PLANTA_MAX = 1.5         # planta declarada / distancia entre nodos extremos; por encima ya no lo explica un voladizo usual


class PisoIn(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    nombre: str = Field(..., min_length=1, max_length=40)
    nodos: list[int] = Field(..., min_length=1, max_length=NODOS_MAX)
    x_cm: float = Field(..., allow_inf_nan=False)
    y_cm: float = Field(..., allow_inf_nan=False)
    altura_entrepiso_m: float = Field(..., le=50, **_POS)
    dim_x_m: float = Field(..., le=1000, **_POS)
    dim_y_m: float = Field(..., le=1000, **_POS)
    carga_vertical_kn: float = Field(..., ge=0, le=1e8, allow_inf_nan=False, description=(
        "Carga vertical muerta + viva del piso, sin mayorar por encima de 1: define Pi en P-Delta (A.6.2-2). No es la masa"))
    peso_sismico_kn: Optional[float] = Field(None, gt=0, le=1e8, allow_inf_nan=False, description=(
        "Peso de la masa sísmica del piso (A.5.2.2): la muerta con muros, particiones y equipos, más el 25 % de la viva en "
        "depósitos o bodegas. Obligatorio en el análisis espectral; en fuerza horizontal equivalente la masa ya viene en Fs"))
    fs_x_kn: float = Field(..., ge=0, le=1e8, allow_inf_nan=False, description="Fuerza sísmica del piso Fs (sin dividir por R)")
    fs_y_kn: float = Field(..., ge=0, le=1e8, allow_inf_nan=False)


class SolicitudEdificio3D(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    nodos: list[_Terna] = Field(..., min_length=2, max_length=NODOS_MAX)
    elementos: list[Elemento3DIn] = Field(..., min_length=1, max_length=ELEMENTOS_MAX)
    apoyos: dict[_Indice, _Apoyo]
    pisos: list[PisoIn] = Field(..., min_length=1, max_length=200, description="De abajo hacia arriba")
    sistema_deriva: Literal["general", "mamposteria_cortante"] = Field(
        ..., description="Tabla A.6.4-1: 'general' = concreto, acero, madera o mampostería que falla por flexión")
    secciones_fisuradas: bool = Field(..., description="A.6.4.1.1: si las inercias ya están fisuradas, deriva × 0,7")
    particiones_acomodan_deriva: bool = Field(
        False, description="A.6.4.1.5: solo en edificaciones de un piso, el ingeniero declara que muros, particiones y "
                           "cielorrasos se diseñan para acomodar la deriva; sin esa declaración se aplica el límite")

    @model_validator(mode="after")
    def _alturas_del_modelo(self):
        """#274/#1245: la deriva admisible y Qi dividen por altura_entrepiso_m, así que debe ser la de las coordenadas; los
        pisos van de abajo hacia arriba porque P y V se acumulan en ese orden."""
        n, cotas = len(self.nodos), []
        for p in self.pisos:
            fuera = [k for k in p.nodos if not 0 <= k < n]
            if fuera:
                raise ValueError(f"Piso {p.nombre}: nodos inexistentes {fuera[:5]} (hay {n} nodos, del 0 al {n - 1})")
            zs = [self.nodos[k][2] for k in p.nodos]
            if max(zs) - min(zs) > 1e-6:
                raise ValueError(f"Piso {p.nombre}: los nodos del diafragma deben estar a la misma cota")
            cotas.append(zs[0])
        bases = [self.nodos[k][2] for k in self.apoyos if 0 <= k < n and self.nodos[k][2] < cotas[0]]
        for i in range(1, len(cotas)):
            if cotas[i] <= cotas[i - 1]:
                raise ValueError(f"Los pisos van de abajo hacia arriba: {self.pisos[i].nombre} (cota {cotas[i]:g} m) no está por "
                                 f"encima de {self.pisos[i - 1].nombre} (cota {cotas[i - 1]:g} m)")
        for i, p in enumerate(self.pisos):
            abajo = [cotas[i - 1]] if i else bases
            if not abajo:
                continue
            menor, mayor = cotas[i] - max(abajo), cotas[i] - min(abajo)       # el primer piso puede tener bases escalonadas
            tol = max(TOL_ALTURA_M, TOL_ALTURA_REL * mayor)
            if not menor - tol <= p.altura_entrepiso_m <= mayor + tol:
                raise ValueError(f"Piso {p.nombre}: altura_entrepiso_m = {p.altura_entrepiso_m:g} m no coincide con las coordenadas "
                                 f"({menor:.3g} m" + (f" a {mayor:.3g} m" if mayor - menor > 1e-6 else "") + "). La deriva "
                                 "admisible (A.6.4) y Qi (A.6.2-2) usan esa altura")
        return self


AVISO_EXENTO_UN_PISO = ("Edificación de un piso: sin límite de deriva porque se declaró que muros, particiones y cielorrasos la "
                        "acomodan (A.6.4.1.5); esa condición la verifica y firma el ingeniero.")


def _advertencias_p_delta(estado: str) -> list[str]:
    """#747: lo que el contrato dice según el estado de P-Δ (A.6.2.3)."""
    if estado == "incluido":
        return ["Qi > 0,10 en algún piso: se sumó δpd = δcm·Qi/(1−Qi) (A.6.2-3) a la deriva; las fuerzas internas por "
                "cargas laterales deben multiplicarse por 1/(1−Qi) en esos pisos (A.6.2.3.2, factor_fuerzas_p_delta)."]
    if estado == "inestable_no_verificado":
        return ["Qi > 0,30 en algún piso: estructura potencialmente inestable (A.6.2.3); debe rigidizarse. La excepción "
                "de C.10.11.6.2(b) para concreto reforzado NO se evalúa, así que la deriva queda NO VERIFICADA."]
    return []


def _aviso_ejes(modelo: Portico3D, pisos: list[Piso]) -> list[str]:
    fuera = ejes_sin_revisar(modelo, pisos)
    return [f"Pisos {fuera}: hay ejes en voladizo sobre el piso de abajo. Su deriva de punto no se revisa (A.6.3.1.2 compara el "
            "mismo eje vertical)."] if fuera else []


def _avisos_modelo(nodos: list, elementos: list[Elemento3DIn], pisos: list[PisoIn]) -> list[str]:
    """#274: rigidez duplicada y plantas que no corresponden a los nodos. Se avisa sin rechazar: pueden ser intencionales."""
    vistos: dict[frozenset, int] = {}
    repetidos = []
    for k, e in enumerate(elementos):
        par = frozenset(tuple(round(v, 6) for v in nodos[i]) for i in (e.i, e.j))
        if par in vistos:
            repetidos.append(f"{vistos[par]} y {k}")
        else:
            vistos[par] = k
    out = [f"Elementos entre los mismos dos puntos: {'; '.join(repetidos[:5])}{' y otros' if len(repetidos) > 5 else ''}. Cada uno suma su "
           "rigidez: si es una copia al importar el modelo, el edificio sale más rígido de lo que es."] if repetidos else []
    for p in pisos:
        for eje, dim, i in (("x", p.dim_x_m, 0), ("y", p.dim_y_m, 1)):
            cs = [nodos[k][i] for k in p.nodos]
            ancho = max(cs) - min(cs)
            if ancho > 0 and not 0.95 * ancho <= dim <= _PLANTA_MAX * ancho:
                out.append(f"Piso {p.nombre}: dim_{eje}_m = {dim:g} m, pero sus nodos abarcan {ancho:g} m. Con esa dimensión se calculan la "
                           "torsión accidental y la inercia de giro de la masa: revísela.")
    return out


def edificio_3d_fhe_contrato(s: SolicitudEdificio3D) -> ResultadoMotor:
    for eje, fs in (("x", [p.fs_x_kn for p in s.pisos]), ("y", [p.fs_y_kn for p in s.pisos])):
        if sum(fs) <= 0:                                                     # #1245: sin sismo la deriva «cumple» sin haberse revisado
            raise ValueError(f"Abstención: las fuerzas sísmicas en {eje} son todas cero, así que no hay deriva que verificar en esa "
                             "dirección. Calcule Fs con A.4.3 en las dos direcciones")
    modelo = Portico3D([Nodo3D(*n) for n in s.nodos],
                       [Elemento3D(e.i, e.j, e.E, e.G, e.A, e.Iy, e.Iz, e.J, e.eje_ref) for e in s.elementos],
                       {k: v for k, v in s.apoyos.items()},
                       [Diafragma(p.nombre, tuple(p.nodos), p.x_cm, p.y_cm) for p in s.pisos])
    pisos = [Piso(p.nombre, p.altura_entrepiso_m, p.dim_x_m, p.dim_y_m, p.carga_vertical_kn, p.peso_sismico_kn) for p in s.pisos]
    r = analizar_fhe(modelo, pisos, [p.fs_x_kn for p in s.pisos], [p.fs_y_kn for p in s.pisos],
                     s.sistema_deriva, s.secciones_fisuradas, particiones_acomodan_deriva=s.particiones_acomodan_deriva)
    cond = modelo.numero_condicion()
    adv = []
    if r["irregularidad_torsional"] != "ninguna":
        adv.append(f"Irregularidad torsional {r['irregularidad_torsional']} (Tabla A.3-6): se amplificó la torsión "
                   "accidental con Ax (A.3.6-2) y la deriva se evaluó en los ejes de columna (A.6.3-1). "
                   "Revise si A.3.4.2 exige análisis dinámico (F2, próximamente).")
    adv += _advertencias_p_delta(r["estado_p_delta"]) + _aviso_ejes(modelo, pisos)
    if r["sin_limite_un_piso"]:
        adv.append(AVISO_EXENTO_UN_PISO)
    elif r["un_piso"]:
        adv.append("Edificación de un piso: se aplicó el límite de deriva porque no se declaró que muros, particiones y "
                   "cielorrasos acomoden la deriva (condición de A.6.4.1.5).")
    return ResultadoMotor(
        valor=r, unidad_si="desplazamientos y derivas en m; derivas relativas adimensionales (fracción de hpi)",
        ecuacion="K·u = F en 3D con diafragma rígido (ux, uy, rz del centro de masa); Mz = ±0,05·L⊥·Fs; "
                 "δtot = |δcm| + |r·θ|; deriva ≤ límite·hpi (×0,7 si fisuradas)",
        referencia_normativa="NSR-10 A.3.6.7, Tabla A.3-6 (1aP/1bP), A.3.6-2, A.6.2, A.6.3, A.6.4 (Tabla A.6.4-1)",
        supuestos=["Fuerzas por piso Fs de A.4.3 (sin dividir por R), calculadas por el llamador (motor-geopot).",
                   "Diafragmas rígidos en su plano, con el nodo maestro en el centro de masa del piso.",
                   "Elementos prismáticos de Euler-Bernoulli, material lineal; P-Δ por A.6.2-3 (δpd = δcm·Qi/(1−Qi)) "
                   "sumado a la deriva cuando 0,10 < Qi ≤ 0,30.",
                   "Se evalúan 4 casos: Ex y Ey, cada uno con la masa corrida a ambos lados (±5 %)."],
        en_borde_dominio=bool(cond > _COND_BORDE or r["Qi_max"] > 0.10),
        advertencias=adv + _avisos_modelo(s.nodos, s.elementos, s.pisos) + ["Efectos ortogonales (A.3.6.3) y análisis dinámico (A.5): próximamente."])


# ── F2: análisis dinámico elástico espectral (A.5.4) ───────────────────────────────────────────────────────────────

def _geopot():
    """motor-geopot/src/cortante_basal.py es autónomo (solo biblioteca estándar): se carga por ruta."""
    import importlib.util
    nombre = "motor_geopot_cortante_basal"
    if nombre in sys.modules:
        return sys.modules[nombre]
    ruta = Path(__file__).resolve().parents[2] / "motor-geopot" / "src" / "cortante_basal.py"
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = mod          # las dataclasses del módulo necesitan estar registradas al ejecutarse
    spec.loader.exec_module(mod)
    return mod


class SitioSismico(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    aa: float = Field(..., gt=0, le=0.6, allow_inf_nan=False)
    av: float = Field(..., gt=0, le=0.6, allow_inf_nan=False)
    perfil: Literal["A", "B", "C", "D", "E"]
    grupo_uso: Literal["I", "II", "III", "IV"]
    sistema_periodo: Literal["porticos_concreto", "porticos_acero", "arriostrados_excentricos", "muros"]


class SolicitudEspectral3D(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    edificio: SolicitudEdificio3D = Field(..., description="fs_x_kn/fs_y_kn se ignoran: se recalculan con el periodo del modelo")
    sitio: SitioSismico
    peso_base_kn: float = Field(..., ge=0, le=1e8, allow_inf_nan=False, description=(
        "Peso de la estructura que no está en ningún piso, como la mitad inferior de las columnas del primero: entra en la masa "
        "total del cortante basal (A.4.3). Use 0 solo si ya lo incluyó en los pisos"))
    otras_irregularidades: bool = Field(..., description="Irregularidades en altura o en planta distintas de la torsional (Tabla A.3-6/A.3-7)")
    torsion_accidental: bool = Field(..., description="A.3.6.7: opcional en análisis dinámico; se modela corriendo el centro de masa ±5 %")
    deriva_con_I_unitario: bool = Field(..., description="A.6.2.1.2: para grupos II-IV se permite I = 1,0 en las fuerzas de deriva")


def _masa_no_uniforme(modelo: Portico3D, pisos: list[PisoIn]) -> list[str]:
    """Pisos cuyo centro de masa se aparta más de 5 % de la planta del centro de sus nudos."""
    fuera = []
    for p in pisos:
        xs, ys = [modelo.nodos[k].x for k in p.nodos], [modelo.nodos[k].y for k in p.nodos]
        if (abs(p.x_cm - (min(xs) + max(xs)) / 2) > 0.05 * p.dim_x_m or abs(p.y_cm - (min(ys) + max(ys)) / 2) > 0.05 * p.dim_y_m):
            fuera.append(p.nombre)
    return fuera


def edificio_3d_espectral_contrato(s: SolicitudEspectral3D) -> dict[str, ResultadoMotor]:
    from .modal3d import espectral, masas_piso, modos
    gp = _geopot()
    e, st = s.edificio, s.sitio
    modelo = Portico3D([Nodo3D(*n) for n in e.nodos],
                       [Elemento3D(x.i, x.j, x.E, x.G, x.A, x.Iy, x.Iz, x.J, x.eje_ref) for x in e.elementos],
                       dict(e.apoyos), [Diafragma(p.nombre, tuple(p.nodos), p.x_cm, p.y_cm) for p in e.pisos])
    pisos = [Piso(p.nombre, p.altura_entrepiso_m, p.dim_x_m, p.dim_y_m, p.carga_vertical_kn, p.peso_sismico_kn) for p in e.pisos]
    fa, fv = gp.coef_fa(st.aa, st.perfil), gp.coef_fv(st.av, st.perfil)
    I = 1.0 if s.deriva_con_I_unitario else gp.COEF_IMPORTANCIA[st.grupo_uso]
    sa = lambda T: gp.sa_espectro(T, st.aa, st.av, fa, fv, I)  # noqa: E731
    alturas = list(__import__("itertools").accumulate(p.altura_entrepiso_m for p in pisos))
    ta = gp.periodo_aproximado(alturas[-1], st.sistema_periodo)
    cuta = gp.cu(st.av, fv) * ta
    masas = masas_piso(pisos)
    md = modos(modelo, masas)
    W = sum(p.peso_sismico_kn for p in pisos) + s.peso_base_kn     # A.4.3: M es la masa total de la estructura
    T_dir, vs, fs = [], [], []
    for j in (0, 1):
        T_mod = float(md.periodos[int(md.masa_efectiva[:, j].argmax())])
        T = min(T_mod, cuta)                                       # A.4.2.1: T del análisis, sin pasar de Cu·Ta
        T_dir.append({"T_modelo_s": T_mod, "Ta_s": ta, "CuTa_s": cuta, "T_usado_s": T})
        vs.append(sa(T) * W)
        fs.append(list(gp.distribuir_fuerzas(vs[-1], tuple(p.peso_sismico_kn for p in pisos), tuple(alturas), T)))
    fhe = analizar_fhe(modelo, pisos, fs[0], fs[1], e.sistema_deriva, e.secciones_fisuradas,
                       particiones_acomodan_deriva=e.particiones_acomodan_deriva)
    regular = fhe["irregularidad_torsional"] == "ninguna" and not s.otras_irregularidades
    din = espectral(modelo, pisos, sa, (vs[0], vs[1]), "regular" if regular else "irregular", e.sistema_deriva,
                    e.secciones_fisuradas, s.torsion_accidental)
    uso = din["uso_max_punto"] if not regular else din["uso_max_cm"]
    sup = ["Masas concentradas en el centro de masa de cada diafragma: m = W/g e inercia de planta rectangular uniforme.",
           "La masa sale de peso_sismico_kn y Pi de carga_vertical_kn; el motor no reparte D y L: que el peso sísmico lleve la "
           "muerta completa y el 25 % de la viva en depósitos o bodegas (A.13) lo declara quien consulta.",
           f"Vs usa la masa total: {W - s.peso_base_kn:g} kN en los pisos + {s.peso_base_kn:g} kN bajo el primero (A.4.3).",
           "Espectro elástico de A.2.6 (motor-geopot), 5 % de amortiguamiento; combinación CQC.",
           "Vs con T = mín(T del modelo, Cu·Ta) en cada dirección (A.4.2)."]
    adv = []
    if not s.torsion_accidental:
        adv.append("Sin torsión accidental (A.3.6.7 lo deja a opción del diseñador en análisis dinámico).")
    corridos = _masa_no_uniforme(modelo, e.pisos)
    if corridos:
        adv.append(f"Pisos {corridos}: el centro de masa declarado se aparta más del 5 % del centro de sus nudos, así que la masa "
                   "no es uniforme en la planta y la inercia rotacional m·(a² + b²)/12 no la representa (A.5.2.2). Los periodos "
                   "y las derivas con torsión son aproximados.")
    adv += _advertencias_p_delta(din["estado_p_delta"]) + _aviso_ejes(modelo, pisos)
    adv += _avisos_modelo(e.nodos, e.elementos, e.pisos)
    exento = fhe["sin_limite_un_piso"]        # #274: A.6.4 limita la deriva sin importar el método de análisis; la excepción también
    cumple_din = None if din["estado_p_delta"] == "inestable_no_verificado" else (exento or uso <= 1.0)
    if exento:
        adv.append(AVISO_EXENTO_UN_PISO)
    if s.deriva_con_I_unitario and gp.COEF_IMPORTANCIA[st.grupo_uso] > 1.0:
        adv.append(f"Vs, Fs y los cortantes de esta respuesta usan I = 1,0 (A.6.2.1.2) y sirven SOLO para la deriva. Para diseñar los "
                   f"elementos multiplíquelos por I = {gp.COEF_IMPORTANCIA[st.grupo_uso]:g} del grupo {st.grupo_uso} (A.2.5) o repita con "
                   "deriva_con_I_unitario = false.")
    r_mod = ResultadoMotor(
        valor={"periodos_s": din["periodos_s"], "masa_participante": din["masa_participante"], "periodo_por_direccion": T_dir,
               "peso_base_kn": s.peso_base_kn, "peso_total_kn": W,
               "masa_por_piso": [{"piso": p.diafragma, "peso_sismico_kn": p.peso_sismico_kn,
                                  "carga_vertical_kn": p.carga_vertical_kn, "masa_mg": m_, "inercia_rotacional_mg_m2": j_}
                                 for p, (m_, j_) in zip(pisos, masas)]},
        unidad_si="s; fracción de la masa total", ecuacion="det(K* − ω²M) = 0 con K* condensada a los maestros; M̄mj = Γ²",
        referencia_normativa="NSR-10 A.5.2.1.1, A.5.4.2 (A.5.4-1, A.5.4-2), A.4.2", supuestos=sup,
        en_borde_dominio=min(din["masa_participante"].values()) < 0.95)
    r_din = ResultadoMotor(
        valor={**{k: din[k] for k in ("direcciones", "torsion_accidental", "limite_deriva", "factor_fisuradas", "Qi_max")},
               "regularidad": "regular" if regular else "irregular", "uso_max_limite": uso, "cumple_deriva": cumple_din,
               "estado_p_delta": din["estado_p_delta"], "sin_limite_un_piso": exento, "coef_importancia_usado": I,
               "regla_deriva": "A.6.3.1.1 (centro de masa)" if regular else "A.6.3-1 (ejes de columna)"},
        unidad_si="kN; m; derivas relativas adimensionales",
        ecuacion="Vt = CQC(Sam·g·M̄mj); factor = máx(1; 0,80 o 0,90·Vs/Vt); derivas por modo combinadas con CQC",
        referencia_normativa="NSR-10 A.5.4.3, A.5.4.4, A.5.4.5 (A.5.4-4/-5), A.6.3, A.6.4 (Tabla A.6.4-1)", supuestos=sup,
        en_borde_dominio=bool(din["Qi_max"] > 0.10), advertencias=adv + ["Efectos ortogonales (A.3.6.3): próximamente."])
    return {"modal": r_mod, "espectral": r_din, "fhe_referencia": edificio_3d_fhe_contrato(
        e.model_copy(update={"pisos": [p.model_copy(update={"fs_x_kn": fx, "fs_y_kn": fy})
                                       for p, fx, fy in zip(e.pisos, fs[0], fs[1])]}))}
