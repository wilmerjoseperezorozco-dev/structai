# L3. Movimiento de tierras: estados volumétricos, incertidumbre y aprendizaje sobre la física

Estado: **Fase 0, protocolo (23 de diciembre de 2026).** Hay una exploración (T0) y ninguna hipótesis confirmada. Los umbrales de la sección 4 se congelan con este documento; después solo cambian por una enmienda escrita.

Épica: [#1459](https://github.com/wilmerjoseperezorozco-dev/structai/issues/1459). Fuentes: [`tierras/fuentes.json`](tierras/fuentes.json). Método general: [`GENERACION_DE_HIPOTESIS.md`](GENERACION_DE_HIPOTESIS.md).

## 1. Pregunta

Al presupuestar un corte y un relleno, ¿cuánto error viene de usar un factor de tabla en lugar de las densidades del suelo, y con qué dato barato se reduce?

## 2. Base simbólica

La masa seca se conserva entre estados. Con `w` en fracción y `RC` el grado de compactación exigido:

| Magnitud | Ecuación |
|---|---|
| Densidad seca | `γd = γh / (1 + w)` |
| Conservación | `V_b·γd_b = V_s·γd_s = V_c·γd_c` |
| Expansión banco → suelto | `E = γd_b/γd_s − 1` |
| Banco necesario por m³ compactado | `F = RC·γd_máx/γd_b` |
| Curva de saturación | `γd = Gs·γw·S / (S + w·Gs)` |
| Incertidumbre de `F` (densidades independientes) | `(σF/F)² ≈ (σγmáx/γmáx)² + (σγb/γb)² + (σRC/RC)²` |

Estas ecuaciones son identidades: no se validan con datos, se verifican con pruebas. Lo empírico es estimar una densidad que no se midió. «Factor de expansión» y «factor de contracción» cambian de definición según la entidad; por eso se guardan densidades y no factores sueltos.

## 3. Exploración T0

Script: `python scripts/tierras/explorar_t0.py`. Informe: [`tierras/RESULTADOS_T0_ESTADOS.md`](tierras/RESULTADOS_T0_ESTADOS.md).

1. En los 12 suelos naturales comparables de Wisconsin, el punto medio de la tabla típica supera a lo medido en los 12 (14,4 puntos en promedio).
2. En Sincelejo (n = 46) la recta con la humedad estima mejor la densidad en banco que la curva de saturación (MAE 0,085 frente a 0,103 g/cm³). En 5 suelos finos de Wisconsin, sin reajustar, ocurre lo contrario (0,140 frente a 0,080).

Los dos resultados nacieron mirando los datos. No confirman nada: dan origen a HT1 y HT2.

## 4. Hipótesis y criterios congelados

Los datos confirmatorios son **nuevos**: ni Sincelejo ni Wisconsin cuentan. Remuestreo por sitio (2000 réplicas, semilla 20261223), intervalos del 95 % y Holm sobre HT1–HT5.

| Id | Hipótesis | Se confirma si | Predicción |
|---|---|---|---|
| HT1 | La tabla típica por clase sobrestima el banco necesario | Media de (tabla − medido) ≥ 5 puntos y límite inferior > 0 | Se cumple |
| HT2 | La curva de saturación con S = 0,800 y Gs = 2,70 se traslada mejor a otro sitio que la recta `1,886 − 1,661·w` en suelos finos | MAE(saturación)/MAE(recta) ≤ 0,85 y límite superior < 1 | Dudosa: nace de n = 5 |
| HT3 | La caja unitaria representa la expansión en volqueta | Diferencia media dentro de ±10 puntos, con el intervalo completo adentro | No se cumple: la volqueta compacta la carga |
| HT4 | Los intervalos del 80 % para el número de viajes son honestos | Cobertura entre 70 y 90 % en ≥ 20 jornadas de ≥ 3 obras | Se cumple solo si se mide la humedad |
| HT5 | Aprender el residuo de la curva mejora a la curva sola | Reduce el MAE ≥ 10 % en sitios completos no vistos, con límite inferior > 0 | No se cumple con menos de 100 suelos |

Mínimo provisional para HT1, HT2 y HT5: 30 suelos de 5 sitios. El tamaño definitivo se fija con una simulación de potencia antes de medir, en una enmienda. Con menos datos el veredicto es NO_EVALUABLE.

**La tabla de HT1** es la de WisDOT (2017) que cita la fuente. Su uso en Colombia es una costumbre por verificar; la hipótesis no afirma nada sobre la norma colombiana.

## 5. Datos sintéticos

- **Para qué sí:** probar el código, calcular la potencia, buscar entradas que rompan el motor y entrenar un modelo que solo imite la física.
- **Para qué no:** confirmar una hipótesis, calibrar un intervalo de campo o elegir el umbral.
- **Cómo:** se muestrean `Gs`, relación de vacíos, `S` y `RC` con sus correlaciones; las densidades se derivan. Se descarta toda combinación sobre la saturación completa. Cada lote guarda semilla, versión y rangos, y se marca `sintetico: true`.

## 6. Camino hasta un motor

| Paso | Tipo | Puede graduarse |
|---|---|---|
| Conversión con densidades medidas ([#1460](https://github.com/wilmerjoseperezorozco-dev/structai/issues/1460)) | Determinista, identidad | Con pruebas literales y ejemplo publicado |
| Densidad estimada | Empírico | Solo si HT2 o HT5 se confirma, con los 10 requisitos del [protocolo de Graduación](../hipotesis/PROTOCOLO_GRADUACION.md) |
| Factor de tabla | Referencia | Nunca como valor por defecto |

Regla de abstención propuesta si HT1 se confirma: sin densidad en banco ni Proctor, StructAI no da un factor puntual; pide el ensayo o entrega un rango con su fuente. Un resultado negativo se reabre según la enmienda #604.

## 7. Límites

- Wisconsin tiene suelos glaciares; no representan el Caribe.
- La densidad suelta de la fuente se midió con material casi seco (0,2–0,5 % de humedad); en obra el suelo va húmedo.
- El Proctor es una referencia de laboratorio. La capa puede quedar por encima o por debajo.
- La curva de saturación solo se propone para suelos finos.
- No se evalúan roca volada, suelos orgánicos ni asentamiento posterior del terraplén.

## 8. Fases

| Fase | Contenido | Condición para pasar |
|---|---|---|
| T0 | Exploración con datos publicados | Hecha |
| T1 | Núcleo determinista y casos literales | Decisión del usuario; tablero [#1366](https://github.com/wilmerjoseperezorozco-dev/structai/issues/1366) |
| T2 | Potencia, plantilla y validador de campo ([#1467](https://github.com/wilmerjoseperezorozco-dev/structai/issues/1467)) | Enmienda con el tamaño de muestra |
| T3 | Medición; sitios reservados sin abrir | 30 suelos de 5 sitios o el tamaño de T2 |
| T4 | Veredicto de HT1–HT5 ([#1468](https://github.com/wilmerjoseperezorozco-dev/structai/issues/1468)) | Informe y registro, salga como salga |
| T5 | Graduación o abstención | Revisión humana |
