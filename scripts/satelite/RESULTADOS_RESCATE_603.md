# Resultados del rescate #603: umbral de lluvia para movimientos en masa en el Caribe — **NO PASA**

**Preregistro:** comentario 7529936360 de #603, congelado el 2026-12-08 antes de mirar la lluvia de los eventos.

**Código:** `rescate_603_analisis.py` en d757dd8 (sin cambios desde entonces). Se corrió una sola vez, el 2026-12-09.

**Datos:**
- CHIRPS v3.0 diario (sat final), como media municipal: 1998–2018 y 2019–2024.
- Eventos de DesInventar 1998–2017 y de la UNGRD 2019–2024 (`rescate_603_eventos.csv`).

**Pertenece a:** la épica #601 y la predicción P-A1 de la teoría candidata A.

## 1. Confirmatoria (held-out UNGRD 2023–2024, Caribe)

| | Valor |
|---|---|
| Eventos de calibración | 228 |
| Eventos held-out | 38 (frente a 142 012 municipio-días negativos) |
| AUC L1A (logística con log1p(L1) y log1p(API15), k = 0,90) | 0,724 |
| AUC L5 (lluvia de 5 días) | 0,754 |
| AUC L1 (máximo diario de 5 días) | 0,711 |
| ΔAUC (L1A − L5) | −0,030, IC95 [−0,067; +0,002] (bootstrap por municipio, 10 000 réplicas, 195 municipios) |
| p unilateral | 0,969 |

| Condición preregistrada | ¿Cumple? |
|---|---|
| IC95 de ΔAUC > 0 | No |
| AUC(L1A) ≥ 0,75 | No (0,724) |
| Falsas alarmas < 0,68 con sensibilidad 0,80 (umbral fijado en calibración) | Sí (0,467; sensibilidad held-out 0,79) |
| p < 0,05/28 = 0,0018 (Holm) | No |

**Veredicto: NO PASA.**
- La intensidad máxima diaria con humedad antecedente no supera a la lluvia acumulada de 5 días: en el held-out queda **por debajo**.
- La humedad antecedente aporta poco. Su coeficiente es 0,21, frente a 0,45 del máximo diario.

### Teoría A: P-A1 **se cumple**

P-A1 predecía que L1A no pasaría. Es la predicción débil, porque la mayoría de los rescates no pasan.

Junto con P-A2 (FALLA: la pendiente municipal y la de microcuencas mejoran las dos, PR #637), aplica esta fila de la tabla fijada en `docs/investigacion/TEORIAS_CANDIDATAS.md`:

> **P-A1 se cumple + ambas mejoran igual → la escala de la medición no importa aquí. Se publica el negativo y la teoría se reformula con las condiciones 1 y 3, con una predicción nueva.**

## 2. Exploratorio (fuera del preregistro; no cambia nada de lo anterior)

Todo lo de esta sección es hipótesis para pruebas futuras con su propio preregistro.

### 2.1 ¿El pico de lluvia de los eventos cae en t+1 (lluvia nocturna en el día UTC siguiente) o en t−1 (reporte tardío)?

Perfil de AUC por desfase (P de un solo día):

| Muestra | t−1 | **t** | t+1 | Fracción con P(t+1) > P(t): eventos / negativos |
|---|---|---|---|---|
| DesInventar 1998–2017 (n = 165) | 0,657 | **0,679** | 0,652 | 0,38 / 0,40 |
| UNGRD 2019–2022 (n = 63) | 0,710 | **0,776** | 0,680 | 0,37 / 0,38 |
| UNGRD 2023–2024 (n = 38) | 0,681 | **0,682** | 0,633 | 0,40 / 0,38 |

**Lectura:**
- En las tres muestras el pico está en el **mismo día** del reporte.
- La fracción de eventos con más lluvia en t+1 que en t es igual a la de los días sin evento.
- **No hay corrimiento sistemático** hacia t+1 (lluvias nocturnas que pasan al día UTC siguiente) ni hacia t−1 (reporte administrativo tardío). Los casos sueltos con pico en t+1 no se distinguen del azar.
- Incluir t+1 (P48, L6, L5+) no mejora de forma consistente.
- Falta confirmar en la documentación de CHIRPS la convención del día (UTC 00–24), aunque estos datos no muestran efecto.

### 2.2 Crecientes rápidas frente a inundaciones lentas (UNGRD 2019–2024, Caribe)

| Clase (etiqueta UNGRD) | n | AUC P(t) | AUC P48 | AUC L5 | AUC L30 |
|---|---|---|---|---|---|
| Creciente súbita y avenida torrencial | 80 | 0,81 | **0,84** | 0,81 | 0,80 |
| Inundación en capital o área metropolitana | 97 | 0,81 | 0,81 | 0,76 | 0,68 |
| Resto de inundaciones | 707 | 0,78 | 0,78 | 0,78 | 0,75 |

- Las crecientes rápidas y las urbanas responden a la lluvia de 1–2 días; la lluvia de 30 días pierde valor en lo urbano.
- Esto mide **detectabilidad**, no sesgo de CHIRPS: sin pluviómetros no se puede medir la subestimación.

## 3. Datos y manifiesto

| Archivo | SHA-256 | En el repo |
|---|---|---|
| `chirps_diario_colombia_1998_2018.json` (44,8 MB) | `4ee861c03c981f746be7afdc0bde22668fe1df795293c0ad874f81a3b08d41ad` | No, por tamaño; se regenera con `extraer_chirps_diario_colombia.py 1998 2018` |
| `chirps_diario_colombia.json` (2019–2024) | `1d7ee39ebb5c2040fcbf9b7b334e3ebc90016ecfe9f1692bba8fd1a73450a00b` | Sí |
| `rescate_603_valores_eventos.csv` (tabla compacta: P(t−19..t+1), L5, L1 y API15 por par municipio-día de los catálogos) | `bfeda21adc6d3c57c966be9216627bb4209a35e607840b2221e4614fd4b62c09` | Sí |
| `rescate_603_eventos_inundacion.csv` | `44665f903a35595fc0e4e941c15cd3d34db5ea79bbd387939760dfb0d624279b` | Sí |
| `rescate_603_resultados.json` | `881d83f758cd59ba8f0efad7a608c114a3da68e8004b3721ffe39b922ee304be` | Sí |

- `MANIFIESTO_CHIRPS_603_cache.sha256` guarda el SHA-256 de cada uno de los 7 670 días en caché (medias municipales por día).
- **Los rásteres no se descargaron:** se leyeron por ventanas sobre HTTP. Por eso no hay un SHA-256 local de ellos. En su lugar, `MANIFIESTO_CHIRPS_603_rasters.json` registra el ETag, la fecha de modificación y el tamaño de cada archivo en el servidor de CHIRPS (UCSB) el día del análisis, de 1998 a 2024. Si un ETag cambia, CHIRPS reprocesó ese día.
- La descarga se interrumpió una vez (2015-03-22, servidor caído) y se reanudó desde la caché sin cambios de código.
