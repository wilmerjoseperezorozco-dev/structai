"""
Ficha territorial de un sitio de Colombia y pre-diseño de la exploración geotécnica (#273).

Dada una coordenada (por ejemplo, el GPS del celular) o un código DIVIPOLA, encadena datos que StructAI ya tiene:

  1. Coordenada → municipio: consulta de la celda de 0,01° al MapServer del SGC «Municipios_Amenaza_NR10»
     (devuelve código DIVIPOLA, Aa, Av y zona). Verificado en vivo el 2026-11-18 con un punto de Bogotá → 11001.
  2. Cruce por código DIVIPOLA en Supabase (1.088 municipios coinciden en las cuatro tablas):
       nsr10_apendice_a4_municipios   Aa, Av, Ae, Ad oficiales (NSR-10 Apéndice A-4)
       igac_suelos_ufh                textura, drenaje e inundabilidad por área (agronómico: primer metro y medio)
       ungrd_emergencias              eventos 2019–2024 y daños (viviendas, vías, puentes)
       sisben_vulnerabilidad_...      porcentaje de viviendas con material vulnerable
  3. Proximidad: estación IDEAM de caudal más cercana y movimientos en masa del SGC (SIMMA) a 15 km.
  4. Microzonificación (Bogotá, Cali, Pereira): las zonas del municipio, sin decir cuál es la del predio ni qué cimentación
     lleva (#1132): eso requiere los polígonos, que no están cargados, y el estudio de suelos.

Salida orientativa: NO reemplaza el estudio geotécnico (NSR-10 Título H). Sin sondeo no hay N ni Su.

Privacidad (Ley 1581): la coordenada se redondea a 0,01° (~1 km) antes de cualquier consulta externa y no se registra
en logs; la ficha solo devuelve la coordenada redondeada.

Ninguna función lanza por fallas de red o de datos. `estado_fuentes` dice qué pasó con cada fuente (#1156): con_datos,
sin_registros (se consultó y no hay), fuera_de_cobertura, parcial (se cortó por tamaño), ambiguo o error. Solo las que
dieron error salen en `fuentes_no_disponibles`: «no hay registros» no es «no se pudo consultar».
"""
from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any, Callable, Optional

import httpx

log = logging.getLogger(__name__)

SGC_MUNICIPIOS_URL = (
    "http://srvags.sgc.gov.co/arcgis/rest/services/"
    "Zonas_amenaza_Sismica_NR10/Municipios_Amenaza_NR10/MapServer/0/query"
)
DECIMALES_PRIVACIDAD = 2          # 0,01° ≈ 1,1 km
# Caja de Colombia continental e insular (San Andrés ≈ −81,7°; Leticia ≈ −4,2°; Punta Gallinas ≈ 12,5°)
LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = -4.3, 13.6, -82.0, -66.8
RADIO_IDEAM_GRADOS = 0.5
_PAGINA = 1000
_MAX_FILAS_IGAC = 10_000
CON_DATOS, SIN_REGISTROS, FUERA_DE_COBERTURA = "con_datos", "sin_registros", "fuera_de_cobertura"
PARCIAL, AMBIGUO, ERROR = "parcial", "ambiguo", "error"

CIUDADES_MICROZONIFICACION = {"11001": "Bogotá, D.C.", "76001": "Santiago de Cali", "66001": "Pereira"}

EVENTOS_HIDRICOS = {"INUNDACION", "CRECIENTE SUBITA", "AVENIDA TORRENCIAL"}
DRENAJE_DEFICIENTE = {"Imperfecto", "Pobre", "Muy pobre"}
INUNDACION_PROLONGADA = {"Largas", "Muy largas"}
DANOS_UNGRD = ("viviendas_destruidas", "viviendas_averiadas", "vias_averiadas", "puentes_vehiculares",
               "puentes_peatonales")


# ── 1. coordenada → municipio ─────────────────────────────────────────────────────────────────────────────────────

