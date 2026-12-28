# Matriz de coherencia entre motores y datos

Generado por `scripts/inventario/matriz_coherencia.py` desde [coherencia_motores.json](coherencia_motores.json); no editar a mano. Dos nodos se conectan cuando una magnitud que produce uno (con su unidad) es una que consume el otro. **Coherente no significa probado**: una conexión coherente dice que la magnitud y la unidad coinciden; una cadena probada tiene una prueba, ejecutada en CI, que pasa el resultado de un motor al siguiente.

- Motores implementados: 34; con declaración completa: 24; **pendientes de declarar: 10** (`motor-vias`, `motor-columnas`, `motor-topologia`, `motor-gerencia`, `motor-vulnerabilidad-vivienda`, `motor-priorizacion`, `motor-cargas`, `motor-escombros`, `motor-existentes`, `motor-deformacion`). Lo no declarado no genera conexiones: no se infiere nada.
- Motores futuros (planificados o bloqueados): 5. Nunca se cuentan como funcionando.
- Magnitudes del vocabulario: 99, cada una con unidad y dominio físico.

## Cuántas conexiones y cadenas cierran

Camino simple = sin repetir nodo. «Solo implementados» no incluye ningún motor futuro; «con futuros» son los adicionales que aparecerían al construirlos.

| Nodos en la cadena | Solo implementados | Adicionales con motores futuros |
|---|---|---|
| 2 (pares) | 31 | 17 |
| 3 (cadenas) | 48 | 25 |
| 4 (cadenas) | 45 | 29 |

Probadas de extremo a extremo: **1**.

## Cadenas probadas

- `orquestador -> motor-analisis -> motor-concreto` — prueba: `packages/dag-proyecto/tests/test_motores_reales.py::test_la_cadena_recorre_los_tres_motores_en_orden`

## Conexiones entre nodos implementados

Vía: **endpoint** = ambos lados son campos del contrato HTTP; **adaptador** = exige una transformación escrita aparte (combinar cargas, armar la malla); **paquete** = solo desde Python.

| Origen | Destino | Magnitudes | Vía |
|---|---|---|---|
| `motor-analisis` | `motor-concreto` | reaccion_vertical_kn | adaptador |
| `motor-analisis` | `motor-pilotes` | reaccion_vertical_kn | endpoint |
| `motor-analisis` | `motor-acero-frio` | momento_flector_knm | endpoint |
| `orquestador` | `motor-analisis` | seccion_columna_mm, seccion_viga_mm | adaptador |
| `orquestador` | `motor-concreto` | seccion_columna_mm | endpoint |
| `orquestador` | `motor-apu` | seccion_columna_mm, seccion_viga_mm | paquete |
| `orquestador` | `motor-estructural` | seccion_columna_mm | endpoint |
| `orquestador` | `optimizador-portico` | costo_directo_cop, deriva_relativa | paquete |
| `motor-concreto` | `motor-geotecnia` | presion_contacto_kpa | adaptador |
| `motor-concreto` | `optimizador-portico` | co2e_kg, costo_directo_cop, masa_acero_kg, razon_demanda_capacidad, volumen_concreto_m3 | paquete |
| `motor-suelos` | `motor-concreto` | peso_unitario_kn_m3 | endpoint |
| `motor-suelos` | `motor-geotecnia` | peso_unitario_kn_m3 | endpoint |
| `motor-suelos` | `motor-pilotes` | peso_unitario_kn_m3 | endpoint |
| `motor-geotecnia` | `motor-concreto` | asentamiento_admisible_mm, q_adm_kpa | endpoint |
| `motor-geotecnia` | `optimizador-portico` | razon_demanda_capacidad | paquete |
| `motor-redes` | `motor-fluidos` | caudal_m3s | paquete |
| `motor-apu` | `optimizador-portico` | costo_directo_cop | paquete |
| `motor-geopot` | `orquestador` | coef_aceleracion_aa, coef_velocidad_av | paquete |
| `motor-estatica` | `motor-concreto` | reaccion_vertical_kn | adaptador |
| `motor-estatica` | `motor-pilotes` | reaccion_vertical_kn | endpoint |
| `motor-estatica` | `motor-acero-frio` | fuerza_axial_kn, fuerza_cortante_kn, momento_flector_knm | endpoint |
| `motor-exploracion` | `motor-concreto` | nivel_freatico_m | endpoint |
| `motor-exploracion` | `motor-suelos` | nivel_freatico_m | endpoint |
| `motor-exploracion` | `motor-geotecnia` | nivel_freatico_m | endpoint |
| `motor-exploracion` | `motor-licuacion` | nivel_freatico_m | endpoint |
| `motor-exploracion` | `motor-pilotes` | nivel_freatico_m | endpoint |
| `motor-pilotes` | `motor-concreto` | asentamiento_admisible_mm | endpoint |
| `motor-pilotes` | `motor-geotecnia` | asentamiento_mm | endpoint |
| `motor-pilotes` | `optimizador-portico` | razon_demanda_capacidad | paquete |
| `motor-acero-frio` | `optimizador-portico` | razon_demanda_capacidad | paquete |
| `dato-factores-emision` | `motor-concreto` | factor_emision_kgco2e_kg | paquete |

