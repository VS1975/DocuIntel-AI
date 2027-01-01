-- Dedicated DocuIntel Free project only. No document/user data is stored here.
create table public.docuintel_quota (
 id integer primary key check (id=1),
 day date not null,
 uploads integer not null default 0,
 answers integer not null default 0,
 last_answer timestamptz
);
alter table public.docuintel_quota enable row level security;
revoke all on public.docuintel_quota from public, anon, authenticated, service_role;
grant select, insert, update on public.docuintel_quota to service_role;
insert into public.docuintel_quota(id,day) values(1,(now() at time zone 'utc')::date);
create function public.docuintel_claim(kind text) returns boolean
language plpgsql security invoker set search_path = '' as $$
declare today date := (now() at time zone 'utc')::date; row_data public.docuintel_quota%rowtype;
begin
 if kind is null or kind not in ('upload','ask') then return false; end if;
 select * into row_data from public.docuintel_quota where id=1 for update;
 if not found then return false; end if;
 if row_data.day <> today then
  update public.docuintel_quota set day=today,uploads=0,answers=0,last_answer=null where id=1 returning * into row_data;
 end if;
 if kind='upload' then
  if row_data.uploads>=12 then return false; end if;
  update public.docuintel_quota set uploads=uploads+1 where id=1;
 else
  if row_data.answers>=8 or row_data.last_answer>now()-interval '15 seconds' then return false; end if;
  update public.docuintel_quota set answers=answers+1,last_answer=now() where id=1;
 end if;
 return true;
end; $$;
revoke all on function public.docuintel_claim(text) from public, anon, authenticated, service_role;
grant execute on function public.docuintel_claim(text) to service_role;
