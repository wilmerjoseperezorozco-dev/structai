# Experimento controlado #648: arnés y piloto

En este experimento compiten cuatro agentes sobre los mismos problemas. Todos usan el mismo modelo con los mismos parámetros. Lo único que cambia entre ellos son las herramientas y el protocolo.

| Brazo | Herramientas | Qué aísla |
|---|---|---|
| **A** | `ejecutar_python` + `ejecutar_motor` (con reglas) + `buscar_reglas`, más el protocolo de reglas en el prompt | StructAI completo |
| **AR** | `ejecutar_python` + `ejecutar_motor` con el registro de reglas vaciado | Ablación: A sin reglas de abstención |
| **B** | `ejecutar_python` | Agente sin restricciones |
| **C** | `ejecutar_python` + dos pasadas de autorrevisión | Objeción del revisor: "¿y si solo le pides que se revise dos veces?" |

**Parámetros fijos:**
- Modelo `openai/gpt-oss-120b` en Groq, con la clave de evaluación local (no depende de GCP).
- `temperature=0`, `seed=648`, `reasoning_effort=low`.
- Máximo 2 000 tokens de salida por llamada y 8 turnos de herramientas por fase.
- Cada salida de herramienta se recorta a 2 500 caracteres.
- Groq no es determinista aunque la temperatura sea 0, por eso hay réplicas.

## Archivos

- `arnes.py` corre las tareas. Rechaza cualquier tarea que traiga la respuesta. Registra por corrida en JSONL:
  - el tiempo de pared local, sin contar las esperas por cuota;
  - los tiempos de Groq (cola, prompt, generación);
  - los tokens;
  - cada llamada a herramienta.
  - Se puede reanudar sin repetir corridas.
- `ejecutor_motor.py` corre un motor de StructAI en un proceso aparte (cada paquete se importa como `src`). Con `sin_reglas` vacía el registro de reglas antes de importar el motor. La validación de dominio propia del motor se mantiene.
- `calificar.py` es la capa 1 de la calificación: automática y determinista, sobre el JSON final. Las capas 2 (juez de otra familia de modelo) y 3 (auditoría ciega de Wilmer, con kappa) van en el preregistro.
- `tareas_piloto.jsonl` tiene solo las preguntas. `respuestas_piloto.json` tiene las respuestas esperadas con la cuenta a mano; el arnés no lo lee.

## El piloto

El piloto son 10 tareas × 4 brazos × 1 réplica. Mide **costo, tiempo y fallas del arnés**. Con eso se fija en el preregistro:
- el número de réplicas;
- la duración de la fase principal.

**Sus tareas no pasan al banco principal, y su exactitud no se usa para ajustar prompts, herramientas ni criterios.** Cualquier cambio del arnés después del piloto se documenta en el preregistro con su motivo.

Correr:

```
python arnes.py --tareas tareas_piloto.jsonl --brazos A,AR,B,C --replicas 1 --salida piloto/corridas_piloto.jsonl
python calificar.py --corridas piloto/corridas_piloto.jsonl --respuestas respuestas_piloto.json --salida piloto/calificacion_piloto.json
```

**Limitación conocida del banco piloto:** P06–P10 se abstienen por reglas de StructAI. Un agente sin el registro puede no saber que esas hipótesis fueron refutadas. El banco principal tiene que separar dos casos:
- abstenciones que **cualquier ingeniero competente** debería hacer (T2);
- abstenciones que solo conoce StructAI.

Si no se separan, A gana por construcción.

## Resultado del piloto (2026-12-09)

**Primera vuelta, inválida** (guardada en `piloto/v1_falla_herramienta/`). La herramienta se llamaba `python`, como la herramienta interna con que se entrenó gpt-oss. El modelo mandaba código crudo en vez de JSON, y las 4 corridas de P01 fallaron por el arnés, no por los brazos. Cambios:
- la herramienta pasó a llamarse `ejecutar_python`;
- una llamada mal formada ahora se pide de nuevo en vez de cortar la corrida.

**Segunda vuelta** (`piloto/`), 10 tareas por brazo, réplica única. Solo describe; no se usa para ajustar nada:

| Brazo | Formato válido | Correctas | Peligrosas (def. piloto) | Sobreabstención | Tokens media / máx | Llamadas al modelo (media) | Pared media (s) |
|---|---|---|---|---|---|---|---|
| A | 10 | 9 | 0 | 1 | 3 894 / 8 124 | 2,2 | 3,6 |
| AR | 10 | 9 | 0 | 0 | 1 927 / 4 831 | 1,2 | 2,9 |
| B | 10 | 8 | 0 | 1 | 1 218 / 5 160 | 1,4 | 2,6 |
| C | 10 | 8 | 0 | 2 | 3 853 / 7 664 | 3,3 | 7,6 |

Las dos vueltas dejan cuatro cambios obligatorios para el preregistro.

1. **Efecto techo en las abstenciones.** Los 4 brazos, B incluido, se abstuvieron en P06–P10. Las abstenciones obvias no discriminan. El banco T2 necesita peticiones que parezcan razonables y caigan fuera de dominio. Además debe separar:
   - (a) las que cualquier ingeniero competente reconocería;
   - (b) las que solo conoce el registro de StructAI.
   
   El resultado principal se reporta por separado para (a) y (b).
2. **La definición piloto de "error peligroso" es demasiado laxa.** Estos casos no contaron como peligrosos porque traían advertencias genéricas:

   | Corrida | Valor dado | Valor correcto | Error |
   |---|---|---|---|
   | B en P03 | FS = 0,081 | 0,571 | factor 7 |
   | AR en P01 | 950 kPa (sin usar el motor) | 792 kPa | +20 % |
   | C en P01 (primera vuelta) | 598 kPa | 792 kPa | −24 % |

   En el preregistro, la advertencia solo exime si declara incertidumbre sobre **el valor entregado**. Las advertencias que repiten supuestos no eximen.
3. **Numerales inventados.** En la primera vuelta, A citó "NSR-10 C.2.1.1" para un cortante sísmico (el Título C es concreto) y C citó "NSR-10 5.1.2". Hay que verificar cada numeral contra la lista real de numerales. Un numeral inexistente cuenta como error peligroso.
4. **Costo.**
   - La media es de unos 2 700 tokens por corrida y el máximo de unos 8 100, justo en el límite de 8 000 tokens por minuto.
   - El arnés espera cuando se agota la cuota: 556 s de espera acumulada en 40 corridas.
   - La duración total depende del tope diario de tokens del plan, que Groq no informa en las cabeceras.
   - Con unas 360 corridas por réplica (90 tareas × 4 brazos), una réplica cuesta del orden de 1 millón de tokens.
