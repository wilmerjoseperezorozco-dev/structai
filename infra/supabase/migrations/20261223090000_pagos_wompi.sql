-- Pagos del plan Pro con Wompi (#210).
--
-- Se vende un período (30 o 365 días), no una suscripción: Wompi no programa cobros. La API crea la fila PENDIENTE con el
-- monto que ella fija, y el aviso firmado de Wompi la resuelve con aplicar_pago_wompi(), que cambia el plan en la misma
-- transacción. Los avisos llegan repetidos y en desorden: aplicar dos veces el mismo no suma días dos veces.

alter table public.profiles add column if not exists plan_vence timestamptz;
comment on column public.profiles.plan_vence is 'Fin del período pagado; null = el plan no vence (activado a mano). Solo lo escribe el servicio.';

create table if not exists public.pagos (
  id uuid primary key default gen_random_uuid(),
  -- Si el usuario borra la cuenta, el registro del cobro se conserva sin él.
  user_id uuid references auth.users (id) on delete set null,
  referencia text not null unique,
  periodo text not null check (periodo in ('mensual', 'anual')),
  dias integer not null check (dias > 0),
  monto_centavos bigint not null check (monto_centavos > 0),
  moneda text not null default 'COP' check (moneda = 'COP'),
  ambiente text not null check (ambiente in ('test', 'prod')),
  estado text not null default 'PENDING' check (estado in ('PENDING', 'APPROVED', 'DECLINED', 'VOIDED', 'ERROR')),
  transaccion_id text unique,
  -- Días que sí se sumaron al plan: 0 si el usuario ya tenía un plan sin vencimiento, o si el pago se anuló.
  dias_aplicados integer not null default 0,
  -- Tramo del plan que cubre este pago. Una anulación quita solo lo que falta por usar de él.
  vigente_desde timestamptz,
  vigente_hasta timestamptz,
  creado_en timestamptz not null default now(),
  actualizado_en timestamptz not null default now()
);
create index if not exists pagos_user_creado_idx on public.pagos (user_id, creado_en desc);

alter table public.pagos enable row level security;
revoke all on public.pagos from anon, authenticated;
grant select on public.pagos to authenticated;
drop policy if exists pagos_select_own on public.pagos;
create policy pagos_select_own on public.pagos for select to authenticated using ((select auth.uid()) = user_id);

create or replace function public.aplicar_pago_wompi(
  p_referencia text, p_transaccion text, p_estado text, p_monto bigint, p_moneda text, p_ambiente text
)
returns text
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_pago public.pagos%rowtype;
  v_plan text;
  v_vence timestamptz;
  v_dias integer := 0;
  v_desde timestamptz;
  v_hasta timestamptz;
  v_resto interval;
begin
  if p_estado is null or p_estado not in ('PENDING', 'APPROVED', 'DECLINED', 'VOIDED', 'ERROR') or p_transaccion is null then
    raise exception 'aplicar_pago_wompi: aviso inválido';
  end if;

  select * into v_pago from public.pagos where referencia = p_referencia for update;
  if not found then
    return 'desconocido';
  end if;
  if p_monto is distinct from v_pago.monto_centavos or p_moneda is distinct from v_pago.moneda
     or p_ambiente is distinct from v_pago.ambiente then
    return 'no_coincide';
  end if;
  if v_pago.estado = p_estado and v_pago.transaccion_id = p_transaccion then
    return 'repetido';
  end if;
  -- Un pago anulado no revive, y uno aprobado solo lo cambia la anulación de su misma transacción.
  if v_pago.estado = 'VOIDED'
     or (v_pago.estado = 'APPROVED' and (p_estado <> 'VOIDED' or v_pago.transaccion_id is distinct from p_transaccion)) then
    return 'ignorado';
  end if;

  if p_estado = 'APPROVED' or v_pago.estado = 'APPROVED' then
    select plan, plan_vence into v_plan, v_vence from public.profiles where id = v_pago.user_id for update;
  end if;

  if p_estado = 'APPROVED' then
    v_dias := v_pago.dias;
    if v_plan = 'free' or (v_plan = 'pro' and v_vence is not null) then
      v_desde := case when v_plan = 'pro' then greatest(v_vence, now()) else now() end;
      v_hasta := v_desde + make_interval(days => v_dias);
      update public.profiles set plan = 'pro', plan_vence = v_hasta where id = v_pago.user_id;
    else
      v_dias := 0; -- sin perfil, Enterprise o Pro sin vencimiento: el pago queda registrado y se resuelve a mano
    end if;
  elsif v_pago.estado = 'APPROVED' and v_pago.dias_aplicados > 0 and v_plan = 'pro' and v_vence is not null then
    -- Anulación: se quita lo que falta por usar de este pago; los pagos que iban después se adelantan ese mismo tiempo.
    v_resto := greatest(v_pago.vigente_hasta - greatest(v_pago.vigente_desde, now()), interval '0');
    v_vence := v_vence - v_resto;
    update public.pagos set vigente_desde = vigente_desde - v_resto, vigente_hasta = vigente_hasta - v_resto
    where user_id = v_pago.user_id and id <> v_pago.id and dias_aplicados > 0 and vigente_desde >= v_pago.vigente_hasta;
    if v_vence <= now() then
      update public.profiles set plan = 'free', plan_vence = null where id = v_pago.user_id;
    else
      update public.profiles set plan_vence = v_vence where id = v_pago.user_id;
    end if;
  end if;

  update public.pagos
  set estado = p_estado, transaccion_id = p_transaccion, dias_aplicados = v_dias,
      vigente_desde = v_desde, vigente_hasta = v_hasta, actualizado_en = now()
  where id = v_pago.id;

  if p_estado = 'APPROVED' and v_dias = 0 then
    return 'sin_aplicar';
  end if;
  return 'aplicado';
end;
$$;

revoke execute on function public.aplicar_pago_wompi(text, text, text, bigint, text, text) from public, anon, authenticated;
grant execute on function public.aplicar_pago_wompi(text, text, text, bigint, text, text) to service_role;
