# Borrador para revisión: referencias cruzadas sin destino en la NSR-10

**Estado:** borrador interno de StructAI; no enviado a la AIS ni a otra entidad.

**Corte de la auditoría:** diciembre de 2026.
**Objeto:** solicitar revisión editorial de cinco citas internas cuyo numeral de destino no se localizó en la copia consolidada del Reglamento NSR-10 usada en la auditoría #436.

## Resumen ejecutivo

Al auditar el grafo de referencias cruzadas de StructAI se revisaron 137 aristas que el resolvedor no podía asociar a un destino (82 numerales distintos). Se cotejó cada destino contra el PDF consolidado y se verificó una muestra de control de 50 aristas que sí tenían destino exacto. La mayor parte de las fallas iniciales correspondió al **resolvedor propio**: 73 numerales (120 aristas) existían tanto en el PDF como en chunks agrupados del corpus. Otros tres numerales (cuatro aristas) empleaban una notación diferente. Un destino, el Apéndice A-4 (ocho aristas), está representado como tabla de datos aparte.

**Cinco citas distintas, una arista cada una, quedaron sin numeral de destino localizable en el PDF cotejado.** Esta nota separa esas observaciones de los defectos de StructAI. No propone reemplazos normativos: los destinos probables de la última columna son hipótesis para que la autoridad competente los confirme o descarte.

| Cita sin destino localizado | Numeral que la cita | Página del PDF cotejado (índice desde 1) | Observación editorial | Posible destino, por verificar |
|---|---|---:|---|---|
| A.1.9 | H.7.4.5 | 1477 | El capítulo A.1 termina en A.1.7 en la copia revisada. | A.2.9, por el tema de microzonificación. |
| F.3.10.1.4 | F.3.11.1.2 y lista de F.3.11.1 | 970, 972 | F.3.10 trata inspección; el destino numerado no aparece allí. | F.3.11.1.4, por las variables de precalificación. |
| F.5.19 | F.5.5.2.2 | 1187 | El capítulo F.5 llega hasta F.5.8 en la copia revisada. | Indeterminado. |
| H.6.2.5 | H.5.2.4 | 1464 | H.6.2 presenta solamente H.6.2.1 y H.6.2.2. | H.5.2.5, por el contexto de sismo de diseño. |
| H.7.5 | H.7.4.5 | 1477 | H.7 termina en H.7.4 en la copia revisada. | Indeterminado. |

## Método y alcance de la evidencia

1. Se identificaron los destinos sin resolver en el grafo de referencias de `nsr10_chunks` y se cotejaron los 82 numerales distintos con el PDF consolidado local de la NSR-10. El informe íntegro y la clasificación por numeral están en [`auditoria_referencias_nsr10.md`](auditoria_referencias_nsr10.md).
2. Se distinguiron los fallos de emparejamiento del corpus, las diferencias de notación, las ausencias de ingesta y las citas sin numeral localizable en el PDF. La muestra de control de 50 aristas con destino exacto resultó 50/50 correcta; esa muestra prueba el control del extractor, no demuestra la exhaustividad de la norma.
3. Se cotejaron además 13 ecuaciones citadas por los motores. Una diferencia de signo en F.4.3.3-38 se corrigió en StructAI mediante el PR #515; no se incluye aquí como errata del Reglamento.

## Comprobaciones antes de comunicación externa

- Revisar para **cada una de las cinco citas** los anexos modificatorios posteriores al PDF de referencia, en especial el [Decreto 1711 de 2021](https://www.minvivienda.gov.co/normativa/decreto-1711-2021), el [Decreto 1401 de 2023](https://www.minvivienda.gov.co/normativa/decreto-1401-2023) y el [Decreto 1580 de 2023](https://minvivienda.gov.co/normativa/decreto-1580-2023), junto con cualquier modificación posterior aplicable. La fuente de adopción es el [Decreto 926 de 2010](https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php/norma.php?i=39255). Este borrador **no afirma** que las cinco citas sigan rotas en una versión normativa posterior sin ese cotejo.
- Obtener una segunda revisión humana de las páginas señaladas y de cualquier destino sugerido. Mantener «indeterminado» cuando no haya correspondencia inequívoca.
- Confirmar el canal institucional, la versión y fecha de los anexos y la atribución de la nota. Solo Wilmer decidirá si se envía y en qué forma.

**Solicitud propuesta a la AIS, sujeta a las comprobaciones anteriores:** indicar si estas cinco citas tienen una corrección editorial oficial, una interpretación vigente o deben incorporarse a una fe de erratas o futura actualización. La tabla pretende facilitar esa revisión; no sustituye el texto reglamentario ni una interpretación autorizada.
