-- Run once in Supabase SQL Editor for the JagMind project.
create table if not exists public.mind_snapshot (
  id int primary key,
  data text not null,
  updated_at timestamptz not null default now()
);
alter table public.mind_snapshot enable row level security;
-- No public policies: anon/public role can read nothing.
-- Only the service role key (server env on Render) can access it.
create or replace function public.touch_mind_snapshot()
returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end $$;
drop trigger if exists trg_touch_mind_snapshot on public.mind_snapshot;
create trigger trg_touch_mind_snapshot before update on public.mind_snapshot
for each row execute function public.touch_mind_snapshot();
