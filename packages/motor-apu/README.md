# motor-apu

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Análisis de precios unitarios

Análisis de precios unitarios (APU) con el catálogo de precios StructAI 2026, desglose por insumo, cálculo dinámico y por lotes.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Catálogo de precios StructAI 2026 (Barranquilla) |
| Endpoints | 7 (5 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 129 funciones en 19 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/apu/calculate` | — | APUDesglose | Apu Calculate |
| POST | `/apu/calculate-batch` | — | sin esquema | Apu Calculate Batch |
| POST | `/apu/calculate-dinamico` | APUCantidadesRequest | APUDesglose | Apu Calculate Dinamico |
| GET | `/apu/list` | — | APUItem[] | Apu List |
| POST | `/apu/losa-aligerada` | APULosaAligeradaRequest | APULosaAligerada | Apu Losa Aligerada |
| POST | `/apu/parejas-criticas` | SolicitudParejasCriticas | ResultadoParejasCriticas | Geometría frente a cobro: formaleta, excavación, acero, concreto, mano de obra y materiales compuestos |
| GET | `/apu/plantilla` | — | sin esquema | Apu Plantilla |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Los precios son del catálogo de Barranquilla; otras ciudades requieren ajuste.
- El ítem «Cemento Gris» del catálogo mezcla unidades (#105).

### Cómo correr las pruebas

```bash
cd packages/motor-apu
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
