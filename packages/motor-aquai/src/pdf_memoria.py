"""
AquaAI — Generador de Memoria de Cálculo (PDF)
Referencia: Resolución 0330/2017 Art. 13 — Requisitos mínimos de documentación técnica

Genera un documento PDF profesional con:
  - Portada con datos del proyecto y prestador
  - Una sección por módulo: datos de entrada, todos los resultados del motor y sus advertencias
  - Tabla de advertencias y alertas regulatorias
  - Bloque de firma del ingeniero responsable

Uso:
  from .pdf_memoria import generar_memoria_pdf
  ruta = generar_memoria_pdf(solicitud: SolicitudMemoria, ruta_salida)
"""

from __future__ import annotations
import html
import os
import re
from datetime import datetime
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether,
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfgen import canvas as rl_canvas

# ─── Paleta AquaAI ───────────────────────────────────────────────────────────
AZUL_OSCURO   = colors.HexColor("#0D2B4E")   # header / títulos
AZUL_MEDIO    = colors.HexColor("#1565C0")   # subtítulos / líneas
AZUL_CLARO    = colors.HexColor("#E3F2FD")   # fondo celdas encabezado
GRIS_TABLA    = colors.HexColor("#F5F5F5")   # filas alternas
VERDE_OK      = colors.HexColor("#1B5E20")
ROJO_ALERTA   = colors.HexColor("#B71C1C")
NARANJA_ADV   = colors.HexColor("#E65100")
BLANCO        = colors.white
GRIS_LINEA    = colors.HexColor("#90A4AE")


# ─── Estilos ─────────────────────────────────────────────────────────────────

def _estilos():
    s = getSampleStyleSheet()
    base = dict(fontName="Helvetica", leading=14, spaceAfter=4)

    estilos = {
        "portada_titulo": ParagraphStyle("portada_titulo",
            fontName="Helvetica-Bold", fontSize=22, leading=28,
            textColor=AZUL_OSCURO, alignment=TA_CENTER, spaceAfter=6),
        "portada_sub": ParagraphStyle("portada_sub",
            fontName="Helvetica", fontSize=13, leading=18,
            textColor=AZUL_MEDIO, alignment=TA_CENTER, spaceAfter=4),
        "portada_dato": ParagraphStyle("portada_dato",
            fontName="Helvetica", fontSize=10, leading=14,
            textColor=colors.black, alignment=TA_CENTER, spaceAfter=3),
        "seccion": ParagraphStyle("seccion",
            fontName="Helvetica-Bold", fontSize=13, leading=18,
            textColor=AZUL_OSCURO, spaceBefore=14, spaceAfter=6,
            borderPad=4),
        "subseccion": ParagraphStyle("subseccion",
            fontName="Helvetica-Bold", fontSize=10, leading=14,
            textColor=AZUL_MEDIO, spaceBefore=8, spaceAfter=4),
        "normal": ParagraphStyle("normal",
            fontName="Helvetica", fontSize=9, leading=13,
            textColor=colors.black, spaceAfter=3, alignment=TA_JUSTIFY),
        "formula": ParagraphStyle("formula",
            fontName="Courier", fontSize=9, leading=13,
            textColor=AZUL_OSCURO, leftIndent=18, spaceAfter=3,
            backColor=colors.HexColor("#EEF2F7"), borderPad=4),
        "alerta": ParagraphStyle("alerta",
            fontName="Helvetica", fontSize=9, leading=13,
            textColor=ROJO_ALERTA, leftIndent=10, spaceAfter=2),
        "advertencia": ParagraphStyle("advertencia",
            fontName="Helvetica", fontSize=9, leading=13,
            textColor=NARANJA_ADV, leftIndent=10, spaceAfter=2),
        "norma": ParagraphStyle("norma",
            fontName="Helvetica-Oblique", fontSize=8, leading=12,
            textColor=colors.HexColor("#455A64"), leftIndent=10, spaceAfter=2),
        "pie": ParagraphStyle("pie",
            fontName="Helvetica", fontSize=7, leading=10,
            textColor=GRIS_LINEA, alignment=TA_CENTER),
    }
    return estilos


# ─── Cabecera y pie de página ─────────────────────────────────────────────────

