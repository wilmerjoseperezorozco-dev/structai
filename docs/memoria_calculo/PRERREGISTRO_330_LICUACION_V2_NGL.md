# Prerregistro #330: motor-licuacion v2 frente a casos de NGL independientes de Cetin 2018

Fijado el 2026-12-02, **antes** de calcular un solo factor de seguridad sobre estos datos.

- **Código:** `packages/motor-licuacion/validacion/medir_ngl.py`, con la v2 en `src/spt.py` (`factor_seguridad_estrato_v2`, commit `531b794`).
- Las fórmulas de la v2 están verificadas a mano en `tests/test_spt_v2.py`.

## Datos

- **Fuente:** NGL Database, Data Tables, versión revisada del 2026-08-21. DesignSafe PRJ-6435, DOI 10.17603/ds2-cpfr-c782, licencia **ODC-BY 1.0**.
  - Citar a Ulmer et al. (2023), Brandenberg et al. (2020), Zimmaro et al. (2019) y la fuente de cada caso (tabla CITATION).
  - 20 tablas en `C:\Users\wilme\dev\descargas\ngl\`, con su sha256 en `SHA256_inicio.txt`. No se versionan.
- **Lo que ya vi (estructura y clases, no resultados):**
  - De 425 observaciones de campo (sitio × sismo), 229 son de sismos que usa Cetin 2018 y se excluyen.
  - Con SPT, nivel freático, PGA, Mw y observación en superficie quedan **158 sondeos, en 85 observaciones de 11 sismos**.
  - Entre las observaciones con SPT, PGA y evidencia (antes de filtrar por NF): 74 con evidencia en superficie y 26 sin ella.
  - Chi-Chi 1999 aporta más de la mitad.
  - La mitad de los SPT tiene finos medidos en la misma muestra.
  - **No he calculado ningún FS ni cruzado el SPT con lo observado.**

## Independencia y sesgos declarados

1. **Sismos excluidos:** los 21 de Cetin 2018 y las réplicas de la misma secuencia: Nihonkai-Chubu 1983 y su réplica, Superstition Hills-01 y -02 de 1987, Miyagiken-Oki 1 y 2 de 1978. La lista está en el código (`SISMOS_CETIN`).
2. **Lo que la prueba es y lo que no:**
   - Es independiente del **diagnóstico** que motivó la v2 (#328).
   - **No** lo es de la calibración de Boulanger e Idriss 2014, cuya base incluye Chi-Chi y Kocaeli. La v2 toma de B&I el ΔN, el MSF y el Kσ, así que juega en parte "de local". Por eso hay un estrato sin Chi-Chi.
3. **La pregunta cambia de escala.** Cetin traía la capa crítica elegida; NGL trae perfiles completos y la evidencia en superficie.
   - El sondeo **predice licuación si alguna muestra evaluable tiene FS < 1**.
   - Por eso la **sensibilidad** está bien planteada: si hubo evidencia en superficie, hubo licuación.
   - La **especificidad no lo está**: que no haya evidencia no prueba que no licuara (una capa profunda o delgada puede no manifestarse). Se reporta, pero no decide nada.
4. **Magnitud:** se usa `EVNT_MAG` tal cual. Algunos sismos traen ML o MS, no Mw; hay un estrato aparte.

## Cómo se arma cada caso (reglas fijas)

- **Unidad:** el par (observación de campo, sondeo SPT del mismo sitio). Un sitio con varios sondeos aporta varios pares. Los IC95 usan bootstrap **por sismo** (2.000 remuestreos, semilla 3300).
- **Evidencia observada:** sí, si alguna FLDM de la observación tiene `FLDM_SFEV = 1`; no, si todas tienen 0.
- **amax:** PGA en g de GMIM para esa observación: RotD50; si no hay, GeoMean; si no, la mayor componente horizontal. Con varios valores, la mediana.
- **Nivel freático:** mediana de las profundidades de WATR del sondeo. Si el sondeo no tiene, queda fuera.
- **Esfuerzos (HIPÓTESIS):** γ = 18 kN/m³ sobre el NF y 19 kN/m³ bajo el NF; γw = 9,81.
- **(N1)60** = N·C_N·C_E·C_R (Youd et al. 2001):
  - C_N = (Pa/σ'v)^0,5 ≤ 1,7;
  - C_E = ER/60 si ISPT_ERAT existe, **1,0 si falta** (HIPÓTESIS: subestima el (N1)60 de los martillos japoneses, de ER ≈ 70–80 %, y eso es conservador);
  - C_R según la tabla de Youd, con la longitud de barra de ISPT_RODL o z + 1,5 m;
  - C_B = C_S = 1.
- **Muestra evaluable**, las cuatro condiciones:
  - bajo el NF y a z ≤ 20 m;
  - **finos medidos en la misma muestra** (INDX por SPEC; con varios valores, la mediana). Sin finos medidos, la muestra no se evalúa;
  - no plástica: se descarta si IP > 7 en PLAS o si el USCS del estrato es CL, CH, MH, OL u OH;
  - que el motor la acepte. Las que rechaza se cuentan.
- **Sondeo sin muestras evaluables:** queda fuera.
- **Brazos:**
  - **M0** = v1 tal cual (`corregir_finos` + `factor_seguridad_estrato`);
  - **V2** = `factor_seguridad_estrato_v2`.

  Los dos reciben las mismas muestras y entradas.

## Predicciones

| Id | Métrica | Predicción |
|---|---|---|
| **L1-V2** (primaria) | Sensibilidad de V2 en sondeos con evidencia | ≥ 0,85, y no detectados con IC95 superior ≤ 0,20 (el mismo criterio L1 de #328) |
| L1-M0 | Sensibilidad de M0 | ≥ 0,85 (a escala de perfil es más fácil que con la capa crítica de Cetin) |
| **D1** | Sensibilidad de V2 − M0 | ≥ 0, y entre 0 y +0,10 |
| E1 | Especificidad (descriptiva) | V2 ≤ M0, y las dos < 0,5 |
| S1 | Estrato sin Chi-Chi: sensibilidad de V2 | dentro de ±0,10 de la global |
| S2 | Estrato con alguna muestra de FC ≥ 35 %: sensibilidad de V2 | Descriptiva. **Es la tasa que se escribirá en la advertencia (opción a)** |
| S3 | Mw < 7 y magnitud distinta de Mw | Descriptiva |

## Regla de decisión

- **La v2 se propone para la API**, con el PR aparte y aprobación de Wilmer, si se cumplen las tres:
  1. L1-V2 se cumple;
  2. la D1 puntual es ≥ 0;
  3. la sensibilidad de V2 sin Chi-Chi es ≥ 0,80.
- Si no, la v2 se queda como función opcional, y el informe dice qué falló y en qué sondeos (lista por id).
- **El FS del motor nunca reemplaza el estudio de suelos ni la firma del ingeniero.** Los criterios no cambian después de ver resultados.
