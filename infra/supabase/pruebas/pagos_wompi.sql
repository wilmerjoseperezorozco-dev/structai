-- Prueba de 20261223090000_pagos_wompi.sql en un Postgres vacío (.github/workflows/migraciones-sql.yml). Imita lo mínimo de
-- Supabase: roles, auth.users, auth.uid() y profiles.
\set ON_ERROR_STOP on
create role anon nologin;
create role authenticated nologin;
create role service_role nologin bypassrls;
create schema auth;
create table auth.users (id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('prueba.uid', true), '')::uuid $$;
grant usage on schema auth, public to anon, authenticated, service_role;
create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  plan text not null default 'free' check (plan in ('free', 'pro', 'enterprise'))
);
\i infra/supabase/migrations/20261223090000_pagos_wompi.sql
-- Aplicarla dos veces no falla.
\i infra/supabase/migrations/20261223090000_pagos_wompi.sql

create function pg_temp.igual(que text, obtenido text, esperado text) returns void language plpgsql as $$
begin
  if obtenido is distinct from esperado then raise exception '%: se obtuvo %, se esperaba %', que, obtenido, esperado; end if;
end $$;
create function pg_temp.dias(u uuid) returns text language sql as $$
  select plan || ' ' || coalesce(round(extract(epoch from plan_vence - now()) / 86400)::text, '-') from public.profiles where id = u
$$;
create function pg_temp.aviso(ref text, tx text, est text, monto bigint default 5990000, amb text default 'prod') returns text language sql as $$
  select public.aplicar_pago_wompi(ref, tx, est, monto, 'COP', amb)
$$;

insert into auth.users select ('00000000-0000-4000-8000-00000000000' || i)::uuid from generate_series(1, 4) i;
insert into public.profiles values
  ('00000000-0000-4000-8000-000000000001', 'free'), ('00000000-0000-4000-8000-000000000002', 'free'),
  ('00000000-0000-4000-8000-000000000003', 'enterprise'), ('00000000-0000-4000-8000-000000000004', 'pro');
insert into public.pagos (user_id, referencia, periodo, dias, monto_centavos, ambiente)
select ('00000000-0000-4000-8000-00000000000' || u)::uuid, r, 'mensual', 30, 5990000, 'prod'
from (values (1, 'A'), (1, 'B'), (2, 'C'), (2, 'F'), (3, 'D'), (4, 'E')) x(u, r);

do $$
declare
  u1 constant uuid := '00000000-0000-4000-8000-000000000001';
  u2 constant uuid := '00000000-0000-4000-8000-000000000002';
