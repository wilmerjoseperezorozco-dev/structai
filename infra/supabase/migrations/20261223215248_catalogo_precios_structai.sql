-- El catálogo propio de precios pasa a llamarse StructAI. Solo cambian rótulos: ningún precio, unidad ni cantidad.
update public.apu_precios_referencia set tipo_fuente = 'catalogo_structai', fuente = 'Catálogo de precios StructAI'
 where tipo_fuente like 'catalogo\_constru%';
update public.apu_insumos_referencia set tipo_fuente = 'catalogo_structai', fuente = 'Catálogo de precios StructAI'
 where tipo_fuente like 'catalogo\_constru%';
update public.apu_precios_referencia
   set fuente = regexp_replace(fuente, '^constru\w+ \(archivo del usuario\)', 'Catálogo de precios StructAI', 'i')
 where tipo_fuente = 'referencia_nacional' and fuente ~* '^constru\w+ \(archivo del usuario\)';
update public.apu_calculations
   set norma_ref = regexp_replace(norma_ref, 'constru\w+ Ed\.187 B/QUILLA ×1\.82', 'Catálogo de precios StructAI B/QUILLA (base 2018 ×1.82)', 'i')
 where norma_ref ~* 'constru\w+ Ed\.187';
update public.ntc_chunks set contenido = regexp_replace(contenido, 'StructAI/constru\w+', 'StructAI', 'gi')
 where contenido ~* 'StructAI/constru\w+';
update public.normas_registro set notas_vigencia = regexp_replace(notas_vigencia, 'packages/constru\w+', 'packages/structai', 'gi')
 where notas_vigencia ~* 'packages/constru\w+';
comment on column public.apu_insumos_referencia.valor_unitario is
  'Para tipo_fuente=catalogo_structai: costo de ESTA línea de insumo dentro de la actividad (cantidad × precio real). NO es precio por unidad de mercado — usar precio_unitario_real para eso. Para otras fuentes (contratos reales, INVIAS) sí es precio unitario real.';
comment on table public.igac_suelos_ufh is
  'Dataset nacional de Unidades Físicas Homogéneas de suelo (IGAC/UPRA, datos.gov.co resource fy2r-gwsd), cargado una vez para no depender de una llamada HTTP externa en cada pregunta del chat. Ver packages/structai/igac_client.py e scripts/ingesta/igac_suelos/cargar_suelos_ufh.py. Referencia general por zona, NUNCA reemplaza el estudio geotécnico NSR-10 Título H.';
