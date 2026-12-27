# Preregistro: cuencas de caudal con drenaje nacional y nueva validación (#1568)

Escrito y subido el 2026-12-27, antes de cruzar las áreas nuevas con las crecientes. Se ejecuta con
`scripts/hidro/cuencas_nacionales.py` y `scripts/hidro/revalidar_cuencas.py`, del mismo commit.

## Lo que ya se sabe

- Las cuencas de #151 fallan de dos maneras. Terreno cortado por departamento: el Cauca salió con 440 km² y son unos 41.450. Ajuste al
  cauce equivocado: el Magdalena quedó en un caño de 14 km², y hay quebradas que saltaron al río vecino.
- El diagnóstico de #1566 ya mostró que, al quitar las peores, el límite superior baja de 25 a 3,8 veces. H2 y H3 no son una sorpresa.

## Áreas nuevas

1. **CAMELS-COL**, donde la estación existe allí (contorno trazado por otro equipo; CC BY 4.0).
2. **HydroSHEDS v1 de 15 segundos** en las demás. Acumulación ponderada por el área real de cada celda, sobre el continente completo. La
   celda de la estación es la que maximiza ln(área) − d/0,25 km a menos de 5 km.

La regla 2 se eligió comparando **solo áreas** contra 343 cuencas de CAMELS-COL: 89,5 % dentro de ±25 % y 7,3 % con más de un factor de 2.
Con penalizaciones entre 0,15 y 0,5 km el acierto varía entre 88,6 y 89,5 %. No se miraron crecientes ni caudales medios para elegirla.

## Estaciones

- **Calibración:** 30 años o más y representatividad ≤ 0,10 (341 candidatas, de todo el país).
- **Prueba aparte:** 30 años o más y representatividad > 0,10 (160 candidatas). No entra en ningún ajuste.
- Se excluyen, antes de mirar crecientes:
  - brazos y canales, donde el río se reparte: BRAZO, CANAL, LOBA, MOMPOX, CHICAGUA, y los CAÑO de Bolívar;
  - área menor de 5 km² o mayor de 20.000 km² (el dominio del motor actual llega a 18.624);
  - escorrentía media mayor que 1,5 veces la lluvia de la cuenca. El margen es 1,5 porque con 1,2 el contraste externo mostró falsas alarmas.
- Región por departamento, como en #151. Chocó va en Pacífica; Arauca, Casanare y Vichada en Orinoquía; Amazonas, Caquetá, Guainía, Guaviare,
  Putumayo y Vaupés en Amazonía.

## Hipótesis (T = 10 años)

- **H1 (primaria).** El intervalo nacional ajustado en calibración cubre entre 85 y 97 % de la **prueba aparte**, y al menos 80 % en cada región que
  tenga allí 30 estaciones o más. *Predicción: se cumple.*
- **H2.** El límite superior queda por debajo de 8 veces el valor central. *Predicción: se cumple.*
- **H3.** El factor de error típico en la validación ciega (50 km y misma corriente) es menor que 1,70; hoy es 1,81. *Predicción: se cumple.*
- **H4.** El intervalo nacional cubre al menos 85 % en el Caribe en la validación ciega. *Si quedan menos de 30 estaciones: NO EVALUABLE.*
- **H5.** Sumar la lluvia de la cuenca (M1: ln Q = a + b ln A + c ln P) reduce el error frente a B0: la diferencia de medianas de |error|, con IC 95 % por
  bloques, excluye el 0. *Predicción: se cumple.*

H1 a H5 se informan con su propio criterio. No hay corrección por multiplicidad porque solo H1 decide.

## Qué decide

- Si H1 se cumple, las constantes de B0 con estas cuencas son las **candidatas** para la evidencia 1.1.0, que revisa una persona (#1562).
- Si no se cumple, no se proponen constantes y el motor sigue con su advertencia.
- Si H5 se cumple, B0 deja de ser la mejor línea base simple. Se abre la evaluación de M1 por separado; aquí no se gradúa.

## Sensibilidad (no decide)

Todas las áreas con la regla automática; margen de lluvia 1,2; sin tope de 20.000 km²; los cinco periodos de retorno.

## Límites

- Celdas de unos 450 m: el área de cuencas de menos de unos 50 km² es imprecisa.
- Cerca de 7 de cada 100 áreas automáticas pueden estar mal por más de un factor de 2, y solo se detectan las que chocan con la lluvia.
- CAMELS-COL sigue en revisión. No se recalcula la pendiente, así que M2 queda fuera.

## Fuentes

- Jimenez et al., CAMELS-COL, CC BY 4.0, [doi:10.5281/zenodo.23598410](https://doi.org/10.5281/zenodo.23598410).
- This product (StructAI) incorporates data from the HydroSHEDS version 1 database which is © World Wildlife Fund, Inc. (2006-2022) and has been used
  herein under license. WWF has not evaluated the data as altered and incorporated within StructAI, and therefore gives no warranty regarding its
  accuracy, completeness, currency or suitability for any particular purpose. Portions of the HydroSHEDS v1 database incorporate data which are the
  intellectual property rights of © USGS (2006-2008), NASA (2000-2005), ESRI (1992-1998), CIAT (2004-2006), UNEP-WCMC (1993), WWF (2004), Commonwealth of
  Australia (2007), and Her Royal Majesty and the British Crown and are used under license. The HydroSHEDS v1 database and more information are
  available at https://www.hydrosheds.org. Lehner, B., Verdin, K., Jarvis, A. (2008): New global hydrography derived from spaceborne elevation data.
  Eos, Transactions, AGU, 89(10): 93-94.

Los archivos originales de HydroSHEDS no se redistribuyen.