def redondear(lat: float, lon: float) -> tuple[float, float]:
    """Valida que la coordenada esté en Colombia y la redondea a 0,01° (privacidad)."""
    for nombre, v in (("lat", lat), ("lon", lon)):
        if not (isinstance(v, (int, float)) and math.isfinite(v)):
            raise ValueError(f"{nombre} debe ser un número finito")
    if not (LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX):
        raise ValueError("La coordenada está fuera de Colombia")
    return round(lat, DECIMALES_PRIVACIDAD), round(lon, DECIMALES_PRIVACIDAD)


def municipios_en_celda(lat: float, lon: float, *, http_get: Callable = httpx.get) -> Optional[list[dict]]:
    """Todos los municipios que toca la celda de 0,01° de la coordenada redondeada. `None` si el servicio falla; `[]` si no hay.

    Se consulta la celda y no el punto (#1102): el redondeo mueve el predio hasta 0,005° por eje y cerca de un límite
    el punto redondeado puede caer en el municipio vecino. Si la celda toca varios, escoge el usuario.
    """
    m = 0.5 * 10 ** -DECIMALES_PRIVACIDAD
    try:
        r = http_get(SGC_MUNICIPIOS_URL, params={
            "geometry": f"{lon - m:.3f},{lat - m:.3f},{lon + m:.3f},{lat + m:.3f}", "geometryType": "esriGeometryEnvelope",
            "inSR": "4326", "spatialRel": "esriSpatialRelIntersects", "returnGeometry": "false", "f": "json",
            "outFields": "NOMBRE_MUNICIPIO,NOMBRE_DEPARTAMENTO,CÓDIGO_MUNICIPIO,AA,AV,ZONA_AMENAZA_SÍSMICA,LATITUD,LONGITUD",
        }, timeout=8.0)
        r.raise_for_status()
        datos = r.json()
        if "error" in datos:
            raise ValueError("el servicio respondió con error")
        hallados: dict[str, dict] = {}
        for f in datos.get("features") or []:
            a = f.get("attributes", {})
            codigo = str(a.get("CÓDIGO_MUNICIPIO") or "").strip().zfill(5)
            if not codigo.strip("0") or codigo in hallados:
                continue
            hallados[codigo] = {
                "codigo_municipio": codigo, "municipio": a.get("NOMBRE_MUNICIPIO"),
                "departamento": a.get("NOMBRE_DEPARTAMENTO"), "aa_sgc": a.get("AA"), "av_sgc": a.get("AV"),
                "zona_amenaza_sgc": a.get("ZONA_AMENAZA_SÍSMICA"),
                "centroide": ({"lat": a["LATITUD"], "lon": a["LONGITUD"]}
                              if a.get("LATITUD") is not None and a.get("LONGITUD") is not None else None)}
        return [hallados[c] for c in sorted(hallados)]
    except Exception as e:  # noqa: BLE001 -- contrato: nunca lanza
        log.warning("SGC municipios: servicio no disponible (%s)", type(e).__name__)
        return None


# ── 2. cruces por DIVIPOLA ────────────────────────────────────────────────────────────────────────────────────────

def _filas(sb, tabla: str, columnas: str, campo: str, valor: str, maximo: int = _MAX_FILAS_IGAC) -> list[dict]:
    """Lectura paginada (PostgREST trunca a 1.000 filas sin avisar; ver test_sgc_amenaza_sismica_paginacion.py)."""
    out: list[dict] = []
    while len(out) < maximo:
        lote = (sb.table(tabla).select(columnas).eq(campo, valor)
                .range(len(out), len(out) + _PAGINA - 1).execute().data or [])
        out.extend(lote)
        if len(lote) < _PAGINA:
            break
    return out


def sismo_nsr10(sb, codigo: str) -> Optional[dict]:
    f = _filas(sb, "nsr10_apendice_a4_municipios", "codigo,municipio,departamento,aa,av,ae,ad,zona", "codigo", codigo, 1)
    return f[0] if f else None