class _HeaderFooterCanvas(rl_canvas.Canvas):
    """Canvas personalizado que dibuja header/footer en cada página."""

    def __init__(self, *args, proyecto: str = "", prestador: str = "",
                 fecha: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self.proyecto   = proyecto
        self.prestador  = prestador
        self.fecha      = fecha
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        n_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_header_footer(n_pages)
            super().showPage()
        super().save()

    def _draw_header_footer(self, total_pages: int):
        self.saveState()
        w, h = letter

        # ── Header ────────────────────────────────────────────────────────────
        self.setFillColor(AZUL_OSCURO)
        self.rect(0, h - 1.8*cm, w, 1.8*cm, fill=1, stroke=0)

        self.setFillColor(BLANCO)
        self.setFont("Helvetica-Bold", 11)
        self.drawString(1.5*cm, h - 1.1*cm, "AquaAI")
        self.setFont("Helvetica", 8)
        self.drawString(1.5*cm, h - 1.55*cm, "Motor de Cálculo Res. 0330/2017 (RAS 2000 solo como método histórico)")

        self.setFont("Helvetica", 8)
        self.drawRightString(w - 1.5*cm, h - 1.1*cm, self.prestador[:55])
        self.drawRightString(w - 1.5*cm, h - 1.55*cm, self.proyecto[:55])

        # ── Footer ────────────────────────────────────────────────────────────
        self.setStrokeColor(GRIS_LINEA)
        self.setLineWidth(0.5)
        self.line(1.5*cm, 1.8*cm, w - 1.5*cm, 1.8*cm)

        self.setFillColor(GRIS_LINEA)
        self.setFont("Helvetica", 7)
        self.drawString(1.5*cm, 1.2*cm,
            f"Generado por AquaAI | {self.fecha} | "
            "Este documento es una memoria técnica de apoyo. "
            "Debe ser revisada y firmada por un ingeniero habilitado.")
        pag_txt = f"Pág. {self._pageNumber} de {total_pages}"
        self.drawRightString(w - 1.5*cm, 1.2*cm, pag_txt)

        self.restoreState()


# ─── Helpers de tabla ────────────────────────────────────────────────────────

def _tabla_kv(filas: list[tuple[str, str]], e) -> Table:
    """Tabla clave-valor de dos columnas para parámetros de entrada/salida."""
    datos = [[Paragraph(f"<b>{k}</b>", e["normal"]),
              Paragraph(str(v), e["normal"])] for k, v in filas]
    t = Table(datos, colWidths=[6.5*cm, 11*cm])
    ts = TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), AZUL_CLARO),
        ("BACKGROUND", (1, 0), (1, -1), BLANCO),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [BLANCO, GRIS_TABLA]),
        ("GRID", (0, 0), (-1, -1), 0.4, GRIS_LINEA),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
    ])
    t.setStyle(ts)
    return t


# ─── Secciones por módulo ─────────────────────────────────────────────────────
# Se imprime TODO campo de la solicitud y de la respuesta del motor (#1199): ningún nombre de campo se escribe a mano aquí,
# así que un campo nuevo del motor aparece solo y uno renombrado no deja la celda vacía.

_UNIDADES = [("_mm_h", "mm/h"), ("_m3s", "m³/s"), ("_m3_s", "m³/s"), ("_ls", "L/s"), ("_lhd", "L/hab·día"),
             ("_kg_dia", "kg/día"), ("_m3_dia", "m³/día"), ("_mg_l", "mg/L"), ("_msnm", "m s.n.m."), ("_mca", "m.c.a."),
             ("_ntu", "NTU"), ("_ms", "m/s"), ("_m_s", "m/s"), ("_kw", "kW"), ("_ha", "ha"), ("_mm", "mm"), ("_min", "min"),
             ("_anos", "años"), ("_pct", "%"), ("_m_m", "m/m"), ("_m2", "m²"), ("_m3", "m³"), ("_m", "m"), ("_s", "s")]
