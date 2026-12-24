# La Mojana desde el satélite: ancho del río, manchas, calor y perfil del agua (EN17, EN19–EN21)

Fecha: 2026-12-23. Ciclo DVT. Método propuesto por Wilmer Pérez: medir la respuesta en la superficie cuando no hay aforos ni batimetría. Continúa el [preregistro EN11–EN18](PREREGISTRO_MOJANA_POST2021_2026-12.md).

**Exposición previa:** ya se conocen los niveles del IDEAM y los [resultados de EN13](RESULTADOS_MOJANA_POST2021.md). De los satélites solo se han contado escenas y pasadas; no se ha mirado ninguna imagen ni valor.

## 1. Qué puede decir cada medida

- **El ancho a igual nivel no mide el fondo.** El ancho del espejo depende de la orilla a esa altura. Si el fondo sube bajo el agua, el ancho no cambia. Si la arena alcanza a asomar, el espejo se hace **más angosto**. Un espejo más ancho apunta a orilla erosionada. Es la lectura contraria a la idea inicial.

| A igual nivel bajo | Lectura |
|---|---|
| Menos agua y más arena a la vista | Depósito de barras |
| Más agua y la misma arena | Retroceso de orilla |
| Sin cambio | No dice nada del fondo sumergido |

- **SWOT mide nivel, pendiente y ancho, no profundidad.** El caudal necesita la profundidad. Sin ella, la fracción que entra por Caregato no queda determinada; dar un porcentaje sería inventarlo.
- **La mancha se mide en área, no en volumen.** El error vertical de los modelos globales de terreno supera el cambio de nivel que se busca. FABDEM tiene además restricciones para uso comercial. El volumen espera el terreno LiDAR.
- **Un umbral nuevo no rescata EN13.** EN13 sigue NO CONCLUYENTE. Lo que sigue son hipótesis nuevas con datos distintos.

## 2. EN19: ancho a igual nivel

- **Imágenes:** Landsat 8 y 9 (colección 2, nivel 2), 2014-2026. Agua: MNDWI > 0. Arena: sin agua, NDVI < 0,2 y dentro del cauce máximo.
- **Zona:** 700 m a cada lado del eje SWORD; solo agua conectada al eje. Ancho = área / longitud. Se exige ≥ 95 % de la zona sin nubes.
- **Tramos y mira:** Las Varas (61204300081, mira 25027200), Achí (61204300061, mira 25027160) y control aguas arriba en Margento (61204500031, mira 25027050).
- **Comparación:** antes (hasta 2021-07-31) y después (desde 2021-09-01), solo días con nivel ≤ mediana de 2015-2019 y dentro del rango común. Ancho = a + b·nivel + c·nivel² + d·después.
- **CONFIRMADA** («el cauce cambió de ancho a igual nivel») si en Las Varas o Achí |d| ≥ 5 % del ancho medio, con IC95 (bootstrap de escenas) sin el 0 y p de Holm < 0,05, y el control cambia menos. Con < 10 escenas a un lado, NO_EVALUABLE.
- La lectura física sale de la tabla del §1 con la arena.

## 3. EN20: manchas alrededor de Guaranda y Achí (exploratoria)

- **Imágenes:** Sentinel-1 RTC, VV < −18 dB, una sola órbita relativa: la de más escenas en el período más pobre.
- **Zonas:** círculo de 5 km alrededor de Guaranda y de Achí, separando la orilla occidental; e interior de La Mojana (longitud −75,12 a −74,72, latitud 8,15 a 8,60).
- **Normalización:** nivel de Las Flores del día anterior y su cuadrado, y nivel de Magangué. Es mejor que la lluvia de la cuenca alta, porque ya incluye embalses y tránsito.
- **Predicción:** con el boquete abierto y el mismo río aguas arriba, el agua baja ≥ 3 puntos porcentuales junto a los dos pueblos y sube ≥ 3 puntos en el interior. Se usan los días con Las Flores sobre su mediana.
- El radar no ve bien el agua entre casas ni bajo la vegetación: es la mancha rural alrededor del pueblo, no la inundación urbana.
- El veredicto será EXPLORATORIA, salga como salga.

