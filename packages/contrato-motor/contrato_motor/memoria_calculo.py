"""Memoria de cálculo legible por máquina (#275, F0). Esquema versionado común a todos los motores.

La memoria es a la vez evidencia técnica (cada línea dice de dónde sale) y una fila del corpus de entrenamiento
(`caracteristicas`: entradas y salidas planas para modelos subrogados). Secciones:
  datos_entrada → cargas → modelacion (análisis) → diseno (elementos y verificaciones) → cantidades → no_verifica.
Estados de cada línea:
  "ENTRADA"         dato del usuario o del proyecto;
  "NSR-10 (leído)"  numeral leído en el corpus nsr10_chunks;
  "CALCULADO"       resultado del motor con una ecuación declarada;
  "HIPÓTESIS"       supuesto de modelación o método que la norma no fija (o que no se leyó en el corpus).
Estado de cumplimiento (#826): "CUMPLE" solo si hay elementos, cada uno con verificaciones, todas cumplen, y la deriva
consta como cumplida o como no aplicable con su razón. Una falla da "NO CUMPLE"; lo que falte da "NO EVALUABLE". La
ausencia de una verificación nunca equivale a aprobarla.
La memoria NO reemplaza la firma de un ingeniero responsable (#18; Ley 400 de 1997).
"""
from __future__ import annotations

import html
import json
import math
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import AVISO_RESPONSABILIDAD

VERSION_ESQUEMA = "structai.memoria_calculo/0.2"  # 0.2 (#826): estado de tres valores y deriva_no_aplica
Estado = Literal["ENTRADA", "NSR-10 (leído)", "CALCULADO", "HIPÓTESIS"]
EstadoCumplimiento = Literal["CUMPLE", "NO CUMPLE", "NO EVALUABLE"]


def _exigir_finito(v: Any) -> None:
    """Un NaN o un infinito, aunque vaya dentro de una lista, no es un valor de memoria y daría un JSON inválido (#826)."""
    if isinstance(v, dict):
        v = list(v.values())
    if isinstance(v, (list, tuple)):
        for x in v:
            _exigir_finito(x)
    elif isinstance(v, float) and not math.isfinite(v):
        raise ValueError("el valor debe ser finito; si el dato falta, use null y dígalo")


class Linea(BaseModel):
    concepto: str
    valor: Any
    unidad: str = ""
    referencia: str = ""
    estado: Estado
    ecuacion: str = ""

    @field_validator("valor")
    @classmethod
    def _finito(cls, v: Any) -> Any:
        _exigir_finito(v)
        return v


class Verificacion(BaseModel):
    """`demanda` es lo pedido y `capacidad` lo disponible: cumple si demanda ≤ capacidad. En un mínimo, lo pedido es el mínimo."""
    model_config = ConfigDict(frozen=True)      # para cambiar un dato se crea otra: así «cumple» se comprueba siempre (#826, #559)

    nombre: str
    demanda: float
    capacidad: float
    unidad: str
    cumple: bool
    referencia: str
    nota: str = ""

    @model_validator(mode="after")
    def _coherente(self):
        """#826: «cumple» no puede contradecir los números. Un «no cumple» con holgura sí se admite: puede fallar por otra condición."""
        if not (math.isfinite(self.demanda) and math.isfinite(self.capacidad)):
            raise ValueError(f"{self.nombre}: demanda y capacidad deben ser finitas")
        if self.cumple and self.demanda > self.capacidad + 1e-6 * abs(self.capacidad) + 1e-12:   # relativa: no depende de la unidad
            raise ValueError(f"{self.nombre}: marcada como cumple con demanda {self.demanda:g} mayor que capacidad {self.capacidad:g} {self.unidad}")
        return self

    @property
    def razon(self) -> float:
        if self.capacidad:
            return self.demanda / self.capacidad
        return 0.0 if self.demanda <= 0 else float("inf")      # sin demanda ni capacidad no hay nada excedido (#826)


class ElementoDisenado(BaseModel):
    grupo: str                         # p. ej. "Vigas nivel 3", "Columnas piso 1"
    tipo: Literal["viga", "columna", "zapata", "muro", "losa", "otro"]
    cantidad: int = Field(ge=1)
    seccion: str                       # "300×500 mm"
    refuerzo: dict[str, Any]
    verificaciones: list[Verificacion]
    demandas: dict[str, float] = Field(default_factory=dict)

    @property
    def cumple(self) -> bool:
        return all(v.cumple for v in self.verificaciones)