_TILDES = {"diseno": "diseño", "poblacion": "población", "periodo": "período", "maximo": "máximo", "maxima": "máxima",
           "minimo": "mínimo", "minima": "mínima", "perdida": "pérdida", "perdidas": "pérdidas", "diametro": "diámetro",
           "presion": "presión", "relacion": "relación", "concentracion": "concentración", "dotacion": "dotación",
           "metodo": "método", "formula": "fórmula", "region": "región", "parametros": "parámetros", "hidraulica":
           "hidráulica", "geometrica": "geométrica", "friccion": "fricción", "succion": "succión", "tension": "tensión",
           "anio": "año", "anos": "años", "categoria": "categoría", "metodologia": "metodología", "mitigacion": "mitigación"}


_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def _txt(v) -> str:
    """Texto seguro para ReportLab: el marcado que venga en los datos se imprime tal cual, nunca se interpreta.

    Helvetica no trae subíndices, el signo menos volado ni ⚠: salían como un cuadro negro (DBO₅, s⁻¹)."""
    t = html.escape(str(v), quote=False)
    t = re.sub("[₀-₉]+", lambda m: f"<sub>{m.group().translate(_SUB)}</sub>", t)
    t = re.sub("[⁰¹²³⁴-⁹⁻]*[⁰⁴-⁹⁻][⁰¹²³⁴-⁹⁻]*", lambda m: f"<super>{m.group().translate(_SUP)}</super>", t)
    return re.sub("⚠\ufe0f? ?", "", t)


def _rotulo(campo: str) -> str:
    unidad = ""
    for suf, u in _UNIDADES:
        if campo.lower().endswith(suf) and len(campo) > len(suf):
            campo, unidad = campo[:-len(suf)], f" ({u})"
            break
    palabras = [_TILDES.get(p, p) for p in campo.split("_") if p]
    s = " ".join(palabras)
    return s[:1].upper() + s[1:] + unidad


def _valor(v) -> str:
    if v is None:
        return "No aplica o no declarado"
    if isinstance(v, bool):
        return "Sí" if v else "No"
    if isinstance(v, float):
        return f"{v:.6g}" if abs(v) < 1e6 else f"{v:,.2f}"
    if isinstance(v, dict):
        return "; ".join(f"{_rotulo(str(k))}: {_valor(x)}" for k, x in v.items())
    if isinstance(v, (list, tuple)):
        return "; ".join(_valor(x) for x in v) if v else "Ninguno"
    return str(v)


def _tabla_modelo(modelo, omitir: set[str], e) -> list:
    """Tabla con los campos simples y, después, una tabla por cada lista de registros."""
    datos, simples, listas = modelo.model_dump(mode="json"), [], []
    for campo, v in datos.items():
        if campo in omitir:
            continue
        if isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
            listas.append((campo, v))
        else:
            simples.append((_txt(_rotulo(campo)), _txt(_valor(v))))
    story = [_tabla_kv(simples, e)] if simples else []
    for campo, filas in listas:
        story.append(Paragraph(_txt(_rotulo(campo)), e["subseccion"]))
        for k, f in enumerate(filas, 1):
            story.append(_tabla_kv([(_txt(_rotulo(c)), _txt(_valor(x))) for c, x in f.items()], e))
            if k < len(filas):
                story.append(Spacer(1, 4))
    return story


def _es_advertencia(campo: str) -> bool:
    return campo.startswith(("advertencia", "alerta"))


def _seccion_header(titulo: str, e) -> list:
    return [
        HRFlowable(width="100%", thickness=1.5, color=AZUL_MEDIO, spaceAfter=2),
        Paragraph(titulo, e["seccion"]),
    ]


