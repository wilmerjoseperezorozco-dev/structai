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
| Icopor, un uso | 0,40 × 1,05 × 111.300 = 46.746 | 389.807 (el mismo de antes) |
| Guadua, 3,5 usos | 13.356 | 348.737 |
| Tríplex, 6 usos | 7.791 | 341.892 |
| Plástico | Alquiler declarado, en equipo | Sin tarifa en el catálogo |

Por confirmar: el catálogo rotula los 111.300 COP/m³ como casetón de icopor; aquí también se usa para madera, por indicación de Wilmer. Y el
mismo día dijo que el icopor dura 4 usos y que se cobra entero en una losa: se aplica lo segundo.
