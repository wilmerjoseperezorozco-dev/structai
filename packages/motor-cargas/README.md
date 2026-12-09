# Motor de cargas: avalúo de cargas muertas y vivas (NSR-10 B.3 y B.4)

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Avalúo de cargas

Carga muerta y viva por m² de entrepiso o cubierta: peso propio de losa maciza o aligerada, elementos no estructurales por tabla o por mínimos alternativos, carga viva mínima por uso, reducción por área de influencia y por número de pisos, y combinaciones por m² (#444).

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título B, capítulos B.2.4, B.3 y B.4 |
| Endpoints | 3 (3 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 24 funciones en 2 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/cargas/avaluo` | SolicitudAvaluo | ResultadoAvaluo | Avalúo de carga muerta y viva por m² de entrepiso o cubierta |
| GET | `/cargas/salud` | — | SaludCargas | Salud |
| GET | `/cargas/tablas` | — | CatalogoCargas | Claves y valores de las tablas de cargas |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Usa los valores mínimos promedio de las tablas de la NSR-10; el ingeniero verifica los materiales reales (B.3.3). Sin impacto (B.4.4), carga parcial (B.4.3), barandas ni puentes grúa.
- Muros y particiones se reparten como carga uniforme por m²; si el sistema de piso no puede tomarlos así, van como cargas lineales. Aún no alimenta al orquestador (F3 de #444).

### Cómo correr las pruebas

```bash
cd packages/motor-cargas
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Issue [#444](https://github.com/wilmerjoseperezorozco-dev/structai/issues/444). Hasta ahora la carga muerta y la viva
entraban al diseño como dos números tecleados. Este motor arma el **avalúo**: de dónde sale cada kN/m² y con qué tabla.

## Qué calcula

| Parte | Cómo | Referencia |
|---|---|---|
| Peso propio de la losa | Maciza: h·γ. Aligerada en una dirección: (t_sup + t_inf + h·b/s)·γ + aligerante. Reticular: (t_sup + t_inf + h·b·(2s − b)/s²)·γ + aligerante. O un peso declarado con fuente | B.3.2, Tabla B.3.2-1 |
| Elementos horizontales | Cielo raso, rellenos, pisos y cubiertas, por m² o por mm de espesor | Tablas B.3.4.1-1 a -4 |
| Muros, particiones, enchapes y ventanas | Carga por m² de superficie × longitud × altura, repartida sobre el área en planta | Tablas B.3.4.2-1 a -5 |
| Mínimos alternativos | Fachada y particiones + afinado por ocupación, solo con altura entre pisos < 3 m | B.3.4.3, Tabla B.3.4.3-1 |
| Carga viva | Mínimo por uso; si se declara una esperada mayor, rige esa | Tabla B.4.2.1-1 |
| Cubierta | Por tipo; azotea o terraza toma la mayor del resto de la edificación | Tabla B.4.2.1-2 y su Nota 1 |
| Reducción | L = L₀(0,25 + 4,6/√Aᵢ), topes 50 % (un piso) y 40 % (dos o más) | B.4.5.1 |
| Coeficientes por pisos | r por piso en edificios de 5 pisos o más | B.4.5.2 |
| Combinaciones por m² | D + L, 1,4D y 1,2D + 1,6L con L₀ | B.2.4 |

Rutas: `GET /cargas/salud`, `GET /cargas/tablas` (todas las claves válidas) y `POST /cargas/avaluo`.

## Decisiones declaradas

- **g = 9,8 m/s²** como dice B.3.2: el concreto reforzado pesa 23,52 kN/m³. El orquestador usa hoy 24 kN/m³ (+2 %).
- **Sin asbesto:** se excluyen los ítems de asbesto-cemento de la Tabla B.3.4.1-4 (Ley 1968 de 2019).
- **Sin interpolar** los espesores de muro de la Tabla B.3.4.2-4: un espesor no tabulado se rechaza.
- Los valores de tabla son números con su referencia; el texto de la norma no se copia al repositorio.

## Validación

- `tests/test_transcripcion_pdf.py` coteja cada valor contra el PDF oficial cuando está en la máquina (12/12).
- `tests/test_avaluo.py`: casos resueltos a mano (error ≤ 0,5 %), rechazos con la norma citada y propiedades de la
  reducción (nunca por debajo de los topes, nunca fuera de su dominio).
- Pendiente (fase siguiente de #444): ≥ 5 avalúos de textos o trabajos académicos públicos, error del total ≤ 1 %.

## Límites

Sin impacto (B.4.4), carga parcial (B.4.3), barandas (B.4.2.2) ni puentes grúa (B.4.6). Aún no alimenta al
orquestador (F3 de #444).

Orienta y no autoriza: el avalúo lo revisa y lo firma el ingeniero responsable.