def suelos_igac(sb, codigo: str) -> Optional[dict]:
    filas = _filas(sb, "igac_suelos_ufh", "textura,drenaje,inund,area_ha", "cod_dane_municipio", codigo)
    total = sum(float(f.get("area_ha") or 0) for f in filas)
    if not filas or total <= 0:
        return None

    def reparto(campo: str) -> dict[str, float]:
        acc: dict[str, float] = {}
        for f in filas:
            k = f.get(campo) or "Sin dato"
            acc[k] = acc.get(k, 0.0) + float(f.get("area_ha") or 0)
        return {k: round(v / total, 3) for k, v in sorted(acc.items(), key=lambda kv: -kv[1])}

    drenaje, inund = reparto("drenaje"), reparto("inund")
    return {"area_ha": round(total), "unidades": len(filas), "truncado": len(filas) >= _MAX_FILAS_IGAC, "textura": reparto("textura"), "drenaje": drenaje,
            "inundabilidad": inund,
            "fraccion_drenaje_deficiente": round(sum(v for k, v in drenaje.items() if k in DRENAJE_DEFICIENTE), 3),
            "fraccion_inundacion_prolongada": round(sum(v for k, v in inund.items() if k in INUNDACION_PROLONGADA), 3),
            "advertencia": "Levantamiento agronómico (primer metro y medio): no sirve para diseñar cimentaciones."}


def emergencias_ungrd(sb, codigo: str) -> Optional[dict]:
    filas = _filas(sb, "ungrd_emergencias", "fecha,evento," + ",".join(DANOS_UNGRD), "codigo_municipio", codigo)
    if not filas:
        return None
    por_evento: dict[str, int] = {}
    danos = {k: 0 for k in DANOS_UNGRD}
    puentes_hidricos = 0
    for f in filas:
        ev = (f.get("evento") or "SIN CLASIFICAR").strip().upper()
        por_evento[ev] = por_evento.get(ev, 0) + 1
        for k in DANOS_UNGRD:
            danos[k] += int(f.get(k) or 0)
        if ev in EVENTOS_HIDRICOS:
            puentes_hidricos += int(f.get("puentes_vehiculares") or 0)
    fechas = sorted(str(f["fecha"]) for f in filas if f.get("fecha"))
    return {"eventos": len(filas), "periodo": [fechas[0][:10], fechas[-1][:10]] if fechas else None,
            "por_evento": dict(sorted(por_evento.items(), key=lambda kv: -kv[1])), "danos": danos,
            "puentes_vehiculares_por_eventos_hidricos": puentes_hidricos}


def vulnerabilidad_sisben(sb, codigo: str) -> Optional[dict]:
    f = _filas(sb, "sisben_vulnerabilidad_vivienda_municipio",
               "n_viviendas_muestra,n_viviendas_material_vulnerable,pct_material_vulnerable,corte",
               "codigo_municipio", codigo, 1)
    return f[0] if f else None


def distancia_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def estacion_ideam_cercana(sb, lat: float, lon: float) -> Optional[dict]:
    """La estación más cercana de todas, no solo de la caja: una de la esquina (77 km) le ganaba a otra fuera de la caja a 57 km. Si la
    mejor queda más lejos que el borde, se repite con una caja que contiene ese círculo (#1101)."""
    def en_caja(dlat: float, dlon: float) -> tuple[list, bool]:
        filas = (sb.table("ideam_estaciones_caudal").select("codigo,nombre,corriente,municipio,estado,latitud,longitud")
                 .gte("latitud", lat - dlat).lte("latitud", lat + dlat).gte("longitud", lon - dlon).lte("longitud", lon + dlon)
                 .limit(_PAGINA).execute().data or [])
        return [f for f in filas if f.get("latitud") is not None and f.get("longitud") is not None], len(filas) >= _PAGINA

    def lejos(f: dict) -> float:
        return distancia_km(lat, lon, f["latitud"], f["longitud"])

    r = RADIO_IDEAM_GRADOS
    filas, truncado = en_caja(r, r)
    if not filas:
        return None
    mejor = min(filas, key=lejos)
    km_grado = math.radians(1) * 6371.0
    grados = lejos(mejor) / km_grado * 1.001
    coseno = max(math.cos(math.radians(min(abs(lat) + grados, 89.0))), 0.01)
    if grados > r * coseno:
        otras, cortada = en_caja(max(r, grados), max(r, grados / coseno))
        mejor, truncado = min([mejor, *otras], key=lejos), truncado or cortada
    return {"codigo": mejor["codigo"], "nombre": mejor["nombre"], "corriente": mejor.get("corriente"),
            "estado": mejor.get("estado"), "truncado": truncado, "distancia_km": round(distancia_km(lat, lon, mejor["latitud"],
                                                                                mejor["longitud"]), 1)}


