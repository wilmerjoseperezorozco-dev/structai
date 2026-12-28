-- Bitácora de obra y cupo de notas de voz (#210).
--
-- La web escribe directo con la sesión del usuario: la RLS deja ver y tocar solo lo propio, y los permisos por columna impiden
-- poner a mano quién la escribió o cuándo. El audio no se guarda en ninguna parte.

create table if not exists public.bitacora_notas (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  obra text not null check (char_length(btrim(obra)) between 1 and 120),
  fecha date not null,
  tipo text not null check (tipo in ('actividad', 'clima', 'personal', 'ensayo', 'material', 'novedad', 'pendiente')),
  texto text not null check (char_length(btrim(texto)) between 1 and 2000),
  por_voz boolean not null default false,
  creada_en timestamptz not null default now(),
  editada_en timestamptz
);
create index if not exists bitacora_notas_user_fecha_idx on public.bitacora_notas (user_id, fecha desc, creada_en desc);

alter table public.bitacora_notas enable row level security;
revoke all on public.bitacora_notas from anon, authenticated;
grant select, delete on public.bitacora_notas to authenticated;
grant insert (obra, fecha, tipo, texto, por_voz) on public.bitacora_notas to authenticated;
grant update (obra, fecha, tipo, texto) on public.bitacora_notas to authenticated;
drop policy if exists bitacora_notas_propias on public.bitacora_notas;
create policy bitacora_notas_propias on public.bitacora_notas for all to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

-- Tope por cuenta: la base es compartida. La edición deja su propia fecha.
create or replace function public.bitacora_notas_guardia()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if tg_op = 'UPDATE' then
    new.editada_en := now();
  elsif (select count(*) from public.bitacora_notas where user_id = new.user_id) >= 5000 then
    raise exception 'Llegaste al máximo de 5000 notas en la bitácora.';
  end if;
  return new;
end;
$$;
revoke execute on function public.bitacora_notas_guardia() from public, anon, authenticated;
drop trigger if exists bitacora_notas_guardia on public.bitacora_notas;
create trigger bitacora_notas_guardia before insert or update on public.bitacora_notas
  for each row execute function public.bitacora_notas_guardia();

alter table public.cupos_mensuales drop constraint if exists cupos_mensuales_recurso_check;
alter table public.cupos_mensuales add constraint cupos_mensuales_recurso_check check (recurso in ('apu', 'chat', 'voz'));

-- La misma función de 20261214120000, con el recurso «voz».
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
    elsif p_recurso = 'voz' then
      v_usados := 0; -- no hay historial de audios: el contador empieza en cero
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