begin
  perform pg_temp.igual('referencia ajena', pg_temp.aviso('Z', 't0', 'APPROVED'), 'desconocido');
  perform pg_temp.igual('monto menor', pg_temp.aviso('A', 't1', 'APPROVED', 100), 'no_coincide');
  perform pg_temp.igual('pago de prueba', pg_temp.aviso('A', 't1', 'APPROVED', 5990000, 'test'), 'no_coincide');
  perform pg_temp.igual('sin cambios', pg_temp.dias(u1), 'free -');

  perform pg_temp.igual('rechazo', pg_temp.aviso('A', 't1', 'DECLINED'), 'aplicado');
  perform pg_temp.igual('sigue gratis', pg_temp.dias(u1), 'free -');
  perform pg_temp.igual('segundo intento', pg_temp.aviso('A', 't2', 'APPROVED'), 'aplicado');
  perform pg_temp.igual('un mes', pg_temp.dias(u1), 'pro 30');
  perform pg_temp.igual('repetido', pg_temp.aviso('A', 't2', 'APPROVED'), 'repetido');
  perform pg_temp.igual('rechazo atrasado', pg_temp.aviso('A', 't1', 'DECLINED'), 'ignorado');
  perform pg_temp.igual('no suma dos veces', pg_temp.dias(u1), 'pro 30');

  perform pg_temp.igual('renovación', pg_temp.aviso('B', 't3', 'APPROVED'), 'aplicado');
  perform pg_temp.igual('dos meses', pg_temp.dias(u1), 'pro 60');
  perform pg_temp.igual('anulación', pg_temp.aviso('A', 't2', 'VOIDED'), 'aplicado');
  perform pg_temp.igual('queda el otro mes', pg_temp.dias(u1), 'pro 30');
  perform pg_temp.igual('anulado no revive', pg_temp.aviso('A', 't2', 'APPROVED'), 'ignorado');
  perform pg_temp.igual('anula el último', pg_temp.aviso('B', 't3', 'VOIDED'), 'aplicado');
  perform pg_temp.igual('vuelve a gratis', pg_temp.dias(u1), 'free -');

  -- Quien renueva con el plan vencido empieza hoy, no en la fecha vieja.
  update public.profiles set plan = 'pro', plan_vence = now() - interval '40 days' where id = u2;
  perform pg_temp.igual('vencido que paga', pg_temp.aviso('C', 't4', 'APPROVED'), 'aplicado');
  perform pg_temp.igual('mes completo', pg_temp.dias(u2), 'pro 30');

  -- Anular un pago cuyo tiempo ya se usó no toca otro posterior.
  update public.pagos set vigente_desde = now() - interval '60 days', vigente_hasta = now() - interval '30 days' where referencia = 'C';
  update public.profiles set plan_vence = now() - interval '30 days' where id = u2;
  perform pg_temp.igual('paga de nuevo', pg_temp.aviso('F', 't7', 'APPROVED'), 'aplicado');
  perform pg_temp.igual('anulación tardía', pg_temp.aviso('C', 't4', 'VOIDED'), 'aplicado');
  perform pg_temp.igual('conserva el pago nuevo', pg_temp.dias(u2), 'pro 30');
  -- Y a medio usar quita solo lo que falta.
  update public.pagos set vigente_desde = now() - interval '20 days', vigente_hasta = now() + interval '10 days' where referencia = 'F';
  update public.profiles set plan_vence = now() + interval '25 days' where id = u2;
  perform pg_temp.igual('anula a medio usar', pg_temp.aviso('F', 't7', 'VOIDED'), 'aplicado');
  perform pg_temp.igual('quedan los otros días', pg_temp.dias(u2), 'pro 15');

  perform pg_temp.igual('Enterprise', pg_temp.aviso('D', 't5', 'APPROVED'), 'sin_aplicar');
  perform pg_temp.igual('no baja de plan', pg_temp.dias('00000000-0000-4000-8000-000000000003'), 'enterprise -');
  perform pg_temp.igual('Pro sin vencimiento', pg_temp.aviso('E', 't6', 'APPROVED'), 'sin_aplicar');
  perform pg_temp.igual('anular no lo toca', pg_temp.aviso('E', 't6', 'VOIDED'), 'aplicado');
  perform pg_temp.igual('sigue sin vencer', pg_temp.dias('00000000-0000-4000-8000-000000000004'), 'pro -');
end $$;

-- Permisos: cada usuario ve solo sus pagos, no los cambia y no puede aplicarse un plan.
set role authenticated;
set prueba.uid = '00000000-0000-4000-8000-000000000002';
do $$
begin
  perform pg_temp.igual('ve solo lo suyo', (select string_agg(referencia, ',' order by referencia) from public.pagos), 'C,F');
  begin
    update public.pagos set estado = 'APPROVED';
    raise exception 'un usuario pudo cambiar un pago';
  exception when insufficient_privilege then null;
  end;
  begin
    perform public.aplicar_pago_wompi('C', 'x', 'APPROVED', 5990000, 'COP', 'prod');
    raise exception 'un usuario pudo aplicar un pago';
  exception when insufficient_privilege then null;
  end;
end $$;
reset role;
\echo 'pagos_wompi: OK'
