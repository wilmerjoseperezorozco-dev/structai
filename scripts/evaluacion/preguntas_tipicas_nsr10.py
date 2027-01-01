"""84 preguntas comunes de obra y el artículo o valor de la NSR-10 que debe llegar al modelo (#1653). No llama a ningún modelo de lenguaje.

La primera mitad se escribió antes de los TEMAS de articulos_fijos.py y la segunda después: con la segunda sin tocar, la lista
no mejoró nada (33 de 42 antes y después). Hoy las dos están vistas; para medir otro buscador hay que escribir preguntas nuevas.
Uso: RAG_INDICE_LOCAL_RUTA=indice_rag.npz python scripts/evaluacion/preguntas_tipicas_nsr10.py [desde:hasta]
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packages" / "structai"))

PREGUNTAS = [  # (pregunta, patrones que deben estar todos en el contexto)
    ("¿Cuál es el recubrimiento mínimo de vigas y columnas?",[r"C\.7\.7\.1",r"40"]),
    ("recubrimiento del concreto en zapatas contra el suelo",[r"C\.7\.7\.1",r"\b75\b"]),
    ("recubrimiento mínimo de una losa",[r"C\.7\.7\.1",r"\b20\b"]),
    ("espesor mínimo de una losa maciza en una dirección",[r"C\.9\.5",r"/\s?20|20\b"]),
    ("dimensión mínima de una columna de concreto",[r"C\.21\.6\.1\.1|300 mm",r"C\.21\.3\.5\.1|250 mm"]),
    ("ancho mínimo de una viga de concreto",[r"250 mm",r"200 mm"]),
    ("separación máxima de estribos en vigas",[r"C\.11\.4\.5\.1|C\.11\.4\.5",r"d\s?/?\s?[24]|600 mm"]),
    ("separación de estribos en zona de confinamiento de vigas",[r"C\.21\.5\.3\.2",r"C\.21\.3\.4\.6|C\.21\.3\.4"]),
    ("factor phi para flexión y cortante",[r"C\.9\.3\.2",r"0[.,]90",r"0[.,]75"]),
    ("longitud de desarrollo mínima de una barra a tensión",[r"C\.12\.2",r"300 mm"]),
    ("longitud mínima de traslapo a tensión",[r"C\.12\.15",r"300 mm|1[.,]3"]),
    ("fy máximo permitido para el diseño",[r"C\.9\.4",r"550"]),
    ("cuantía mínima de retracción y temperatura en losas",[r"C\.7\.12\.2\.1",r"0[.,]0018"]),
    ("separación máxima del refuerzo en losas",[r"C\.7\.6\.5|C\.7\.12\.2\.2|C\.13\.3\.2",r"450"]),
    ("espesor mínimo de un muro de concreto",[r"C\.14\.5\.3|C\.14\.6\.1",r"100 mm|150 mm"]),
    ("relación agua cemento máxima para concreto expuesto a cloruros",[r"C\.4\.3",r"0[.,]40"]),
    ("deriva máxima permitida",[r"A\.6\.4",r"1[.,]0\s?%|0[.,]010"]),
    ("separación mínima entre edificios vecinos",[r"A\.6\.5",r"%"]),
    ("carga viva para vivienda",[r"B\.4\.2\.1",r"1[.,]8"]),
    ("carga viva de escaleras en vivienda",[r"B\.4\.2\.1",r"3[.,]0"]),
    ("carga viva de cubierta",[r"B\.4\.2\.1",r"0[.,]50|0[.,]5\b"]),
    ("combinaciones de carga para diseño por resistencia",[r"B\.2\.4",r"1[.,]2",r"1[.,]6"]),
    ("R0 de un pórtico de concreto DMO",[r"5[.,]0"]),("R0 de un pórtico de concreto DES",[r"7[.,]0"]),
    ("coeficiente de importancia de un hospital",[r"A\.2\.5",r"1[.,]50"]),
    ("número mínimo de sondeos para un edificio",[r"H\.3\.2",r"sondeos"]),
    ("factor de seguridad para capacidad portante",[r"H\.4\.7|H\.2\.4",r"3[.,]0"]),
    ("asentamiento diferencial máximo permitido",[r"H\.4\.9",r"/\s?1000|/\s?500|/\s?300"]),
    ("espesor mínimo de muros en casas de mampostería confinada",[r"E\.3\.5",r"\b110\b"]),
    ("área mínima de una columna de confinamiento",[r"E\.4\.3|D\.10\.5",r"20[ .]?000|200 cm"]),
    ("resistencia mínima del mortero de pega",[r"7[.,]5"]),
    ("huella y contrahuella de una escalera",[r"K\.3\.8\.3\.4",r"280"]),
    ("altura mínima de una baranda o pasamanos",[r"K\.",r"1[.,]0?\d? ?m|\b[89]00|\b90 cm|1\.00"]),
    ("espesor mínimo de una zapata",[r"C\.15\.7",r"150 mm"]),
    ("número mínimo de barras en una columna",[r"C\.10\.9\.2",r"\b4\b"]),
    ("diámetro mínimo de estribos en columnas",[r"C\.7\.10\.5",r"No\. ?3|10M"]),
    ("columna fuerte viga débil",[r"C\.21\.6\.2\.2|C\.21\.3\.6",r"1[.,]20?"]),
    ("¿desde qué área es obligatoria la supervisión técnica?",[r"2000 m|2 ?000 m"]),
    ("espaciamiento libre mínimo entre barras",[r"C\.7\.6\.1",r"25 mm"]),
    ("cuantía mínima de una zapata",[r"C\.10\.5\.4|C\.7\.12",r"0[.,]0018"]),
    ("longitud mínima del gancho estándar de 90 grados",[r"C\.7\.1",r"12\s?d?"]),
    ("tamaño máximo del agregado grueso",[r"C\.3\.3\.2",r"1/5|1/3|3/4"]),
    ("separación máxima de estribos en columnas",[r"C\.7\.10\.5\.2",r"16|48"]),
    ("cuantía mínima de una viga de concreto",[r"C\.10\.5\.1",r"1\.4"]),
    ("cuantía máxima de una columna",[r"C\.10\.9\.1",r"0[.,]04"]),
    ("cuantía mínima de un muro de concreto",[r"C\.14\.3",r"0[.,]0012|0[.,]0020"]),
    ("cuantía mínima de una losa maciza",[r"C\.7\.12\.2\.1|C\.13\.3\.1|C\.10\.5\.4",r"0[.,]0018"]),
    ("altura mínima de una viga para no calcular deflexiones",[r"C\.9\.5",r"/\s?16|/\s?18\.?5|/\s?21|16\b"]),
    ("deflexión máxima permitida en losas y vigas",[r"C\.9\.5",r"/\s?180|/\s?360|/\s?480|360"]),
    ("espesor mínimo de losa sin vigas interiores",[r"C\.9\.5\.3\.2",r"/\s?33|125|/\s?30"]),
    ("módulo de elasticidad del concreto",[r"C\.8\.5\.1",r"4\s?700|0[.,]043"]),
    ("resistencia al cortante del concreto en vigas",[r"C\.11\.2",r"0[.,]17"]),
    ("refuerzo mínimo a cortante",[r"C\.11\.4\.6",r"0[.,]062|0[.,]35"]),
    ("cortante por punzonamiento en losas y zapatas",[r"C\.11\.11",r"0[.,]33"]),
    ("longitud de desarrollo del gancho",[r"C\.12\.5",r"0[.,]24|150 mm"]),
    ("longitud de desarrollo a compresión",[r"C\.12\.3",r"200 mm|0[.,]24"]),
    ("empalme de barras en columnas",[r"C\.12\.1[67]",r"300 mm|traslapo"]),
    ("diámetro de doblado mínimo de barras",[r"C\.7\.2",r"6\s?d|tabla|Tabla"]),
    ("recubrimiento de concreto expuesto a la intemperie",[r"C\.7\.7\.1",r"\b50\b"]),
    ("tiempo mínimo de curado del concreto",[r"C\.5\.11",r"7 días|siete"]),
    ("cuántos cilindros hay que tomar por vaciado",[r"C\.5\.6\.2",r"40 m|200 m|una vez"]),
    ("aceptación de la resistencia del concreto",[r"C\.5\.6\.3\.3",r"3[.,]5"]),
    ("tamaño máximo de tuberías embebidas en columnas",[r"C\.6\.3",r"4\s?(?:%|por ciento)"]),
    ("asentamiento máximo permitido de una edificación",[r"H\.4\.9",r"300 mm|150 mm|1000"]),
    ("profundidad de los sondeos",[r"H\.3\.2",r"6 m|15 m"]),
    ("cuándo es obligatorio el estudio geotécnico",[r"H\.",r"definitivo|obligatori"]),
    ("factor de seguridad al volcamiento de un muro de contención",[r"H\.",r"volc",r"1[.,]5|2[.,]0|3[.,]0"]),
    ("factor de seguridad de taludes",[r"H\.",r"talud",r"1[.,][0-9]"]),
    ("coeficiente de sitio Fa para suelo E",[r"A\.2\.4",r"Fa",r"2[.,]5"]),
    ("período fundamental aproximado de una edificación",[r"A\.4\.2",r"0[.,]047"]),
    ("irregularidad torsional en planta",[r"A\.3",r"1[.,]2"]),
    ("ancho mínimo de viga en pórtico DMO",[r"C\.21\.3\.4",r"200 mm"]),
    ("carga viva para oficinas",[r"B\.4\.2\.1",r"Oficinas: 2[.,]0"]),
    ("carga viva para parqueaderos",[r"B\.4\.2\.1",r"2[.,]5"]),
    ("carga de granizo",[r"B\.4\.8|granizo",r"1[.,]0|2000|2 000"]),
    ("peso del concreto reforzado para carga muerta",[r"B\.3",r"2400|2 ?400|24"]),
    ("viento mínimo de diseño",[r"B\.6\.1\.3",r"0[.,]40"]),
    ("resistencia mínima del concreto en casas de uno y dos pisos",[r"17[.,]5"]),
    ("longitud mínima de muros en casas de uno y dos pisos",[r"E\.3\.6",r"Mo"]),
    ("dimensiones mínimas de vigas de amarre en mampostería confinada",[r"E\.4\.4|D\.10\.6",r"100 mm|20 ?000|\bárea\b"]),
    ("ancho mínimo de puertas de salida",[r"K\.3",r"m\b"]),
    ("resistencia al fuego de columnas y vigas",[r"J\.3",r"hora"]),
    ("esbeltez máxima de una columna de acero",[r"F\.2\.5",r"200"]),
    ("separación mínima entre pernos",[r"F\.2\.10\.3|F\.4\.5\.3",r"2[.,]67|\b3\b"]),
]


def faltan(texto, patrones):
    return [p for p in patrones if not re.search(p, texto)]


def main(desde=0, hasta=None):
    import rag_multi_norma as r
    bien = 0
    grupo = PREGUNTAS[desde:hasta]
    for pregunta, patrones in grupo:
        motor = r.route_motor(pregunta)
        chunks = r._buscar_en_motor_y_normas(pregunta, motor if motor and motor != "apu_precios" else "normativa_general", 10)
        falta = faltan(" ".join(" ".join(f"{c.seccion or ''} {c.contenido}" for c in chunks).split()), patrones)
        bien += not falta
        if falta:
            print("FALTA", pregunta, falta, [(c.seccion or "")[:16] for c in chunks], flush=True)
    print(f"{bien} de {len(grupo)}")


if __name__ == "__main__":
    main(*(int(x) if x else None for x in (sys.argv[1] if len(sys.argv) > 1 else "0:").split(":")))
