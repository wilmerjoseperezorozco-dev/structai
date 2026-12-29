-- Huella del contenido que forma el índice RAG local, calculada dentro de la base. El despliegue la compara con la del índice que
-- ya corre en producción y, si es igual, lo reutiliza en vez de descargar las tablas (cupo de transferencia, 2026-12-23).
-- Solo lee. Cubre las mismas columnas que scripts/rag/construir_indice_local.py: un UPDATE en el sitio también la cambia (#1061).
-- Una tabla por llamada: el límite por consulta de la API es de 8 s. Tabla desconocida: NULL.
create or replace function public.huella_indice_rag(p_tabla text)
returns jsonb
language sql
stable
security invoker
set search_path = ''
as $$
  select case p_tabla
    when 'nsr10_chunks' then (
      select jsonb_build_object('filas', count(*), 'md5', md5(coalesce(string_agg(h, '' order by k collate "C"), ''))) from (
        select id::text k, md5(row(id, capitulo, seccion, texto, norma_id, md5(extensions.vector_send(embedding)))::text) h from public.nsr10_chunks) t)
    when 'ntc_chunks' then (
      select jsonb_build_object('filas', count(*), 'md5', md5(coalesce(string_agg(h, '' order by k collate "C"), ''))) from (
        select id::text k, md5(row(id, norma, seccion, contenido, norma_id, md5(extensions.vector_send(embedding)))::text) h from public.ntc_chunks) t)
    when 'motor_chunks' then (
      select jsonb_build_object('filas', count(*), 'md5', md5(coalesce(string_agg(h, '' order by k collate "C"), ''))) from (
        select id::text k, md5(row(id, norma_ref, seccion, contenido, motor, norma_id, md5(extensions.vector_send(embedding)))::text) h from public.motor_chunks) t)
    when 'peru_e030_chunks' then (
      select jsonb_build_object('filas', count(*), 'md5', md5(coalesce(string_agg(h, '' order by k collate "C"), ''))) from (
        select id::text k, md5(row(id, capitulo, seccion, texto, md5(extensions.vector_send(embedding)))::text) h from public.peru_e030_chunks) t)
    when 'ecuador_nec_se_ds_chunks' then (
      select jsonb_build_object('filas', count(*), 'md5', md5(coalesce(string_agg(h, '' order by k collate "C"), ''))) from (
        select id::text k, md5(row(id, capitulo, seccion, texto, md5(extensions.vector_send(embedding)))::text) h from public.ecuador_nec_se_ds_chunks) t)
    when 'normas_registro' then (
      select jsonb_build_object('filas', count(*), 'md5', md5(coalesce(string_agg(h, '' order by k collate "C"), ''))) from (
        select id::text k, md5(row(id, nombre_completo, estado_vigencia, derogada_por, alcance_derogacion)::text) h from public.normas_registro) t)
  end;
$$;
revoke execute on function public.huella_indice_rag(text) from public, anon, authenticated;
grant execute on function public.huella_indice_rag(text) to service_role;
