# Criterios de obra (#528)

Fuente: Wilmer, ingeniero civil, costa Caribe, 2026-12-27. Es la experiencia de una persona. No es norma ni medición: los avisos no
descartan diseños ni cambian `cumple`.

## Qué entró en el código

| Criterio | Dónde | Efecto |
|---|---|---|
| En 5 pisos o menos, columnas de más de 55×55 o vigas de más de 60 cm (luces ≤ 8 m) no son usuales | `constructibilidad.tamano_poco_usual` | Aviso: estudiar muros estructurales |
| Con menos de 70 mm libres entre barras, la aguja de 1½" a 2" no entra | `constructibilidad.congestion` | Aviso de hormigueros |
| Misma sección hasta 5 pisos; con más, cambio cada 3 o 4 | `max_columnas_distintas` sin declarar | **Cambia el valor por defecto** del diseño por pisos; se puede declarar otro |
| Casetón: el volumen descuenta concreto; el cobro depende de cómo se consigue | `aligerante.py`, `/apu/losa-aligerada` | Icopor entero en una losa; madera, compra / usos; plástico, alquiler dentro de equipo |
| Desperdicio: concreto premezclado 3–4 % u 7–8 % en obra; acero 2–3 % de planta u 8–12 % cortado en obra | `concreto_origen`, `acero_origen` | El 3 % que ya se usaba queda igual; 7,5 % y 10 % si se declara obra |

## Contraste 1: precio de columnas grandes

Costo directo por metro de altura, columna de 3 m, f'c de 3000 psi. El modelo por ítems (`items_obra`) se calibró el 2026-12-06 solo con una
columna de 30×30. Los armados son supuestos: el precio de obra no vino con el suyo.

| Columna (miles de COP/m) | Precio de obra | Modelo actual | Modelo por ítems |
|---|---|---|---|
| 50×50, 12 #6 @100 a 12 #7 @80 (1,4–1,9 %) | 520–650 | 460–529 | 527–611 |
| 60×60, 16 #7 @100 a 16 #7 @80 (1,7 %) | 740–920 | 674–702 | 797–832 |
| 60×60, 20 #7 @100 a 20 #7 @80 (2,2 %) | 740–920 | 757–790 | 898–939 |

- El segundo precio se dio primero como 50×60; Wilmer confirmó que es de 60×60. Cuadra con el área: 0,36/0,25 = 1,44 y 520 × 1,44 = 749.
- El modelo por ítems cae dentro del rango en las dos secciones con armados corrientes. Con 20 #7 y estribos cada 80 mm se pasa 2 %.
- El modelo actual queda por debajo en 60×60 con 16 barras y en el borde bajo en 50×50.
- Cada barra intermedia lleva su tensor en las dos direcciones, como en el diseño del motor.
- El precio y la calibración vienen de la misma persona: no es validación externa. `items_obra` sigue apagado por defecto.

## Contraste 2: tamaño de sección en 5 pisos sin muros

Pórticos de 3 vanos, 5 pisos de 3 m, D = 22 y L = 8 kN/m, f'c de 4000 psi, suelos C y D, luces de 5, 6 y 7 m; rejilla de columnas de 400 a 800 mm
y vigas de 350 mm por 450 a 800 mm. Casos con alguna sección uniforme que cumple dentro del límite de obra (columna ≤ 550, viga ≤ 600):

| Municipio | Cumplen dentro del límite |
|---|---|
| Pereira (DES) | 0 de 6 |
| Medellín (DMO) | 2 de 6 |
| Barranquilla (DMI) | 5 de 6 |

En zona alta es la deriva (A.6.4) la que pide secciones grandes: el criterio de pasar a muros coincide con el cálculo. El pórtico con muros
no se calculó aquí.

## Losa aligerada: geometría y cobro

`V_concreto = espesor − V_casetón`. La placa del catálogo tiene 0,20 m³ de concreto y 0,40 m³ de casetón por m²: mide 60 cm. No sirve para
cotizar una losa de 20 o 25 cm; para esa se declara su propia geometría.