## 4. EN17: calor junto a ciénagas secas

- **Imágenes:** MODIS Terra, temperatura de día (MOD11A2) y reflectancia (MOD09A1), 2001-2026, cada 8 días.
- **Ciénagas:** Ayapel, La Iguana, Montecristo, El Floral y El Arcial (polígonos de OpenStreetMap).
- **Medida:** T(borde ≤ 1 km fuera) − T(fondo entre 5 y 15 km), explicada por la fracción con agua (MNDWI > 0) y el mes. Efecto = cambio al pasar del percentil 90 al 10 de agua.
- **CONFIRMADA** si la mediana de las cinco ciénagas es ≥ 1 °C e IC95 (bootstrap de años) > 0. Se informa además el anillo de 1 a 3 km, sin píxeles mezclados con agua.
- Mide la superficie, no el aire. No es una «ola de calor».

## 5. EN21: perfil SWOT (descriptivo)

- Nivel, pendiente y ancho por tramo desde julio de 2023, en el Cauca (Margento a Tres Cruces) y el San Jorge.
- Se informa la caída de nivel entre el Cauca y el San Jorge a la misma latitud. Es la carga de agua disponible, no la presión bajo el dique.

## 6. Lo que no se puede hacer todavía

- **Deformación en milímetros:** las imágenes con fase exigen una cuenta gratuita de NASA Earthdata que debe crear Wilmer. En pasto y humedal la señal de banda C se pierde con facilidad. Aunque funcione, una deformación no prueba subpresión: hace falta un piezómetro.
- **Jarillones privados:** con píxeles de 10 m un terraplén de 3 a 5 m no se ve de forma confiable. Exige imágenes de 0,5 m o el LiDAR. No se publicarán ubicaciones que señalen a un propietario.

## 7. Fuentes

Microsoft Planetary Computer (Landsat, Sentinel-1, MODIS), NASA PO.DAAC Hydrocron (SWOT), SWORD v17b, OpenStreetMap (ODbL), IDEAM.

## 8. Adición: EN22, ancho a igual nivel con radar

Escrita el 2026-12-23 **después** de ver que EN19 no es evaluable por nubes (Las Varas: 2 escenas antes y 0 después) y que en Achí, con 7 y 8 escenas, el ancho óptico cambió +1,1 % [IC95 con el 0 dentro]. No se había medido ningún ancho con radar. EN19 conserva su veredicto.

- **Imágenes:** Sentinel-1 RTC a 10 m, VV < −18 dB; por tramo, la órbita con más fechas en su período más pobre. Zona, conexión con el eje, miras, períodos, nivel ≤ mediana, modelo, umbral del 5 %, control de Margento y Holm: iguales a EN19. Mínimo: 10 fechas por período también en el control; si falta, NO_EVALUABLE.
- **Límite:** la arena seca y lisa también se ve oscura en radar. La medida es «cauce sin vegetación ni oleaje», no agua pura; puede ocultar barras nuevas.
- **Incertidumbre:** el remuestreo se hace por meses calendario completos, porque las fechas seguidas se parecen.

## 9. Cambios técnicos antes de tener datos de radar

Escritos el 2026-12-23. Las primeras descargas de Sentinel-1 y MODIS se interrumpieron por la red y no dejaron ningún valor.

- **EN20:** la fracción con VV < −18 dB la calcula el servidor de Planetary Computer sobre cada polígono, con lado máximo de 2048 píxeles. El interior se divide en cuatro cuadros. Solo se piden los días con Las Flores sobre su mediana, que son los únicos que usa el contraste.
- **EN22:** se lee a 20 m (promedio de 2 × 2 píxeles) y solo los días con nivel ≤ mediana.
- Zonas, umbrales y modelos no cambian.
