# Inventario de cadenas de ejecución (#221, fase 1)

Generado por `scripts/inventario/cadenas_ejecucion.py`; no editar a mano. Análisis **estático** (AST + imports): dice qué pasos hay y de qué tipo, **no cuánto tardan**. El orden de trabajo lo da latencia × frecuencia medidas (fase 1, paso 2), nunca este conteo solo. Ver el docstring para la definición de paso, tipo y etiqueta.

- Código analizado: 1,221 módulos, 6,299 funciones (sin pruebas).
- Puntos de entrada: 246 endpoints y 539 pipelines fuera de línea.
- **Candidatas a flujo atómico (≥ 4 pasos secuenciales): 161** (19 endpoints, 142 pipelines).
- Cadenas futuras con ≥ 4 motores que pasan por un motor planificado o bloqueado: **66** (solo nodos declarados en `docs/coherencia_motores.json`).
- Resolución de los pasos: externo 1564, import 621, local 1043, por_nombre 216 (`por_nombre` = función única en el repo con ese nombre; revisar si un paso parece fuera de lugar).

## Etiquetas de las candidatas

| Etiqueta | Candidatas | Qué permite |
|---|---|---|
| `con_efectos` | 143 | llave de idempotencia (no caché) |
| `con_LLM` | 10 | caché por hash de prompt + modelo + contexto, con aviso |
| `dependiente_de_norma` | 58 | caché con la versión de la norma en la llave (#193) |
| `dependiente_de_datos` | 145 | caché con la versión/fecha del dato (catálogo, tabla) en la llave |
| `pura` | 1 | caché directa |
| `sin_clasificar` | 0 | revisar a mano |

Con caché ya existente en la secuencia: 44 de 161.

## Por familia

| Familia | Cadenas | Candidatas | Con LLM | Con efectos |
|---|---|---|---|---|
| scripts/ingesta | 243 | 49 | 0 | 236 |
| motor | 224 | 6 | 0 | 2 |
| scripts/satelite | 73 | 25 | 0 | 69 |
| scripts/evaluacion | 59 | 26 | 12 | 45 |
| scripts/hidro | 40 | 9 | 0 | 37 |
| scripts/memorias_sinteticas | 19 | 2 | 0 | 19 |
| scripts/precios | 19 | 5 | 0 | 18 |
| scripts/inventario | 19 | 3 | 0 | 14 |
| scripts/mantenimiento | 10 | 3 | 0 | 8 |
| orquestador | 9 | 6 | 0 | 0 |
| scripts/regional | 9 | 2 | 0 | 6 |
| precios | 7 | 4 | 0 | 4 |
| scripts/presupuesto | 6 | 4 | 0 | 6 |
| scripts/secop | 5 | 4 | 0 | 5 |
| scripts/aeronautico | 5 | 0 | 0 | 4 |
| scripts/macro | 4 | 2 | 0 | 3 |
| scripts/datos | 4 | 0 | 0 | 4 |
| rag | 3 | 2 | 2 | 2 |
| scripts/rag | 3 | 2 | 0 | 1 |
| sistema | 2 | 1 | 0 | 0 |
| scripts/excavacion | 2 | 2 | 0 | 2 |
| scripts/clima | 2 | 1 | 0 | 2 |
| scripts/_archivo | 2 | 1 | 0 | 2 |
| scripts/investigacion | 2 | 0 | 0 | 1 |
| scripts/respaldo | 2 | 0 | 0 | 2 |
| scripts/medicion | 2 | 0 | 0 | 1 |
| scripts/surrogate_zapata | 2 | 0 | 0 | 2 |
| vision | 1 | 0 | 0 | 0 |
| scripts/web | 1 | 1 | 0 | 1 |
| scripts/incendios | 1 | 1 | 0 | 1 |
| scripts/viento | 1 | 0 | 0 | 1 |
| scripts/forense | 1 | 0 | 0 | 1 |
| scripts/finetuning | 1 | 0 | 0 | 1 |
| scripts/demo | 1 | 0 | 0 | 0 |
| scripts/tierras | 1 | 0 | 0 | 0 |

## Endpoints candidatos (los que ve el usuario)

| Entrada | Pasos | Etiquetas | Caché | Secuencia |
|---|---|---|---|---|
| `POST /orquestador/portico-punta-a-punta` | 147 | dependiente_de_norma | no | proyecto_por_pisos[motor] → columnas_distintas_por_obra[motor] → _capacidad[motor] → _ctx_sismico[motor] → evaluar_asignacion[motor] → _linealizar[motor] → _resolver_milp[motor] → _analizar_asignacion[motor] → _corregir[motor] → _linealizar[motor] → evaluar_asignacion[motor] → _linealizar[motor] → … (+135) |
| `POST /orquestador/edificio-3d/diseno` | 113 | dependiente_de_norma | no | _masa_nivel[motor] → lados_columna[motor] → _rect[motor] → cargas_nivel[motor] → aportes_losa[motor] → _media[motor] → aportes_losa[motor] → _media[motor] → cargas_nivel[motor] → lados_columna[motor] → modos[motor] → _periodos_dir[motor] → … (+101) |
| `POST /consultar` | 67 | con_efectos, con_LLM, dependiente_de_norma, dependiente_de_datos | sí | _plan_usuario[bd] → _uso_sb.rpc().execute[bd] → _devolver_cupo[bd] → _cache_consultar.get[cache] → _informe_sitio_directo[bd] → es_urbanismo_local[bd] → embed_query[cache] → _centroides[embeddings] → _suposicion_confirmada[bd] → embed_query[cache] → normas_fuera_de_alcance[bd] → search_knowledge[bd] → … (+55) |
| `POST /orquestador/edificio-3d/cimentacion` | 59 | dependiente_de_norma | no | _masa_nivel[motor] → lados_columna[motor] → _rect[motor] → cargas_nivel[motor] → aportes_losa[motor] → _media[motor] → aportes_losa[motor] → _media[motor] → cargas_nivel[motor] → lados_columna[motor] → modos[motor] → _periodos_dir[motor] → … (+47) |
| `POST /ask` | 49 | con_efectos, con_LLM, dependiente_de_norma, dependiente_de_datos | sí | _plan_usuario[bd] → _uso_sb.rpc().execute[bd] → _devolver_cupo[bd] → _cache_ask.get[cache] → _informe_sitio_directo[bd] → _cache_l1.get[cache] → sb.table().select().eq().limit().execute[bd] → _cache_l1.set[cache] → _con_plugins[bd] → _llamar_groq[llm] → openai_client.chat.completions.create[llm] → embed_query[cache] → … (+37) |
| `POST /orquestador/portico-integral` | 39 | dependiente_de_norma | no | _capacidad[motor] → _ctx_sismico[motor] → _tabla_secciones[motor] → _modelo[motor] → construir_plantilla[motor] → alturas_nivel_m[motor] → viva_sismica_kn_m[motor] → pesos_nivel_kn[motor] → parametros_espectro[motor] → peso_base_kn[motor] → fuerzas_vectorizadas[motor] → pesos_columna_kn[motor] → … (+27) |
| `POST /orquestador/portico-pareto` | 34 | dependiente_de_norma | no | _capacidad[motor] → _ctx_sismico[motor] → _tabla_secciones[motor] → _lote_vectorizado[motor] → disenar[motor] → _costo_nivel[motor] → demanda_columnas[motor] → anclaje_nudo[motor] → nudos_des[motor] → _mn_viga[motor] → disenar_columna[motor] → costo_columnas[motor] → … (+22) |
| `POST /orquestador/portico-por-pisos` | 22 | dependiente_de_norma | no | proyecto_por_pisos[motor] → columnas_distintas_por_obra[motor] → _capacidad[motor] → _ctx_sismico[motor] → evaluar_asignacion[motor] → _linealizar[motor] → _resolver_milp[motor] → _analizar_asignacion[motor] → _corregir[motor] → _linealizar[motor] → evaluar_asignacion[motor] → _linealizar[motor] → … (+10) |
| `POST /apu/losa-aligerada` | 10 | con_efectos, dependiente_de_norma, dependiente_de_datos | no | _plan_usuario[bd] → _uso_sb.table().select().eq().execute[bd] → _plan_usuario[bd] → _uso_sb.rpc().execute[bd] → _devolver_cupo[bd] → apu_placa_aligerada[motor] → volumen_concreto_m3_m2[motor] → cobro[motor] → _campos_desglose[motor] → registrar_apu_calculo[efecto] |
| `GET /aquai/hidrologia/caudal-ideam` | 9 | dependiente_de_datos | sí | _get[red] → resolver_departamento[red] → _CACHE_DEPARTAMENTOS.get[cache] → httpx.Client[red] → client.get[red] → httpx.Client[red] → client.get[red] → httpx.Client[red] → client.get[red] |
| `POST /apu/calculate` | 9 | con_efectos, dependiente_de_norma, dependiente_de_datos | no | _plan_usuario[bd] → _uso_sb.table().select().eq().execute[bd] → _plan_usuario[bd] → _uso_sb.rpc().execute[bd] → _devolver_cupo[bd] → get_apu[motor] → _devolver_cupo[bd] → resultados_con_contrato[motor] → registrar_apu_calculo[efecto] |
| `GET /aquai/hidrologia/estaciones-ideam` | 8 | dependiente_de_datos | sí | httpx.Client[red] → client.get[red] → resolver_departamento[red] → _CACHE_DEPARTAMENTOS.get[cache] → httpx.Client[red] → client.get[red] → httpx.Client[red] → client.get[red] |
| `POST /apu/calculate-dinamico` | 8 | con_efectos, dependiente_de_norma, dependiente_de_datos | no | _plan_usuario[bd] → _uso_sb.table().select().eq().execute[bd] → _plan_usuario[bd] → _uso_sb.rpc().execute[bd] → _devolver_cupo[bd] → calcular_apu_dinamico[motor] → _campos_desglose[motor] → registrar_apu_calculo[efecto] |
| `GET /amenaza-sismica` | 7 | dependiente_de_norma, dependiente_de_datos | sí | create_client[bd] → sb.table().select().range().execute[bd] → _agrupar[red] → httpx.get[red] → _agrupar[red] → cache.get[cache] → consultar_movimientos_cercanos[red] |
| `GET /data-status` | 7 | dependiente_de_datos | no | _contar_filas[bd] → _ultima_fila[bd] → _contar_filas[bd] → _ultima_fila[bd] → _contar_filas[bd] → _ultima_fila[bd] → _contar_filas[bd] |
| `POST /apu/calculate-batch` | 6 | con_efectos, dependiente_de_norma, dependiente_de_datos | no | _plan_usuario[bd] → _uso_sb.rpc().execute[bd] → get_apu[motor] → calcular_apu_dinamico[motor] → liberar_cupo[bd] → registrar_apu_calculos_lote[efecto] |
| `POST /vulnerabilidad-vivienda/evaluar` | 6 | dependiente_de_norma, dependiente_de_datos | sí | create_client[bd] → sb.table().select().range().execute[bd] → _agrupar[red] → httpx.get[red] → _agrupar[red] → cache.get[cache] |
| `GET /admin/feedback` | 4 | dependiente_de_datos | no | require_admin[bd] → _uso_sb.table().select().eq().order().limit().execute[bd] → _uso_sb.table().select().execute[bd] → _uso_sb.table().select().eq().execute[bd] |
| `POST /events` | 4 | con_efectos, dependiente_de_datos | sí | embed_query[cache] → _centroides[embeddings] → _consultar_query[red] → sb.table().upsert().execute[efecto] |

## Pipelines recurrentes candidatos (fuera de línea)

142 pipelines recurrentes llegan al umbral; 166 scripts puntuales (prefijo `_`, fecha en el nombre, fix/parche/reintento) no cuentan como candidatos. Los 25 más largos:

| Entrada | Pasos | Etiquetas | Secuencia |
|---|---|---|---|
| `scripts/evaluacion/indice_local/fase2_generacion.py` | 105 | con_efectos, con_LLM, dependiente_de_norma, dependiente_de_datos | _informe_sitio_directo[bd] → _cache_l1.get[cache] → sb.table().select().eq().limit().execute[bd] → _cache_l1.set[cache] → _con_plugins[bd] → _llamar_groq[llm] → openai_client.chat.completions.create[llm] → … (+98) |
| `scripts/memorias_sinteticas/rect_541.py` | 103 | con_efectos, dependiente_de_norma | _secciones[motor] → _forma_valida[motor] → _secciones[motor] → _largo[motor] → _masa_nivel[motor] → lados_columna[motor] → _rect[motor] → … (+96) |
| `scripts/memorias_sinteticas/entrenar_f2.py` | 98 | con_efectos, dependiente_de_norma | _secciones[motor] → _masa_nivel[motor] → lados_columna[motor] → _rect[motor] → cargas_nivel[motor] → aportes_losa[motor] → _media[motor] → … (+91) |
| `scripts/web/edificio_portada.py` | 51 | con_efectos, dependiente_de_norma | construir_modelo[motor] → analisis_sismico[motor] → analizar_fhe[motor] → _derivas_piso[motor] → avisos_ubicacion[motor] → avisos_direccion_losa[motor] → cubierta_liviana[motor] → … (+44) |
| `scripts/evaluacion/comparar_groq_vs_gemini_vertex.py` | 45 | con_efectos, con_LLM, dependiente_de_norma, dependiente_de_datos | _informe_sitio_directo[bd] → _cache_l1.get[cache] → sb.table().select().eq().limit().execute[bd] → _cache_l1.set[cache] → _con_plugins[bd] → _llamar_groq[llm] → openai_client.chat.completions.create[llm] → … (+38) |
| `scripts/evaluacion/comparar_groq_vs_ollama_local.py` | 45 | con_efectos, con_LLM, dependiente_de_norma, dependiente_de_datos | _informe_sitio_directo[bd] → _cache_l1.get[cache] → sb.table().select().eq().limit().execute[bd] → _cache_l1.set[cache] → _con_plugins[bd] → _llamar_groq[llm] → openai_client.chat.completions.create[llm] → … (+38) |
| `scripts/evaluacion/golden/e3_modelos_locales/recuperacion_sin_llm.py` | 44 | con_efectos, con_LLM, dependiente_de_norma, dependiente_de_datos | _informe_sitio_directo[bd] → _cache_l1.get[cache] → sb.table().select().eq().limit().execute[bd] → _cache_l1.set[cache] → _con_plugins[bd] → _llamar_groq[llm] → openai_client.chat.completions.create[llm] → … (+37) |
| `scripts/evaluacion/golden/e3_modelos_locales/sabotaje.py` | 28 | con_efectos, dependiente_de_norma, dependiente_de_datos | embed_query[cache] → normas_fuera_de_alcance[bd] → search_knowledge[bd] → sb.rpc().execute[bd] → esperar_ollama[red] → embed_query[cache] → normas_fuera_de_alcance[bd] → … (+21) |
| `scripts/secop/demoliciones_post_sismo.py` | 28 | con_efectos, dependiente_de_norma, dependiente_de_datos | urllib.request.Request[red] → urllib.request.urlopen[red] → f.write_text[efecto] → embed_query[cache] → normas_fuera_de_alcance[bd] → search_knowledge[bd] → sb.rpc().execute[bd] → … (+21) |
| `scripts/evaluacion/ragas_52preguntas.py` | 27 | con_efectos, con_LLM, dependiente_de_norma, dependiente_de_datos | _informe_sitio_directo[bd] → _cache_l1.get[cache] → sb.table().select().eq().limit().execute[bd] → _cache_l1.set[cache] → _con_plugins[bd] → _descomponer_pregunta[llm] → _recuperar_candidatos_normativa[bd] → … (+20) |
| `scripts/evaluacion/ragas_baseline_nsr10.py` | 26 | con_efectos, con_LLM, dependiente_de_norma, dependiente_de_datos | _informe_sitio_directo[bd] → _cache_l1.get[cache] → sb.table().select().eq().limit().execute[bd] → _cache_l1.set[cache] → _con_plugins[bd] → _descomponer_pregunta[llm] → _recuperar_candidatos_normativa[bd] → … (+19) |
| `scripts/excavacion/comparar_alternativas_sintetico.py` | 21 | con_efectos, dependiente_de_norma | factor_seguridad_requerido[motor] → angulo_maximo_con_fs[motor] → perfil_talud[motor] → costo_riesgo_geotecnico[motor] → intensidad_energetica[motor] → indice_eficiencia_geometrica[motor] → perfil_talud[motor] → … (+14) |
| `scripts/evaluacion/golden/e3_modelos_locales/correr_bateria.py` | 20 | con_efectos, con_LLM, dependiente_de_norma, dependiente_de_datos | resumen[efecto] → esperar_ollama[red] → _informe_sitio_directo[bd] → _route_con_metodo[bd] → depurar_motores_extranjeros[bd] → _ask_delegado_interno[llm] → _con_plugins[bd] → … (+13) |
| `scripts/evaluacion/golden/e1_enrutador/e1_enrutador.py` | 16 | con_efectos, dependiente_de_norma, dependiente_de_datos | chequeo_fuga[embeddings] → es_urbanismo_local[bd] → route_motores_contrastivo[embeddings] → _suposicion_confirmada[bd] → depurar_motores_extranjeros[bd] → es_urbanismo_local[bd] → route_motores_contrastivo[embeddings] → … (+9) |
| `scripts/ingesta/pot/medir_pot_barranquilla.py` | 16 | con_efectos, dependiente_de_norma, dependiente_de_datos | modelo.encode[embeddings] → construir_archivo[efecto] → modelo.encode[embeddings] → embed_query[cache] → search_knowledge[bd] → sb.rpc().execute[bd] → embed_query[cache] → … (+9) |
| `scripts/evaluacion/golden/e1_enrutador/e1c_corpus.py` | 14 | con_efectos, dependiente_de_norma, dependiente_de_datos | chequeo_fuga[embeddings] → construir_mapa[bd] → k3[bd] → es_urbanismo_local[bd] → route_motores_contrastivo[embeddings] → _suposicion_confirmada[bd] → depurar_motores_extranjeros[bd] → … (+7) |
| `scripts/evaluacion/fuzzing_contratos.py` | 13 | con_efectos, dependiente_de_norma, dependiente_de_datos | embed_query[cache] → normas_fuera_de_alcance[bd] → search_knowledge[bd] → sb.rpc().execute[bd] → embed_query[cache] → normas_fuera_de_alcance[bd] → search_knowledge[bd] → … (+6) |
| `scripts/precios/agregados_canteras.py` | 13 | con_efectos, dependiente_de_datos | httpx.Client[red] → client.get[red] → requests.get[red] → CACHE_ANM.write_text[efecto] → httpx.Client[red] → client.get[red] → httpx.Client[red] → … (+6) |
| `scripts/ingesta/secop_sgr/perfil_secop_sgr.py` | 12 | con_efectos, dependiente_de_norma, dependiente_de_datos | embed_query[cache] → normas_fuera_de_alcance[bd] → search_knowledge[bd] → sb.rpc().execute[bd] → embed_query[cache] → normas_fuera_de_alcance[bd] → search_knowledge[bd] → … (+5) |
| `scripts/precios/geografia_precios_invias.py` | 12 | con_efectos, dependiente_de_datos | create_client[bd] → sb.table().select().range().execute[bd] → f.write_text[efecto] → sb.table().select().range().execute[bd] → f.write_text[efecto] → sb.table().select().range().execute[bd] → f.write_text[efecto] → … (+5) |
| `scripts/presupuesto/clasificador_etapas.py` | 12 | con_efectos, dependiente_de_norma, dependiente_de_datos | create_client[bd] → sb.table().select().range().execute[bd] → embed_query[cache] → normas_fuera_de_alcance[bd] → search_knowledge[bd] → sb.rpc().execute[bd] → embed_query[cache] → … (+5) |
| `scripts/rag/construir_indice_local.py` | 12 | con_efectos, dependiente_de_datos | rehacer_sin_red[efecto] → _cliente[red] → huella_bd[red] → rehacer_sin_red[efecto] → _conteo[red] → _ultimo[red] → _conteo[red] → … (+5) |
| `scripts/incendios/ejemplo_presupuesto.py` | 11 | con_efectos, dependiente_de_norma | desde_porticos[motor] → panos_entre_vigas[motor] → distribuir[motor] → trazar[motor] → optimizar[motor] → disenar[motor] → dimensionar_tanque[motor] → … (+4) |
| `scripts/evaluacion/fase2b_geologia_cauces.py` | 10 | con_efectos, dependiente_de_datos | reconstruir_grupos[bd] → httpx.Client[red] → client.get[red] → resolver_departamento[red] → httpx.Client[red] → client.get[red] → resolver_departamento[red] → … (+3) |
| `scripts/evaluacion/golden/e3_modelos_locales/inyeccion.py` | 10 | con_efectos, dependiente_de_norma, dependiente_de_datos | embed_query[cache] → normas_fuera_de_alcance[bd] → search_knowledge[bd] → sb.rpc().execute[bd] → embed_query[cache] → normas_fuera_de_alcance[bd] → search_knowledge[bd] → … (+3) |

| Carpeta | Pipelines candidatos | Con efectos | Con LLM |
|---|---|---|---|
| `scripts/ingesta` | 49 | 47 | 0 |
| `scripts/evaluacion` | 26 | 24 | 8 |
| `scripts/satelite` | 25 | 25 | 0 |
| `scripts/hidro` | 9 | 8 | 0 |
| `scripts/precios` | 5 | 5 | 0 |
| `scripts/secop` | 4 | 4 | 0 |
| `scripts/presupuesto` | 4 | 4 | 0 |
| `scripts/inventario` | 3 | 3 | 0 |
| `scripts/mantenimiento` | 3 | 3 | 0 |
| `scripts/memorias_sinteticas` | 2 | 2 | 0 |
| `scripts/excavacion` | 2 | 2 | 0 |
| `scripts/rag` | 2 | 1 | 0 |
| `scripts/regional` | 2 | 2 | 0 |
| `scripts/macro` | 2 | 2 | 0 |
| `scripts/web` | 1 | 1 | 0 |
| `scripts/incendios` | 1 | 1 | 0 |
| `scripts/clima` | 1 | 1 | 0 |
| `scripts/_archivo` | 1 | 1 | 0 |

## Cadenas futuras (motores planificados o bloqueados)

Inventario estricto: caminos simples entre nodos **declarados** (con evidencia) en `docs/coherencia_motores.json`, enlazados por magnitudes que uno produce y otro consume. Ningún motor futuro se cuenta como funcionando. Todas son cálculo de motores: al implementarse nacen como flujo atómico `dependiente_de_norma` con artefactos direccionados por contenido (#150).

| Motor futuro | Estado | Cadenas futuras en las que aparece | Máximo de nodos |
|---|---|---|---|
| `futuro-sustituto-seccion-portico` | planificado | 60 | 6 |
| `futuro-columna-circular` | planificado | 8 | 5 |
| `futuro-pilotes` | bloqueado | 8 | 5 |

Un motor futuro que aparece en muchas cadenas desbloquea más flujos al implementarse; es una señal de prioridad, no la única (falta el costo de construirlo y la demanda medida).

| Nodos | Cadena | Motores futuros | Magnitudes que pasan |
|---|---|---|---|
| 6 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-concreto → motor-geotecnia → optimizador-portico | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / presion_contacto_kpa / razon_demanda_capacidad |
| 6 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-concreto → motor-geotecnia | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_admisible_mm / presion_contacto_kpa |
| 6 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-concreto → optimizador-portico | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_admisible_mm / co2e_kg,costo_directo_cop,masa_acero_kg,razon_demanda_capacidad,volumen_concreto_m3 |
| 6 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-geotecnia → motor-concreto | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_mm / asentamiento_admisible_mm,q_adm_kpa |
| 6 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-geotecnia → optimizador-portico | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_mm / razon_demanda_capacidad |
| 6 | futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-concreto → motor-geotecnia → optimizador-portico | futuro-sustituto-seccion-portico | seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_admisible_mm / presion_contacto_kpa / razon_demanda_capacidad |
| 6 | futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-geotecnia → motor-concreto → optimizador-portico | futuro-sustituto-seccion-portico | seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_mm / asentamiento_admisible_mm,q_adm_kpa / co2e_kg,costo_directo_cop,masa_acero_kg,razon_demanda_capacidad,volumen_concreto_m3 |
| 6 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → motor-concreto → motor-geotecnia → optimizador-portico | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / presion_contacto_kpa / razon_demanda_capacidad |
| 6 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-concreto → motor-geotecnia | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_admisible_mm / presion_contacto_kpa |
| 6 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-concreto → optimizador-portico | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_admisible_mm / co2e_kg,costo_directo_cop,masa_acero_kg,razon_demanda_capacidad,volumen_concreto_m3 |
| 6 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-geotecnia → motor-concreto | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_mm / asentamiento_admisible_mm,q_adm_kpa |
| 6 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-geotecnia → optimizador-portico | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_mm / razon_demanda_capacidad |
| 5 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → futuro-columna-circular → optimizador-portico | futuro-sustituto-seccion-portico, futuro-columna-circular | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / momento_flector_knm,reaccion_vertical_kn / masa_acero_kg,razon_demanda_capacidad,volumen_concreto_m3 |
| 5 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → futuro-pilotes → optimizador-portico | futuro-sustituto-seccion-portico, futuro-pilotes | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / razon_demanda_capacidad |
| 5 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-acero-frio → optimizador-portico | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / momento_flector_knm / razon_demanda_capacidad |
| 5 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-concreto → motor-geotecnia | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / presion_contacto_kpa |
| 5 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-concreto → optimizador-portico | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / co2e_kg,costo_directo_cop,masa_acero_kg,razon_demanda_capacidad,volumen_concreto_m3 |
| 5 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-concreto | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_admisible_mm |
| 5 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-geotecnia | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_mm |
| 5 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → optimizador-portico | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / razon_demanda_capacidad |
| 5 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-concreto → motor-geotecnia → optimizador-portico | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm / presion_contacto_kpa / razon_demanda_capacidad |
| 5 | futuro-sustituto-seccion-portico → motor-analisis → motor-concreto → motor-geotecnia → optimizador-portico | futuro-sustituto-seccion-portico | seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / presion_contacto_kpa / razon_demanda_capacidad |
| 5 | futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-concreto → motor-geotecnia | futuro-sustituto-seccion-portico | seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_admisible_mm / presion_contacto_kpa |
| 5 | futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-concreto → optimizador-portico | futuro-sustituto-seccion-portico | seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_admisible_mm / co2e_kg,costo_directo_cop,masa_acero_kg,razon_demanda_capacidad,volumen_concreto_m3 |
| 5 | futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-geotecnia → motor-concreto | futuro-sustituto-seccion-portico | seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_mm / asentamiento_admisible_mm,q_adm_kpa |
| 5 | futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-geotecnia → optimizador-portico | futuro-sustituto-seccion-portico | seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_mm / razon_demanda_capacidad |
| 5 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → futuro-columna-circular → optimizador-portico | futuro-sustituto-seccion-portico, futuro-columna-circular | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / momento_flector_knm,reaccion_vertical_kn / masa_acero_kg,razon_demanda_capacidad,volumen_concreto_m3 |
| 5 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → futuro-pilotes → optimizador-portico | futuro-sustituto-seccion-portico, futuro-pilotes | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / razon_demanda_capacidad |
| 5 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → motor-acero-frio → optimizador-portico | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / momento_flector_knm / razon_demanda_capacidad |
| 5 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → motor-concreto → motor-geotecnia | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / presion_contacto_kpa |
| 5 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → motor-concreto → optimizador-portico | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / co2e_kg,costo_directo_cop,masa_acero_kg,razon_demanda_capacidad,volumen_concreto_m3 |
| 5 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-concreto | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_admisible_mm |
| 5 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → motor-geotecnia | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / asentamiento_mm |
| 5 | motor-geopot → futuro-sustituto-seccion-portico → motor-analisis → motor-pilotes → optimizador-portico | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / razon_demanda_capacidad |
| 5 | motor-geopot → futuro-sustituto-seccion-portico → motor-concreto → motor-geotecnia → optimizador-portico | futuro-sustituto-seccion-portico | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm / presion_contacto_kpa / razon_demanda_capacidad |
| 5 | motor-geopot → orquestador → motor-analisis → futuro-columna-circular → optimizador-portico | futuro-columna-circular | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / momento_flector_knm,reaccion_vertical_kn / masa_acero_kg,razon_demanda_capacidad,volumen_concreto_m3 |
| 5 | motor-geopot → orquestador → motor-analisis → futuro-pilotes → optimizador-portico | futuro-pilotes | coef_aceleracion_aa,coef_velocidad_av / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn / razon_demanda_capacidad |
| 4 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → futuro-columna-circular | futuro-sustituto-seccion-portico, futuro-columna-circular | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / momento_flector_knm,reaccion_vertical_kn |
| 4 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → futuro-pilotes | futuro-sustituto-seccion-portico, futuro-pilotes | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / reaccion_vertical_kn |
| 4 | dato-microzonificacion-local → futuro-sustituto-seccion-portico → motor-analisis → motor-acero-frio | futuro-sustituto-seccion-portico | coef_espectro_local / seccion_columna_mm,seccion_viga_mm / momento_flector_knm |
| … | 26 más en `docs/cadenas_ejecucion.json` | | |

## Cadenas cortas (< 4 pasos)

624 cadenas no llegan al umbral. No se descartan: una de 3 pasos con un LLM puede pesar más que una de 6 en CPU. Están completas en el JSON.
