# Cero vertical del nivel freático

Todos los motores reciben el nivel freático como **profundidad en metros, positiva hacia abajo, desde la superficie del terreno**. `0` significa agua en la superficie. `null` significa que no se declaró agua; no es lo mismo que agua profunda. La definición vive en `contrato_motor/datum.py`.

El cero es el mismo que usa cada motor para sus demás profundidades:

| Motor | Campo | Comparte el cero con |
|---|---|---|
| `motor-exploracion` | `nivel_freatico_medido_m` | el punto donde se midió |
| `motor-geotecnia` | `nivel_freatico_m` | `Df_m` |
| `motor-pilotes` | `nivel_freatico_m` | los estratos y la cabeza del pilote |
| `motor-licuacion` | `nivel_freatico_m` | `z_top_m` y `z_base_m` |
| `motor-suelos` (perfil) | `profundidad_freatico_m` | los estratos |
| `motor-suelos` (empujes) | `profundidad_freatico_m` | la superficie del relleno |
| `motor-concreto` (talud) | `prof_freatico_m` | la corona del talud |

## De cotas a profundidades

`profundidad = cota del terreno en ese punto − cota del agua`

**Terreno inclinado.** Se usa la cota del terreno en el punto de cálculo, no la del sondeo. Con agua en la cota 96,0 m, un sondeo con boca en 100,0 m la mide a 4,0 m. En un apoyo cuyo terreno está en 98,5 m, la entrada es 98,5 − 96,0 = **2,5 m**.

**Relleno o descapote.** Se usa la superficie final. Si sobre ese sondeo se rellenan 1,5 m, el terreno queda en 101,5 m y la entrada es 101,5 − 96,0 = **5,5 m**. Si se descapotan 0,8 m, es 99,2 − 96,0 = **3,2 m**. El desplante y los estratos se pasan al mismo cero.

El contrato de `motor-licuacion` ya mide así, pero su descripción en la API todavía no lo dice: cambiarla exige una versión nueva de su paquete de evidencia.

Una profundidad negativa indicaría agua por encima del terreno (inundación o artesianismo). Los motores la rechazan: ese caso no está modelado.

El nivel varía con la época del año. El que se ingresa es el de diseño, normalmente el más alto esperado (NSR-10 H.10.2.1 pide determinar sus fluctuaciones).
