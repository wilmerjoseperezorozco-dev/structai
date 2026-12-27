# Revisión del área de las 494 estaciones en uso, sin mirar crecientes (#1568)

Hecha el 2026-12-27. Responde a la advertencia de [`REVISION_ESTACIONES_SIN_AGUA.md`](REVISION_ESTACIONES_SIN_AGUA.md): corregir solo las estaciones a las que les falta
agua favorecería al modelo. Aquí se revisan todas con los mismos criterios.

## Resultado

| Clase | Estaciones | Qué hacer |
|---|---:|---|
| Los dos mapas coinciden (HydroSHEDS y CAMELS-COL, ±25 %) | 247 | usar |
| Con alguna marca, revisada y sin conflicto | 72 | usar |
| Sin contraste posible: un solo mapa y ninguna marca | 151 | usar, declarándolo |
| **Área dudosa** | **12** | excluir; no hay evidencia para corregirla |
| **Área de otro río** | **12** | excluir |

Clase y motivo por estación: `scripts/hidro/revision_area_estaciones.csv`. Las 12 malas son 5 de calibración, 2 aparte y 5 nuevas.

- Las 9 de la primera revisión salieron otra vez, ahora **sin usar la pista del agua**.
- Las 3 adicionales (La Pereira, Negro y Nechí) son errores de CAMELS-COL. Su contorno contradice al mismo río en otra estación o copia el área del vecino.

## Cómo se hizo

`revision_red.py` sigue el cauce de cada estación aguas abajo y pone cinco marcas. Se contrastaron **solo con áreas** de CAMELS-COL, donde 26 de 343 áreas automáticas
están mal por más de 2 veces:

| Marca | Aciertos | Uso |
|---|---|---|
| Comparte canal y área con otro río, y es la intrusa | 3 de 4 | fuerte |
| Quebrada, caño o arroyo con más de 500 km² | 3 de 3 | fuerte |
| Comparte canal, sin saber cuál es la intrusa | 2 de 19 | solo para mirar |
| El mismo río llega entrando a un cauce mayor | 5 de 39 | solo para mirar |
| Cauce elegido lejos y mucho mayor que el cercano | 4 de 34 | solo para mirar |

Son muy pocos casos para dar por probada ninguna marca. Por eso ninguna excluye sola: se leyeron 109 fichas una por una, con nombre, ubicación, áreas y estaciones vecinas de la
red. Las fichas no traían caudal, creciente, error del modelo ni conjunto.

## Límites

- **La ceguera no fue perfecta.** De las 12 excluidas, el error del modelo en 5 ya se había visto en el análisis anterior (Chenche, Meche, Los Micos, Campanario y La Pereira).
- La lectura la hizo un modelo de lenguaje (Claude), no un hidrólogo. Las 24 excluidas merecen una mirada humana.
- En las 151 sin contraste no hay evidencia a favor ni en contra. Entre las que sí se pueden comparar y no tienen marca, 15 de 257 áreas automáticas están mal.
- Gachaneca, Ariguaní y Totare no se excluyen aquí. Sus problemas de captación y registro se buscaron solo en estaciones con poca agua, y excluirlas sería sesgado.

## Qué sigue

Preregistrar el nuevo ajuste con las 470 estaciones. Ya no quedan estaciones vírgenes, así que la prueba tendría que ser validación ciega por zonas, y su resultado valdría menos que
uno con datos nuevos.
