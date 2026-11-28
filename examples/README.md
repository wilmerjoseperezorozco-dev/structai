# Ejemplos ejecutables de la API

Cada carpeta es un caso de ingeniería listo para mandar a la API. Tiene tres archivos:

- `entrada.json`: el endpoint y el cuerpo de la solicitud.
- `salida_esperada.json`: los valores que deben salir, su tolerancia y **de dónde sale cada uno**.
- `README.md`: el caso explicado, paso a paso.

Los valores esperados vienen de una referencia independiente: un ejemplo publicado o un cálculo a mano escrito en el archivo. Nunca vienen de lo que devolvió el código. El CI corre todos los ejemplos en cada PR ([`apps/api/tests/test_ejemplos.py`](../apps/api/tests/test_ejemplos.py)), así que si un motor cambia su resultado, el ejemplo lo detecta.

| Ejemplo | Endpoint | Referencia |
|---|---|---|
| [Viento: succión en cubierta](viento-fema-p55-8-7/README.md) | `/viento/presiones-componentes` | FEMA P-55 (2011), Ejemplo 8.7 |
| [Redes: tanque y nudo](redes-hazen-williams/README.md) | `/redes/permanente` | Hazen-Williams a mano |
| [Topovía: poligonal cuadrada](topovia-poligonal-cuadrada/README.md) | `/topovia/poligonal-cerrada` | Geometría |
| [GeoPot: AASHTO A-7-6](geopot-aashto-a-7-6/README.md) | `/geopot/laboratorio/suelos/aashto` | AASHTO M145 a mano |

## Llamar a la API real

1. Inicia sesión en [structai.online](https://www.structai.online).
2. Copia tu token de sesión. En el navegador: herramientas de desarrollador → *Application* (Aplicación) → *Local Storage* → la clave que termina en `-auth-token` → el campo `access_token`. Dura una hora. Es tuyo: no lo pegues en el código ni lo compartas.
3. Corre el ejemplo:

```bash
export STRUCTAI_TOKEN="<access_token>"
python examples/llamar.py examples/redes-hazen-williams
```

`llamar.py` solo usa la biblioteca estándar de Python. Imprime la respuesta y dice si cuadra con lo esperado. La API admite de 20 a 30 llamadas por minuto por endpoint. La documentación interactiva de todos los endpoints está en [`/docs`](https://structai-api-235651108862.us-east1.run.app/docs), y el contrato completo en [`docs/api/`](../docs/api/ENDPOINTS.md).

Cada resultado de cálculo trae la ecuación, la referencia normativa, los supuestos y el aviso de responsabilidad: StructAI **orienta y no autoriza**. El diseño lo firma el ingeniero.

## Agregar un ejemplo

1. Una carpeta nueva con los tres archivos.
2. Solo casos publicados o sintéticos: **nada de memorias reales ni datos de colegas**.
3. Cada valor de `salida_esperada.json` lleva su `calculo`, y el archivo su `fuente`. La tolerancia se declara antes de correrlo.
4. `pytest apps/api/tests/test_ejemplos.py` lo recoge solo.
