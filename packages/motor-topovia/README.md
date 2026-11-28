# motor-topovia

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## TopoVía — topografía vial

Poligonal cerrada, áreas y volúmenes de movimiento de tierra, curva horizontal y replanteo, radio mínimo INVIAS y número estructural de pavimento flexible.

| Ficha | |
|---|---|
| Estado | **sin endpoint** |
| Normas y métodos | MAGNA-SIRGAS / IGAC; INVIAS; AASHTO-93 |
| Endpoints | 0 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 27 funciones en 1 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en Cloud Run | sin atestar |

### Límites conocidos

- Sin endpoint. El número estructural duplica el de motor-vias; se expondrá solo lo propio de topografía (#357).

### Cómo correr las pruebas

```bash
cd packages/motor-topovia
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
