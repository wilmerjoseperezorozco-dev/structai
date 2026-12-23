-- Fotos de la bitácora de obra (#210).
--
-- Depósito privado. Cada foto queda en <usuario>/<id>.jpg; la web la reduce antes de subirla, y al volver a codificarla se pierde
-- la ubicación que trae la cámara. El tope por cuenta existe porque el espacio es compartido.

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('bitacora', 'bitacora', false, 716800, array['image/jpeg'])
on conflict (id) do update set public = excluded.public, file_size_limit = excluded.file_size_limit, allowed_mime_types = excluded.allowed_mime_types;

-- Solo los ids: la carpeta la pone siempre la sesión de quien mira.
alter table public.bitacora_notas add column if not exists fotos uuid[] not null default '{}'
  check (cardinality(fotos) <= 6 and array_position(fotos, null) is null);
grant insert (fotos) on public.bitacora_notas to authenticated;

-- Responde solo por quien pregunta. Va aparte de la política porque contar storage.objects dentro de su propia política es recursivo.
create or replace function public.bitacora_cabe_otra_foto()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select count(*) < (
    select case when p.plan = 'enterprise' then 5000
                when p.plan = 'pro' and (p.plan_vence is null or p.plan_vence > now()) then 500
                else 50 end
    from public.profiles p where p.id = (select auth.uid()))
  from storage.objects o
  where o.bucket_id = 'bitacora' and o.name like (select auth.uid())::text || '/%';
$$;
revoke execute on function public.bitacora_cabe_otra_foto() from public, anon;
grant execute on function public.bitacora_cabe_otra_foto() to authenticated;

drop policy if exists bitacora_fotos_leer on storage.objects;
create policy bitacora_fotos_leer on storage.objects for select to authenticated
  using (bucket_id = 'bitacora' and name like (select auth.uid())::text || '/%');
drop policy if exists bitacora_fotos_borrar on storage.objects;
create policy bitacora_fotos_borrar on storage.objects for delete to authenticated
  using (bucket_id = 'bitacora' and name like (select auth.uid())::text || '/%');
-- Sin política de actualización: una foto guardada no se reemplaza.
drop policy if exists bitacora_fotos_subir on storage.objects;
create policy bitacora_fotos_subir on storage.objects for insert to authenticated
  with check (bucket_id = 'bitacora'
    and name ~ ('^' || (select auth.uid())::text || '/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.jpg$')
    and (select public.bitacora_cabe_otra_foto()));
