-- Made-up schema. Planted faults: orders has no row level security, notes is open to everyone.
create table public.customers (
  id uuid primary key,
  name text not null
);
alter table public.customers enable row level security;
create policy "own row" on public.customers for select using (id = auth.uid());

create table if not exists orders (
  id bigint primary key,
  customer_id uuid references public.customers (id),
  total_satang bigint not null
);

create table public.notes (id bigint primary key, body text);
alter table public.notes enable row level security;
create policy "notes" on public.notes for all using (true) with check (true);
