# Teoría A-v2: saturación de mecanismos físicos fuera del Caribe (#631). Resultados

**Prerregistro:** `PRERREGISTRO_AV2_SATURACION.md`, commit 0e0e804, escrito antes de tocar los datos reales. Los criterios no cambiaron.
**Datos congelados antes del análisis:** commit 8fce021.
- `av2_ftorr_regiones.json`: F_torr de 867 municipios, con DEM de 30 m leído por red y 0 errores.
- `av2_eventos_rapidas.csv`: 1 412 pares municipio-día de la UNGRD, 2019–2024 (creciente súbita y avenida torrencial). SHA-256 `0e1976193a734913f2a73f9d6a70f5f81d4bad33e4786ea5f73b8b6d8bd0dd3a`.

**Análisis:** `av2_analisis.py`. Salida completa en `av2_resultados.json`. Modelo NB2; calibración 2019–2022 y prueba (held-out) 2023–2024; bootstrap por municipio con 10 000 réplicas y semilla 631.

## Veredicto

| Región | Rol | PV2-1: ¿el relieve mejora? | PV2-2: g por día-evento [IC95] | Clase | Veredicto |
|---|---|---|---|---|---|
| **Andina** | principal | **sí**: ΔLL +25,10 [13,74; 36,71], p < 0,0001 | **0,00016** [−0,00007; 0,00039] | SATURA (p97,5 < δ = 0,05) | **CORROBORADA en forma débil** |
| Pacífica | réplica | no: ΔLL +0,81, p = 0,117 | 0,0024 | — | NO EVALUABLE |
| Orinoquía | réplica | no: ΔLL +0,63 [−0,36; 1,96], p = 0,151 | −0,89 | — | NO EVALUABLE |

**Andina:**
- **Datos:** 628 municipios, 579 días-evento en calibración y 261 en el held-out, 166 municipios con al menos un evento en el held-out.
- **Guarda de discriminación:** Spearman(F_torr, pendiente municipal) = 0,46, por debajo del límite de 0,9. La saturación no es trivial: son dos medidas bastante distintas del relieve.
- **Mejor medida individual:** elegida en la calibración, fue la pendiente media municipal (M_mun).
- **F_torr sola** mejora a M0 en el held-out: −514,86 frente a −524,59.
- **F_torr sobre la pendiente** no agrega nada: 0,04 nats en total sobre 261 días-evento.

**En palabras:** en la región Andina, el relieve sí explica las crecientes súbitas y avenidas torrenciales, por encima de la lluvia (P48 ≥ 50 mm) y la población. Una segunda medida del mismo mecanismo (F_torr, la fracción del municipio en microcuencas torrenciales) no aporta información nueva cuando ya está la primera. Eso es lo que predijo la teoría: **una capa nueva solo suma si representa un mecanismo físico nuevo.**

**Réplicas:** con Holm (m = 2) sobre el p de PV2-1, ni la Pacífica ni la Orinoquía muestran que el relieve mejore. Por la tabla de veredicto del prerregistro quedan **no evaluables** (no hay mecanismo que saturar). **No cuentan como confirmación ni como refutación.**

## Declaraciones

1. **Convergencia.** En la Andina, el optimizador de M_ambos terminó con la bandera "no convergió". El prerregistro no fijó una regla para ese caso, así que se informa tal cual y se revisó la consistencia:
   - M_ambos contiene a M_mun; su log-verosimilitud en la calibración (−774,460) alcanza la de M_mun (−774,461);
   - F_torr agrega 0,001 nats en la calibración: el optimizador se detuvo en una dirección plana, que es justamente la saturación.

   Aun así, el resultado de PV2-2 en la Andina depende de un ajuste marcado como no convergido, y queda dicho.
2. **Orinoquía:** 29 municipios y 21 días-evento en el held-out, apenas sobre el piso de 20. Su M_ambos sobreajusta: la calibración mejora 3,9 nats y el held-out empeora 18. No altera el veredicto, porque PV2-1 no mejora.
3. **Normalización del evento:** la comparación en mayúsculas agrega 2 pares escritos "Creciente Subita" (1 410 → 1 412). Es la misma categoría, ya listada como variante en `_datos_caribe.EVENTOS_INUNDACION`.
4. **Datos de reporte:** la UNGRD tiene sesgo de reporte (DVT-SESGO). La pendiente se midió con DEM de 90 m y F_torr con DEM de 30 m; la población viene de V1.

## Alcance

- **Forma débil, no validada:** es una sola región, de un solo país, con datos de reporte. La generalización fuera de Colombia exige una tercera prueba, según el prerregistro.
- **Antecedente:** la teoría A original está ARCHIVADA (P-A1 se cumplió en #603 y P-A2 falló en #637). A-v2 es una formulación nueva, prerregistrada aparte; su resultado no reabre la teoría A.
- **Propuesta (necesita aprobación de Wilmer; nada pasa a motores sin ella):** una regla ADVERTIR para los modelos territoriales: «antes de agregar una capa, identifique qué mecanismo físico nuevo representa». **Aprobada por Wilmer el 2026-12-09** como regla de solo registro (metodológica; ningún endpoint agrega capas).
- **Uso:** ningún resultado de este análisis sirve para decir que un lugar es seguro.