class FactorCO2(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    rol: str
    valor: float
    material: Optional[str]
    nivel: Optional[str]
    fuente: str


class ProcedenciaCO2(BaseModel):
    """De qué edición del registro salieron los factores de emisión (#1381). La produce `factores_emision.procedencia`."""
    model_config = ConfigDict(extra="forbid")
    edicion: str = Field(min_length=1)
    huella: str = Field(pattern=r"^[0-9a-f]{16,64}$")
    unidad: str
    frontera: str
    factores: list[FactorCO2] = Field(min_length=1)
    advertencias: list[str]


class Cantidades(BaseModel):
    """#1002: sin dominio, un área 0 rompía el informe y una negativa daba indicadores por m² sin sentido."""
    model_config = ConfigDict(allow_inf_nan=False)

    concreto_m3: float = Field(ge=0)
    acero_kg: float = Field(ge=0)
    encofrado_m2: float = Field(ge=0)
    costo_cop: float = Field(ge=0)
    co2_kg: float = Field(ge=0)
    area_construida_m2: float = Field(gt=0)
    fuente_precios: str
    fecha_precios: Optional[str] = None
    factores_co2: Optional[ProcedenciaCO2] = None                       # #1381: edición, huella y nivel de cada factor usado
    co2_kg_segun_factor_cemento: Optional[dict[str, float]] = None

    @property
    def por_m2(self) -> dict[str, float]:
        a = self.area_construida_m2
        return {"concreto_m3_m2": self.concreto_m3 / a, "acero_kg_m2": self.acero_kg / a,
                "costo_cop_m2": self.costo_cop / a, "co2_kg_m2": self.co2_kg / a}


class MemoriaCalculo(BaseModel):
    esquema: str = VERSION_ESQUEMA
    generado: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
    motor: str
    aviso: str = AVISO_RESPONSABILIDAD
    proyecto: dict[str, Any]           # nombre, tipología, uso, DIVIPOLA (nunca coordenadas exactas), sistema
    datos_entrada: list[Linea]
    cargas: list[Linea]
    modelacion: list[Linea]
    resultados_analisis: dict[str, Any]
    diseno: list[ElementoDisenado]
    # Lo que el motor no pudo diseñar o no cumple, aunque no tenga una fila en `diseno`: una memoria parcial no aprueba (#815)
    fallas_diseno: list[str] = Field(default_factory=list)
    cantidades: Optional[Cantidades] = None
    no_verifica: list[str]
    advertencias: list[str] = Field(default_factory=list)
    caracteristicas: dict[str, float | int | str | bool | None] = Field(default_factory=dict)
    # Razón por la que la deriva no se evalúa (p. ej. una evaluación geotécnica). Sin ella, y sin
    # resultados_analisis["cumple_deriva"], la memoria queda NO EVALUABLE.
    deriva_no_aplica: Optional[str] = None

    @field_validator("no_verifica")
    @classmethod
    def _declarar_limites(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("Toda memoria debe declarar lo que el motor NO verifica")
        return v

    @field_validator("deriva_no_aplica")
    @classmethod
    def _razon_no_vacia(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("deriva_no_aplica debe decir por qué la deriva no se evalúa")
        return v

    @model_validator(mode="after")
    def _deriva_coherente(self) -> "MemoriaCalculo":
        if self.deriva_no_aplica is not None and "cumple_deriva" in self.resultados_analisis:
            raise ValueError("La memoria no puede evaluar la deriva y a la vez declararla no aplicable")
        return self

    @property
    def pendientes(self) -> list[str]:
        """Lo que falta para poder declarar el cumplimiento; vacío si la memoria está completa."""
        faltan: list[str] = []
        if not self.diseno:
            faltan.append("No hay elementos diseñados ni verificados")
        faltan += [f"{e.grupo}: sin verificaciones" for e in self.diseno if not e.verificaciones]
        deriva = self.resultados_analisis.get("cumple_deriva")
        if self.deriva_no_aplica is None:
            if "cumple_deriva" not in self.resultados_analisis:
                faltan.append("La deriva no consta como evaluada ni como no aplicable")
            elif not isinstance(deriva, bool):
                faltan.append(f"La deriva tiene un resultado no booleano: {deriva!r}")
        return faltan

    @property
    def estado(self) -> EstadoCumplimiento:
        falla = any(not v.cumple for e in self.diseno for v in e.verificaciones)
        if falla or self.fallas_diseno or self.resultados_analisis.get("cumple_deriva") is False:
            return "NO CUMPLE"
        return "NO EVALUABLE" if self.pendientes else "CUMPLE"

    @property
    def cumple(self) -> bool:
        """True solo con estado CUMPLE; NO EVALUABLE no es una aprobación."""
        return self.estado == "CUMPLE"

    def a_json(self) -> str:
        d = self.model_dump()
        d["estado"] = self.estado
        # null si no es evaluable: ni aprobado (true) ni reprobado (false).
        d["cumple"] = {"CUMPLE": True, "NO CUMPLE": False}.get(self.estado)
        d["pendientes"] = self.pendientes
        if self.cantidades is not None:
            d["cantidades"]["por_m2"] = self.cantidades.por_m2
        return json.dumps(d, ensure_ascii=False, indent=1, allow_nan=False)

    def a_html(self) -> str:
        """Vista legible para imprimir. Todo el texto se escapa (los nombres vienen del usuario)."""
        e = html.escape

        def tabla_lineas(titulo, lineas):
            filas = "".join(f"<tr><td>{e(l.concepto)}</td><td>{e(_fmt(l.valor))} {e(l.unidad)}</td><td>{e(l.ecuacion)}</td>"
                            f"<td>{e(l.referencia)}</td><td class='est'>{e(l.estado)}</td></tr>" for l in lineas)
            return (f"<h2>{e(titulo)}</h2><table><tr><th>Concepto</th><th>Valor</th><th>Ecuación</th><th>Referencia</th>"
                    f"<th>Estado</th></tr>{filas}</table>")

        partes = [f"<h1>Memoria de cálculo: {e(str(self.proyecto.get('nombre', '')))}</h1>",
                  f"<p class='aviso'>{e(self.aviso)}</p>",
                  f"<p>Esquema {e(self.esquema)} · motor {e(self.motor)} · {e(self.generado)} · "
                  f"<b>{e(self.estado)}</b></p>",
                  *([f"<p class='aviso'>No se puede declarar el cumplimiento: "
                     f"{e('; '.join(self.pendientes))}.</p>"] if self.estado == "NO EVALUABLE" else []),
                  tabla_lineas("1. Datos de entrada", self.datos_entrada),
                  tabla_lineas("2. Cargas", self.cargas),
                  tabla_lineas("3. Modelación y análisis", self.modelacion)]
        partes.append("<h2>4. Diseño de elementos</h2>")
        for el in self.diseno:
            filas = "".join(f"<tr><td>{e(v.nombre)}</td><td>{'</td><td>'.join(_par(v.demanda, v.capacidad))}</td><td>{e(v.unidad)}</td>"
                            f"<td>{'sí' if v.cumple else '<b>NO</b>'}</td><td>{e(v.referencia)}</td><td>{e(v.nota)}</td></tr>"
                            for v in el.verificaciones)
            partes.append(f"<h3>{e(el.grupo)} ({el.cantidad} × {e(el.seccion)})</h3><p>Refuerzo: {e(_fmt(el.refuerzo))}</p>"
                          f"<table><tr><th>Verificación</th><th>Demanda</th><th>Capacidad</th><th>Unidad</th><th>Cumple</th>"
                          f"<th>Numeral</th><th>Nota</th></tr>{filas}</table>")
        if self.cantidades is not None:
            c, pm = self.cantidades, self.cantidades.por_m2
            partes.append(f"<h2>5. Cantidades y costo</h2><p>Concreto {c.concreto_m3:.1f} m³ · acero {c.acero_kg:,.0f} kg · "
                          f"encofrado {c.encofrado_m2:,.0f} m² · costo directo {c.costo_cop:,.0f} COP · {c.co2_kg:,.0f} kg CO₂e</p>"
                          f"<p>Por m² construido ({c.area_construida_m2:,.0f} m²): {pm['concreto_m3_m2']:.3f} m³ · "
                          f"{pm['acero_kg_m2']:.1f} kg · {pm['costo_cop_m2']:,.0f} COP · {pm['co2_kg_m2']:.1f} kg CO₂e. "
                          f"Precios: {e(c.fuente_precios)}</p>")
            if c.factores_co2 is not None:
                f = c.factores_co2
                partes.append(f"<p>Factores de emisión {e(f.frontera)}, registro {e(f.edicion)}, huella {e(f.huella[:16])}: "
                              + "; ".join(f"{e(x.rol)} {x.valor:g} ({e(x.nivel or 'declarado por quien llama')})" for x in f.factores)
                              + ".</p>" + "".join(f"<p>{e(a)}</p>" for a in f.advertencias))
            if c.co2_kg_segun_factor_cemento:
                partes.append("<p>kg CO₂e según el factor de cemento: " + "; ".join(
                    f"{e(k)} → {v:,.0f}" for k, v in c.co2_kg_segun_factor_cemento.items()) + ".</p>")
        partes.append("<h2>6. Lo que este cálculo NO verifica</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in self.no_verifica) + "</ul>")
        if self.advertencias:
            partes.append("<h2>Advertencias</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in self.advertencias) + "</ul>")
        estilo = ("body{font-family:system-ui,sans-serif;max-width:1100px;margin:auto;padding:16px;color:#1a1a1a}"
                  "table{border-collapse:collapse;width:100%;font-size:13px;margin-bottom:12px}"
                  "td,th{border:1px solid #ccc;padding:4px 6px;text-align:left;vertical-align:top}"
                  ".aviso{background:#fff4d6;padding:8px;border-left:4px solid #c90}.est{white-space:nowrap}")
        return (f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>Memoria de cálculo</title>"
                f"<style>{estilo}</style></head><body>{''.join(partes)}</body></html>")


def _par(a: float, b: float) -> tuple[str, str]:
    """Cuatro cifras, o las que hagan falta para que dos valores distintos no se lean iguales: 1,0001 contra 1 no es «1 y 1» (#826)."""
    for n in range(4, 18):
        x, y = f"{a:.{n}g}", f"{b:.{n}g}"
        if x != y or a == b:
            break
    return x, y


def _fmt(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:.4g}"
    if isinstance(v, (dict, list, tuple)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)
