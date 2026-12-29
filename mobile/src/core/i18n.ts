// OTOMATİK ÜRETİLDİ: app/public/i18n.js → node app/scripts/dil-kopyala.mjs. Elle değiştirmeyin.
export type Lang = 'tr' | 'sq';
// Telefon metinleri. Anahtar Türkçe metnin kendisidir; karşılığı yoksa Türkçe görünür (boş ekran olmaz).
// mobile/src/core/i18n.ts bu dosyanın kopyasıdır: app/scripts/dil-kopyala.mjs üretir, test farkı yakalar.
// Arnavutça metinler anadili Arnavutça olan biri tarafından henüz kontrol edilmedi.
export const SQ: Record<string, string> = {
  'Giriş': 'Hyrja', 'Giriş yap': 'Hyr', 'Kullanıcı adı': 'Përdoruesi', 'Parola': 'Fjalëkalimi', 'Çıkış': 'Dil', 'Çıkış yap': 'Dil', 'Vazgeç': 'Anulo',
  'Kullanıcı adı ve parolayı muhasebeciniz verir.': 'Përdoruesin dhe fjalëkalimin jua jep kontabilisti.',
  'Kullanıcı adı ve parolayı girin.': 'Shkruani përdoruesin dhe fjalëkalimin.', 'Kullanıcı adı veya parola hatalı': 'Përdoruesi ose fjalëkalimi është i gabuar',
  'Kullanıcı adını muhasebecinizin verdiği gibi yazın.': 'Shkruani përdoruesin ashtu siç jua dha kontabilisti.', 'Parola 12 karakter olmalı (ör. ABCD-EFGH-JKMN).': 'Fjalëkalimi duhet të ketë 12 shenja (p.sh. ABCD-EFGH-JKMN).',
  'Faturanı çek, gerisi bizde': 'Fotografo faturën, pjesën tjetër e bëjmë ne', 'Fatura çek': 'Fotografo faturën', 'Dosyadan seç': 'Zgjidh nga telefoni', 'Galeriden seç': 'Zgjidh nga galeria',
  'Faturayı düz yere koyun, dört kenarı da görünsün.': 'Vendoseni faturën në vend të rrafshët, me të katër anët të dukshme.',
  'Muhasebecin istiyor': 'Kontabilisti kërkon', 'Son gün': 'Afati', 'Yükle': 'Ngarko', 'Geldi': 'U dërgua', 'Gönderdiklerin': 'Të dërguarat', 'Henüz fatura göndermedin.': 'Ende nuk keni dërguar asnjë faturë.',
  'Yükleniyor…': 'Duke u ngarkuar…', 'Gönderildi. Muhasebecin inceleyecek.': 'U dërgua. Kontabilisti do ta shqyrtojë.', 'Bu belge daha önce gönderilmiş.': 'Ky dokument është dërguar më parë.', 'Belge': 'Dokumenti', 'Tekrar dene': 'Provo përsëri',
  'Sırada': 'Në pritje', 'Gönderiliyor': 'Duke u dërguar', 'Gönderildi': 'U dërgua', 'Gönderilemedi': 'Nuk u dërgua', 'Gönderilmeyi bekleyenler': 'Në pritje për dërgim', 'Kaldır': 'Hiq', 'Listeyi temizle': 'Pastro listën',
  'İnceleniyor': 'Në shqyrtim', 'Onaylandı': 'U miratua', 'Reddedildi': 'U refuzua', 'Tekrar çek': 'Fotografo përsëri', 'Bugün': 'Sot', 'Dün': 'Dje',
  'Fotoğraf sıraya alındı. İnternet varsa hemen gönderilir.': 'Fotografia u ruajt. Nëse ka internet, dërgohet menjëherë.', 'Fotoğraf alınamadı': 'Fotografia nuk u mor',
  'İnternet yok. Çektiğin fotoğraflar telefonda bekler, bağlantı gelince gider.': 'Nuk ka lidhje. Fotografitë ruhen në telefon dhe dërgohen kur të kthehet lidhja.',
  'Kamera izni verilmedi. Telefon ayarlarından izin verin.': 'Nuk është dhënë leja për kamerën. Lejojeni te cilësimet e telefonit.', 'Galeri izni verilmedi.': 'Nuk është dhënë leja për galerinë.',
  'Listeden kaldırılsın mı?': 'Të hiqet nga lista?', 'Muhasebecideki belge silinmez.': 'Dokumenti te kontabilisti nuk fshihet.', 'Gönderilmemiş fotoğraf telefondan silinir.': 'Fotografia e padërguar fshihet nga telefoni.',
  'Çıkış yapılsın mı?': 'Dëshironi të dilni?', 'Gönderilmemiş fotoğraflar telefonda kalır, tekrar girince gönderilir.': 'Fotografitë e padërguara mbeten në telefon dhe dërgohen kur të hyni përsëri.',
  'Muhasebecinin adresi': 'Adresa e kontabilistit', 'Bilgisayardaki programda "Telefon bağlantı adresi" menüsünde yazan adresi girin.': 'Shkruani adresën që shfaqet në programin e kontabilistit, te menyja "Telefon bağlantı adresi".',
  'Bağlan': 'Lidhu', 'Adresi değiştir': 'Ndrysho adresën', 'Yalnız muhasebecinizin verdiği adresi kullanın.': 'Përdorni vetëm adresën që jua dha kontabilisti.',
  'Adres geçersiz. Örnek: 192.168.1.20:3000': 'Adresa nuk është e saktë. Shembull: 192.168.1.20:3000', 'Programa ulaşılamadı. Telefon ve bilgisayar aynı Wi-Fi\'de mi, adres doğru mu?': 'Programi nuk u gjet. A janë telefoni dhe kompjuteri në të njëjtin Wi-Fi dhe a është adresa e saktë?',
  // Sunucu ve kuyruk iletileri
  'Programa ulaşılamadı. Açık olduğundan emin olup tekrar deneyin.': 'Nuk u lidh me programin e kontabilistit. Provoni përsëri më vonë.', 'Sunucuya ulaşılamadı': 'Nuk u lidh me programin e kontabilistit', 'Sunucu yanıt vermedi (zaman aşımı)': 'Programi i kontabilistit nuk u përgjigj', 'Yükleme sırasında bağlantı koptu': 'Lidhja u ndërpre gjatë dërgimit', 'Sunucudan beklenmeyen yanıt': 'Përgjigje e papritur nga programi', 'Sunucu hatası': 'Gabim në programin e kontabilistit',
  'Dosya 10 MB sınırını aşıyor': 'Skedari është mbi 10 MB', 'İstek çok büyük': 'Skedari është mbi 10 MB', 'Dosya 10 MB üstünde; daha düşük çözünürlükte çekin': 'Skedari është mbi 10 MB; përdorni cilësi më të ulët', 'Dosya boş': 'Skedari është bosh', 'Dosya boyutu okunamadı': 'Madhësia e skedarit nuk u lexua',
  'Yalnız JPEG, PNG veya PDF kabul edilir': 'Pranohen vetëm JPEG, PNG ose PDF', 'Yalnız JPEG veya PNG fotoğraf yüklenebilir': 'Pranohen vetëm fotografi JPEG ose PNG', 'Talep kapalı': 'Kërkesa është mbyllur', 'Talep bulunamadı': 'Kërkesa nuk u gjet',
  'Çok fazla başarısız deneme; sonra tekrar deneyin': 'Shumë përpjekje të gabuara; provoni më vonë', 'Sistem geçici olarak kilitli': 'Hyrja është bllokuar përkohësisht', 'Çok fazla istek; bir dakika sonra tekrar deneyin': 'Shumë kërkesa; provoni pas një minute', 'Kuyruk dolu; önce bekleyen yüklemeleri tamamlayın': 'Lista është plot; prisni të dërgohen fotografitë e tjera', 'Kuyruk kaydedilemedi (depolama dolu olabilir)': 'Fotografia nuk u ruajt; memoria mund të jetë plot', 'Oturum geçersiz veya süresi dolmuş': 'Duhet të hyni përsëri',
};
const MONTHS: Record<Lang, string[]> = { tr: ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'], sq: ['janar', 'shkurt', 'mars', 'prill', 'maj', 'qershor', 'korrik', 'gusht', 'shtator', 'tetor', 'nëntor', 'dhjetor'] };
export function pickLang(saved: string | null, locale: string | undefined): Lang { return saved === 'tr' || saved === 'sq' ? saved : String(locale || '').toLowerCase().startsWith('tr') ? 'tr' : 'sq'; }
export function tr(lang: Lang, text: string): string { return lang === 'sq' ? (SQ[text] ?? text) : text; }
/** '2027-01-10' veya tam zaman → '10 Ocak' / 'Bugün 18.55' (telefonun saatine göre). */
export function when(lang: Lang, iso: string | null, now = new Date()): string {
  if (!iso) return '';
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) return `${Number(iso.slice(8))} ${MONTHS[lang][Number(iso.slice(5, 7)) - 1]}`;
  const d = new Date(iso); if (Number.isNaN(d.getTime())) return '';
  const clock = `${String(d.getHours()).padStart(2, '0')}.${String(d.getMinutes()).padStart(2, '0')}`; const k = (x: Date): number => x.getFullYear() * 10000 + x.getMonth() * 100 + x.getDate(); const y = new Date(now); y.setDate(y.getDate() - 1);
  return k(d) === k(now) ? `${tr(lang, 'Bugün')} ${clock}` : k(d) === k(y) ? `${tr(lang, 'Dün')} ${clock}` : `${d.getDate()} ${MONTHS[lang][d.getMonth()]}`;
}
export const DOC_STATUS: Record<string, ['ok' | 'warn' | 'err', string]> = { YUKLENDI: ['warn', 'İnceleniyor'], INCELEMEDE: ['warn', 'İnceleniyor'], ONAYLANDI: ['ok', 'Onaylandı'], REDDEDILDI: ['err', 'Reddedildi'], YENIDEN_ISTENDI: ['err', 'Tekrar çek'] };
