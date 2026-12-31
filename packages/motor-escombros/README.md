# motor-escombros

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Escombros y plantas de trituración

Escombro por edificación (toneladas, composición y sospecha de asbesto) y dónde abrir plantas de trituración temporales: costo convencional contra mina urbana, aprovechamiento frente a la meta de la Res. 1257 y sensibilidad (#391).

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Res. 0472 de 2017 modificada por la Res. 1257 de 2021; Ley 1968 de 2019 (asbesto) |
| Endpoints | 2 (2 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 23 funciones en 4 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/escombros/estrategia` | EscombrosRequest | EscombrosResponse | Costo convencional contra mina urbana del escombro de un conjunto de edificaciones |
| GET | `/escombros/salud` | — | SaludEscombros | Salud |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Los coeficientes de generación y todos los costos los declara el usuario: el E0 (#389) no encontró coeficientes colombianos de demolición ni tarifas de escombrera.
- No autoriza demoliciones; distancias en línea recta por un factor de ruta; el transporte del acero y del asbesto va en sus precios.

### Cómo correr las pruebas

```bash
cd packages/motor-escombros
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Estima el **escombro de cada edificación** y decide **dónde abrir plantas de trituración temporales** y a dónde va cada flujo. Con eso compara el costo total de dos estrategias:
- **convencional:** todo a escombrera;
- **mina urbana:** demolición selectiva, venta del acero y trituración del pétreo.

Es la fase E2 de la rama de escombros del terremoto del 10 de agosto de 2026 (#388, #391). Los datos y sus fuentes están en [`docs/investigacion/ESCOMBROS_E0_DATOS_2026-11.md`](../../docs/investigacion/ESCOMBROS_E0_DATOS_2026-11.md).

> Compara estrategias de manejo del escombro; no autoriza ninguna demolición. La decide el comité de demoliciones con el ingeniero responsable, y solo después de la búsqueda y rescate. Una tarjeta roja significa no ocupar, no demoler.

## Qué entra

Todo lo declara el usuario. **No hay valores por defecto**, porque el E0 no encontró coeficientes colombianos de demolición ni tarifas de escombrera.

- **`coeficientes`:** uno por tipología, con `t_por_m2`, `m3_por_m2` y las fracciones de pétreo, acero y resto (deben sumar 1). La `fuente` es obligatoria.
- **`edificaciones`:**
  - tipología, área construida, año y m² de fibrocemento inventariado;
  - coordenadas locales en km, sin direcciones.
- **`escombreras`:** costo por tonelada y capacidad opcional.
- **`plantas`:** sitios candidatos, cada uno con:
  - costo fijo del periodo y capacidad;
  - costo de proceso por tonelada;
  - rendimiento (fracción del pétreo que sale como agregado);
  - valor del agregado por tonelada. Solo cuentan usos permitidos por la NSR-10 y las NTC; se empieza por los no estructurales.
- **`costos`:**
  - transporte en COP por t·km (por ejemplo INVIAS T0100037, del E0) y factor de ruta;
  - demolición por m² y sobrecosto de la demolición selectiva;
  - precio de la chatarra;
  - celda de seguridad para asbesto;
  - kg de fibrocemento por m².
- **`meta_aprovechamiento`** (opcional): la meta del art. 19 de la Res. 0472/1257. Por ejemplo, 0,5 en un municipio de categoría especial desde 2026. Con `exigir_meta`, la mina urbana debe cumplirla.

## Qué calcula

1. **Por edificación:**
   - toneladas, volumen y composición: masa = `t_por_m2` × área, repartida por fracción;
   - **sospecha de asbesto:** año anterior a 2021 o sin año (Ley 1968 de 2019). El fibrocemento sospechoso va siempre a celda de seguridad y **nunca entra a una planta**.
2. **Localización y flujos:** programación entera mixta con `scipy.optimize.milp` (HiGHS):

```text
mín  Σ_p F_p·y_p + Σ f[b,d]·(τ·d_bd + c_d) + Σ g[p,e]·(τ·d_pe + c_e)
s.a. Σ_d f[b,d] = pétreo_b                (y resto_b solo a escombreras)
     Σ_e g[p,e] = (1 − ρ_p)·Σ_b f[b,p]    (el rechazo de la planta va a escombrera)
     Σ_b f[b,p] ≤ K_p·y_p                 (capacidad de la planta abierta)
     Σ llegadas a e ≤ K_e                 (capacidad de la escombrera)
     [Σ ρ_p·Σ_b f[b,p] + acero ≥ meta·total]   (si se exige la meta)
     c_planta = proceso − ρ·valor_agregado;  τ = costo_tkm · factor_ruta;  y binaria
```

3. **Salida:**
   - el costo total y su desglose por estrategia: demolición, transporte, disposición, proceso, crédito del agregado, crédito de la chatarra, asbesto y costo fijo de las plantas;
   - el aprovechamiento en peso frente a la meta y las plantas abiertas. El asbesto cuenta en el total de RCD; también se da la cifra sin él (#707);
   - los flujos en toneladas, incluido el asbesto a la celda de seguridad;
   - una sensibilidad de ±20 % en la generación y de +20 % en el transporte. Si la estrategia más barata cambia, se advierte.

## Cómo se verifica

- **Enumeración de todos los subconjuntos de plantas abiertas**, con el mismo criterio del #378:
  - sin capacidades, contra una referencia cerrada (cada tonelada al destino más barato), en 150 carteras aleatorias;
  - con capacidades, contra un LP denso propio por subconjunto, en 60 carteras.
- Casos derivados a mano en el docstring de `tests/test_motor_escombros.py`: planta que conviene, planta cara, meta exigida y asbesto.
- La cartera máxima (300 edificaciones, 15 plantas y 20 escombreras) resuelve en segundos.
- Las pruebas encontraron que el presolve de HiGHS declaraba infactibles casos factibles. Por eso, antes de aceptar una infactibilidad, el motor repite la resolución sin presolve.

## Límites

- **Los coeficientes dominan el resultado.** Los valores de demolición disponibles son internacionales y secundarios (E0). La sensibilidad de ±20 % dice si la conclusión aguanta esa incertidumbre.
- Las distancias son en línea recta, multiplicadas por un factor de ruta. El transporte del acero y del asbesto va dentro de sus precios.
- Los flujos son continuos: el modelo dice cuántas toneladas, no cuántos viajes.
- La demanda de agregado reciclado de las obras de reconstrucción no se modela; el agregado se valora a `valor_agregado_t`.
- No autoriza demoliciones ni dice que un edificio deba demolerse.

## Cómo correr las pruebas

```powershell
cd packages/motor-escombros
python -m pytest -q
```
