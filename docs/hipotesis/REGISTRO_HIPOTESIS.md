# Registro central de hipótesis (RVI + DVT)

<!-- generado por scripts/inventario/registro_hipotesis.py desde docs/hipotesis/registro_hipotesis.json; no editar a mano -->

Cada hipótesis preregistrada de StructAI, con su veredicto y su destino. Las confirmadas pueden graduarse como motor ([protocolo](PROTOCOLO_GRADUACION.md)); las que fallaron se convierten en reglas de abstención para que StructAI sepa decir que no. El CI falla si aparece un informe de resultados sin registrar.

**87 hipótesis** · DVT: 53 · RVI: 34 · reglas de abstención: 28

| Veredicto | n |
|---|---:|
| CONFIRMADA | 45 |
| DESCRIPTIVA | 7 |
| EN_CONTRA | 4 |
| EXPLORATORIA | 1 |
| NO_CONCLUYENTE | 3 |
| NO_CONFIRMADA | 23 |
| NO_EVALUABLE | 1 |
| VALIDACION | 3 |

## Ya es parte de un motor (20)

| Id | Ciclo | Hipótesis | Veredicto | Efecto | Issue | Motor o regla | Fuente |
|---|---|---|---|---|---|---|---|
| `DVT-H2B-273` | DVT | La regla de relieve se sostiene fuera de muestra en Casanare y no sirve en Quindío | CONFIRMADA | Casanare AUC 0,74; Quindío (andino) no sirve | #273 | packages/motor-exploracion/src/alertas.py · ABSTENERSE | [RESULTADOS_H2B_VALIDACION.md](../../scripts/satelite/RESULTADOS_H2B_VALIDACION.md) |
| `DVT-H2C-273` | DVT | Alarma de nivel freático somero por relieve dentro de llanura de Hammond | CONFIRMADA | AUC 0,77 [0,67; 0,85] dentro de llanura; VPP 0,78 | #273 | packages/motor-exploracion/src/alertas.py | [RESULTADOS_H2C_LLANURA.md](../../scripts/satelite/RESULTADOS_H2C_LLANURA.md) |
| `DVT-REG-B0` | DVT | Caudal específico regional constante (B0) como tamizaje de caudal máximo en sitios sin aforo | VALIDACION | Validación ciega en 257 estaciones (T = 10): factor de error típico 1,81, cobertura del IC90 0,90; tan bueno como M2 y mejor calibrado | #151 | packages/motor-aquai/src/caudal_regional.py · ABSTENERSE | [RESULTADOS_REGIONALIZACION_CAUDALES.md](../../scripts/hidro/RESULTADOS_REGIONALIZACION_CAUDALES.md) |
| `RVI-292A-VIGAS` | RVI | Margen u_máx = 0,90 solo en vigas de zona baja sube β sin sobrecosto | CONFIRMADA | Δβ mediano +0,65 [0,50; 1,14]; sobrecosto mediano 0 %; 0 de 358 dejan de cumplir | #292 | packages/orquestador/src/diseno_edificio_3d.py | [RESULTADOS_292A_MARGEN_VIGAS.md](../../docs/memoria_calculo/RESULTADOS_292A_MARGEN_VIGAS.md) |
| `RVI-334-BUSQ` | RVI | Búsqueda de columna extendida en el optimizador 3D | CONFIRMADA | 8 predicciones se cumplen y 2 quedan refutadas | #334 | packages/orquestador | [RESULTADOS_334_BUSQUEDA_EXTENDIDA.md](../../docs/memoria_calculo/RESULTADOS_334_BUSQUEDA_EXTENDIDA.md) |
| `RVI-HE1-274` | RVI | El periodo del pórtico desnudo supera Cu·Ta con inercias fisuradas | CONFIRMADA | 487 de 500 (97,4 %), T/Cu·Ta mediano 1,23; refutada con inercias brutas | #274 | packages/motor-analisis | [RESULTADOS_HE1_HE3.md](../../packages/motor-analisis/validacion/RESULTADOS_HE1_HE3.md) |
| `RVI-HE2-274` | RVI | Gobierna el ajuste de A.5.4.5 | CONFIRMADA | — | #274 | packages/motor-analisis | [RESULTADOS_HE1_HE3.md](../../packages/motor-analisis/validacion/RESULTADOS_HE1_HE3.md) |
| `RVI-HE3-274` | RVI | Omitir la torsión accidental cambia el diseño | CONFIRMADA | No es exclusivo de plantas flexibles | #274 | packages/motor-analisis | [RESULTADOS_HE1_HE3.md](../../packages/motor-analisis/validacion/RESULTADOS_HE1_HE3.md) |
| `RVI-HE5-274` | RVI | El diafragma rígido equivale al semirrígido en pórticos | CONFIRMADA | 2 de 162 con error ≥ 5 %; solo pórticos sin muros | #274 | packages/motor-analisis · ADVERTIR | [RESULTADOS_HE5_DIAFRAGMA.md](../../packages/motor-analisis/validacion/RESULTADOS_HE5_DIAFRAGMA.md) |
| `RVI-HE6-274` | RVI | Qi es raro en pórticos que cumplen la deriva | CONFIRMADA | Raro en la malla con pesos iguales; el subgrupo exploratorio no | #274 | packages/motor-analisis | [RESULTADOS_HE6_QI_DERIVA.md](../../packages/motor-analisis/validacion/RESULTADOS_HE6_QI_DERIVA.md) |
| `RVI-ZAPATA-DESP` | RVI | La zapata prismática desperdicia hasta ~30 % del concreto | CONFIRMADA | Se confirma según la carga: ahorro mediano de concreto 0 % con 300 kN, 14,9 % con 600 kN y 21,6 % con 1 000 kN frente al tronco de pirámide; C.7.7.6 no da recubrimiento numérico para ambiente corrosivo | — | packages/motor-concreto | [EXPERIMENTO_DESPERDICIO_ZAPATA_2026-11.md](../../docs/experimentos/EXPERIMENTO_DESPERDICIO_ZAPATA_2026-11.md) |
| `DVT-H1-273` | RVI | Diseño conservador de pilotes frente a prueba de carga, por tipo de suelo | CONFIRMADA | El margen depende del suelo | #273 | packages/motor-exploracion/src/alertas.py | [RESULTADOS_H1_PUNTO_EQUILIBRIO.md](../../packages/motor-pilotes/validacion/RESULTADOS_H1_PUNTO_EQUILIBRIO.md) |
| `DVT-H7-273` | RVI | Valor de conocer el nivel freático antes de diseñar pilotes | CONFIRMADA | Suponer perfil seco deja 46 % [42; 50] de sitios bajo 0,9·Q en excavados; NF = 0 no es conservador en hincados (7-18 %) | #273 | packages/motor-exploracion/src/alertas.py | [RESULTADOS_H7_NIVEL_FREATICO.md](../../packages/motor-pilotes/validacion/RESULTADOS_H7_NIVEL_FREATICO.md) |
| `RVI-330-LIC-V2` | RVI | motor-licuacion v2 (Boulanger e Idriss) frente a NGL | CONFIRMADA | Sensibilidad 0,965 [0,93; 1,00]; especificidad 0,14; Mw < 7 sin medir (n = 2) | #330 | packages/motor-licuacion/src/contrato_api.py · ADVERTIR | [RESULTADOS_330_LICUACION_V2_NGL.md](../../docs/memoria_calculo/RESULTADOS_330_LICUACION_V2_NGL.md) |
| `RVI-PIL-CYCU` | RVI | motor-pilotes frente a la base CYCU (arcilla) | CONFIRMADA | Conservador en arcilla | #118 | packages/motor-pilotes | [RESULTADOS_CYCU_2025.md](../../packages/motor-pilotes/validacion/RESULTADOS_CYCU_2025.md) |
| `RVI-PIL-ELDORADO` | RVI | Prueba de realidad de pilotes en El Dorado, Bogotá | VALIDACION | Prueba de realidad de un sitio | #118 | packages/motor-pilotes | [RESULTADOS_ELDORADO_2008.md](../../packages/motor-pilotes/validacion/RESULTADOS_ELDORADO_2008.md) |
| `RVI-242-ALTURA` | RVI | El viento B.6 método general cambia el refuerzo de edificios que no son bajos | CONFIRMADA | H-A1 no cumple el umbral de inocuidad: 24/272 (8,8 %) cambian con W36D; H-A2 ρ escala con h (pendiente 0,90) | #242 | packages/motor-viento | [RESULTADOS_242_VIENTO_ALTURA.md](../../docs/memoria_calculo/RESULTADOS_242_VIENTO_ALTURA.md) |
| `RVI-322-TORSION` | RVI | Los casos 2-4 de viento cambian el refuerzo | CONFIRMADA | 10/272 (3,7 %) en W36D; columnas 9, vigas 1 | #322 | packages/motor-viento | [RESULTADOS_322_VIENTO_TORSIONAL.md](../../docs/memoria_calculo/RESULTADOS_322_VIENTO_TORSIONAL.md) |
| `RVI-324-REDIM` | RVI | Redimensionar por viento encuentra diseño en todos los que fallan | CONFIRMADA | 11/11; sobrecosto mediano +8,6 % [+1,5; +18,0] | #324 | packages/orquestador | [RESULTADOS_324_REDIMENSIONAR_VIENTO.md](../../docs/memoria_calculo/RESULTADOS_324_REDIMENSIONAR_VIENTO.md) |
| `RVI-VIENTO-FEMA` | RVI | motor-viento B.6 frente a FEMA P-55, ejemplos 8.5 y 8.7 | VALIDACION | Pasa, con una corrección declarada del script | #292 | packages/motor-viento | [RESULTADOS_FEMA_P55.md](../../packages/motor-viento/validacion/RESULTADOS_FEMA_P55.md) |

