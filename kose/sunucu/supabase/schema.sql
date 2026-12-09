-- Tuana's sunucu şeması (Supabase / PostgreSQL)
-- Supabase panelinde: SQL Editor -> bu dosyanın tamamını yapıştırıp çalıştırın.

create table if not exists otp (
  id bigserial primary key,
  phone text not null,
  ch text not null check (ch in ('wa','vb')),
  code_hash text not null,
  ip text,
  tries int not null default 0,
  used boolean not null default false,
  created_at timestamptz not null default now()
);
create index if not exists otp_phone_idx on otp (phone, created_at desc);
create index if not exists otp_ip_idx on otp (ip, created_at desc);

create table if not exists verified (
  token text primary key,
  phone text not null,
  ch text not null,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null
);

create table if not exists orders (
  no text primary key,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  phone text not null,
  ch text not null,
  lang text not null default 'sq',
  status text not null default 'pending',
  total numeric(10,2) not null default 0,
  data jsonb not null
);
create index if not exists orders_updated_idx on orders (updated_at desc);
create index if not exists orders_phone_idx on orders (phone);

create table if not exists settings (
  key text primary key,
  value jsonb not null,
  updated_at timestamptz not null default now()
);

create table if not exists suggestions (
  id text primary key,
  created_at timestamptz not null default now(),
  status text not null default 'new',
  data jsonb not null
);

create table if not exists messages (
  id bigserial primary key,
  at timestamptz not null default now(),
  phone text, ch text, kind text, ok boolean, info text
);

-- Tarayıcıdan doğrudan erişim kapalı: tüm okuma/yazma yalnızca "api" fonksiyonu (service role) üzerinden.
alter table otp enable row level security;
alter table verified enable row level security;
alter table orders enable row level security;
alter table settings enable row level security;
alter table suggestions enable row level security;
alter table messages enable row level security;
