# Paquetes de evidencia de los motores (#613)

**Criterio único de publicación:** ningún motor responde como VIGENTE si su paquete no existe, no coincide con el código publicado o no tiene revisión humana enlazada.

Cada archivo `docs/evidencia/<paquete>/<módulo>@<versión>.json` sigue el esquema `contrato_motor.evidencia.PaqueteEvidencia`. Contiene:
- los hashes (sha256, con finales de línea LF) del código, de los datos y de la configuración publicada (constantes importadas del módulo);
- el informe de evaluación;
- la hipótesis de origen en el registro;
- la comparación con la línea base, con su intervalo;
- el ámbito de uso;
- la revisión humana.

| Estado | Significado |
|---|---|
| BORRADOR | En construcción |
| CANDIDATA | Evidencia completa, sin revisión humana enlazada. La API todavía no lo distingue (#613 F1) |
| VIGENTE | Revisado por una persona, con enlace al comentario o PR donde aprobó. Hay a lo sumo una versión vigente por motor |
| SUSPENDIDA | Desactivada por un disparador (#613 §3) |
| RETIRADA | Sustituida o descartada. Su evidencia queda congelada en `git_ref` |

## Reglas
- `python scripts/inventario/paquete_evidencia.py --verificar` corre en el CI. Falla en estos casos:
  - cambió un archivo o una constante sin cambiar de versión;
  - la hipótesis no tiene destino MOTOR en el registro;
  - una sustitución apunta a un paquete que no existe o forma un ciclo;
  - hay dos versiones VIGENTES del mismo motor.
- `--actualizar <archivo>` recalcula hashes **solo** de un paquete BORRADOR o CANDIDATA. La evidencia de una versión ya revisada no se reescribe: se crea una versión nueva.
- La sección `revision_humana` la escribe el revisor, **nunca un agente**.
- La norma se cita con numeral y página del PDF local, nunca con el texto. Si no hay numeral, `norma_nota` explica por qué.

## Fases (#613)
- **F0:** este esquema, el verificador en el CI y los primeros paquetes. Hecha.
- **F1:** la API respeta el estado:
  - CANDIDATA solo con `?experimental=1`;
  - SUSPENDIDA responde 503;
  - RETIRADA responde 410.

  Además, un trinquete en el CI obliga a que el número de motores con paquete solo suba, y `MemoriaCalculo` lleva `motor@versión`.
- **F2:** monitoreo y disparadores. Los umbrales los decide Wilmer.
- **F3:** paquetes para los demás motores.