## Candidata a graduarse como motor (5)

| Id | Ciclo | Hipótesis | Veredicto | Efecto | Issue | Motor o regla | Fuente |
|---|---|---|---|---|---|---|---|
| `DVT-H5-273` | DVT | La amenaza sísmica normativa (Aa) no ordena el daño estructural reportado; el daño es mayormente hídrico | CONFIRMADA | ρ parcial(Aa, daño) = −0,04 [−0,18; +0,15]; daño hídrico 73 % [64; 80], sísmico 0,4 % [0,1; 0,9]; 994 municipios 2019-2024 | #273 | ADVERTIR | [RESULTADOS_H5_ASIMETRIA.md](../../scripts/satelite/RESULTADOS_H5_ASIMETRIA.md) |
| `DVT-T1-LLUVIA5D` | DVT | La lluvia acumulada de 5 días discrimina los días con movimiento en masa reportado | CONFIRMADA | AUC 0,775 [0,752; 0,790]; regla simple TSS +0,253 (sensibilidad 0,93, falsas alarmas 0,68) | #153 | ABSTENERSE | [RESULTADOS_UMBRALES_Y_FORMULAS.md](../../scripts/satelite/RESULTADOS_UMBRALES_Y_FORMULAS.md) |
| `DVT-AERO-332` | DVT | Techo aeronáutico de Barranquilla frente al POT | CONFIRMADA | Las superficies de SKBQ solo alcanzan el borde sur (221 ha, casi todo bajo la cónica); obstáculos sin poder estadístico | #332 | ADVERTIR | [RESULTADOS_TECHO_AERONAUTICO_BAQ.md](../../scripts/aeronautico/RESULTADOS_TECHO_AERONAUTICO_BAQ.md) |
| `RVI-F2-275` | RVI | Subrogados entrenados con memorias sintéticas y guardia de reparación | CONFIRMADA | Factibilidad 0,920; costo MAPE 4,6 %; guardia 90,4 % [85,5; 93,8]; 0 diseños inseguros; ~40 veces más rápido | #275 | — | [RESULTADOS_F2_SUBROGADOS.md](../../docs/memoria_calculo/RESULTADOS_F2_SUBROGADOS.md) |
| `RVI-352-EMB` | RVI | Embeddings sin truncar a 128 tokens recuperan mejor | CONFIRMADA | e5-small R@4 0,375 frente a 0,233; C-todo agrega 5 callejones y no es admisible | #352 | — | [RESULTADOS_352_EMBEDDINGS_TRUNCADOS.md](../../docs/evaluacion/RESULTADOS_352_EMBEDDINGS_TRUNCADOS.md) |

