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

-- Panel güvenliği: işlem kaydı, ayar geçmişi, stok farkı, sipariş durumu tek işlemde
create table if not exists audit (
  id bigserial primary key,
  at timestamptz not null default now(),
  who text not null, act text not null, det text not null default ''
);
create index if not exists audit_at_idx on audit (at desc);
create table if not exists cfg_log (
  id bigserial primary key,
  at timestamptz not null default now(),
  who text not null, keys text not null default '', cfg jsonb not null
);
-- İptal ya da teslim alınmayan siparişin stoğu geri eklendi mi? (iki cihaz aynı siparişi iki kez iade edemesin)
do $$ begin
  if not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'orders' and column_name = 'restocked') then
    alter table orders add column restocked boolean not null default false;
    update orders set restocked = true where status in ('cancelled', 'refused');
  end if;
end $$;

-- Stoğa fark ekle/çıkar. p_take: {"tray":{id:n},"item":{...},"prod":{...}}; takip edilmeyen ürüne dokunmaz.
create or replace function stock_add(p_take jsonb, p_sign int) returns void language plpgsql set search_path = public as $$
declare st jsonb; k text; id text; n numeric;
begin
  select value into st from settings where key = 'stock' for update;
  if st is null or p_take is null then return; end if;
  foreach k in array array['tray','item','prod'] loop
    for id, n in select key, value::numeric from jsonb_each_text(coalesce(p_take->k, '{}'::jsonb)) loop
      if n <> 0 and st->k ? id then
        st := jsonb_set(st, array[k, id], to_jsonb(greatest(0, coalesce((st->k->>id)::numeric, 0) + n * p_sign)));
      end if;
    end loop;
  end loop;
  update settings set value = st, updated_at = now() where key = 'stock';
end $$;

-- Panelden stok değişikliği: [[tür, ürün, fark, panelde görünen eski miktar], ...]. Yeni stok döner.
create or replace function stock_adj(p_rows jsonb) returns jsonb language plpgsql set search_path = public as $$
declare st jsonb; r jsonb; k text; id text;
begin
  insert into settings (key, value) values ('stock', '{"tray":{},"item":{},"prod":{}}') on conflict (key) do nothing;
  select value into st from settings where key = 'stock' for update;
  for r in select * from jsonb_array_elements(p_rows) loop
    k := r->>0; id := r->>1;
    if k not in ('tray','item','prod') then continue; end if;
    if not st ? k then st := jsonb_set(st, array[k], '{}'::jsonb); end if;
    st := jsonb_set(st, array[k, id], to_jsonb(greatest(0, least(100000, coalesce((st->k->>id)::numeric, (r->>3)::numeric, 0) + (r->>2)::numeric))));
  end loop;
  update settings set value = st, updated_at = now() where key = 'stock';
  return st;
end $$;

-- Sipariş durumu + stok iadesi tek işlemde. Dönüş: 'none' | 'same' | önceki durum
create or replace function order_status(p_no text, p_status text, p_take jsonb) returns text language plpgsql set search_path = public as $$
declare r orders%rowtype; back boolean := p_status in ('cancelled','refused');
begin
  select * into r from orders where no = p_no for update;
  if not found then return 'none'; end if;
  if r.status = p_status then return 'same'; end if;
  if back and not r.restocked then perform stock_add(p_take, 1);
  elsif not back and r.restocked then perform stock_add(p_take, -1); end if;
  update orders set status = p_status, restocked = back, data = jsonb_set(data, '{status}', to_jsonb(p_status)), updated_at = now() where no = p_no;
  return r.status;
end $$;

create or replace function cleanup() returns void language sql set search_path = public as $$
  delete from otp where created_at < now() - interval '2 days';
  delete from verified where expires_at < now();
  delete from auth_fail where at < now() - interval '2 days';
  delete from messages where at < now() - interval '180 days';
  delete from audit where at < now() - interval '365 days';
$$;

alter table audit enable row level security;
alter table cfg_log enable row level security;
revoke all on audit, cfg_log from anon, authenticated;
revoke all on sequence audit_id_seq, cfg_log_id_seq from anon, authenticated;
grant all on audit, cfg_log to service_role;
grant usage, select on sequence audit_id_seq, cfg_log_id_seq to service_role;
revoke all on function stock_add(jsonb, int), stock_adj(jsonb), order_status(text, text, jsonb), cleanup() from public, anon, authenticated;
grant execute on function stock_add(jsonb, int), stock_adj(jsonb), order_status(text, text, jsonb), cleanup() to service_role;

-- Ürün fotoğrafları (herkes görebilir, yalnız sunucu yazabilir)
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
  values ('site', 'site', true, 2097152, array['image/webp','image/jpeg','image/png']) on conflict (id) do nothing;
