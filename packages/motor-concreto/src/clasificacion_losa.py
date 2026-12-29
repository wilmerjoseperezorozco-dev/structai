"""¿La losa trabaja en una o en dos direcciones? NSR-10 C.13.1.6, dicho de forma explícita (refs #1591).

La relación de luces NO basta: C.13.1.6 tiene tres condiciones y cualquiera de ellas la vuelve de una dirección. Un panel cuadrado
con dos bordes libres, o con viguetas, trabaja en una dirección aunque su relación sea 1. Se evalúan las tres, se dice cuál manda,
cómo se reparte el área a cada apoyo y con qué cálculo seguir. Lo que la norma no clasifica (dos bordes vecinos apoyados, tres
bordes) se dice y no se inventa.
"""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import Field, model_validator

from . import losas_comunes as lc
from . import schemas_salida as sal

RELACION_LIMITE = 2.0                  # C.13.1.6.2: mayor que 2
BANDA_LIMITE = 0.10                    # aviso de caso límite: ±10 % alrededor de 2 (criterio del motor, no de la norma)
Apoyo = Literal["viga", "muro", "libre", "solo_columnas"]


class SolicitudClasificacionLosa(lc.Entrada):
    luz_x_m: float = Field(..., ge=0.5, le=30, description="Entre ejes de apoyos, en x")
    luz_y_m: float = Field(..., ge=0.5, le=30, description="Entre ejes de apoyos, en y")
    ancho_apoyos_mm: float = Field(300, ge=0, le=1500, description="Ancho de vigas o muros, para pasar a luz libre")
    sistema: Literal["maciza", "nervada_una_direccion", "reticular", "colaborante"]
    nervios_paralelos_a: Optional[Literal["x", "y"]] = Field(None, description="Obligatorio en nervada de una dirección y en colaborante; "
                                                                               "en las demás no aplica")
    borde_izquierdo: Apoyo = Field(..., description="Borde en x = 0. libre: sin apoyo; solo_columnas: columnas en las esquinas, sin viga")
    borde_derecho: Apoyo
    borde_inferior: Apoyo = Field(..., description="Borde en y = 0")
    borde_superior: Apoyo
    carga_mayorada_kn_m2: float = Field(..., gt=0, le=200)

    @model_validator(mode="after")
    def _nervios(self):
        dirigida = self.sistema in ("nervada_una_direccion", "colaborante")
        if dirigida != (self.nervios_paralelos_a is not None):
            raise ValueError("nervios_paralelos_a es obligatorio en nervada_una_direccion y colaborante, y no va en maciza ni reticular.")
        if min(self.luz_x_m, self.luz_y_m) <= self.ancho_apoyos_mm / 1000:
            raise ValueError("La luz entre ejes debe ser mayor que el ancho de los apoyos.")
        return self


class ReglaEvaluada(sal._Valor):
    norma: str
    pregunta: str
    cumple: bool = Field(description="Si se cumple, la losa es de una dirección por esta regla")
    explicacion: str


class AreaApoyo(sal._Valor):
    apoyo: str
    forma: Literal["rectangulo", "triangulo", "trapecio", "cuarto_de_panel", "minimo_45_grados"]
    area_m2: float
    carga_total_kn: float
    carga_media_kn_m: Optional[float] = Field(None, description="Carga total entre la longitud del apoyo; nulo en columnas")


class ValorClasificacionLosa(sal._Valor):
    trabaja_en: Literal["una_direccion", "dos_direcciones", "voladizo", "no_clasificable"]
    direccion_principal: Optional[Literal["x", "y"]] = Field(None, description="Hacia dónde va la carga (y el refuerzo principal); nulo en dos "
                                                                               "direcciones y si no se clasifica")
    conclusion: str
    relacion_luces: float = Field(description="Luz larga entre corta, con luces libres")
    reglas: List[ReglaEvaluada]
    fraccion_por_luz_corta: Optional[float] = Field(None, description="Parte de la carga que iría por la luz corta con los cuatro bordes "
                                                                      "apoyados y sin continuidad: b⁴/(a⁴ + b⁴)")
    areas: List[AreaApoyo]
    refuerzo_que_no_se_puede_omitir: List[str]
    calculo_siguiente: Optional[str] = Field(None, description="Ruta de StructAI con la que se sigue; nulo si ninguna la cubre")