## Conexiones que abrirían los motores futuros

| Origen | Destino | Magnitudes |
|---|---|---|
| `motor-analisis` | `futuro-columna-circular` | momento_flector_knm, reaccion_vertical_kn |
| `motor-analisis` | `futuro-pilotes` | reaccion_vertical_kn |
| `motor-geopot` | `futuro-cortante-basal-espectro-local` | coef_aceleracion_aa, coef_velocidad_av |
| `motor-geopot` | `futuro-sustituto-seccion-portico` | coef_aceleracion_aa, coef_velocidad_av |
| `motor-estatica` | `futuro-columna-circular` | momento_flector_knm, reaccion_vertical_kn |
| `motor-estatica` | `futuro-pilotes` | reaccion_vertical_kn |
| `motor-exploracion` | `futuro-pilotes` | nivel_freatico_m |
| `futuro-columna-circular` | `optimizador-portico` | masa_acero_kg, razon_demanda_capacidad, volumen_concreto_m3 |
| `futuro-losas` | `optimizador-portico` | masa_acero_kg, razon_demanda_capacidad, volumen_concreto_m3 |
| `futuro-pilotes` | `optimizador-portico` | razon_demanda_capacidad |
| `dato-microzonificacion-local` | `futuro-cortante-basal-espectro-local` | coef_espectro_local |
| `dato-microzonificacion-local` | `futuro-sustituto-seccion-portico` | coef_espectro_local |
| `futuro-sustituto-seccion-portico` | `motor-analisis` | seccion_columna_mm, seccion_viga_mm |
| `futuro-sustituto-seccion-portico` | `motor-concreto` | seccion_columna_mm |
| `futuro-sustituto-seccion-portico` | `motor-apu` | seccion_columna_mm, seccion_viga_mm |
| `futuro-sustituto-seccion-portico` | `motor-estructural` | seccion_columna_mm |
| `futuro-sustituto-seccion-portico` | `optimizador-portico` | costo_directo_cop |

## Huecos

**Magnitudes que algún nodo consume y ninguno produce** (las aporta el usuario o un estudio externo): `aceleracion_pico_g`, `angulo_friccion_deg`, `angulo_medido`, `armadura_plana`, `barra_axial`, `bloque_friccion`, `cable_cargado`, `carga_muerta_kn_m`, `carga_viva_kn_m`, `caudal_medio_m3_dia`, `cohesion_kpa`, `coliformes_fecales_nmp_100ml`, `columna_pandeo`, `cuerpo_rigido_3d`, `cuerpos_rigidos_planos`, `dbo5_afluente_mg_l`, `estado_esfuerzos`, `estratos_arcilla`, `geometria_portico`, `grupo_uso`, `magnitud_momento_mw`, `modulo_balasto_kn_m3`, `municipio_codigo_dane`, `observaciones_poligonal`, `perfil_c_formado_frio`, `perfil_spt`, `perfil_suelo_clase`, `problema_numerico`, `razon_amortiguamiento`, `red_hidraulica`, `red_rociadores`, `seccion_compuesta`, `seccion_rectangulos`, `secciones_transversales`, `temperatura_agua_c`, `triangulo_medido`, `vector_sobre_plano`, `velocidad_basica_viento_m_s`.

**Magnitudes que algún nodo produce y ninguno consume** (hoy salen de la cadena sin uso): `angulo_giro_rad`, `area_espejo_lagunas_m2`, `capacidad_pilote_kn`, `carga_critica_pandeo_kn`, `caudal_agua_lpm`, `componentes_vector`, `coordenadas_planas_m`, `cortante_basal_kn`, `curva_horizontal`, `dbo5_efluente_mg_l`, `direccion_plana`, `error_numerico_pct`, `esfuerzo_cortante_mpa`, `esfuerzo_efectivo_vertical_kpa`, `esfuerzo_normal_mpa`, `esfuerzo_principal_mpa`, `factor_seguridad_talud`, `frontera_pareto`, `fs_licuacion_minimo`, `fuerza_barra_kn`, `fuerza_friccion_critica_kn`, `golpe_ariete_pico_m`, `lpi`, `momento_inercia_m4`, `periodo_natural_s`, `presion_absoluta_pa`, `presion_agua_kpa`, `presion_m`, `presion_viento_pa`, `q_ult_kpa`, `resistencia_axial_kn`, `resistencia_flexion_knm`, `tension_cable_kn`, `triangulo_resuelto`, `velocidad_agua_tuberia_m_s`, `velocidad_ms`, `volumen_movimiento_tierra_m3`.

## Nodos