## Enseña a StructAI a decir que no (regla de abstención) (19)

| Id | Ciclo | Hipótesis | Veredicto | Efecto | Issue | Motor o regla | Fuente |
|---|---|---|---|---|---|---|---|
| `DVT-GEN-349-A1` | DVT | El AUC agrupado sobreestima el desempeño de un departamento típico | CONFIRMADA | 0,827 agrupado frente a mediana 0,735 por departamento; solo 13 de 23 llegan a 0,7; la validación aleatoria infla 0,06 (B1) | #349 | ADVERTIR | [RESULTADOS_GENERALIZACION_DEPARTAMENTOS.md](../../scripts/satelite/RESULTADOS_GENERALIZACION_DEPARTAMENTOS.md) |
| `DVT-H2-ED-ONI` | DVT | Umbral E–D ajustado por pendiente y ONI | EN_CONTRA | ΔTSS −0,031 [−0,036; −0,026]: significativamente peor | — | ABSTENERSE | [RESULTADOS_UMBRALES_Y_FORMULAS.md](../../scripts/satelite/RESULTADOS_UMBRALES_Y_FORMULAS.md) |
| `DVT-H4-273` | DVT | La consulta de movimientos en masa por cabecera subestima el municipio | NO_CONCLUYENTE | Fracción subestimada 9,7 % [7,1; 12,3] frente al umbral de 10 %; heterogeneidad CV 0,49 | #273 | ADVERTIR | [RESULTADOS_H4_SUBESTIMACION.md](../../scripts/satelite/RESULTADOS_H4_SUBESTIMACION.md) |
| `DVT-M2-SIMMA` | DVT | El área de los movimientos en masa tiene cola de ley de potencia | CONFIRMADA | α = 2,31 (KS p 0,32, 60 polígonos); la log-normal se rechaza | — | ABSTENERSE | [RESULTADOS_UMBRALES_Y_FORMULAS.md](../../scripts/satelite/RESULTADOS_UMBRALES_Y_FORMULAS.md) |
| `DVT-SUSC-MUN` | DVT | Índice de susceptibilidad municipal frente al mapa del SGC | CONFIRMADA | AUC fuera de muestra 0,90; discrepa en Andina y es contrario en Pacífica | #131 | ABSTENERSE | [RESULTADOS_SUSCEPTIBILIDAD_MUNICIPAL.md](../../scripts/satelite/RESULTADOS_SUSCEPTIBILIDAD_MUNICIPAL.md) |
| `DVT-T3-CURVA-ED` | DVT | La curva lluvia–duración (E–D) supera a la regla de un solo D* | NO_CONFIRMADA | Curva E–D TSS +0,090 con falsas alarmas 0,90 frente a +0,253 de la regla simple | #153 | ABSTENERSE | [RESULTADOS_UMBRALES_Y_FORMULAS.md](../../scripts/satelite/RESULTADOS_UMBRALES_Y_FORMULAS.md) |
| `DVT-CLIMA-NL` | DVT | Relación no lineal con rezago ONI/TNA → lluvia y temperatura del Caribe | NO_CONFIRMADA | Ningún no lineal supera al lineal estacional (p Holm 1,000); temperatura sin habilidad | — | NO_PREDECIR | [RESULTADOS_REZAGOS_NO_LINEALES.md](../../scripts/clima/RESULTADOS_REZAGOS_NO_LINEALES.md) |
| `DVT-H8-273` | DVT | La alarma de relieve calculada en la cabecera municipal representa al lote | NO_CONFIRMADA | Con la cabecera la alarma cae por debajo del azar: ΔAUC +0,35 [+0,21; +0,49] frente al lote | #273 | packages/motor-exploracion/src/alertas.py · ABSTENERSE | [RESULTADOS_H8_CABECERA.md](../../scripts/satelite/RESULTADOS_H8_CABECERA.md) |
| `DVT-CHIRPS-B` | DVT | La corrección por cuantiles de CHIRPS mejora las lluvias fuertes | NO_CONFIRMADA | p99: −0,015 [−0,114; +0,142]; empeora el total | — | ABSTENERSE | [RESULTADOS_SESGO_CHIRPS.md](../../scripts/hidro/RESULTADOS_SESGO_CHIRPS.md) |
| `DVT-CHIRPS-H1` | DVT | Las normales de CHIRPS concuerdan con las del IDEAM | CONFIRMADA | Correlación 0,98, demasiado buena para ser independiente | — | ADVERTIR | [RESULTADOS_NORMALES_CHIRPS.md](../../scripts/hidro/RESULTADOS_NORMALES_CHIRPS.md) |
| `DVT-CUENCAS-156` | DVT | Delineación automática de cuencas IDEAM con DSM de 30 m y admisión por cauce | CONFIRMADA | El filtro de admisión funciona: 7 de 26 con cobertura y solo Atrato y Putumayo admitidas; sin ajuste Putumayo daba 0,03 km² | #156 | ABSTENERSE | [RESULTADOS_DELINEACION_CUENCAS_156.md](../../docs/investigacion/RESULTADOS_DELINEACION_CUENCAS_156.md) |
| `DVT-H4B-ENSO` | DVT | ENSO (ONI) mejora el pronóstico de crecientes fuera de muestra | EN_CONTRA | La candidata gana solo en 43,1 % de estaciones: significativo, pero peor que el azar | — | NO_PREDECIR | [RESULTADOS_UMBRALES_Y_FORMULAS.md](../../scripts/satelite/RESULTADOS_UMBRALES_Y_FORMULAS.md) |
| `DVT-NOEST` | DVT | Un modelo de caudales por región natural supera al nacional | NO_CONFIRMADA | Δ mediana \|ε\| = 0,000 [−0,067; 0,000]; el nacional no se transfiere al Caribe (factor 3) | #151 | ADVERTIR | [RESULTADOS_NO_ESTACIONARIEDAD.md](../../scripts/hidro/RESULTADOS_NO_ESTACIONARIEDAD.md) |
| `DVT-ACERO-262` | DVT | Pronóstico del precio del acero corrugado (ICOCIV) | NO_CONFIRMADA | Ningún modelo supera al ingenuo de forma preregistrada | #262 | NO_PREDECIR | [RESULTADOS_ACERO_262.md](../../scripts/precios/RESULTADOS_ACERO_262.md) |
| `DVT-A4-SGC` | DVT | Apéndice A-4 de la NSR-10 frente a la capa del SGC | DESCRIPTIVA | 29 municipios con Aa o Av distinto; no se sabe cuál fuente es la vigente | #135 | ADVERTIR | [RESULTADOS_AUDITORIA_A4_VS_SGC.md](../../scripts/ingesta/nsr10/RESULTADOS_AUDITORIA_A4_VS_SGC.md) |
| `DVT-INTENSIDAD-A4` | DVT | Capas de intensidad del SGC frente al A-4 | DESCRIPTIVA | Ningún municipio con intensidad ≥ 8 en zona Baja; el PGA del SGC no es comparable con el Aa | — | ABSTENERSE | [RESULTADOS_INTENSIDAD_VS_A4.md](../../scripts/ingesta/nsr10/RESULTADOS_INTENSIDAD_VS_A4.md) |
| `DVT-H6-273` | DVT | Vías principales en terreno bajo y vías averiadas por eventos hídricos | CONFIRMADA | ρ parcial +0,12 [+0,03; +0,21], justo encima del umbral; AUC para predecir 0,48 | #273 | NO_PREDECIR | [RESULTADOS_H6_VIAS.md](../../scripts/satelite/RESULTADOS_H6_VIAS.md) |
| `DVT-INDICE-VIAL` | DVT | Índice geomorfométrico (pendiente + TWI + distancia a drenaje) para vías terciarias | NO_CONFIRMADA | No supera a la pendiente sola (ΔAUC −0,095 [−0,386; +0,091]) | #155 | ABSTENERSE | [RESULTADOS_INDICE_VIAL.md](../../scripts/satelite/RESULTADOS_INDICE_VIAL.md) |
| `DVT-V1` | DVT | La exposición vial a terreno bajo predice viviendas dañadas fuera del Caribe | NO_CONFIRMADA | ρ = 0,00 en 14 departamentos; no mejora la focalización | — | NO_PREDECIR | [RESULTADOS_V1.md](../../scripts/satelite/RESULTADOS_V1.md) |

