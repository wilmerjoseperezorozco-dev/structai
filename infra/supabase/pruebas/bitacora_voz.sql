-- Prueba de 20261223150000_bitacora_voz.sql en un Postgres vacío (.github/workflows/migraciones-sql.yml).
\set ON_ERROR_STOP on
do $$ declare r text; begin
  foreach r in array array['anon', 'authenticated', 'service_role'] loop
    if not exists (select 1 from pg_roles where rolname = r) then execute format('create role %I nologin', r); end if;
  end loop;
end $$;
create schema auth;
create table auth.users (id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('prueba.uid', true), '')::uuid $$;
grant usage on schema auth, public to anon, authenticated, service_role;
create table public.apu_calculations (user_id uuid, created_at timestamptz);
create table public.consultas_history (user_id uuid, created_at timestamptz);
\i infra/supabase/migrations/20261214120000_cupos_mensuales_atomicos.sql
\i infra/supabase/migrations/20261223150000_bitacora_voz.sql
-- Aplicarla dos veces no falla.
\i infra/supabase/migrations/20261223150000_bitacora_voz.sql

create function pg_temp.igual(que text, obtenido text, esperado text) returns void language plpgsql as $$
begin
  if obtenido is distinct from esperado then raise exception '%: se obtuvo %, se esperaba %', que, obtenido, esperado; end if;
end $$;
create function pg_temp.rechaza(que text, orden text) returns void language plpgsql as $$
begin
  begin execute orden; exception when others then return; end;
  raise exception '%: se esperaba un rechazo', que;
end $$;
insert into auth.users select ('00000000-0000-4000-8000-00000000000' || i)::uuid from generate_series(1, 2) i;

set role authenticated;
set prueba.uid = '00000000-0000-4000-8000-000000000001';
insert into public.bitacora_notas (obra, fecha, tipo, texto, por_voz) values ('Torre A', '2026-12-23', 'actividad', 'Vaciado eje B', true);
select pg_temp.igual('ve lo suyo', (select count(*)::text from public.bitacora_notas), '1');
update public.bitacora_notas set texto = 'Vaciado eje C';
select pg_temp.igual('la edición queda fechada', (select (editada_en is not null)::text from public.bitacora_notas), 'true');
select pg_temp.rechaza('fecha de creación a mano', $$update public.bitacora_notas set creada_en = '2020-01-01'$$);
select pg_temp.rechaza('nota a nombre de otro', $$insert into public.bitacora_notas (user_id, obra, fecha, tipo, texto) values ('00000000-0000-4000-8000-000000000002', 'x', '2026-12-23', 'clima', 'x')$$);
select pg_temp.rechaza('texto vacío', $$insert into public.bitacora_notas (obra, fecha, tipo, texto) values ('x', '2026-12-23', 'clima', '  ')$$);
select pg_temp.rechaza('cupo desde el cliente', $$select public.reservar_cupo('00000000-0000-4000-8000-000000000001', 'voz', 20, 1)$$);
set prueba.uid = '00000000-0000-4000-8000-000000000002';
select pg_temp.igual('no ve lo ajeno', (select count(*)::text from public.bitacora_notas), '0');
delete from public.bitacora_notas;
set role anon;
select pg_temp.rechaza('sin sesión', 'select * from public.bitacora_notas');
reset role;
select pg_temp.igual('no borró lo ajeno', (select count(*)::text from public.bitacora_notas), '1');
select pg_temp.igual('cupo de voz', public.reservar_cupo('00000000-0000-4000-8000-000000000001', 'voz', 2, 3)::text, '2');
select pg_temp.igual('cupo agotado', public.reservar_cupo('00000000-0000-4000-8000-000000000001', 'voz', 2, 1)::text, '0');
select pg_temp.rechaza('recurso desconocido', $$select public.reservar_cupo('00000000-0000-4000-8000-000000000001', 'otro', 2, 1)$$);
insert into public.bitacora_notas (user_id, obra, fecha, tipo, texto)
  select '00000000-0000-4000-8000-000000000002', 'x', '2026-12-23', 'clima', 'x' from generate_series(1, 5000);
select pg_temp.rechaza('tope de notas', $$insert into public.bitacora_notas (user_id, obra, fecha, tipo, texto) values ('00000000-0000-4000-8000-000000000002', 'x', '2026-12-23', 'clima', 'x')$$);