def microzonificacion(sb, codigo: str) -> Optional[dict]:
    ciudad = CIUDADES_MICROZONIFICACION.get(codigo)
    if not ciudad:
        return None
    filas = _filas(sb, "microzonificacion_sismica_local", "zona,descripcion_zona,fa_diseno,fv_diseno,fuente",
                   "ciudad", ciudad, 200)
    return {"ciudad": ciudad,
            "nota": "Se listan todas las zonas de la ciudad. No se sabe en cuál está el predio: consúltelo en el mapa "
                    "oficial de microzonificación.",
            "zonas": [{"zona": f["zona"], "descripcion": f.get("descripcion_zona"), "fa": f.get("fa_diseno"),
                       "fv": f.get("fv_diseno")} for f in filas]}


# ── 3b. indicador hídrico (H3/H5, #273) ───────────────────────────────────────────────────────────────────────────

_INDICE_HIDRICO: Optional[dict] = None
RUTA_INDICE_HIDRICO = Path(__file__).resolve().parent / "data" / "indice_hidrico_h3.json"
PERCENTIL_HIDRICO_ALTO = 0.80


def _indice_hidrico() -> dict:
    global _INDICE_HIDRICO
    if _INDICE_HIDRICO is None:
        _INDICE_HIDRICO = json.loads(RUTA_INDICE_HIDRICO.read_text(encoding="utf-8"))
    return _INDICE_HIDRICO


def indicador_hidrico(codigo: str) -> Optional[dict]:
    """Índice de riesgo hídrico para puentes y vías (H3) del municipio, con su respaldo. None si no está en la cobertura."""
    d = _indice_hidrico()
    m = d["municipios"].get(codigo)
    if m is None:
        return None
    q = m["percentil"]
    nivel = "alto" if q >= PERCENTIL_HIDRICO_ALTO else ("medio" if q >= 0.5 else "bajo")
    return {**m, "nivel": nivel, "version": d["version"], "metodo": d["metodo"], "validacion": d["validacion"],
            "cobertura": d["cobertura"],
            "contexto": "En 2019-2024, el 73 % del daño estructural reportado por la UNGRD (viviendas, vías y puentes) "
                        "fue de origen hídrico y el 0,4 % sísmico (H5, #273). El Aa de la NSR-10 no ordena ese daño una vez "
                        "descontados relieve, población y reporte: el indicador hídrico complementa al sísmico, no lo "
                        "reemplaza.",
            "uso": "Priorizar inspección y estudios hidráulicos; no sirve para diseñar."}


# ── 4. pre-diseño de la exploración ───────────────────────────────────────────────────────────────────────────────

