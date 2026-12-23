-- Prueba de 20261223180000_bitacora_fotos.sql en un Postgres vacío (.github/workflows/migraciones-sql.yml).
\set ON_ERROR_STOP on
do $$ declare r text; begin
  foreach r in array array['anon', 'authenticated', 'service_role'] loop
    if not exists (select 1 from pg_roles where rolname = r) then execute format('create role %I nologin', r); end if;
  end loop;
end $$;
create schema auth;
create table auth.users (id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('prueba.uid', true), '')::uuid $$;
create table public.apu_calculations (user_id uuid, created_at timestamptz);
create table public.consultas_history (user_id uuid, created_at timestamptz);
create table public.profiles (id uuid primary key, plan text not null default 'free', plan_vence timestamptz);
create schema storage;
create table storage.buckets (id text primary key, name text, public boolean, file_size_limit bigint, allowed_mime_types text[]);
create table storage.objects (bucket_id text, name text, primary key (bucket_id, name));
alter table storage.objects enable row level security;
grant usage on schema auth, public, storage to anon, authenticated, service_role;
grant select, insert, update, delete on storage.objects to anon, authenticated;
\i infra/supabase/migrations/20261214120000_cupos_mensuales_atomicos.sql
\i infra/supabase/migrations/20261223150000_bitacora_voz.sql
\i infra/supabase/migrations/20261223180000_bitacora_fotos.sql
\i infra/supabase/migrations/20261223180000_bitacora_fotos.sql

create function pg_temp.igual(que text, obtenido text, esperado text) returns void language plpgsql as $$
begin
  if obtenido is distinct from esperado then raise exception '%: se obtuvo %, se esperaba %', que, obtenido, esperado; end if;
end $$;
create function pg_temp.rechaza(que text, orden text) returns void language plpgsql as $$
begin
  begin execute orden; exception when others then return; end;
  raise exception '%: se esperaba un rechazo', que;
end $$;
insert into auth.users values ('00000000-0000-4000-8000-000000000001'), ('00000000-0000-4000-8000-000000000002');
insert into public.profiles (id, plan) values ('00000000-0000-4000-8000-000000000001', 'free'), ('00000000-0000-4000-8000-000000000002', 'free');

set role authenticated;
set prueba.uid = '00000000-0000-4000-8000-000000000001';
insert into storage.objects values ('bitacora', '00000000-0000-4000-8000-000000000001/' || gen_random_uuid() || '.jpg');
select pg_temp.igual('ve su foto', (select count(*)::text from storage.objects), '1');
select pg_temp.rechaza('carpeta ajena', $$insert into storage.objects values ('bitacora', '00000000-0000-4000-8000-000000000002/' || gen_random_uuid() || '.jpg')$$);
select pg_temp.rechaza('nombre raro', $$insert into storage.objects values ('bitacora', '00000000-0000-4000-8000-000000000001/../x.jpg')$$);
select pg_temp.rechaza('otro depósito', $$insert into storage.objects values ('otro', '00000000-0000-4000-8000-000000000001/' || gen_random_uuid() || '.jpg')$$);
insert into public.bitacora_notas (obra, fecha, tipo, texto, fotos) values ('Torre A', '2026-12-23', 'novedad', 'Fisura', array[gen_random_uuid()]);
select pg_temp.rechaza('más de seis fotos', $$insert into public.bitacora_notas (obra, fecha, tipo, texto, fotos) values ('x', '2026-12-23', 'clima', 'x', array(select gen_random_uuid() from generate_series(1, 7)))$$);
insert into storage.objects select 'bitacora', '00000000-0000-4000-8000-000000000001/' || gen_random_uuid() || '.jpg' from generate_series(1, 49);
select pg_temp.rechaza('tope del plan Gratis', $$insert into storage.objects values ('bitacora', '00000000-0000-4000-8000-000000000001/' || gen_random_uuid() || '.jpg')$$);

set prueba.uid = '00000000-0000-4000-8000-000000000002';
select pg_temp.igual('no ve lo ajeno', (select count(*)::text from storage.objects), '0');
delete from storage.objects;
insert into storage.objects values ('bitacora', '00000000-0000-4000-8000-000000000002/' || gen_random_uuid() || '.jpg');
set role anon;
select pg_temp.igual('sin sesión no ve nada', (select count(*)::text from storage.objects), '0');
select pg_temp.rechaza('sin sesión no sube', $$insert into storage.objects values ('bitacora', 'x/' || gen_random_uuid() || '.jpg')$$);
reset role;
select pg_temp.igual('nadie borró lo ajeno', (select count(*)::text from storage.objects), '51');
update public.profiles set plan = 'pro', plan_vence = now() + interval '1 day' where id = '00000000-0000-4000-8000-000000000001';
set role authenticated;
set prueba.uid = '00000000-0000-4000-8000-000000000001';
insert into storage.objects values ('bitacora', '00000000-0000-4000-8000-000000000001/' || gen_random_uuid() || '.jpg');
reset role;
update public.profiles set plan_vence = now() - interval '1 day' where id = '00000000-0000-4000-8000-000000000001';
set role authenticated;
select pg_temp.rechaza('Pro vencido vuelve al tope de Gratis', $$insert into storage.objects values ('bitacora', '00000000-0000-4000-8000-000000000001/' || gen_random_uuid() || '.jpg')$$);