def _bloque_modulo(n: int, titulo: str, req, resp, e) -> tuple[list, list[str]]:
    story = _seccion_header(f"{n}. {_txt(titulo)}", e)
    avisos: list[str] = []
    for campo in type(resp).model_fields:
        if _es_advertencia(campo):
            avisos += [str(x) for x in (getattr(resp, campo) or []) if str(x) not in avisos]
    if getattr(resp, "estado_idf", None) == "NO_DIMENSIONABLE":
        story.append(Paragraph("<b>NO DIMENSIONABLE — curva IDF ilustrativa sin fuente verificable</b>", e["alerta"]))
    story.append(Paragraph("Datos de entrada", e["subseccion"]))
    story += _tabla_modelo(req, set(), e)
    story.append(Paragraph("Resultados", e["subseccion"]))
    aparte = {"supuestos", "borde_dominio"}
    story += _tabla_modelo(resp, {c for c in type(resp).model_fields if _es_advertencia(c)} | aparte, e)
    for campo, rotulo in (("supuestos", "Supuestos del cálculo"), ("borde_dominio", "En el borde del dominio de validez")):
        if lista := getattr(resp, campo, None):
            story.append(Paragraph(rotulo, e["subseccion"]))
            story += [Paragraph(f"• {_txt(x)}", e["normal"]) for x in lista]
    if avisos:
        story.append(Paragraph("Advertencias de este cálculo", e["subseccion"]))
        story += [Paragraph(f"• {_txt(a)}", e["advertencia"]) for a in avisos]
    return story, [f"{titulo}: {a}" for a in avisos]


# ─── Sección advertencias globales ───────────────────────────────────────────

def _bloque_advertencias(advertencias: list[str], e) -> list:
    if not advertencias:
        return []
    story = _seccion_header("Advertencias Técnicas y Regulatorias", e)
    story.append(Paragraph(
        "Las siguientes advertencias fueron generadas automáticamente por el motor "
        "AquaAI durante los cálculos. Deben ser evaluadas por el ingeniero responsable.",
        e["normal"]))
    story.append(Spacer(1, 6))
    for adv in advertencias:
        estilo = e["alerta"] if "⚠" in adv else e["advertencia"]
        story.append(Paragraph(f"• {_txt(adv)}", estilo))
    return story


# ─── Bloque de firma ─────────────────────────────────────────────────────────