def recomendaciones(ficha: dict) -> list[dict]:
    """Qué pedir en el estudio geotécnico según los datos del sitio. Cada ítem cita el dato que lo dispara."""
    rec: list[dict] = []
    s = ficha.get("sismo_nsr10") or {}
    aa = s.get("aa")
    if isinstance(aa, (int, float)) and aa >= 0.15:
        rec.append({"tema": "sismo", "por_que": f"Aa = {aa} (NSR-10 A-4), amenaza {s.get('zona', '').lower()}",
                    "pedir": "Clasificación del perfil de suelo (NSR-10 A.2.4: Vs30 o N̄) y, si hay arenas bajo el "
                             "nivel freático, evaluación de licuación."})
    g = ficha.get("suelos_igac") or {}
    if g.get("fraccion_drenaje_deficiente", 0) >= 0.25 or g.get("fraccion_inundacion_prolongada", 0) >= 0.10:
        rec.append({"tema": "agua", "por_que": f"IGAC: {g.get('fraccion_drenaje_deficiente', 0):.0%} del área con "
                                               f"drenaje deficiente y {g.get('fraccion_inundacion_prolongada', 0):.0%} "
                                               "con inundaciones largas",
                    "pedir": "Nivel freático medido (piezómetro o lectura estabilizada en sondeo), no supuesto."})
    u = ficha.get("emergencias_ungrd") or {}
    if u.get("puentes_vehiculares_por_eventos_hidricos", 0) > 0:
        rec.append({"tema": "socavacion",
                    "por_que": f"UNGRD: {u['puentes_vehiculares_por_eventos_hidricos']} puentes vehiculares averiados "
                               "por inundación o creciente en el municipio",
                    "pedir": "Si la obra es un puente o está junto a un cauce: estudio hidráulico y de socavación local "
                             "(CCP-14 Sección 2)."})
    h = ficha.get("indicador_hidrico") or {}
    if h.get("nivel") == "alto":
        rec.append({"tema": "hidrico",
                    "por_que": f"Indicador hídrico en el percentil {h['percentil']:.0%} de {h['cobertura']} (H3: AUC 0,75 "
                               "para puentes averiados)",
                    "pedir": "Estudio hidrológico e hidráulico del sitio (crecientes, drenaje, socavación si hay cauce) "
                             "antes de definir cimentación y cota de implantación."})
    m = ficha.get("movimientos_masa") or {}
    if m.get("total", 0) > 0:
        rec.append({"tema": "ladera", "por_que": f"SGC SIMMA: {m['total']} movimientos en masa a {m.get('radio_km')} km",
                    "pedir": "Evaluación de estabilidad de ladera si el sitio tiene pendiente (NSR-10 H.6)."})
    rec.append({"tema": "cimentacion_profunda",
                "por_que": "En la validación de #118, el método SPT en arena dejó el 14 % de las pruebas con capacidad "
                           "medida por debajo de la admisible",
                "pedir": "Si se proyectan pilotes: prueba de carga (ASTM D1143) o PDA. APU INVIAS 2026-1 las cotiza "
                         "entre ≈ $9 y $12,5 M por unidad (valor por verificar)."})
    return rec


# ── ficha completa ────────────────────────────────────────────────────────────────────────────────────────────────

