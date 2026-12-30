# ATK'da bakılacak sayfalar

Amaç: programın dosya yerleştirme ve rakam doldurma adımlarını gerçek sayfalara uydurmak. **Yalnız bakılır; hiçbir şey yazılmaz, yüklenmez, gönderilmez.**

## Önce
1. Hesap sahibinin **izni alınır** (kısa bir yazılı mesaj yeter: kim, hangi sayfalar, yalnız bakılacak).
2. Girişi hesabın yetkilisi kendi yapar. Parola ve doğrulama kodu paylaşılmaz.
3. Firma adı, NUI, çalışan adı ve tutarlar not edilmez. Ekran görüntüsü alınırsa bunlar kapatılır.
4. Onay soran, taslak açan ya da "Dërgo / Deklaro / Ruaj" yazan düğmeye **basılmaz**. Bir sayfa ancak yeni kayıt açılarak görülebiliyorsa orada durulur.

## Sayfalar
| # | Sayfa | Bakılacak alanlar |
|---|---|---|
| 1 | Giriş sonrası ana sayfa | Menü adları ve sırası, adres çubuğundaki yol, dil seçimi, NUI'nin göründüğü yer |
| 2 | KDV beyanı (Deklarata e TVSH-së) | Dönem seçimi (liste mi, yazı mı, biçimi), kutu numaraları ve adları, kutuların yazılabilir olup olmadığı, sitenin kendi hesapladıkları, kuruş ayırıcı (virgül/nokta), beyan / düzeltme seçimi, taslak kaydı var mı |
| 3 | Alış defteri yükleme (Libri i Blerjes) | Dosya düğmesi sayısı, kabul edilen dosya türü, dönem seçimi, boş örnek (Mostra) bağlantısı, düğme adları |
| 4 | Satış defteri yükleme (Libri i Shitjes) | 3 ile aynı |
| 5 | Bordro ve emeklilik (Deklarimi i Pagave dhe Pensioneve) | 3 ile aynı, ayrıca "Arsyeja" (Deklarim/Korrigjim) |
| 6 | Verilmiş beyanlar listesi | Durum adları, onay ya da UNIREF numarasının yeri |
| 7 | Eski bir beyanın sonuç sayfası | Başarı iletisinin tam yazısı, numara biçimi, makbuz indirme |
| 8 | Stopaj (Tatimi në burim, WR) | Liste yükleme: boş örnek dosya, sütun adları ve sırası, dosya türü; liste sonrası çıkan toplam |
| 9 | Üç aylık beyan (QS, QL; gerçek kişide IS, IL, kira IR) | Kutu numaraları ve adları, sitenin kendi hesapladıkları, 37,50 € tabanını sitenin nasıl uyguladığı |
| 10 | Yıllık beyan (CD, PD) | Kutu numaraları ve adları, düzeltme kalemlerinin yeri, zarar ve fazla ödeme kutuları |
| 11 | Çalışan kaydı (Shërbimet, Regjistro punëtorin e ri) | Alan adları, öğrenim ve meslek listelerindeki seçenekler, toplu yükleme olup olmadığı |

Her sayfada: sayfa çerçeve (iframe) içinde mi, alanlar tıklanınca yeni pencere açıyor mu, ne kadar sonra oturum düşüyor.

## Sonra
Sahte prova sayfası bu bilgilere göre güncellenir, program önce orada denenir. Gerçek siteye yalnız gerçek beyan, muhasebecinin onayıyla gider.