| Nodo | Tipo | Estado | Declaración | Entradas | Salidas | En cadena probada |
|---|---|---|---|---|---|---|
| `dato-factores-emision` | dato | implementado | completa | 0 | 1 | no |
| `dato-microzonificacion-local` | dato | implementado | completa | 0 | 1 | no |
| `motor-acero-frio` | motor | implementado | completa | 4 | 3 | no |
| `motor-analisis` | motor | implementado | completa | 5 | 2 | sí |
| `motor-apu` | motor | implementado | completa | 2 | 1 | no |
| `motor-aquai` | motor | implementado | completa | 4 | 2 | no |
| `motor-cargas` | motor | implementado | **?** pendiente | 0 | 0 | no |
| `motor-columnas` | motor | implementado | **?** pendiente | 0 | 0 | no |
| `motor-concreto` | motor | implementado | completa | 10 | 7 | sí |
| `motor-deformacion` | motor | implementado | **?** pendiente | 0 | 0 | no |
| `motor-dinamica` | motor | implementado | completa | 1 | 1 | no |
| `motor-escombros` | motor | implementado | **?** pendiente | 0 | 0 | no |
| `motor-estatica` | motor | implementado | completa | 6 | 8 | no |
| `motor-estructural` | motor | implementado | completa | 1 | 1 | no |
| `motor-existentes` | motor | implementado | **?** pendiente | 0 | 0 | no |
| `motor-exploracion` | motor | implementado | completa | 1 | 1 | no |
| `motor-fluidos` | motor | implementado | completa | 1 | 2 | no |
| `motor-geometria` | motor | implementado | completa | 3 | 3 | no |
| `motor-geopot` | motor | implementado | completa | 1 | 2 | no |
| `motor-geotecnia` | motor | implementado | completa | 7 | 5 | no |
| `motor-gerencia` | motor | implementado | **?** pendiente | 0 | 0 | no |
| `motor-incendios` | motor | implementado | completa | 1 | 3 | no |
| `motor-licuacion` | motor | implementado | completa | 4 | 2 | no |
| `motor-numerico` | motor | implementado | completa | 1 | 1 | no |
| `motor-pilotes` | motor | implementado | completa | 7 | 4 | no |
| `motor-priorizacion` | motor | implementado | **?** pendiente | 0 | 0 | no |
| `motor-redes` | motor | implementado | completa | 1 | 4 | no |
| `motor-resistencia` | motor | implementado | completa | 4 | 5 | no |
| `motor-suelos` | motor | implementado | completa | 1 | 2 | no |
| `motor-topologia` | motor | implementado | **?** pendiente | 0 | 0 | no |
| `motor-topovia` | motor | implementado | completa | 2 | 3 | no |
| `motor-vias` | motor | implementado | **?** pendiente | 0 | 0 | no |
| `motor-viento` | motor | implementado | completa | 1 | 1 | no |
| `motor-vulnerabilidad-vivienda` | motor | implementado | **?** pendiente | 0 | 0 | no |
| `optimizador-portico` | motor | implementado | completa | 11 | 7 | no |
| `orquestador` | motor | implementado | completa | 7 | 4 | sí |
| `futuro-columna-circular` | motor | planificado | completa | 2 | 3 | no |
| `futuro-cortante-basal-espectro-local` | motor | planificado | completa | 4 | 1 | no |
| `futuro-losas` | motor | planificado | completa | 3 | 3 | no |
| `futuro-pilotes` | motor | bloqueado (bloqueado: El corpus no tiene norma específica de pilotes (AASHTO LRFD, FHWA); sin ella el motor tendría que inventar criterios.) | completa | 3 | 2 | no |
| `futuro-sustituto-seccion-portico` | motor | planificado | completa | 5 | 3 | no |

## Qué se valida hacia el futuro

- `--verificar` (en CI) falla si el documento está desactualizado, si una evidencia («ruta::texto») ya no existe en el código, si aparece un paquete `motor-*` sin figurar aquí, si un motor con endpoints queda «pendiente» sin estar en la lista `SIN_DECLARAR` (que solo puede bajar) o sus endpoints difieren de los del router, o si una cadena probada no apunta a una prueba que el CI ejecuta y que declara esos mismos nodos (`@pytest.mark.cadena`).
- `--validar-declaracion` revisa la declaración de un motor o dato nuevo antes de añadirlo: magnitudes del vocabulario, accesos y evidencia vigente.
- `--validar-valores` (y la función `validar_valor`) rechaza datos fuera del dominio físico de su magnitud: negativos donde no cabe, no finitos, por encima del máximo (p. ej. aceleración pico > 2 g, ángulo de fricción > 90°).

## Límites

- La coincidencia de magnitudes es condición necesaria, no suficiente: una conexión puede exigir un adaptador (columna «vía») o supuestos que el contrato de cada motor declara.
- La matriz no mide si una cadena es correcta; eso lo hacen las condiciones 1 y 2 del [registro de motores](REGISTRO_MOTORES.md).
