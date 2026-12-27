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
| CANDIDATA | Evidencia completa sin revisión humana enlazada, o motor publicado antes de #613 sin paquete. Responde, marcado como CANDIDATA (#613 F1) |
| VIGENTE | Revisado por una persona, con enlace al comentario o PR donde aprobó. Hay a lo sumo una versión vigente por motor |
| SUSPENDIDA | Desactivada por un disparador (#613 §3) |
| RETIRADA | Sustituida o descartada. Su evidencia queda congelada en `git_ref` |

## Reglas
- `python scripts/inventario/paquete_evidencia.py --verificar` corre en el CI. Falla en estos casos:
  - cambió un archivo o una constante sin cambiar de versión;
  - la hipótesis no tiene destino MOTOR en el registro (salvo en una versión RETIRADA);
  - una sustitución apunta a un paquete que no existe o forma un ciclo;
  - hay dos versiones VIGENTES del mismo motor.
- `--actualizar <archivo>` recalcula hashes **solo** de un paquete BORRADOR o CANDIDATA. La evidencia de una versión ya revisada no se reescribe: se crea una versión nueva.
- La decisión de pasar a VIGENTE es del revisor, **nunca de un agente**. El agente solo puede transcribir una aprobación textual del revisor, rotulada como transcripción y enlazada ([GOBERNANZA.md](GOBERNANZA.md) §4).
- La norma se cita con numeral y página del PDF local, nunca con el texto. Si no hay numeral, `norma_nota` explica por qué.

## Fases (#613)
- **F0:** este esquema, el verificador en el CI y los primeros paquetes. Hecha.
- **F1:** la API respeta el estado:
  - CANDIDATA responde con la marca CANDIDATA, sin bloquear (decisión de Wilmer del 2026-12-07; bloquear apagaría la mayor parte de la API);
  - SUSPENDIDA responde 503;
  - RETIRADA responde 410.

  Además, un trinquete en el CI obliga a que el número de motores con paquete solo suba, y `MemoriaCalculo` lleva `motor@versión`.
- **F2:** monitoreo y disparadores, con los umbrales U1–U4 de [GOBERNANZA.md](GOBERNANZA.md), aprobados el 2026-12-07.
- **F3:** paquetes para los demás motores.