class ResultadoClasificacionLosa(sal.ResultadoMotor):
    valor: ValorClasificacionLosa


def _area(nombre, forma, area, q, largo) -> AreaApoyo:
    return AreaApoyo(apoyo=nombre, forma=forma, area_m2=area, carga_total_kn=q * area, carga_media_kn_m=None if largo is None else q * area / largo)


def clasificar_losa(s: SolicitudClasificacionLosa) -> ResultadoClasificacionLosa:
    lx, ly, q = s.luz_x_m, s.luz_y_m, s.carga_mayorada_kn_m2
    b = s.ancho_apoyos_mm / 1000
    bordes = {"izquierdo": s.borde_izquierdo, "derecho": s.borde_derecho, "inferior": s.borde_inferior, "superior": s.borde_superior}
    firme = {k: v in ("viga", "muro") for k, v in bordes.items()}
    # Luz libre: solo descuenta apoyo donde lo hay (medio ancho por borde)
    nx = lx - b / 2 * (firme["izquierdo"] + firme["derecho"])
    ny = ly - b / 2 * (firme["inferior"] + firme["superior"])
    r, r_ejes = max(nx, ny) / min(nx, ny), max(lx, ly) / min(lx, ly)
    corta = "x" if nx <= ny else "y"
    px, py = firme["izquierdo"] and firme["derecho"], firme["inferior"] and firme["superior"]
    n_f, n_lib = sum(firme.values()), sum(v == "libre" for v in bordes.values())
    dirigida = s.nervios_paralelos_a is not None
    opuestos = n_f == 2 and n_lib == 2 and (px or py)
    r1 = ReglaEvaluada(norma="C.13.1.6.1", pregunta="¿Tiene dos bordes libres y vigas o muros en los otros dos, opuestos?", cumple=opuestos,
                       explicacion=("Sí: la carga solo puede ir hacia los dos bordes apoyados, sin importar la relación de luces." if opuestos
                                    else f"No: hay {n_f} bordes con viga o muro y {n_lib} libres."))
    larga = n_f == 4 and r > RELACION_LIMITE + 1e-9
    r2 = ReglaEvaluada(norma="C.13.1.6.2", pregunta="¿Está apoyada en los cuatro lados y la luz larga es más de 2 veces la corta?", cumple=larga,
                       explicacion=(f"Relación {r:.2f}." if n_f == 4 else f"No aplica: solo {n_f} de los cuatro lados tienen viga o muro.")
                       + ("" if n_f != 4 else " Supera 2: casi toda la carga va por la luz corta." if larga else
                          " No supera 2: las dos direcciones cargan."))
    r3 = ReglaEvaluada(norma="C.13.1.6.3", pregunta="¿Es nervada con los nervios principalmente en una dirección?", cumple=dirigida,
                       explicacion=(f"Sí: nervios paralelos a {s.nervios_paralelos_a}; llevan la carga en esa dirección aunque el panel sea cuadrado."
                                    + (" La norma no nombra la lámina colaborante: se asimila a una nervada (HIPÓTESIS) y F.4.7 la calcula por "
                                       "franjas en un sentido." if s.sistema == "colaborante" else "")
                                    if dirigida else "No: maciza o con nervios en los dos sentidos."))
    area = lx * ly
    frac = None
    dirp: Optional[str] = None
    areas: List[AreaApoyo] = []
    refuerzo: List[str] = []
    avisos: List[str] = []
    siguiente = None
    columnas = sum(v == "solo_columnas" for v in bordes.values())
    una = {"maciza": "/concreto/losa-una-direccion", "reticular": None, "nervada_una_direccion": "/concreto/losa-nervada",
           "colaborante": "/concreto/losa-colaborante"}[s.sistema]

    def par(d):
        return ("izquierdo", "derecho") if d == "x" else ("inferior", "superior")

    if columnas == 4 and not dirigida:
        if r_ejes <= RELACION_LIMITE + 1e-9:
            tipo, concl = "dos_direcciones", ("Placa sobre columnas sin vigas: trabaja en DOS direcciones y toda la carga pasa por cada una "
                                              "(no se reparte entre x e y).")
            siguiente = "/concreto/losa-dos-direcciones" if s.sistema == "maciza" else None
        else:
            tipo, concl = "no_clasificable", (f"Placa sobre columnas con relación {r_ejes:.2f} > 2: queda fuera del método directo (C.13.6.1.2) y "
                                              "C.13.1.6.2 exige apoyo en los cuatro lados. Use pórtico equivalente o elementos finitos.")
        areas = [_area("cada una de las 4 columnas", "cuarto_de_panel", area / 4, q, None)]
        refuerzo = ["Dos barras inferiores continuas por la columna en cada dirección, por integridad (C.13.3.8.5).",
                    "Punzonamiento en cada columna (C.11.11)."]
        avisos.append("Un sistema losa-columna no se permite como sistema sísmico en amenaza alta y tiene altura limitada en las demás (Tabla A.3-3).")
        if s.sistema == "reticular":
            avisos.append("Reticular sobre columnas: exige capiteles o zonas macizas de al menos 1/6 de la luz (C.13.1.5). StructAI todavía no lo calcula.")
    elif columnas:
        tipo, concl = "no_clasificable", ("Unos bordes tienen viga o muro y otros solo columnas: la norma no lo clasifica. Use pórtico equivalente "
                                          "(C.13.7) o elementos finitos.")
    elif dirigida or opuestos or larga or n_f == 1:
        if dirigida:
            dirp = s.nervios_paralelos_a
        elif opuestos:
            dirp = "x" if px else "y"
        elif larga:
            dirp = corta
        else:
            dirp = "x" if firme["izquierdo"] or firme["derecho"] else "y"
        e1, e2 = par(dirp)
        L, B = (lx, ly) if dirp == "x" else (ly, lx)
        n_ext = firme[e1] + firme[e2]
        if n_ext == 0:
            tipo, dirp, concl = "no_clasificable", None, ("Los nervios no llegan a ningún apoyo: así la losa no se sostiene. Gire los nervios o "
                                                          "agregue vigas en sus extremos.")
        elif n_ext == 1:
            tipo = "voladizo"
            concl = f"Voladizo en la dirección {dirp}: todo el momento es negativo y el acero principal va ARRIBA."
            areas = [_area(f"borde {e1 if firme[e1] else e2}", "rectangulo", area, q, B)]
            refuerzo = ["Acero superior anclado con su longitud de desarrollo dentro del vano vecino o del apoyo (C.12.12).",
                        "Refuerzo de repartición perpendicular (C.7.12)."]
            siguiente = None if una is None or s.sistema == "colaborante" else una
            avisos.append("La ruta sugerida calcula el voladizo junto con el vano que lo equilibra." if siguiente else
                          "StructAI no calcula este voladizo suelto; en lámina colaborante la lámina no cuenta en compresión (F.4.7).")
        else:
            tipo = "una_direccion"
            causa = ("los nervios van en ese sentido" if dirigida else "los otros dos bordes son libres" if opuestos else
                     f"la relación de luces es {r:.2f}, mayor que 2")
            concl = f"Trabaja en UNA dirección, paralela a {dirp}, porque {causa}."
            areas = [_area(f"borde {e}", "rectangulo", area / 2, q, B) for e in (e1, e2)]
            refuerzo = [f"Principal paralelo a {dirp}.", "Retracción y temperatura perpendicular al principal: es obligatorio (C.7.12)."]
            otros = [e for e in bordes if e not in (e1, e2) and firme[e]]
            if larga and not dirigida:
                refuerzo += ["Negativo paralelo a la luz larga, como si m = 0,5 (C.13.9.3)."]
                areas += [_area(f"borde {e}", "minimo_45_grados", L * L / 4, q, L) for e in otros]
                avisos.append("Las vigas cortas también reciben losa: no las diseñe solo con su peso. Se muestra el mínimo de C.13.9.10.1 "
                              "(triángulo a 45°), que se suma aparte del reparto principal, del lado seguro.")
            elif otros:
                avisos.append("Los apoyos paralelos a la dirección de carga no reciben carga de la losa en este modelo, pero la losa vecina a ellos "
                              "sí se apoya algo: ponga acero superior.")
            if otros:
                refuerzo.append("Superior sobre las vigas paralelas a la dirección principal, cada 5 espesores o 450 mm como máximo (C.8.12.5).")
            siguiente = una
            if una is None:
                avisos.append("Un reticular que por sus apoyos carga en una dirección no aprovecha los nervios cruzados; diséñelo como nervada en una "
                              "dirección.")
            if n_f == 4 and dirigida and dirp != corta:
                avisos.append("Los nervios van por la luz LARGA: lo habitual es ponerlos en la corta, con menos altura y menos flecha.")
            if opuestos and dirp != corta:
                avisos.append(f"Ojo: carga por la luz LARGA ({L:.2f} m), porque en la corta los bordes están libres. Diseñarla por la luz corta "
                              "sería inseguro.")
    elif n_f == 4:
        tipo = "dos_direcciones"
        concl = f"Trabaja en DOS direcciones: apoyada en los cuatro lados y relación de luces {r:.2f}, no mayor que 2."
        a_, b_ = min(lx, ly), max(lx, ly)
        cortos, largos = (par("y"), par("x")) if lx <= ly else (par("x"), par("y"))      # bordes que miden la luz corta y la larga
        areas = ([_area(f"borde {e}", "triangulo", a_ * a_ / 4, q, a_) for e in cortos]
                 + [_area(f"borde {e}", "trapecio", a_ * (2 * b_ - a_) / 4, q, b_) for e in largos])
        refuerzo = ["Principal en las DOS direcciones; el de la luz corta va por fuera.",
                    "Esquinas exteriores: acero arriba y abajo en 1/5 de la luz larga (C.13.3.6)."]
        siguiente = "/concreto/losa-sobre-vigas"
    else:
        tipo = "no_clasificable"
        concl = (f"Con {n_f} bordes apoyados en esta disposición la norma no la clasifica: no es de una dirección ni tiene los cuatro apoyos. "
                 "C.13.1.7 pide un análisis (líneas de rotura o elementos finitos).")
        avisos.append("Repartir el área a 45° aquí sería inventar: no se dan áreas aferentes.")
    if n_f == 4 and not dirigida:
        c, g = min(nx, ny), max(nx, ny)
        frac = g ** 4 / (c ** 4 + g ** 4)
        if abs(r / RELACION_LIMITE - 1) <= BANDA_LIMITE or (r > RELACION_LIMITE) != (r_ejes > RELACION_LIMITE):
            avisos.append(f"Caso límite: la relación es {r:.2f} con luces libres y {r_ejes:.2f} entre ejes. El comportamiento no salta en 2: "
                          "revise las dos hipótesis y use la más desfavorable.")
    valor = ValorClasificacionLosa(trabaja_en=tipo, direccion_principal=dirp, conclusion=concl, relacion_luces=r, reglas=[r1, r2, r3],
                                   fraccion_por_luz_corta=frac, areas=areas, refuerzo_que_no_se_puede_omitir=refuerzo,
                                   calculo_siguiente=siguiente)
    return ResultadoClasificacionLosa(
        valor=valor, unidad_si="m, m², kN, kN/m",
        ecuacion="C.13.1.6; una dirección: A = L·B/2; dos direcciones a 45°: a²/4 y a(2b − a)/4; luz corta: b⁴/(a⁴ + b⁴)",
        referencia_normativa="NSR-10 C.13.1.5, C.13.1.6, C.13.6.1.2, C.13.9.3 y C.13.9.10",
        supuestos=["Panel rectangular con carga uniforme y sin aberturas grandes; con ellas, use /concreto/losa-placa.",
                   "La relación usa luces libres; C.13.1.6.2 no dice cuál tomar.",
                   "Un borde con viga cuenta como apoyado si la viga es bastante más rígida que la losa: compruébelo con αf (C.13.9.1.1).",
                   "Las áreas son de este panel; sume las del panel vecino en cada viga.", lc.FIRMA],
        en_borde_dominio=tipo == "no_clasificable", advertencias=avisos)