def _bloque_firma(ingeniero, e) -> list:
    story = [PageBreak()]
    story += _seccion_header("Firma y Responsabilidad Técnica", e)
    story.append(Paragraph(
        "Esta memoria de cálculo fue elaborada con el apoyo de AquaAI. "
        "El ingeniero firmante certifica haber revisado los resultados, "
        "verificado los datos de entrada y validado el cumplimiento normativo. "
        "La responsabilidad técnica y legal recae exclusivamente en el profesional habilitado.",
        e["normal"]))
    story.append(Spacer(1, 30))

    firma_data = [
        ["", ""],
        [
            Paragraph("_" * 40, e["normal"]),
            Paragraph("_" * 40, e["normal"]),
        ],
        [
            Paragraph(f"<b>{_txt(ingeniero.nombre or 'Nombre del Ingeniero')}</b>", e["normal"]),
            Paragraph(f"<b>{_txt(ingeniero.empresa or 'Razón Social del Prestador')}</b>", e["normal"]),
        ],
        [
            Paragraph(f"Matrícula profesional: {_txt(ingeniero.matricula or '________')}", e["normal"]),
            Paragraph(f"NIT / Código SUI: {_txt(ingeniero.nit or '________')}", e["normal"]),
        ],
        [
            Paragraph(f"Fecha: {_txt(ingeniero.fecha or '__ / __ / ____')}", e["normal"]),
            Paragraph("Ciudad y fecha: ______________________", e["normal"]),
        ],
    ]
    t = Table(firma_data, colWidths=[8.5*cm, 9*cm])
    t.setStyle(TableStyle([
        ("VALIGN",  (0, 0), (-1, -1), "BOTTOM"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(t)
    story.append(Spacer(1, 20))
    story.append(Paragraph(
        "Documento generado por AquaAI — Motor de Cálculo Resolución 0330/2017 (RAS 2000 solo como método histórico). "
        "Versión 3.0.",
        e["pie"]))
    return story


# ─── Portada ─────────────────────────────────────────────────────────────────

def _portada(meta, fecha: str, e) -> list:
    story = []
    story.append(Spacer(1, 2.5*cm))

    # Línea decorativa superior
    story.append(HRFlowable(width="100%", thickness=3, color=AZUL_OSCURO))
    story.append(Spacer(1, 0.5*cm))

    story.append(Paragraph("MEMORIA DE CÁLCULO", e["portada_titulo"]))
    story.append(Paragraph("Sistema de Agua Potable y Saneamiento Básico", e["portada_sub"]))
    story.append(Spacer(1, 0.5*cm))
    story.append(HRFlowable(width="100%", thickness=1, color=AZUL_MEDIO))
    story.append(Spacer(1, 1.5*cm))

    # Datos del proyecto
    portada_data = [
        ["PROYECTO",   Paragraph(_txt(meta.nombre_proyecto or "—"), e["normal"])],
        ["PRESTADOR",  Paragraph(_txt(meta.nombre_prestador or "—"), e["normal"])],
        ["MUNICIPIO",  Paragraph(_txt(meta.municipio or "—"), e["normal"])],
        ["DEPARTAMENTO", Paragraph(_txt(meta.departamento or "—"), e["normal"])],
        ["CÓDIGO DANE", Paragraph(_txt(meta.codigo_dane or "—"), e["normal"])],
        ["ELABORÓ",    Paragraph(_txt(meta.ingeniero_nombre or "—"), e["normal"])],
        ["FECHA",      fecha],
        ["VERSIÓN",    meta.version or "1.0"],
    ]

    t = Table(portada_data, colWidths=[5*cm, 12.5*cm])
    ts = TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), AZUL_OSCURO),
        ("TEXTCOLOR",  (0, 0), (0, -1), BLANCO),
        ("BACKGROUND", (1, 0), (1, -1), BLANCO),
        ("ROWBACKGROUNDS", (1, 0), (1, -1), [BLANCO, AZUL_CLARO]),
        ("FONTNAME",   (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME",   (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE",   (0, 0), (-1, -1), 10),
        ("GRID",       (0, 0), (-1, -1), 0.5, GRIS_LINEA),
        ("LEFTPADDING",(0, 0), (-1, -1), 10),
        ("RIGHTPADDING",(0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
    ])
    t.setStyle(ts)
    story.append(t)

    story.append(Spacer(1, 2*cm))
    story.append(HRFlowable(width="100%", thickness=1, color=AZUL_MEDIO))
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph(
        "Generado con AquaAI — Motor de Cálculo Resolución 0330/2017 (RAS 2000 solo como método histórico)",
        e["portada_dato"]))
    story.append(Paragraph(
        "Este documento es una memoria técnica de apoyo. "
        "Debe ser revisado y firmado por un ingeniero habilitado ante el COPNIA.",
        ParagraphStyle("aviso", fontName="Helvetica-Oblique", fontSize=8,
                       textColor=ROJO_ALERTA, alignment=TA_CENTER, spaceAfter=4)))
    story.append(PageBreak())
    return story


# ─── Función principal ────────────────────────────────────────────────────────

def generar_memoria_pdf(solicitud, ruta_salida: str) -> str:
    """Calcula los módulos de la SolicitudMemoria y escribe la memoria en PDF. Devuelve la ruta absoluta."""
    from .memoria import calcular_modulos

    resultados = calcular_modulos(solicitud.modulos)
    meta, e = solicitud.meta, _estilos()
    fecha = datetime.today().strftime("%d/%m/%Y %H:%M")
    Path(ruta_salida).parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        ruta_salida, pagesize=letter, leftMargin=1.8*cm, rightMargin=1.8*cm, topMargin=2.5*cm, bottomMargin=2.5*cm,
        title=f"Memoria de Cálculo — {meta.nombre_proyecto or 'AquaAI'}", author="AquaAI Motor de Cálculo",
        subject="Memoria técnica sistema acueducto y saneamiento — Colombia")
    story = _portada(meta, fecha, e)
    todas: list[str] = []
    for n, (titulo, req, resp) in enumerate(resultados, 1):
        bloque, avisos = _bloque_modulo(n, titulo, req, resp, e)
        story += bloque + [Spacer(1, 8)]
        todas += avisos
    if todas:
        story.append(PageBreak())
        story += _bloque_advertencias(todas, e)
    story += _bloque_firma(solicitud.ingeniero, e)

    def make_canvas(filename, **kw):
        return _HeaderFooterCanvas(filename, proyecto=meta.nombre_proyecto or "AquaAI",
                                   prestador=meta.nombre_prestador or "", fecha=fecha, **kw)

    doc.build(story, canvasmaker=make_canvas)
    return os.path.abspath(ruta_salida)
