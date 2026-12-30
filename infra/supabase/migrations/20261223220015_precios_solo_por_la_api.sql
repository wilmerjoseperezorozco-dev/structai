-- El catálogo de precios se consulta por la API (service_role), no directo desde el navegador.
-- Para deshacer: grant select a anon y authenticated, y recrear las políticas de lectura con using (true).
drop policy if exists apu_precios_referencia_select on public.apu_precios_referencia;
drop policy if exists apu_insumos_referencia_select on public.apu_insumos_referencia;
revoke all on public.apu_precios_referencia, public.apu_insumos_referencia from public, anon, authenticated;
grant select, insert, update, delete on public.apu_precios_referencia, public.apu_insumos_referencia to service_role;
