-- Tuana's sunucu şeması (Supabase / PostgreSQL)
-- Supabase panelinde: SQL Editor -> bu dosyanın tamamını yapıştırıp çalıştırın.

create table if not exists otp (
  id bigserial primary key,
  phone text not null,
  ch text not null check (ch in ('wa','vb','em')),
  code_hash text not null,
  ip text,
  tries int not null default 0,
  used boolean not null default false,
  created_at timestamptz not null default now()
);
-- Eski kurulumlarda e-posta kanalını ekler ('em' satırlarında phone sütunu e-posta adresini tutar)
alter table otp drop constraint if exists otp_ch_check;
alter table otp add constraint otp_ch_check check (ch in ('wa','vb','em'));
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

-- Sonradan eklenen alanlar (eski kurulumlarda da güvenle çalışır)
alter table orders add column if not exists coupon text;
create index if not exists orders_coupon_idx on orders (coupon) where coupon is not null;
create index if not exists orders_status_idx on orders (status);
create index if not exists otp_created_idx on otp (created_at desc);
alter table suggestions add column if not exists ip text;
create index if not exists suggestions_ip_idx on suggestions (ip, created_at desc);

-- Başarısız admin girişleri ve sipariş takibi denemeleri (deneme-yanılma sınırı için)
create table if not exists auth_fail (
  id bigserial primary key,
  ip text not null,
  kind text not null,
  at timestamptz not null default now()
);
create index if not exists auth_fail_idx on auth_fail (ip, kind, at desc);

-- Siparişi kaydet + stoğu düş: tek işlemde ve stok satırı kilitliyken.
-- Aynı anda gelen iki sipariş aynı son ürünü alamaz. Dönüş: 'ok' | 'duplicate' | 'stock:<ürün>'
create or replace function place_order(p_no text, p_phone text, p_ch text, p_lang text, p_total numeric, p_coupon text, p_data jsonb, p_take jsonb)
returns text language plpgsql set search_path = public as $$
declare st jsonb; k text; id text; n int; have numeric;
begin
  if exists (select 1 from orders where no = p_no) then return 'duplicate'; end if;
  select value into st from settings where key = 'stock' for update;
  if st is not null and p_take is not null then
    foreach k in array array['tray','item','prod'] loop
      for id, n in select key, value::int from jsonb_each_text(coalesce(p_take->k, '{}'::jsonb)) loop
        if st->k ? id then
          have := coalesce((st->k->>id)::numeric, 0);
          if have < n then return 'stock:' || id; end if;
          st := jsonb_set(st, array[k, id], to_jsonb(have - n));
        end if;
      end loop;
    end loop;
    update settings set value = st, updated_at = now() where key = 'stock';
  end if;
  insert into orders (no, phone, ch, lang, status, total, coupon, data)
    values (p_no, p_phone, p_ch, p_lang, 'pending', p_total, p_coupon, p_data);
  return 'ok';
exception when unique_violation then return 'duplicate';
end $$;

-- Doğrulama kodunu denetle: satır kilitliyken say. Aynı anda gelen denemeler de 5 sınırına takılır.
-- Dönüş: 'ok:wa' | 'ok:vb' | 'code' | 'tries' | 'expired'
create or replace function otp_check(p_phone text, p_hash text) returns text language plpgsql set search_path = public as $$
declare r otp%rowtype;
begin
  select * into r from otp where id = (select id from otp where phone = p_phone and created_at >= now() - interval '10 minutes' order by created_at desc, id desc limit 1) for update;
  if not found or r.used then return 'expired'; end if;
  if r.tries >= 5 then return 'tries'; end if;
  if r.code_hash <> p_hash then update otp set tries = tries + 1 where id = r.id; return 'code'; end if;
  update otp set used = true where id = r.id;
  return 'ok:' || r.ch;
end $$;

-- Eski kayıtları temizle (kişisel veriyi gereğinden uzun tutmamak için)
create or replace function cleanup() returns void language sql set search_path = public as $$
  delete from otp where created_at < now() - interval '2 days';
  delete from verified where expires_at < now();
  delete from auth_fail where at < now() - interval '2 days';
  delete from messages where at < now() - interval '180 days';
$$;

-- Bu fonksiyonları yalnızca sunucu fonksiyonu (service role) çağırabilir, tarayıcı çağıramaz
revoke all on function place_order(text, text, text, text, numeric, text, jsonb, jsonb) from public, anon, authenticated;
revoke all on function otp_check(text, text) from public, anon, authenticated;
revoke all on function cleanup() from public, anon, authenticated;

-- Her gece 03:17'de temizlik (pg_cron eklentisi yoksa bu adım atlanır; Database > Extensions'tan açılabilir)
do $$ begin
  create extension if not exists pg_cron;
  perform cron.schedule('tuanas-cleanup', '17 3 * * *', 'select cleanup()');
exception when others then raise notice 'pg_cron kullanılamadı, temizlik elle çalıştırılabilir: select cleanup();';
end $$;

-- Tarayıcıdan doğrudan erişim kapalı: tüm okuma/yazma yalnızca "api" fonksiyonu (service role) üzerinden.
alter table otp enable row level security;
alter table verified enable row level security;
alter table orders enable row level security;
alter table settings enable row level security;
alter table suggestions enable row level security;
alter table messages enable row level security;
alter table auth_fail enable row level security;
-- Ek güvence: tarayıcı anahtarlarıyla (anon / authenticated) hiçbir tabloya erişilemez
revoke all on all tables in schema public from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;
alter default privileges in schema public revoke all on tables from anon, authenticated;
-- Sunucu fonksiyonunun yetkileri (yeni Supabase projelerinde kendiliğinden verilmeyebilir)
grant usage on schema public to service_role;
grant all on all tables in schema public to service_role;
grant usage, select on all sequences in schema public to service_role;
grant execute on function place_order(text, text, text, text, numeric, text, jsonb, jsonb), otp_check(text, text), cleanup() to service_role;