def ficha_sitio(sb, *, lat: Optional[float] = None, lon: Optional[float] = None, codigo_municipio: Optional[str] = None,
                http_get: Callable = httpx.get, simma: Optional[Callable] = None) -> dict:
    """Ficha territorial. Con lat/lon resuelve el municipio en el SGC; con codigo_municipio va directo al cruce."""
    if (lat is None) != (lon is None):
        raise ValueError("Envíe lat y lon juntos")
    if lat is None and not codigo_municipio:
        raise ValueError("Envíe lat/lon o codigo_municipio")
    estados: dict[str, str] = {}
    punto = None
    municipio = None
    if lat is not None:
        lat_r, lon_r = redondear(lat, lon)
        punto = {"lat": lat_r, "lon": lon_r, "precision": "0,01° (~1 km), redondeada por privacidad"}
        hallados = municipios_en_celda(lat_r, lon_r, http_get=http_get)
        pedido = str(codigo_municipio).strip().zfill(5) if codigo_municipio else None
        if hallados and pedido:
            municipio = next((m for m in hallados if m["codigo_municipio"] == pedido), None)
            if municipio is None:
                raise ValueError("El municipio indicado no contiene la ubicación")
        elif hallados and len(hallados) == 1:
            municipio = hallados[0]
        estados["sgc_municipio"] = (ERROR if hallados is None else SIN_REGISTROS if not hallados
                                    else CON_DATOS if municipio else AMBIGUO)
        if municipio is None and not (hallados is None and pedido):
            candidatos = [{k: m[k] for k in ("codigo_municipio", "municipio", "departamento")} for m in hallados or []]
            return {"punto": punto, "municipio": None, "municipios_candidatos": candidatos, "estado_fuentes": estados,
                    "fuentes_no_disponibles": [k for k, v in estados.items() if v == ERROR], "recomendaciones": [],
                    "aviso": _AVISO}
        codigo_municipio = (municipio or {}).get("codigo_municipio") or codigo_municipio
    codigo = str(codigo_municipio).strip().zfill(5)
    if not (codigo.isdigit() and len(codigo) == 5):
        raise ValueError("codigo_municipio debe ser el código DIVIPOLA de 5 dígitos")

    ficha: dict[str, Any] = {"punto": punto, "municipio": municipio or {"codigo_municipio": codigo}}

    def _fuente(nombre: str, fn: Callable, *args, vacio: str = SIN_REGISTROS):
        """Consulta una fuente y anota qué pasó. `vacio`: qué significa que la función devuelva None."""
        try:
            v = fn(*args)
            estados[nombre] = vacio if v is None else PARCIAL if v.get("truncado") else CON_DATOS
        except Exception as e:  # noqa: BLE001 -- contrato: una fuente caída no tumba la ficha
            log.warning("sitio: fuente %s no disponible (%s)", nombre, type(e).__name__)
            v, estados[nombre] = None, ERROR
        ficha[nombre] = v

    _fuente("sismo_nsr10", sismo_nsr10, sb, codigo)
    if municipio is None and ficha["sismo_nsr10"]:
        ficha["municipio"] = {"codigo_municipio": codigo, "municipio": ficha["sismo_nsr10"].get("municipio"),
                              "departamento": ficha["sismo_nsr10"].get("departamento")}
    _fuente("suelos_igac", suelos_igac, sb, codigo)
    _fuente("emergencias_ungrd", emergencias_ungrd, sb, codigo)
    _fuente("vulnerabilidad_sisben", vulnerabilidad_sisben, sb, codigo)
    _fuente("microzonificacion", microzonificacion, sb, codigo, vacio=FUERA_DE_COBERTURA)
    _fuente("indicador_hidrico", indicador_hidrico, codigo, vacio=FUERA_DE_COBERTURA)
    if estados["indicador_hidrico"] == FUERA_DE_COBERTURA:
        ficha["indicador_hidrico"] = {"nivel": "sin_dato", "cobertura": _indice_hidrico()["cobertura"]}
    ref = punto or (municipio or {}).get("centroide")
    if ref:
        _fuente("estacion_ideam_cercana", estacion_ideam_cercana, sb, ref["lat"], ref["lon"])
        if simma is None:
            import sgc_movimientos_masa
            simma = sgc_movimientos_masa.consultar_movimientos_cercanos
        _fuente("movimientos_masa", simma, ref["lat"], ref["lon"], vacio=ERROR)   # esa consulta devuelve None solo si falla
    ficha["estado_fuentes"] = estados
    ficha["fuentes_no_disponibles"] = [k for k, v in estados.items() if v == ERROR]
    ficha["recomendaciones"] = recomendaciones(ficha)
    ficha["aviso"] = _AVISO
    return ficha


_AVISO = ("Ficha orientativa a partir de datos públicos (SGC, NSR-10 A-4, IGAC, UNGRD, Sisbén, IDEAM) y del indicador "
          "hídrico de StructAI (#273). No reemplaza el "
          "estudio geotécnico exigido por la NSR-10 Título H; sirve para planear qué exploración pedir.")