## Límite documentado de un método o motor (11)

| Id | Ciclo | Hipótesis | Veredicto | Efecto | Issue | Motor o regla | Fuente |
|---|---|---|---|---|---|---|---|
| `DVT-SGC-UNGRD` | DVT | El mapa de amenaza del SGC ordena los municipios como los eventos de la UNGRD | CONFIRMADA | AUC 0,76 [0,68; 0,85]; la pendiente p90 sola da 0,78; Caribe 0,59 | — | ADVERTIR | [RESULTADOS_SGC_VS_UNGRD.md](../../scripts/satelite/RESULTADOS_SGC_VS_UNGRD.md) |
| `DVT-H2-273` | DVT | Índice de saturación con IGAC + estación IDEAM + cota para nivel freático ≤ 2 m | NO_CONCLUYENTE | La cadena completa no mejora al relieve solo: ΔAUC −0,06 [−0,12; +0,01]; el IGAC municipal resta | #273 | — | [RESULTADOS_H2_SATURACION.md](../../scripts/satelite/RESULTADOS_H2_SATURACION.md) |
| `DVT-REG-CAUDAL` | DVT | Caudal de diseño en sitio sin aforo por regionalización (área, lluvia, pendiente) | CONFIRMADA | Validación ciega: factor de error típico 1,75 frente a 1,88 del área sola | #151 | — | [RESULTADOS_REGIONALIZACION_CAUDALES.md](../../scripts/hidro/RESULTADOS_REGIONALIZACION_CAUDALES.md) |
| `DVT-REG-PEND` | DVT | Caudal regional por régimen de pendiente (p90): ln Q = ln a + b ln A + c ln P en montaña supera a B0 | NO_CONFIRMADA | Held-out montaña T = 10 (n = 138): factor 1,55 frente a 2,04 (B0-E) y 1,97 (B0); IC95 > 0 pero p = 0,0072 y 0,0021 no sobreviven a Holm (0,05/28) | #602 | — | [RESULTADOS_RESCATE_602.md](../../scripts/hidro/RESULTADOS_RESCATE_602.md) |
| `RVI-ESCOMBROS-E0` | DVT | Costos y coeficientes publicados para escombros | DESCRIPTIVA | Varias cifras no encontradas (escombrera, demolición de alto riesgo, asbesto, bahareque) | #389 | — | [ESCOMBROS_E0_DATOS_2026-11.md](../../docs/investigacion/ESCOMBROS_E0_DATOS_2026-11.md) |
| `DVT-H3-273` | DVT | Índice de socavación (hidrología + relieve) para puentes averiados | CONFIRMADA | AUC 0,75 [0,70; 0,81]; no supera al historial solo: +0,04 [−0,02; +0,12] | #273 | ADVERTIR | [RESULTADOS_H3_SOCAVACION.md](../../scripts/satelite/RESULTADOS_H3_SOCAVACION.md) |
| `RVI-292-UMAX` | RVI | Adoptar u_máx = 0,90 bajo gravedad como valor por defecto en zona baja | NO_CONFIRMADA | No adoptar como defecto | #292 | packages/orquestador/src/diseno_edificio_3d.py | [RESULTADOS_292_RESERVA_ZONA_BAJA.md](../../docs/memoria_calculo/RESULTADOS_292_RESERVA_ZONA_BAJA.md) |
| `RVI-HE5B-607` | RVI | El diafragma rígido equivale al semirrígido (error < 5 %) en sistemas con muros (muros; pórtico + muros) | EN_CONTRA | Error ≥ 5 % en 376/486 (muros, IC95 [73 %; 81 %]) y 465/486 (pórtico + muros, [93 %; 97 %]); ningún dominio; domina la deriva | #607 | packages/motor-analisis | [RESULTADOS_HE5B_MUROS_607.md](../../packages/motor-analisis/validacion/RESULTADOS_HE5B_MUROS_607.md) |
| `RVI-328-LIC-M0` | RVI | motor-licuacion v1 frente a 210 casos de Cetin 2018 | NO_CONFIRMADA | Sensibilidad 0,847 con IC superior de no detectados 27 %: no cumple | #328 | — | [RESULTADOS_328_LICUACION_CETIN2018.md](../../docs/memoria_calculo/RESULTADOS_328_LICUACION_CETIN2018.md) |
| `RVI-PIL-CYCU-ARENA` | RVI | motor-pilotes frente a la base CYCU (suelo granular) | NO_CONCLUYENTE | La cola baja no se puede atribuir con estos datos | #118 | — | [RESULTADOS_CYCU_ARENA_2025.md](../../packages/motor-pilotes/validacion/RESULTADOS_CYCU_ARENA_2025.md) |
| `RVI-323-GF` | RVI | El factor de ráfaga Gf es poco sensible al amortiguamiento y al periodo | NO_CONFIRMADA | Más sensible de lo previsto al amortiguamiento: 29/272 cambian con β = 0,01 | #323 | — | [RESULTADOS_323_SENSIBILIDAD_GF.md](../../docs/memoria_calculo/RESULTADOS_323_SENSIBILIDAD_GF.md) |

