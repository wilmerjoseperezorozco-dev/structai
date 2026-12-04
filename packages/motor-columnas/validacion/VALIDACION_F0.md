# Validación de F0 contra ejemplos publicados (#490)

Preregistro publicado en #490 antes de abrir cualquier ejemplo. De cada fuente se toman solo entradas y resultados numéricos,
con su cita. Las fuentes no se versionan ni se copia su texto. Pruebas: `tests/test_validacion_publicada.py`.

| Familia | Fuente | Estado | Resultado |
|---|---|---|---|
| Madera (G.4.3) | Universidad del Valle, guía metodológica de diseño en madera con el Título G, caso de estudio 5 (carga axial), págs. 79–85 | **validada con erratas en la fuente** | λ, FCE y Fc* iguales; con los números que usa el ejemplo, Pa = 57,40 kN contra 57,3 kN publicado (Δ = +0,17 %, criterio ≤ 2 %) |
| Acero (F.2.5.3) | AISC Companion, Design Examples (aisc.org) | **pendiente** | aisc.org no dejó descargar el PDF (ni de forma automática ni desde el navegador del usuario, 2026-12-04) |
| CFST (F.2.9.2.2) | AISC Companion, Design Examples (aisc.org) | **pendiente** | igual que acero |
| Guadua (G.12.9.2) | — | **sin validar externamente** | no se encontró un ejemplo publicado con todos los números |

## Madera: caso 5 de la guía de Univalle

**Entradas del ejemplo:**
- ℓu = 3000 mm y Ke = 1,5, así que ℓe = 4500 mm;
- madera aserrada ES2 con Fc = 22 MPa;
- factores CD = 1,00, Cm = 0,75, Ct = 1,00, CF = 1,15, Cin = 1,00 y Cr = 1,15, que dan Fc* = 21,82 MPa;
- E'min = 7130 MPa y c = 0,8.

| Magnitud | Publicado | Motor | Nota |
|---|---|---|---|
| λ = ℓe/b | 30 | 30,000 | con b = 150 mm |
| FCE (Tabla G.4.3-3) | 6,51 MPa | 6,512 MPa | |
| Cp (G.4.3-3) | 0,263 | 0,2631 con FCE = 6,15 / 0,2772 con FCE = 6,51 | el ejemplo escribe 6,51 pero usa 6,15 en Cp |
| Pa = F'c·An (G.4.3-5) | 57 300 N | 57 400 N con An = 10 000 mm² y Cp = 0,263 | Δ = +0,17 % por el redondeo de F'c = 5,73 |

**Erratas en la fuente, que no son del motor:**
1. FCE se calcula como 6,51 MPa, pero en Cp se usa 6,15. Con 6,51, Cp = 0,277 y no 0,263: el ejemplo queda un 5 % del lado conservador.
2. Los datos dan b = h = 100 mm y An = 10 000 mm², pero la esbeltez se calcula con b = h = 150 mm. Con 150 × 150 consistente, Pa = 136 kN. Con 100 × 100 consistente, λ = 45 y Pa sería mucho menor. El ejemplo mezcla las dos secciones.
3. El texto dice que Cm afecta también el módulo de elasticidad, pero E'min = Emin·Ct·Cin no incluye Cm = 0,75. Si se incluye, E'min = 5348 MPa.

**Qué valida y qué no.** Valida la cadena λ → FCE → Cp → Pa de G.4.3 con c = 0,8. No valida los factores de modificación, porque el motor los recibe ya aplicados en Fc* y E'min: son responsabilidad del ingeniero y están declarados en los supuestos de la salida.

## Pendientes

- **Acero y CFST.** Se necesita una copia oficial del Companion de AISC; el usuario la intentará descargar. El criterio sigue siendo el preregistrado (|Δ| ≤ 1 %). Para CFST, con una edición posterior a 360-10, se compara solo Pno.
- **Guadua.** Queda sin validar externamente hasta conseguir un ejemplo publicado completo o ensayos propios.
