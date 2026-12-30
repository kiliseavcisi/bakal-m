// OTOMATİK ÜRETİLDİ: app/public/i18n.js → node app/scripts/dil-kopyala.mjs. Elle değiştirmeyin.
export type Lang = 'tr' | 'sq' | 'en';
/** Programın görünen adı. TEK KAYNAK: burada değiştirin, sonra `node app/scripts/dil-kopyala.mjs` çalıştırın; masaüstü, telefon ve sayfa başlıkları buradan üretilir (docs/AD.md). */
export const AD = 'Defteri';
// Telefon metinleri. Anahtar Türkçe metnin kendisidir; karşılığı yoksa Türkçe görünür (boş ekran olmaz).
// mobile/src/core/i18n.ts bu dosyanın kopyasıdır: app/scripts/dil-kopyala.mjs üretir, test farkı yakalar.
// Arnavutça metinler anadili Arnavutça olan biri tarafından henüz kontrol edilmedi.
export const SQ: Record<string, string> = {
  'Giriş': 'Hyrja', 'Giriş yap': 'Hyr', 'Kullanıcı adı': 'Përdoruesi', 'Parola': 'Fjalëkalimi', 'Çıkış': 'Dil', 'Çıkış yap': 'Dil', 'Vazgeç': 'Anulo',
  'Kullanıcı adı ve parolayı muhasebeciniz verir.': 'Përdoruesin dhe fjalëkalimin jua jep kontabilisti.',
  'Kullanıcı adı ve parolayı girin.': 'Shkruani përdoruesin dhe fjalëkalimin.', 'Kullanıcı adı veya parola hatalı': 'Përdoruesi ose fjalëkalimi është i gabuar',
  'Kullanıcı adını muhasebecinizin verdiği gibi yazın.': 'Shkruani përdoruesin ashtu siç jua dha kontabilisti.', 'Parola 12 karakter olmalı (ör. ABCD-EFGH-JKMN).': 'Fjalëkalimi duhet të ketë 12 shenja (p.sh. ABCD-EFGH-JKMN).',
  'Faturanı çek, gerisi bizde': 'Fotografo faturën, pjesën tjetër e bëjmë ne', 'Fatura çek': 'Fotografo faturën', 'Dosyadan seç': 'Zgjidh nga telefoni', 'Z raporu çek (kasa gün sonu)': 'Fotografo raportin Z (mbyllja e ditës)', 'Z raporu': 'Raporti Z', 'Galeriden seç': 'Zgjidh nga galeria',
  'Faturayı düz yere koyun, dört kenarı da görünsün.': 'Vendoseni faturën në vend të rrafshët, me të katër anët të dukshme.',
  'Muhasebecin şu an yeni belge ve istek alamıyor. Eski kayıtların duruyor.': 'Kontabilisti juaj për momentin nuk pranon dokumente dhe kërkesa të reja. Të dhënat e vjetra janë ruajtur.', 'Fotoğrafların telefonda bekler, muhasebecin hazır olunca gider.': 'Fotografitë presin në telefon dhe dërgohen kur kontabilisti të jetë gati.',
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
  // Bildirimler (ad ve tutar taşımaz: kilit ekranında görünür)
  'Muhasebecin bir belge istiyor': 'Kontabilisti kërkon një dokument', 'Gönderdiğin bir belge geri geldi': 'Një dokument që dërguat u kthye', 'İsteğin yanıtlandı': 'Kërkesa juaj mori përgjigje', 'Yeni bordro hazır': 'Lista e re e pagave është gati',
  'Yaklaşan bir vergi ödemesi var': 'Po afrohet një pagesë tatimore', 'Görmek için uygulamayı açın.': 'Hapni aplikacionin për ta parë.', 'Haberler': 'Njoftimet',
  'Yeni bir haber olunca telefonuna bildirim gelsin.': 'Merrni njoftim në telefon kur ka diçka të re.', 'Bildirimleri aç': 'Aktivizo njoftimet', 'Bildirimler kapalı kaldı. Telefon ayarlarından açabilirsiniz.': 'Njoftimet mbetën të çaktivizuara. Mund t\'i aktivizoni te cilësimet e telefonit.',
  'Uygulama gibi açmak için Safari\'de Paylaş düğmesine, sonra "Ana Ekrana Ekle"ye basın.': 'Për ta hapur si aplikacion, në Safari shtypni butonin Ndaj, pastaj "Shto në ekranin bazë".', 'Tamam': 'Në rregull',
  // Gelir gider, bordro ve istekler
  'Fatura': 'Fatura', 'Durum': 'Gjendja', 'Bordro': 'Pagat', 'İstekler': 'Kërkesat', 'Bölümler': 'Pjesët',
  'Gelir': 'Të ardhurat', 'Gider': 'Shpenzimet', 'Kalan': 'Mbetja', 'Son 6 ay': '6 muajt e fundit', 'En büyük giderler': 'Shpenzimet më të mëdha', 'Yaklaşan ödemeler': 'Pagesat e ardhshme', 'KDV': 'TVSH', 'Ödenecek KDV': 'TVSH për pagesë', 'Alacak KDV': 'TVSH e kreditueshme',
  'Yıllık vergi beyanı': 'Deklarata vjetore e tatimit', 'Stopaj beyanı': 'Deklarata e tatimit në burim', 'KDV beyanı': 'Deklarimi i TVSH-së', 'Üç aylık beyan': 'Deklarimi tremujor', 'Ücret vergisi ve emeklilik': 'Tatimi në paga dhe kontributet', 'Alacaklarım': 'Për t\'u arkëtuar', 'Borçlarım': 'Për t\'u paguar', 'Personel maliyeti': 'Kostoja e personelit',
  'Geçici rakamlar. Muhasebecin ayı kapatınca kesinleşir.': 'Shifra të përkohshme. Bëhen përfundimtare kur kontabilisti e mbyll muajin.', 'Ay kapandı, rakamlar kesin.': 'Muaji u mbyll, shifrat janë përfundimtare.', 'Muhasebecinin henüz işlemediği belge sayısı': 'Dokumente ende të papërpunuara nga kontabilisti',
  'Bu ay için kayıt yok.': 'Nuk ka shënime për këtë muaj.', 'Güncellendi': 'Përditësuar', 'Bağlantı yok. Son görülen rakamlar gösteriliyor.': 'Nuk ka lidhje. Shfaqen shifrat e fundit.', 'Önceki ay': 'Muaji i kaluar', 'Sonraki ay': 'Muaji tjetër',
  'Henüz bordro yok.': 'Ende nuk ka paga.', 'çalışan': 'punëtorë', 'net': 'neto', 'Geri': 'Kthehu', 'Yazdır veya PDF': 'Printo ose PDF', 'Bordro kâğıdı': 'Fletëpagesa', 'Bordro telefonda saklanmaz; açmak için bağlantı gerekir.': 'Pagat nuk ruhen në telefon; për t\'i hapur duhet lidhje.',
  'Temel ücret': 'Paga bazë', 'Fazla mesai': 'Orë shtesë', 'Hafta sonu ve tatil': 'Fundjavë dhe festa', 'Gece zammı': 'Shtesa e natës', 'Ek ödeme': 'Shtesë', 'Brüt ücret': 'Paga bruto', 'Emeklilik kesintisi': 'Kontributi pensional i punëtorit', 'Vergiye esas ücret': 'Paga e tatueshme', 'Ücret vergisi': 'Tatimi në paga', 'Avans ve diğer kesinti': 'Avans dhe ndalesa të tjera', 'Ödenecek net ücret': 'Paga neto për pagesë', 'İşverenin emeklilik payı': 'Kontributi pensional i punëdhënësit',
  'Muhasebecinden iste': 'Kërko nga kontabilisti', 'Çalışma belgesi': 'Vërtetim pune', 'Hesap ekstresi': 'Pasqyra e llogarisë', 'Vergi borcu durumu': 'Gjendja e borxhit tatimor', 'Başka bir şey': 'Diçka tjetër', 'Not (ör. hangi ay, kimin için)': 'Shënim (p.sh. cili muaj, për kë)', 'Gönder': 'Dërgo', 'İsteğin muhasebecine ulaştı.': 'Kërkesa i shkoi kontabilistit.', 'Henüz istek yok.': 'Ende nuk ka kërkesa.', 'Yanıt bekliyor': 'Në pritje të përgjigjes', 'Yanıtlandı': 'U përgjigj', 'Dosyayı aç': 'Hape skedarin', 'Dosya açılamadı': 'Skedari nuk u hap',
  'Bu bölümü görmek için muhasebecinizden yetki isteyin': 'Për ta parë këtë pjesë, kërkoni qasje nga kontabilisti', 'Ne istediğinizi yazın': 'Shkruani çfarë ju duhet', 'Bekleyen çok fazla isteğiniz var': 'Keni shumë kërkesa në pritje', 'Bordro bulunamadı': 'Pagat nuk u gjetën', 'Dosya bulunamadı': 'Skedari nuk u gjet',
  'Mal alımı (gıda/içecek)': 'Blerje malli (ushqim/pije)', 'Genel giderler': 'Shpenzime të përgjithshme', 'Kira ve işletme giderleri': 'Qira dhe shpenzime operative', 'Ücret giderleri': 'Shpenzimet e pagave', 'İşveren emeklilik payı': 'Kontributi pensional i punëdhënësit',
  // Sunucu ve kuyruk iletileri
  'Programa ulaşılamadı. Açık olduğundan emin olup tekrar deneyin.': 'Nuk u lidh me programin e kontabilistit. Provoni përsëri më vonë.', 'Sunucuya ulaşılamadı': 'Nuk u lidh me programin e kontabilistit', 'Sunucu yanıt vermedi (zaman aşımı)': 'Programi i kontabilistit nuk u përgjigj', 'Yükleme sırasında bağlantı koptu': 'Lidhja u ndërpre gjatë dërgimit', 'Sunucudan beklenmeyen yanıt': 'Përgjigje e papritur nga programi', 'Sunucu hatası': 'Gabim në programin e kontabilistit',
  'Dosya 10 MB sınırını aşıyor': 'Skedari është mbi 10 MB', 'İstek çok büyük': 'Skedari është mbi 10 MB', 'Dosya 10 MB üstünde; daha düşük çözünürlükte çekin': 'Skedari është mbi 10 MB; përdorni cilësi më të ulët', 'Dosya boş': 'Skedari është bosh', 'Dosya boyutu okunamadı': 'Madhësia e skedarit nuk u lexua',
  'Yalnız JPEG, PNG veya PDF kabul edilir': 'Pranohen vetëm JPEG, PNG ose PDF', 'Yalnız JPEG veya PNG fotoğraf yüklenebilir': 'Pranohen vetëm fotografi JPEG ose PNG', 'Talep kapalı': 'Kërkesa është mbyllur', 'Talep bulunamadı': 'Kërkesa nuk u gjet',
  'Çok fazla yanlış deneme. {0} dakika sonra yeniden deneyin.': 'Shumë përpjekje të gabuara. Provoni përsëri pas {0} minutash.', 'Parolayı göster': 'Shfaq fjalëkalimin', 'Oturumunuz kapandı, yeniden giriş yapın.': 'Seanca juaj u mbyll, hyni përsëri.', 'Giremiyor musunuz?': 'Nuk po hyni dot?',
  'Parolanızı unuttuysanız muhasebecinizden yeni parola isteyin. Gönderdikleriniz silinmez.': 'Nëse e keni harruar fjalëkalimin, kërkojini kontabilistit një të ri. Dërgesat tuaja nuk fshihen.', 'Muhasebecinizin gönderdiği adresi yazın ya da mesajın tamamını buraya yapıştırın.': 'Shkruani adresën që ju dërgoi kontabilisti ose ngjitni këtu gjithë mesazhin.',
  'Çok fazla başarısız deneme; sonra tekrar deneyin': 'Shumë përpjekje të gabuara; provoni më vonë', 'Sistem geçici olarak kilitli': 'Hyrja është bllokuar përkohësisht', 'Çok fazla istek; bir dakika sonra tekrar deneyin': 'Shumë kërkesa; provoni pas një minute', 'Kuyruk dolu; önce bekleyen yüklemeleri tamamlayın': 'Lista është plot; prisni të dërgohen fotografitë e tjera', 'Kuyruk kaydedilemedi (depolama dolu olabilir)': 'Fotografia nuk u ruajt; memoria mund të jetë plot', 'Oturum geçersiz veya süresi dolmuş': 'Duhet të hyni përsëri',
};
// İngilizce telefon metinleri (docs/PANEL_DILI_V6.md §5).
export const EN: Record<string, string> = {
  'Uygulama gibi açmak için Safari\'de Paylaş düğmesine, sonra "Ana Ekrana Ekle"ye basın.': 'To open this like an app, tap the Share button in Safari, then "Add to Home Screen".', 'Tamam': 'OK',
  'Giriş': 'Sign in',
  'Giriş yap': 'Sign in',
  'Kullanıcı adı': 'Username',
  'Parola': 'Password',
  'Çıkış': 'Sign out',
  'Çıkış yap': 'Sign out',
  'Vazgeç': 'Cancel',
  'Kullanıcı adı ve parolayı muhasebeciniz verir.': 'Your accountant gives you the username and password.',
  'Kullanıcı adı ve parolayı girin.': 'Enter your username and password.',
  'Kullanıcı adı veya parola hatalı': 'Wrong username or password',
  'Kullanıcı adını muhasebecinizin verdiği gibi yazın.': 'Enter the username exactly as your accountant gave it.',
  'Parola 12 karakter olmalı (ör. ABCD-EFGH-JKMN).': 'The password must have 12 characters (e.g. ABCD-EFGH-JKMN).',
  'Faturanı çek, gerisi bizde': 'Photograph your invoice, we do the rest',
  'Fatura çek': 'Photograph invoice',
  'Dosyadan seç': 'Choose a file',
  'Z raporu çek (kasa gün sonu)': 'Photograph Z report (end of day)',
  'Z raporu': 'Z report',
  'Galeriden seç': 'Choose from gallery',
  'Faturayı düz yere koyun, dört kenarı da görünsün.': 'Place the invoice on a flat surface with all four edges visible.',
  'Muhasebecin istiyor': 'Your accountant needs',
  'Son gün': 'Due',
  'Yükle': 'Upload',
  'Geldi': 'Received',
  'Gönderdiklerin': 'What you sent',
  'Henüz fatura göndermedin.': 'You have not sent any invoices yet.',
  'Yükleniyor…': 'Loading…',
  'Gönderildi. Muhasebecin inceleyecek.': 'Sent. Your accountant will review it.',
  'Bu belge daha önce gönderilmiş.': 'This document was already sent.',
  'Belge': 'Document',
  'Tekrar dene': 'Try again',
  'Sırada': 'Queued',
  'Gönderiliyor': 'Sending',
  'Gönderildi': 'Sent',
  'Gönderilemedi': 'Not sent',
  'Gönderilmeyi bekleyenler': 'Waiting to be sent',
  'Kaldır': 'Remove',
  'Listeyi temizle': 'Clear list',
  'İnceleniyor': 'Under review',
  'Onaylandı': 'Approved',
  'Reddedildi': 'Rejected',
  'Tekrar çek': 'Retake photo',
  'Bugün': 'Today',
  'Dün': 'Yesterday',
  'Fotoğraf sıraya alındı. İnternet varsa hemen gönderilir.': 'Photo queued. It is sent right away if you are online.',
  'Fotoğraf alınamadı': 'Could not take the photo',
  'İnternet yok. Çektiğin fotoğraflar telefonda bekler, bağlantı gelince gider.': 'No internet. Your photos wait on the phone and are sent once you are back online.',
  'Kamera izni verilmedi. Telefon ayarlarından izin verin.': 'Camera access was not allowed. Allow it in your phone settings.',
  'Galeri izni verilmedi.': 'Gallery access was not allowed.',
  'Listeden kaldırılsın mı?': 'Remove from the list?',
  'Muhasebecideki belge silinmez.': 'The document at your accountant is not deleted.',
  'Gönderilmemiş fotoğraf telefondan silinir.': 'The unsent photo is deleted from the phone.',
  'Çıkış yapılsın mı?': 'Sign out?',
  'Gönderilmemiş fotoğraflar telefonda kalır, tekrar girince gönderilir.': 'Unsent photos stay on the phone and are sent when you sign in again.',
  'Muhasebecinin adresi': 'Your accountant\'s address',
  'Bilgisayardaki programda "Telefon bağlantı adresi" menüsünde yazan adresi girin.': 'Enter the address shown in the accountant\'s program, in the "Phone connection address" menu.',
  'Bağlan': 'Connect',
  'Adresi değiştir': 'Change address',
  'Yalnız muhasebecinizin verdiği adresi kullanın.': 'Only use the address your accountant gave you.',
  'Adres geçersiz. Örnek: 192.168.1.20:3000': 'Invalid address. Example: 192.168.1.20:3000',
  'Programa ulaşılamadı. Telefon ve bilgisayar aynı Wi-Fi\'de mi, adres doğru mu?': 'Could not reach the program. Are the phone and the computer on the same Wi-Fi, and is the address correct?',
  'Muhasebecin bir belge istiyor': 'Your accountant needs a document',
  'Gönderdiğin bir belge geri geldi': 'A document you sent was returned',
  'İsteğin yanıtlandı': 'Your request was answered',
  'Yeni bordro hazır': 'A new payslip is ready',
  'Yaklaşan bir vergi ödemesi var': 'A tax payment is coming up',
  'Görmek için uygulamayı açın.': 'Open the app to see it.',
  'Haberler': 'Notifications',
  'Yeni bir haber olunca telefonuna bildirim gelsin.': 'Get a notification on your phone when there is news.',
  'Bildirimleri aç': 'Turn on notifications',
  'Bildirimler kapalı kaldı. Telefon ayarlarından açabilirsiniz.': 'Notifications are still off. You can turn them on in your phone settings.',
  'Fatura': 'Invoice',
  'Durum': 'Overview',
  'Bordro': 'Payroll',
  'İstekler': 'Requests',
  'Bölümler': 'Sections',
  'Gelir': 'Income',
  'Gider': 'Expenses',
  'Kalan': 'Difference',
  'Son 6 ay': 'Last 6 months',
  'En büyük giderler': 'Largest expenses',
  'Yaklaşan ödemeler': 'Upcoming payments',
  'KDV': 'VAT',
  'Ödenecek KDV': 'VAT to pay',
  'Alacak KDV': 'VAT credit',
  'Yıllık vergi beyanı': 'Annual tax return',
  'Stopaj beyanı': 'Withholding tax return',
  'KDV beyanı': 'VAT return',
  'Üç aylık beyan': 'Quarterly return',
  'Ücret vergisi ve emeklilik': 'Payroll tax and pension',
  'Alacaklarım': 'Owed to me',
  'Borçlarım': 'I owe',
  'Personel maliyeti': 'Staff cost',
  'Geçici rakamlar. Muhasebecin ayı kapatınca kesinleşir.': 'Provisional figures. They become final when your accountant closes the month.',
  'Ay kapandı, rakamlar kesin.': 'The month is closed, the figures are final.',
  'Muhasebecinin henüz işlemediği belge sayısı': 'Documents your accountant has not processed yet',
  'Bu ay için kayıt yok.': 'No records for this month.',
  'Güncellendi': 'Updated',
  'Bağlantı yok. Son görülen rakamlar gösteriliyor.': 'No connection. Showing the last known figures.',
  'Önceki ay': 'Previous month',
  'Sonraki ay': 'Next month',
  'Henüz bordro yok.': 'No payroll yet.',
  'çalışan': 'employees',
  'net': 'net',
  'Geri': 'Back',
  'Yazdır veya PDF': 'Print or PDF',
  'Bordro kâğıdı': 'Payslip',
  'Bordro telefonda saklanmaz; açmak için bağlantı gerekir.': 'Payroll is not stored on the phone; you need a connection to open it.',
  'Temel ücret': 'Base pay',
  'Fazla mesai': 'Overtime',
  'Hafta sonu ve tatil': 'Weekend and holiday',
  'Gece zammı': 'Night supplement',
  'Ek ödeme': 'Extra pay',
  'Brüt ücret': 'Gross pay',
  'Emeklilik kesintisi': 'Pension contribution (employee)',
  'Vergiye esas ücret': 'Taxable pay',
  'Ücret vergisi': 'Wage tax',
  'Avans ve diğer kesinti': 'Advance and other deductions',
  'Ödenecek net ücret': 'Net pay due',
  'İşverenin emeklilik payı': 'Employer\'s pension contribution',
  'Muhasebecinden iste': 'Ask your accountant',
  'Çalışma belgesi': 'Employment certificate',
  'Hesap ekstresi': 'Account statement',
  'Vergi borcu durumu': 'Tax debt status',
  'Başka bir şey': 'Something else',
  'Not (ör. hangi ay, kimin için)': 'Note (e.g. which month, for whom)',
  'Gönder': 'Send',
  'İsteğin muhasebecine ulaştı.': 'Your request reached your accountant.',
  'Henüz istek yok.': 'No requests yet.',
  'Yanıt bekliyor': 'Awaiting answer',
  'Yanıtlandı': 'Answered',
  'Dosyayı aç': 'Open file',
  'Dosya açılamadı': 'Could not open the file',
  'Bu bölümü görmek için muhasebecinizden yetki isteyin': 'Ask your accountant for access to see this section',
  'Ne istediğinizi yazın': 'Write what you need',
  'Bekleyen çok fazla isteğiniz var': 'You have too many open requests',
  'Bordro bulunamadı': 'Payroll not found',
  'Dosya bulunamadı': 'File not found',
  'Mal alımı (gıda/içecek)': 'Purchase of goods (food/drinks)',
  'Genel giderler': 'General expenses',
  'Kira ve işletme giderleri': 'Rent and operating expenses',
  'Ücret giderleri': 'Wage expenses',
  'İşveren emeklilik payı': 'Employer pension contribution',
  'Programa ulaşılamadı. Açık olduğundan emin olup tekrar deneyin.': 'Could not reach the program. Make sure it is running and try again.',
  'Sunucuya ulaşılamadı': 'Could not reach the server',
  'Sunucu yanıt vermedi (zaman aşımı)': 'The server did not respond (timeout)',
  'Yükleme sırasında bağlantı koptu': 'The connection was lost during upload',
  'Sunucudan beklenmeyen yanıt': 'Unexpected response from the server',
  'Sunucu hatası': 'Server error',
  'Dosya 10 MB sınırını aşıyor': 'The file is over the 10 MB limit',
  'İstek çok büyük': 'The request is too large',
  'Dosya 10 MB üstünde; daha düşük çözünürlükte çekin': 'The file is over 10 MB; take the photo at a lower resolution',
  'Dosya boş': 'The file is empty',
  'Dosya boyutu okunamadı': 'Could not read the file size',
  'Yalnız JPEG, PNG veya PDF kabul edilir': 'Only JPEG, PNG or PDF is accepted',
  'Yalnız JPEG veya PNG fotoğraf yüklenebilir': 'Only JPEG or PNG photos can be uploaded',
  'Talep kapalı': 'The request is closed',
  'Talep bulunamadı': 'Document request not found',
  'Çok fazla yanlış deneme. {0} dakika sonra yeniden deneyin.': 'Too many wrong attempts. Try again in {0} minutes.',
  'Parolayı göster': 'Show password',
  'Oturumunuz kapandı, yeniden giriş yapın.': 'Your session ended, sign in again.',
  'Giremiyor musunuz?': 'Trouble signing in?',
  'Parolanızı unuttuysanız muhasebecinizden yeni parola isteyin. Gönderdikleriniz silinmez.': 'If you forgot your password, ask your accountant for a new one. What you sent is not deleted.',
  'Muhasebecinizin gönderdiği adresi yazın ya da mesajın tamamını buraya yapıştırın.': 'Enter the address your accountant sent you, or paste the whole message here.',
  'Çok fazla başarısız deneme; sonra tekrar deneyin': 'Too many failed attempts; try again later',
  'Sistem geçici olarak kilitli': 'The system is temporarily locked',
  'Çok fazla istek; bir dakika sonra tekrar deneyin': 'Too many requests; try again in a minute',
  'Kuyruk dolu; önce bekleyen yüklemeleri tamamlayın': 'The queue is full; let the waiting uploads finish first',
  'Kuyruk kaydedilemedi (depolama dolu olabilir)': 'The queue could not be saved (storage may be full)',
  'Oturum geçersiz veya süresi dolmuş': 'Your session is invalid or has expired',
  'Muhasebecin şu an yeni belge ve istek alamıyor. Eski kayıtların duruyor.': 'Your accountant cannot receive new documents and requests right now. Your earlier records are kept.',
  'Fotoğrafların telefonda bekler, muhasebecin hazır olunca gider.': 'Your photos wait on the phone and are sent once your accountant is ready.',
};
const DICT: Partial<Record<Lang, Record<string, string>>> = { sq: SQ, en: EN };
const MONTHS: Record<Lang, string[]> = { tr: ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'], sq: ['janar', 'shkurt', 'mars', 'prill', 'maj', 'qershor', 'korrik', 'gusht', 'shtator', 'tetor', 'nëntor', 'dhjetor'], en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'] };
/** Kayıtlı seçim → telefonun dili (Türkçe, İngilizce) → Arnavutça */
export function pickLang(saved: string | null, locale: string | undefined): Lang { if (saved === 'tr' || saved === 'sq' || saved === 'en') return saved; const l = String(locale || '').toLowerCase(); return l.startsWith('tr') ? 'tr' : l.startsWith('en') ? 'en' : 'sq'; }
export function tr(lang: Lang, text: string): string {
  const D = DICT[lang]; if (!D) return text; if (Object.hasOwn(D, text)) return D[text] as string;
  const n = /^(\D*)(\d+)(\D*)$/.exec(text); const k = n ? `${n[1]}{0}${n[3]}` : ''; // "… 7 dakika sonra …"
  return n && Object.hasOwn(D, k) ? (D[k] as string).replace('{0}', n[2] as string) : text;
}
/** Müşteriye verilecek mesaj; telefon uygulaması aynı metni okur (parseMessage). */
export function message(lang: Lang, address: string, username: string, password: string): string {
  const L = lang === 'en' ? ['your sign-in details', 'Address', 'Username', 'Password', 'In the app: paste this message into the address field.', 'Without the app, open on your phone'] : lang === 'sq' ? ['hyrja juaj', 'Adresa', 'Përdoruesi', 'Fjalëkalimi', 'Në aplikacion: ngjiteni këtë mesazh te fusha e adresës.', 'Pa aplikacion, hapeni në telefon'] : ['giriş bilgileriniz', 'Adres', 'Kullanıcı adı', 'Parola', 'Uygulamada: bu mesajı adres alanına yapıştırın.', 'Uygulama yoksa telefonda açın'];
  return [`${AD}, ${L[0]}`, address ? `${L[1]}: ${address}` : null, `${L[2]}: ${username}`, `${L[3]}: ${password}`, address ? '' : null, address ? L[4] : null, address ? `${L[5]}: ${address}/m` : null].filter((x) => x !== null).join('\n');
}
/** Yapıştırılan mesajdan adres, ad ve parola. Mesaj değilse null. */
export function parseMessage(text: string): { address: string; username: string; password: string } | null {
  const s = String(text).slice(0, 2000); const g = (re: RegExp): string => re.exec(s)?.[1] ?? ''; const address = g(/(?:Adresa|Address|Adres):\s*(\S+)/); const username = g(/(?:Përdoruesi|Username|Kullanıcı adı):\s*([A-Za-z0-9._-]{3,30})/); const password = g(/(?:Fjalëkalimi|Password|Parola):\s*([0-9A-Za-z]{4}-?[0-9A-Za-z]{4}-?[0-9A-Za-z]{4})\b/);
  return address && username ? { address, username, password } : null;
}
/** '2027-01-10' veya tam zaman → '10 Ocak' / 'Bugün 18.55' (telefonun saatine göre). */
export function when(lang: Lang, iso: string | null, now = new Date()): string {
  if (!iso) return '';
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) return `${Number(iso.slice(8))} ${MONTHS[lang][Number(iso.slice(5, 7)) - 1]}`;
  const d = new Date(iso); if (Number.isNaN(d.getTime())) return '';
  const clock = `${String(d.getHours()).padStart(2, '0')}.${String(d.getMinutes()).padStart(2, '0')}`; const k = (x: Date): number => x.getFullYear() * 10000 + x.getMonth() * 100 + x.getDate(); const y = new Date(now); y.setDate(y.getDate() - 1);
  return k(d) === k(now) ? `${tr(lang, 'Bugün')} ${clock}` : k(d) === k(y) ? `${tr(lang, 'Dün')} ${clock}` : `${d.getDate()} ${MONTHS[lang][d.getMonth()]}`;
}
export const DOC_STATUS: Record<string, ['ok' | 'warn' | 'err', string]> = { YUKLENDI: ['warn', 'İnceleniyor'], INCELEMEDE: ['warn', 'İnceleniyor'], ONAYLANDI: ['ok', 'Onaylandı'], REDDEDILDI: ['err', 'Reddedildi'], YENIDEN_ISTENDI: ['err', 'Tekrar çek'] };
/** İstek türleri (sunucudaki ASK_KINDS ile aynı) */
export const ASK: Record<string, string> = { payslip: 'Bordro kâğıdı', certificate: 'Çalışma belgesi', vat: 'KDV beyanı', statement: 'Hesap ekstresi', tax: 'Vergi borcu durumu', other: 'Başka bir şey' };
export const ASK_STATUS: Record<string, ['ok' | 'warn' | 'err', string]> = { open: ['warn', 'Yanıt bekliyor'], done: ['ok', 'Yanıtlandı'], rejected: ['err', 'Reddedildi'] };
export const DUE: Record<string, string> = { vat: 'KDV beyanı', quarter: 'Üç aylık beyan', payroll: 'Ücret vergisi ve emeklilik', annual: 'Yıllık vergi beyanı', wht: 'Stopaj beyanı' };
export function monthLabel(lang: Lang, p: string): string { const m = MONTHS[lang][Number(p.slice(5, 7)) - 1] as string; return `${(m[0] as string).toUpperCase()}${m.slice(1)} ${p.slice(0, 4)}`; }
export function addMonth(p: string, k: number): string { const m = Number(p.slice(0, 4)) * 12 + Number(p.slice(5, 7)) - 1 + k; return `${Math.floor(m / 12)}-${String((m % 12) + 1).padStart(2, '0')}`; }
export function thisMonth(now = new Date()): string { return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`; }
/** Tamsayı cent → '1.234,50 €' */
export function eur(c: number): string { const a = Math.abs(c); return `${c < 0 ? '−' : ''}${String(Math.floor(a / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, '.')},${String(a % 100).padStart(2, '0')} €`; }
/** Bordro kâğıdının satırları: [metin anahtarı, tutar, t = toplam satırı]. Kesintiler eksi yazılır; sıfır olan isteğe bağlı satırlar çıkmaz. */
export interface SlipLine { id: number; firstName: string; lastName: string; personalNo: string; base: number; overtime: number; holiday: number; night: number; bonus: number; gross: number; employeePension: number; employerPension: number; taxBase: number; tax: number; deduction: number; net: number }
export type SlipRow = [string, number, string];
export function slipRows(l: SlipLine): SlipRow[] {
  const opt: SlipRow[] = [['Fazla mesai', l.overtime, ''], ['Hafta sonu ve tatil', l.holiday, ''], ['Gece zammı', l.night, ''], ['Ek ödeme', l.bonus, '']];
  return [['Temel ücret', l.base, ''], ...opt.filter((x) => x[1] !== 0), ['Brüt ücret', l.gross, 't'], ['Emeklilik kesintisi', -l.employeePension, ''], ['Vergiye esas ücret', l.taxBase, ''], ['Ücret vergisi', -l.tax, ''], ...(l.deduction ? [['Avans ve diğer kesinti', -l.deduction, '']] as SlipRow[] : []), ['Ödenecek net ücret', l.net, 't'], ['İşverenin emeklilik payı', l.employerPension, '']];
}