## Resultado informativo (no cambia el comportamiento) (30)

| Id | Ciclo | Hipótesis | Veredicto | Efecto | Issue | Motor o regla | Fuente |
|---|---|---|---|---|---|---|---|
| `DVT-DEM30-350` | DVT | El relieve a 30 m mejora la susceptibilidad andina frente a 90 m | EN_CONTRA | Δ = −0,009 [−0,014; −0,003]: empeora levemente | #350 | — | [RESULTADOS_RESOLUCION_DEM_350.md](../../scripts/satelite/RESULTADOS_RESOLUCION_DEM_350.md) |
| `DVT-H3-LOG` | DVT | Variables en logaritmo mejoran la susceptibilidad a movimientos en masa | CONFIRMADA | ΔAUC +0,015 [+0,006; +0,029] | — | — | [RESULTADOS_UMBRALES_Y_FORMULAS.md](../../scripts/satelite/RESULTADOS_UMBRALES_Y_FORMULAS.md) |
| `DVT-SIMMA-DET` | DVT | Amenaza por movimientos en masa a mayor detalle con SIMMA | DESCRIPTIVA | Inventario de detalle; sin validación | — | — | [RESULTADOS_SIMMA_DETALLE.md](../../scripts/satelite/RESULTADOS_SIMMA_DETALLE.md) |
| `DVT-BARRIDO-CARIBE` | DVT | Barrido exploratorio de relaciones municipales del Caribe | EXPLORATORIA | 39 candidatos y 3 hipótesis para preregistrar | — | — | [RESULTADOS_BARRIDO_CARIBE.md](../../scripts/satelite/RESULTADOS_BARRIDO_CARIBE.md) |
| `DVT-ESA-CCI` | DVT | Cobertura de la humedad del suelo ESA CCI sobre Colombia | DESCRIPTIVA | Barranquilla 99 % de días con dato; vacíos en selva y relieve sin causa verificada | — | — | [RESULTADOS_ESA_CCI_COBERTURA.md](../../scripts/satelite/RESULTADOS_ESA_CCI_COBERTURA.md) |
| `DVT-SESGO-REP` | DVT | El sesgo de reporte de la UNGRD explica el efecto del Caribe | NO_CONFIRMADA | Atenuación 6 %; descarte débil | — | — | [RESULTADOS_SESGO_REPORTE.md](../../scripts/satelite/RESULTADOS_SESGO_REPORTE.md) |
| `DVT-VALOR-INFO` | DVT | Valor informativo y costo de los datos (P0-P1) | CONFIRMADA | Las estrategias simples ya logran lo posible; no hace falta un método sofisticado | — | — | [RESULTADOS_VALOR_INFORMATIVO.md](../../scripts/datos/RESULTADOS_VALOR_INFORMATIVO.md) |
| `DVT-ANOM-COMP` | DVT | Modelos no medidos para anomalías de caudal (AR(2), bosque de aislamiento) | CONFIRMADA | AR(2) gana por 0,001 de AUC: no vale el cambio | — | — | [RESULTADOS_COMPARATIVO.md](../../scripts/datos/RESULTADOS_COMPARATIVO.md) |
| `DVT-COHERENCIA` | DVT | Coherencia espacio-temporal de anomalías de caudal | DESCRIPTIVA | ≈ 3 estaciones efectivas para el promedio regional mensual | — | — | [RESULTADOS_COHERENCIA.md](../../scripts/hidro/RESULTADOS_COHERENCIA.md) |
| `DVT-E1-PENDCAUCE` | DVT | La pendiente del cauce principal mejora la regionalización | NO_CONFIRMADA | Solo en pendiente > 30 % y del orden de 1 % | #155 | — | [RESULTADOS_PENDIENTE_CAUCE.md](../../scripts/hidro/RESULTADOS_PENDIENTE_CAUCE.md) |
| `DVT-H3-TERMICO` | DVT | El régimen térmico (Holdridge) mejora la regionalización de caudales | NO_CONFIRMADA | No mejora fuera de muestra | — | — | [RESULTADOS_REGIMEN_TERMICO.md](../../scripts/hidro/RESULTADOS_REGIMEN_TERMICO.md) |
| `DVT-H4A-ENSO` | DVT | Efecto de ENSO (ONI) sobre las crecientes máximas, dentro de la muestra | CONFIRMADA | 29,2 % de estaciones con efecto frente a 5 % esperado (p Holm 0,003) | — | — | [RESULTADOS_UMBRALES_Y_FORMULAS.md](../../scripts/satelite/RESULTADOS_UMBRALES_Y_FORMULAS.md) |
| `DVT-AGREGADOS-B1` | DVT | El precio de agregados se asocia con canteras ANM | NO_CONFIRMADA | Nulo en 140 provincias | — | — | [RESULTADOS_AGREGADOS_CANTERAS.md](../../scripts/precios/RESULTADOS_AGREGADOS_CANTERAS.md) |
| `DVT-P3P4` | DVT | Transmisión TRM/WTI e intervalo Monte Carlo del costo (ICOCIV) | CONFIRMADA | Cobertura 0,79 del intervalo 80 % a 6 meses; costo en riesgo 6-8 %; transmisión no significativa | #113 | — | [RESULTADOS_P3_P4.md](../../scripts/precios/RESULTADOS_P3_P4.md) |
| `DVT-REGIMEN-ACERO` | DVT | Régimen del precio del acero con cadenas de Markov | NO_CONFIRMADA | Resultado nulo | #266 | — | [RESULTADOS_REGIMEN_ACERO.md](../../scripts/precios/RESULTADOS_REGIMEN_ACERO.md) |
| `DVT-A4-BRECHA-B1` | DVT | Los municipios con brecha A-4/SGC son más vulnerables | NO_CONFIRMADA | B1 no se cumple | #135 | — | [RESULTADOS_BRECHA_NORMATIVA.md](../../scripts/ingesta/nsr10/RESULTADOS_BRECHA_NORMATIVA.md) |
| `DVT-CATALOGO-A4` | DVT | El catálogo de sismos del SGC concuerda con el Aa | CONFIRMADA | C1 ρ +0,21 [+0,11; +0,34] débil; C2 mal definido | — | — | [RESULTADOS_CATALOGO_SISMOS_VS_A4.md](../../scripts/ingesta/nsr10/RESULTADOS_CATALOGO_SISMOS_VS_A4.md) |
| `DVT-SISM-HIST` | DVT | El mapa municipal de intensidad máxima se reproduce desde sus puntos | NO_CONFIRMADA | No se reproduce; no implica que el mapa esté mal | — | — | [RESULTADOS_SISMICIDAD_HISTORICA.md](../../scripts/ingesta/nsr10/RESULTADOS_SISMICIDAD_HISTORICA.md) |
| `DVT-C1-VIASHAND` | DVT | Exposición de la red vial principal a terreno bajo (HAND) en el Caribe | NO_CONFIRMADA | Mediana +0,029 [−0,001; +0,074]; no se cumple por poco | — | — | [RESULTADOS_VIAS_HAND.md](../../scripts/satelite/RESULTADOS_VIAS_HAND.md) |
| `DVT-V1-PERU` | DVT | Réplica de V1 en Perú (SINPAD) | NO_CONFIRMADA | RR 1,09 con límite inferior 0,99; costa positiva y sierra negativa | #110 | — | [RESULTADOS_V1_PERU.md](../../scripts/regional/RESULTADOS_V1_PERU.md) |
| `RVI-F3-275` | RVI | Confiabilidad bajo gravedad de pórticos NSR-10 (β ≥ 3,8) | CONFIRMADA | H-F3a: mediana de β ≥ 3,8 en las tres zonas | #276 | — | [RESULTADOS_F3_CONFIABILIDAD.md](../../docs/memoria_calculo/RESULTADOS_F3_CONFIABILIDAD.md) |
| `RVI-F3B-275` | RVI | Confiabilidad sin censura: dispersión de β entre zonas y alturas | CONFIRMADA | H-F3b-1/2/3 confirmadas; puerta de calidad 100 % concordancia | #276 | — | [RESULTADOS_F3B_SIN_CENSURA.md](../../docs/memoria_calculo/RESULTADOS_F3B_SIN_CENSURA.md) |
| `RVI-324C-CIM` | RVI | La cimentación de los edificios redimensionados por viento | NO_CONFIRMADA | Predicciones de Wilmer refutadas (+0,24 pp; 0/11 por excentricidad); con 100 kPa de 9-12 pisos no caben zapatas aisladas | #324 | — | [RESULTADOS_324C_CIMENTACION_VIENTO.md](../../docs/memoria_calculo/RESULTADOS_324C_CIMENTACION_VIENTO.md) |
| `RVI-333-H5H6` | RVI | Costo real de la transición de cimentación | CONFIRMADA | Zapata rectangular resuelve 5/5 con 200 kPa; losa rígida infactible 0/11 con 100 kPa | #333 | — | [RESULTADOS_333_H5_H6.md](../../docs/memoria_calculo/RESULTADOS_333_H5_H6.md) |
| `RVI-333-H7H8` | RVI | Qué explica que las zapatas no quepan | NO_CONFIRMADA | La regla N ≥ 11 o P > 3.500 kN falla en ambos sentidos | #333 | — | [RESULTADOS_333_H7_H8.md](../../docs/memoria_calculo/RESULTADOS_333_H7_H8.md) |
| `RVI-617-G2-ADV` | RVI | Búsqueda adversarial de invariantes encuentra violaciones que el muestreo aleatorio no ve | CONFIRMADA | B gana en 2 de 5 funciones (umbral preregistrado: 2); 1 error numérico del motor de pilotes corregido (fuste sobrestimado 0,3 %); 5 propiedades del método documentadas | #617 | — | [RESULTADOS_617_G2_ADVERSARIAL.md](../../scripts/evaluacion/adversarial/RESULTADOS_617_G2_ADVERSARIAL.md) |
| `RVI-DOCLING-A2` | RVI | Docling extrae mejor que pypdf las tablas del A.2 | CONFIRMADA | +3,4 puntos (2 de 59 fichas); 32/32 filas de la Tabla A.2.3-2; no decodifica ecuaciones | — | — | [RESULTADOS_DOCLING_A2.md](../../scripts/ingesta/nsr10/RESULTADOS_DOCLING_A2.md) |
| `DVT-COSTO-PARAM` | RVI | Costo paramétrico de pavimentos y periodo de retorno de alcantarillas | CONFIRMADA | T* = 100 años en 56 de 60 combinaciones; encontró el error de unidades de motor-vias (#103) | #139 | — | [RESULTADOS_COSTO_PARAMETRICO.md](../../scripts/precios/RESULTADOS_COSTO_PARAMETRICO.md) |
| `RVI-292W-VIENTO` | RVI | El viento B.6 no cambia el refuerzo de pórticos de zona baja con losa | CONFIRMADA | 0/86, IC95 [0; 4,3 %] | #292 | — | [RESULTADOS_292W_VIENTO_ZONA_BAJA.md](../../docs/memoria_calculo/RESULTADOS_292W_VIENTO_ZONA_BAJA.md) |
| `RVI-CURADURIA-213` | RVI | Cuántas etiquetas hacen falta para clasificar fisuras | CONFIRMADA | Con 400 etiquetas, típicos 0,767 frente a azar 0,747: la curaduría aporta poco | #213 | — | [RESULTADO_CURADURIA.md](../../docs/forense/RESULTADO_CURADURIA.md) |

## Abierta: falta evaluarla (2)

| Id | Ciclo | Hipótesis | Veredicto | Efecto | Issue | Motor o regla | Fuente |
|---|---|---|---|---|---|---|---|
| `DVT-F1-FILO` | DVT | Cribado hidroeléctrico a filo de agua | DESCRIPTIVA | 256 cuencas, 68 % con tramo candidato; sin validación externa | #152 | — | [RESULTADOS_F1_FILO_DE_AGUA.md](../../scripts/hidro/RESULTADOS_F1_FILO_DE_AGUA.md) |
| `DVT-LIT-CAUDAL` | DVT | Ecuaciones de caudal máximo de la literatura | NO_EVALUABLE | Ninguna evaluable (acceso al texto y rango de validez) | #154 | — | [RESULTADOS_LITERATURA_CAUDALES.md](../../scripts/hidro/RESULTADOS_LITERATURA_CAUDALES.md) |

## Reglas de abstención

Se publican en `packages/contrato-motor/contrato_motor/reglas_abstencion.json` y se consultan con `contrato_motor.abstencion.reglas_aplicables(contexto)`.

| Regla | Acción | Cuándo | Mensaje |
|---|---|---|---|
| `AB-DVT-H5-273` | ADVERTIR | uso ∈ {priorizar_riesgo_municipal}; indicador ∈ {Aa} | El Aa de la NSR-10 sirve para diseñar, no para priorizar el riesgo municipal: no ordena el daño reportado 2019-2024, que fue 73 % hídrico y 0,4 % sísmico (H5, #273). |
| `AB-DVT-H2B-273` | ABSTENERSE | tema ∈ {nivel_freatico_por_relieve}; terreno ∈ {fuera_de_llanura, andino} | Fuera de llanura la alarma de relieve no está validada (falló en Quindío, H2b; sensibilidad 0,15 fuera de llanura, H2c): mida el nivel freático en el lote. |
| `AB-DVT-H8-273` | ABSTENERSE | tema ∈ {nivel_freatico_por_relieve}; ubicacion ∈ {cabecera, municipio} | Sin el punto del lote no evalúo la alarma de nivel freático: con la cabecera municipal queda por debajo del azar (H8). Su silencio no significa nivel profundo. |
| `AB-DVT-H3-273` | ADVERTIR | tema ∈ {socavacion_puentes}; hay_historial ∈ {True} | Donde ya hay historial de puentes averiados, el índice de socavación no agrega información demostrada al historial (H3 C2). |
| `AB-DVT-H4-273` | ADVERTIR | tema ∈ {movimientos_en_masa}; ubicacion ∈ {cabecera, municipio} | El conteo de movimientos en masa cambia en promedio 49 % según dónde caiga el punto dentro del municipio (H4): use la ubicación del lote. |
| `AB-DVT-H6-273` | NO_PREDECIR | indicador ∈ {exposicion_vial}; uso ∈ {predecir, focalizar} | La exposición vial se asocia débilmente con vías averiadas, pero no predice (AUC 0,48, H6) ni mejora la focalización (V1). |
| `AB-DVT-T1-LLUVIA5D` | ABSTENERSE | tema ∈ {umbral_lluvia_movimientos}; region ∈ {caribe} | En el Caribe no hay umbral de lluvia calibrado (63 eventos de calibración, menos de 100): no doy una señal de lluvia para movimientos en masa ahí. |
| `AB-DVT-T3-CURVA-ED` | ABSTENERSE | tema ∈ {umbral_lluvia_movimientos}; metodo ∈ {curva_E_D} | La curva E–D calibrada alerta casi todos los días (falsas alarmas 0,90) y no supera a la regla simple de 5 días: no la uso. |
| `AB-DVT-H2-ED-ONI` | ABSTENERSE | tema ∈ {umbral_lluvia_movimientos}; predictor ∈ {ONI} | Agregar ONI y pendiente al umbral de lluvia lo empeora de forma significativa (ΔTSS −0,031): no lo uso. |
| `AB-DVT-H4B-ENSO` | NO_PREDECIR | uso ∈ {pronosticar_crecientes}; predictor ∈ {ONI, ENSO} | ENSO se asocia con las crecientes dentro de la muestra, pero falló fuera de muestra (H4b): no pronostico crecientes con el ONI. |
| `AB-DVT-M2-SIMMA` | ABSTENERSE | uso ∈ {dimensionar_contencion}; fuente ∈ {SIMMA} | El inventario SIMMA no tiene volumen ni fecha y la muestra no es probabilística: no sirve para dimensionar obras de contención. |
| `AB-DVT-CLIMA-NL` | NO_PREDECIR | uso ∈ {pronosticar_temperatura, pronosticar_lluvia}; predictor ∈ {ONI, TNA} | Con ONI y TNA no hay habilidad para pronosticar la temperatura del Caribe, y los modelos no lineales no mejoran la lluvia: no doy ese pronóstico. |
| `AB-DVT-REG-B0` | ABSTENERSE | tema ∈ {caudal_especifico_regional}; region ∈ {amazonia} | No doy un caudal de tamizaje en la Amazonía: ninguna de las 257 estaciones calibradas está en esa región (#151). |
| `AB-DVT-NOEST` | ADVERTIR | tema ∈ {caudal_regionalizado}; region ∈ {caribe} | El modelo de caudales no se transfiere bien al Caribe (error de factor 3): tómelo solo como orden de magnitud y busque aforos. |
| `AB-DVT-CHIRPS-B` | ABSTENERSE | accion ∈ {corregir_chirps_por_cuantiles} | No corrijo CHIRPS por cuantiles: no mejora las lluvias fuertes y empeora el total (Etapa B). |
| `AB-DVT-CHIRPS-H1` | ADVERTIR | fuente ∈ {CHIRPS}; uso ∈ {evidencia_exactitud_sin_estaciones} | El acuerdo de CHIRPS con el IDEAM no es independiente (CHIRPS se calibra con estaciones): no prueba su exactitud donde no hay estaciones. |
| `AB-DVT-CUENCAS-156` | ABSTENERSE | tema ∈ {area_de_cuenca}; admision ∈ {no_admitida, sin_verificar} | No reporto el área de una cuenca delineada automáticamente que no pasó la admisión (cobertura, cauce identificado en tres radios y estabilidad de área): puede ser otro cauce (#156). |
| `AB-DVT-SGC-UNGRD` | ADVERTIR | tema ∈ {amenaza_movimientos_sgc}; region ∈ {caribe} | En el Caribe el mapa de amenaza del SGC ordena poco los eventos reportados (AUC 0,59, sin intervalo). |
| `AB-DVT-SUSC-MUN` | ABSTENERSE | tema ∈ {susceptibilidad_municipal}; region ∈ {andina, pacifica} | El índice de susceptibilidad no concuerda con el SGC en la región Andina y es contrario en la Pacífica: ahí uso solo el mapa oficial. |
| `AB-DVT-GEN-349-A1` | ADVERTIR | tema ∈ {susceptibilidad_municipal}; departamento ∈ {Cundinamarca, Huila, Quindío} | En este departamento el modelo de susceptibilidad falla al validarlo dejándolo fuera (#349): use el mapa oficial y estudios locales. |
| `AB-DVT-INDICE-VIAL` | ABSTENERSE | uso ∈ {priorizar_vias_terciarias}; indicador ∈ {indice_geomorfometrico_I3} | El índice geomorfométrico vial no ordena mejor que la pendiente sola ni que el azar de forma detectable: no lo uso para priorizar tramos. |
| `AB-DVT-V1` | NO_PREDECIR | indicador ∈ {exposicion_vial}; uso ∈ {focalizar_vivienda} | La exposición vial no predice viviendas dañadas fuera del Caribe (V1, ρ = 0,00): no la uso para focalizar. |
| `AB-DVT-A4-SGC` | ADVERTIR | tema ∈ {aa_municipal}; discrepancia_a4_sgc ∈ {True} | Para este municipio el Apéndice A-4 y la capa del SGC dan valores distintos y no está verificado cuál es el vigente: confirme con la curaduría. |
| `AB-DVT-INTENSIDAD-A4` | ABSTENERSE | accion ∈ {comparar_pga_sgc_con_aa} | El PGA «esperado» del SGC es otro producto, sin periodo de retorno documentado: no lo comparo con el Aa de la NSR-10. |
| `AB-DVT-AERO-332` | ADVERTIR | tema ∈ {altura_aeronautica} | La capa de superficies aeronáuticas orienta y no autoriza: no reemplaza el permiso de la Aerocivil ni la licencia de construcción. |
| `AB-DVT-ACERO-262` | NO_PREDECIR | uso ∈ {pronosticar_precio}; insumo ∈ {acero} | Ningún modelo probado pronostica el precio del acero mejor que «igual al último mes» (#262, #266): doy el rango de variación, no un pronóstico. |
| `AB-RVI-HE5-274` | ADVERTIR | tema ∈ {diafragma_rigido}; sistema ∈ {muros, combinado, dual} | La equivalencia del diafragma rígido se midió solo en pórticos sin muros (HE5). Con muros (HE5b, #607) no se confirmó: el rígido cambió cortantes o derivas ≥ 5 % en 77 % (muros) y 96 % (pórtico + muros) de los edificios, sobre todo en las columnas lejos de los muros. Use el modelo semirrígido o verifique la deriva de esas columnas. |
| `AB-RVI-330-LIC-V2` | ADVERTIR | tema ∈ {licuacion}; magnitud ∈ {mw_menor_7} | Para sismos de Mw < 7 el motor de licuación no está medido (solo 2 sondeos en la base): el resultado no tiene validación en ese rango. |