| Material | Cobro por m² con 0,40 m³ | Precio unitario de la placa |
|---|---|---|
| Icopor, un uso | 0,40 × 1,05 × 111.300 = 46.746 | 455.237 |
| Guadua, 4 usos | 56.500 / 4 = 14.125 | 415.113 |
| Tríplex, 6 usos | 112.500 / 6 × 1,10 = 20.625 | 423.108 |
| Plástico | Alquiler declarado, en equipo | Sin tarifa en el catálogo |

Precios de compra de la madera, costa Caribe (Wilmer, 2026-12-27): tríplex 95.000–130.000 y guadua 48.000–65.000 COP por m² de losa. El precio
del icopor (111.300 COP/m³) es de un bloque de un solo uso y no sirve para la madera. El alquiler del plástico suele ir de 9.500 a 15.000 COP por
m² y vaciado: fuera de ese rango se avisa, y sin tarifa no se calcula.

## Precios del catálogo: fuente, fecha y sesgo de 2018

Muchos precios venían de 2018 multiplicados por 1,82. En promedio acierta (19 insumos, sesgo de 3 %; ver
`scripts/precios/actualizacion_2018/RESULTADOS_ACTUALIZACION_2018.md`), pero no sirve igual para cada insumo: con la malla daba 235.000 COP y en 2026 vale unos
184.000; con el desencofrante daba 498.000 y vale unos 162.000. Desde el 2026-12-27 cada precio se compara con fuentes de 2026
(`packages/motor-apu/data/precios_fuentes.json`) y solo cambia si queda fuera de su rango. Los que no tienen fuente están en la lista `pendientes`,
y una prueba impide que crezca. Los jornales salen del salario mínimo de 2027 (Decreto 1985 de 2026) por los múltiplos de INVIAS 2026-1:
1,05 el ayudante, 1,70 el oficial y 2,50 el maestro. El concreto no se cambió: 504.700 COP/m³ cae dentro del precio de obra de la costa.

## Parejas críticas: lo que da el plano y lo que se paga

`POST /apu/parejas-criticas` recibe por separado la cantidad del plano y la forma de cobro, y devuelve cuánto se dejaría de presupuestar.
Es costo directo, sin AIU ni IVA. Las tarifas las declara quien consulta.

| Pareja | Regla |
|---|---|
| Formaleta | Tablero por m² de contacto y uso; soporte por m² de planta y mes, según los días hasta descimbrar (losas: 14 a 21) |
| Excavación | Transporte = volumen en banco × (1 + expansión); usual 20 a 35 % |
| Acero | Peso real = cuantía / (1 − 15 %); más merma por corte (3 % en planta, 10 % en obra) y alambre aparte |
| Concreto | Volumen pedido con merma; la bomba cobra el mayor entre su mínimo por despacho y tarifa × m³ |
| Mano de obra | Jornal básico × factor prestacional; sin pluma ni malacate se pierde 5 % por piso, hasta 20 % desde el piso 5 |
| Compuestos | Suma de ingredientes más merma; avisa si el precio del compuesto no paga sus ingredientes |

**Comprobación del 12–18 % de acero.** Se tomaron 26 cartillas de pórticos del motor (Pereira, Medellín y Barranquilla; 2, 3 y 5 pisos; luces de
5, 6 y 7 m; un caso no tuvo diseño). El peso teórico usa las mismas barras con longitudes entre ejes, sin ganchos, traslapos ni arranques de
cimentación. Lo omitido va de 10,8 a 20,6 % del peso real, con mediana de 15,0 %. Sin contar los arranques, la mediana es 10,4 %. No es una
muestra de obras: mide solo pórticos diseñados por StructAI. La merma por corte optimizado fue de 3,0 a 8,5 %, con mediana de 4,6 %.

**Cantidades corregidas en el catálogo.** ACER-001 cobraba 0,015 barras por kg de acero (son 0,298) y MAMP-003 llevaba 0,0024 m³ de concreto por
metro de columneta de 20 × 12 cm (son 0,024). Una prueba compara ahora el concreto de cada actividad con las medidas de su nombre.
