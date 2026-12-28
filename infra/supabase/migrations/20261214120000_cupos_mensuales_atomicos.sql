-- Cupos mensuales del plan Gratis reservados de forma atómica.
--
-- Antes la API contaba las filas del mes (apu_calculations, consultas_history), calculaba y registraba al final:
-- dos peticiones simultáneas veían el mismo saldo. Ahora reserva el cupo antes de calcular con un bloqueo de fila y
-- lo devuelve si el cálculo falla. Las filas siguen siendo el historial que ve el usuario; este contador solo decide
-- si queda cupo.

create table if not exists public.cupos_mensuales (
  user_id uuid not null references auth.users (id) on delete cascade,
  recurso text not null check (recurso in ('apu', 'chat')),
  periodo date not null,
  usados integer not null default 0 check (usados >= 0),
  actualizado_en timestamptz not null default now(),
  primary key (user_id, recurso, periodo)
);

alter table public.cupos_mensuales enable row level security;
-- Sin políticas: solo el rol de servicio (que salta la RLS) lee y escribe.
revoke all on public.cupos_mensuales from anon, authenticated;

-- Reserva hasta p_cantidad unidades sin pasar de p_limite. Devuelve cuántas otorgó (0 = sin cupo).
-- La primera reserva del mes parte de lo ya registrado en las filas del mes, para no regalar cupo al estrenarse.
create or replace function public.reservar_cupo(p_user uuid, p_recurso text, p_limite integer, p_cantidad integer default 1)
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_periodo date := (date_trunc('month', now() at time zone 'utc'))::date;
  v_inicio timestamptz := (date_trunc('month', now() at time zone 'utc')) at time zone 'utc';
  v_usados integer;
  v_otorgado integer;
begin
  if p_cantidad is null or p_cantidad < 1 or p_limite is null or p_limite < 0 then
    raise exception 'reservar_cupo: cantidad o límite inválidos';
  end if;

  if not exists (select 1 from public.cupos_mensuales where user_id = p_user and recurso = p_recurso and periodo = v_periodo) then
    if p_recurso = 'apu' then
      select count(*) into v_usados from public.apu_calculations where user_id = p_user and created_at >= v_inicio;
    elsif p_recurso = 'chat' then
      select count(*) into v_usados from public.consultas_history where user_id = p_user and created_at >= v_inicio;
    else
      raise exception 'reservar_cupo: recurso desconocido %', p_recurso;
    end if;
    insert into public.cupos_mensuales (user_id, recurso, periodo, usados)
    values (p_user, p_recurso, v_periodo, v_usados)
    on conflict (user_id, recurso, periodo) do nothing;
  end if;

  select usados into v_usados from public.cupos_mensuales
  where user_id = p_user and recurso = p_recurso and periodo = v_periodo
  for update;

  v_otorgado := least(p_cantidad, greatest(p_limite - v_usados, 0));
  if v_otorgado > 0 then
    update public.cupos_mensuales set usados = usados + v_otorgado, actualizado_en = now()
    where user_id = p_user and recurso = p_recurso and periodo = v_periodo;
  end if;
  return v_otorgado;
end;
$$;

-- Devuelve unidades reservadas que no se usaron (el cálculo falló o el lote calculó menos filas).
create or replace function public.liberar_cupo(p_user uuid, p_recurso text, p_cantidad integer)
returns void
language sql
security definer
set search_path = ''
as $$
  update public.cupos_mensuales
  set usados = greatest(usados - greatest(p_cantidad, 0), 0), actualizado_en = now()
  where user_id = p_user and recurso = p_recurso
    and periodo = (date_trunc('month', now() at time zone 'utc'))::date;
$$;

revoke execute on function public.reservar_cupo(uuid, text, integer, integer) from public, anon, authenticated;
revoke execute on function public.liberar_cupo(uuid, text, integer) from public, anon, authenticated;
grant execute on function public.reservar_cupo(uuid, text, integer, integer) to service_role;
grant execute on function public.liberar_cupo(uuid, text, integer) to service_role;
