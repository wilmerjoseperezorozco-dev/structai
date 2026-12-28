-- POT de Barranquilla: Decreto Distrital 0212 de 2014. Texto ORIGINAL, no compilado: la vigencia queda 'desconocido' para que
-- la respuesta lleve el aviso hasta que se revisen los actos posteriores. Solo inserta.
insert into normas_registro (codigo, nombre_completo, entidad_emisora, tipo, fecha_expedicion, estado_vigencia,
                             notas_vigencia, cadena_modificaciones, pais)
select 'DECRETO-0212-2014-BARRANQUILLA',
       'Decreto Distrital 0212 de 2014 — Plan de Ordenamiento Territorial de Barranquilla 2012-2032',
       'Alcaldía Distrital de Barranquilla', 'decreto', date '2014-02-28', 'desconocido',
       'Texto original del PDF oficial de la Alcaldía, sin actos posteriores incorporados (hay correcciones cartográficas y reglamentaciones que no se han cotejado). Las tablas y los planos no están cargados. El texto oficial repite la numeración 457-481.',
       'no_revisada', 'CO'
where not exists (select 1 from normas_registro r where r.codigo = 'DECRETO-0212-2014-BARRANQUILLA');
