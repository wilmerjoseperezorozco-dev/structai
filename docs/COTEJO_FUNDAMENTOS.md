# Cotejo del alcance de los fundamentos (#1238 a #1243)

Regla R20: un issue se cierra con su alcance cotejado. Estos seis se cerraron antes de esa regla. Aquí está cada punto del alcance original, el endpoint que lo resuelve y las pruebas que lo respaldan (selección, no lista completa). Fecha: 2026-12-22.

**Resultado: 44 puntos; 40 estaban cubiertos, 2 necesitaban una verificación cruzada que se agrega aquí y 2 quedan parciales con su issue.**

«Cubierto» dice que el punto existe y tiene prueba; no reemplaza la revisión de un ingeniero ni la auditoría de métodos numéricos (#1357).

## #1238 — Estática (`motor-estatica`)

| Punto del alcance | Endpoint | Pruebas | Estado |
|---|---|---|---|
| 1. Vectores y equilibrio | `/estatica/cuerpos-rigidos`, `/estatica/cuerpo-3d` | [`test_momento_aplicado_da_par_de_reacciones`](../packages/motor-estatica/tests/test_motor_estatica.py)<br>[`test_placa_sobre_rotula_y_bielas`](../packages/motor-estatica/tests/test_estatica_f3.py) | **Parcial:** hay equilibrio 2D y 3D, pero no se puede pedir la resultante ni un sistema equivalente (#1379) |
| 2. Apoyos y reacciones | `/estatica/cuerpos-rigidos`, `/estatica/cuerpo-3d` | [`test_carga_triangular`](../packages/motor-estatica/tests/test_motor_estatica.py)<br>[`test_rodillo_inclinado`](../packages/motor-estatica/tests/test_motor_estatica.py)<br>[`test_puerta_con_bisagra_y_cojinete`](../packages/motor-estatica/tests/test_estatica_f3.py) | Cubierto |
| 3. Determinación y estabilidad | los mismos y las armaduras | [`test_reacciones_concurrentes_son_inestables`](../packages/motor-estatica/tests/test_motor_estatica.py)<br>[`test_biempotrada_es_hiperestatica_de_grado_3`](../packages/motor-estatica/tests/test_motor_estatica.py) | Cubierto |
| 4. Armaduras planas y espaciales | `/estatica/armadura`, `/estatica/armadura-espacial` | [`test_metodo_de_las_secciones_igual_al_de_los_nudos`](../packages/motor-estatica/tests/test_estatica_cierre.py)<br>[`test_barras_nulas_por_inspeccion`](../packages/motor-estatica/tests/test_estatica_cierre.py)<br>[`test_tripode_a_mano`](../packages/motor-estatica/tests/test_estatica_cierre.py) | Cubierto |
| 5. Cables | `/estatica/cable` | [`test_cable_con_dos_cargas`](../packages/motor-estatica/tests/test_estatica_f3.py)<br>[`test_cable_parabolico`](../packages/motor-estatica/tests/test_estatica_f3.py)<br>[`test_catenaria`](../packages/motor-estatica/tests/test_estatica_f3.py) | Cubierto |
| 6. Fuerzas internas | `/estatica/cuerpos-rigidos` | [`test_viga_simple_carga_uniforme`](../packages/motor-estatica/tests/test_motor_estatica.py)<br>[`test_marco_en_l`](../packages/motor-estatica/tests/test_motor_estatica.py) | Cubierto |
| 7. Propiedades geométricas | `/estatica/seccion` | [`test_seccion_t_por_ejes_paralelos`](../packages/motor-estatica/tests/test_estatica_f3.py)<br>[`test_triangulo_rectangulo_con_producto_de_inercia`](../packages/motor-estatica/tests/test_estatica_f3.py) | Cubierto |
| 8. Fricción | `/estatica/friccion` | [`test_bloque_en_piso_vuelca_antes_de_deslizar`](../packages/motor-estatica/tests/test_estatica_f3.py)<br>[`test_cuna_con_friccion_a_mano_y_autobloqueo`](../packages/motor-estatica/tests/test_estatica_cierre.py) | Cubierto |

## #1239 — Resistencia de materiales (`motor-resistencia`)

| Punto del alcance | Endpoint | Pruebas | Estado |
|---|---|---|---|
| 1. Carga axial | `/resistencia/axial` | [`test_barra_escalonada_en_voladizo`](../packages/motor-resistencia/tests/test_motor_resistencia.py)<br>[`test_temperatura_entre_muros_y_holgura`](../packages/motor-resistencia/tests/test_motor_resistencia.py) | Cubierto |
| 2. Torsión | `/resistencia/torsion`, `/resistencia/eje` | [`test_bredt_tubo_rectangular`](../packages/motor-resistencia/tests/test_motor_resistencia.py)<br>[`test_seccion_abierta_y_abstencion_de_pared_gruesa`](../packages/motor-resistencia/tests/test_motor_resistencia.py)<br>[`test_eje_empotrado_en_ambos_extremos_reparte_por_rigidez`](../packages/motor-resistencia/tests/test_resistencia_f3.py) | Cubierto |
| 3. Flexión y cortante | `/resistencia/flexion` | [`test_seccion_t_flujo_en_la_union_del_ala`](../packages/motor-resistencia/tests/test_motor_resistencia.py)<br>[`test_seccion_transformada_acero_madera`](../packages/motor-resistencia/tests/test_motor_resistencia.py)<br>[`test_flexion_biaxial_mas_axial`](../packages/motor-resistencia/tests/test_motor_resistencia.py) | Cubierto |
| 4. Estados de esfuerzo | `/resistencia/esfuerzos` | [`test_mohr_plano`](../packages/motor-resistencia/tests/test_motor_resistencia.py)<br>[`test_estado_triaxial`](../packages/motor-resistencia/tests/test_motor_resistencia.py) | Cubierto |
| 5. Criterios de falla | `/resistencia/esfuerzos` | [`test_criterios_ductil_cortante_puro`](../packages/motor-resistencia/tests/test_motor_resistencia.py)<br>[`test_criterios_fragil`](../packages/motor-resistencia/tests/test_motor_resistencia.py) | Cubierto |
| 6. Recipientes | `/resistencia/recipiente` | [`test_recipientes`](../packages/motor-resistencia/tests/test_motor_resistencia.py) | Cubierto |
| 7. Comportamiento del material | `/resistencia/material` | [`test_curva_elastoplastica`](../packages/motor-resistencia/tests/test_motor_resistencia.py)<br>[`test_curva_fragil_sin_fluencia`](../packages/motor-resistencia/tests/test_motor_resistencia.py) | Cubierto: la curva se declara por puntos, no eligiendo un modelo |
| 8. Carga combinada | `/resistencia/combinada` | [`test_eje_con_flexion_y_torsion_en_la_fibra_superior`](../packages/motor-resistencia/tests/test_resistencia_f3.py) | Cubierto |
| 9. Pandeo | `/resistencia/pandeo` | [`test_johnson_corta_y_k_por_apoyos`](../packages/motor-resistencia/tests/test_resistencia_f3.py)<br>[`test_esbeltez_mayor_a_200_advierte`](../packages/motor-resistencia/tests/test_resistencia_f3.py) | Cubierto |

## #1240 — Análisis estructural (`motor-analisis`)

| Punto del alcance | Endpoint | Pruebas | Estado |
|---|---|---|---|
| 1. Liberaciones de extremo | `/analisis/portico` | [`test_armadura_triangular_biarticulada`](../packages/motor-analisis/tests/test_liberaciones_1240.py)<br>[`test_mecanismos_se_rechazan`](../packages/motor-analisis/tests/test_liberaciones_1240.py) | Cubierto |
| 2. Trabajo virtual y Castigliano | `/analisis/trabajo-virtual` | [`test_armadura_en_v`](../packages/motor-analisis/tests/test_energia_1240.py)<br>[`test_temperatura_y_fabricacion_en_viga_simple`](../packages/motor-analisis/tests/test_energia_1240.py) | Cubierto |
| 3. Método de las fuerzas | `/analisis/metodo-fuerzas` | [`test_fuerzas_viga_continua_dos_vanos_5wl_4`](../packages/motor-analisis/tests/test_energia_1240.py)<br>[`test_fuerzas_abstenciones`](../packages/motor-analisis/tests/test_energia_1240.py) | Cubierto |
| 4. Pendiente-deflexión y Cross | `/analisis/cross` | [`test_viga_continua_dos_vanos_wl2_8`](../packages/motor-analisis/tests/test_clasicos_1240.py)<br>[`test_portico_con_ladeo_se_abstiene`](../packages/motor-analisis/tests/test_clasicos_1240.py) | Cubierto; con ladeo se abstiene, como preveía el alcance |
| 5. Líneas de influencia | `/analisis/lineas-influencia` | [`test_reaccion_central_viga_continua_por_muller_breslau`](../packages/motor-analisis/tests/test_clasicos_1240.py)<br>[`test_lineas_de_influencia_viga_simple_y_carga_movil`](../packages/motor-analisis/tests/test_clasicos_1240.py) | Cubierto para vigas continuas; los ejes del camión los declara el usuario |
| 6. Diagramas | `/analisis/portico` | [`test_viga_biempotrada_inflexion_en_0211L`](../packages/motor-analisis/tests/test_liberaciones_1240.py)<br>[`test_viga_simple_uniforme_puntos_notables_y_deformada`](../packages/motor-analisis/tests/test_liberaciones_1240.py) | Cubierto |
| 7. Cargas tributarias | `/analisis/cargas-tributarias` | [`test_una_direccion_y_combinaciones`](../packages/motor-analisis/tests/test_tributarias_1240.py)<br>[`test_dos_direcciones_triangulo_y_criterios`](../packages/motor-analisis/tests/test_tributarias_1240.py) | Cubierto |

## #1241 — Dinámica estructural (`motor-dinamica`)

| Punto del alcance | Endpoint | Pruebas | Estado |
|---|---|---|---|
| 1. Vibración libre | `/dinamica/vibracion-libre` | [`test_libre_subamortiguado_decremento`](../packages/motor-dinamica/tests/test_dinamica_f1.py)<br>[`test_libre_critico_y_sobreamortiguado`](../packages/motor-dinamica/tests/test_dinamica_f1.py) | Cubierto |
| 2. Carga armónica | `/dinamica/armonica` | [`test_armonica_resonancia_y_fase`](../packages/motor-dinamica/tests/test_dinamica_f1.py)<br>[`test_armonica_desbalance_rotatorio`](../packages/motor-dinamica/tests/test_dinamica_f1.py) | Cubierto |
| 3. Cargas generales | `/dinamica/carga-general` | [`test_pulso_rectangular_espectro_de_choque`](../packages/motor-dinamica/tests/test_dinamica_f1.py)<br>[`test_tabulada_igual_al_pulso_y_con_amortiguamiento`](../packages/motor-dinamica/tests/test_dinamica_f1.py) | Cubierto |
| 4. Integración numérica | `/dinamica/integracion` | [`test_escalon_duplica_y_el_error_es_de_segundo_orden`](../packages/motor-dinamica/tests/test_dinamica_f2.py)<br>[`test_abstiene_si_el_paso_viola_la_estabilidad`](../packages/motor-dinamica/tests/test_dinamica_f2.py) | Cubierto |
| 5. Espectro de respuesta | `/dinamica/espectro` | [`test_espectro_de_diseno_nsr10_a_mano`](../packages/motor-dinamica/tests/test_dinamica_f2.py)<br>[`test_periodo_corto_tiende_a_la_aceleracion_del_terreno`](../packages/motor-dinamica/tests/test_dinamica_f2.py) | Cubierto |
| 6. Varios GDL y verificación del modal 3D | `/dinamica/edificio-cortante` | [`test_dos_pisos_iguales_a_mano`](../packages/motor-dinamica/tests/test_dinamica_f3.py)<br>[`test_modal_3d_contra_edificio_de_cortante`](../apps/api/tests/test_verificacion_cruzada_1359.py) | **Faltaba** la comparación con el modal 3D; se agrega con este cotejo |
| 7. No lineal de 1 GDL | `/dinamica/elastoplastico` | [`test_escalon_de_aceleracion_perfectamente_plastico`](../packages/motor-dinamica/tests/test_dinamica_f3.py)<br>[`test_mas_reduccion_mas_ductilidad_y_endurecimiento`](../packages/motor-dinamica/tests/test_dinamica_f3.py) | Cubierto |

## #1242 — Mecánica de fluidos (`motor-fluidos`)

| Punto del alcance | Endpoint | Pruebas | Estado |
|---|---|---|---|
| 1. Propiedades | `/fluidos/agua` | [`test_valores_de_control_de_iapws`](../packages/motor-fluidos/tests/test_f3.py) | Cubierto para agua; otro fluido se declara con su fuente |
| 2. Hidrostática | `/fluidos/presion`, `manometro`, `compuerta`, `plano-inclinado`, `superficie-curva`, `flotacion`, `aceleracion` | [`test_superficie_curva_cuarto_de_circulo`](../packages/motor-fluidos/tests/test_f1b_hidrostatica.py)<br>[`test_flotacion_cajon`](../packages/motor-fluidos/tests/test_f1b_hidrostatica.py)<br>[`test_aceleracion_lineal_y_rotacion`](../packages/motor-fluidos/tests/test_f1b_hidrostatica.py) | Cubierto |
| 3. Conservación | `/fluidos/energia`, `momento`, `codo`, `chorro` | [`test_energia_a_mano`](../packages/motor-fluidos/tests/test_f1.py)<br>[`test_codo_90_grados`](../packages/motor-fluidos/tests/test_f1b_hidrostatica.py)<br>[`test_alabe`](../packages/motor-fluidos/tests/test_chorros.py) | Cubierto (chorros y álabes entraron en #1334) |
| 4. Pérdidas en tuberías | `/fluidos/tuberia` | [`test_colebrook_contra_moody_y_forma_cerrada`](../packages/motor-fluidos/tests/test_f2.py)<br>[`test_transicion_y_hazen_williams`](../packages/motor-fluidos/tests/test_f2.py) | Cubierto |
| 5. Medidores | `/fluidos/medidor-presion`, `orificio`, `vertedero`, `compuerta-fondo` | [`test_venturi`](../packages/motor-fluidos/tests/test_f2.py)<br>[`test_vertederos`](../packages/motor-fluidos/tests/test_f2.py)<br>[`test_compuerta_de_fondo`](../packages/motor-fluidos/tests/test_f2.py) | Cubierto |
| 6. Análisis dimensional | `/fluidos/buckingham`, `similitud` | [`test_buckingham_arrastre`](../packages/motor-fluidos/tests/test_f3.py)<br>[`test_similitud_froude`](../packages/motor-fluidos/tests/test_f3.py) | Cubierto |
| F3. Verificación cruzada con redes | — | [`test_perdida_de_darcy_contra_ariete_y_red`](../apps/api/tests/test_verificacion_cruzada_1359.py) | **Faltaba**; se agrega con este cotejo |

## #1243 — Mecánica de suelos (`motor-suelos`)

| Punto del alcance | Endpoint | Pruebas | Estado |
|---|---|---|---|
| 1. Relaciones de fase | `/suelos/fases` | [`test_relaciones_de_fase_a_mano_y_por_diagrama`](../packages/motor-suelos/tests/test_f1.py)<br>[`test_rechaza_estados_fuera_de_dominio`](../packages/motor-suelos/tests/test_f1.py) | Cubierto |
| 2. Perfil de esfuerzos | `/suelos/perfil`, `/suelos/filtracion`, `/suelos/empuje-rankine` | [`test_freatico_dentro_de_un_estrato`](../packages/motor-suelos/tests/test_f1.py)<br>[`test_capilaridad_en_el_perfil`](../packages/motor-suelos/tests/test_f3.py)<br>[`test_flujo_ascendente_y_sifonamiento`](../packages/motor-suelos/tests/test_f2_flujo.py)<br>[`test_rankine_pasivo_y_reposo`](../packages/motor-suelos/tests/test_f2_empujes.py) | Cubierto; σh con K0 sale en el empuje en reposo, no en el perfil |
| 3. Flujo | `/suelos/permeametro`, `/suelos/filtracion`, `/suelos/red-flujo` | [`test_permeametros`](../packages/motor-suelos/tests/test_f2_flujo.py)<br>[`test_red_contra_solucion_conforme`](../packages/motor-suelos/tests/test_f2_flujo.py)<br>[`test_barrido_contra_la_exacta`](../packages/motor-suelos/tests/test_f2_flujo.py) | **Parcial:** la red cubre tablestacas; faltan las presas (#1427) |
| 4. Empujes | `/suelos/empuje-rankine`, `/suelos/empuje-coulomb` | [`test_rankine_cohesion_y_grieta`](../packages/motor-suelos/tests/test_f2_empujes.py)<br>[`test_coulomb_con_delta_y_relleno_inclinado`](../packages/motor-suelos/tests/test_f2_empujes.py)<br>[`test_mononobe_okabe`](../packages/motor-suelos/tests/test_f2_empujes.py) | Cubierto |
| 5. Compresibilidad | `/suelos/consolidacion` | [`test_asentamiento_nc_sc_y_cruzando`](../packages/motor-suelos/tests/test_f3.py)<br>[`test_terzaghi_valores_de_tabla_y_numerico`](../packages/motor-suelos/tests/test_f3.py)<br>[`test_secundaria`](../packages/motor-suelos/tests/test_f3.py) | Cubierto |
| 6. Resistencia | `/suelos/trayectoria`, `/suelos/envolvente` | [`test_trayectoria_drenada_y_no_drenada`](../packages/motor-suelos/tests/test_f3.py)<br>[`test_envolvente_desde_ensayos`](../packages/motor-suelos/tests/test_f3.py) | Cubierto |
