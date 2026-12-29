# Telefonların büro dışından bağlanması

Müşterinin telefonu, büro bilgisayarındaki programa Cloudflare tüneliyle bağlanır. Veriler büro bilgisayarında kalır. İnternete yalnız telefon sayfaları açılır, büro paneli açılmaz.

**Bilmeniz gerekenler**
- Büro bilgisayarı açık ve Muhasebe programı çalışıyor olmalı. Kapalıyken telefon son gördüğü özeti gösterir, faturalar telefonda bekler.
- Tünel ücretsizdir, bir alan adı gerekir (yıllık ücretlidir).
- Trafik şifrelidir ama Cloudflare'in sunucularında açılıp yeniden şifrelenir. Cloudflare teknik olarak içeriği görebilir; müşterilerinize söyleyin.
- Program hâlâ deneme sürümüdür. Muhasebecinin teyidi bitmeden gerçek veriyle dışarı açmayın.

## Kurulum (bir kez, yaklaşık yarım saat)
1. https://dash.cloudflare.com adresinde hesap açın, **iki adımlı girişi** açın.
2. Alan adınızı Cloudflare'e ekleyin (yoksa oradan satın alın). Alan adının **SSL/TLS > Edge Certificates** bölümünde **Always Use HTTPS** seçeneğini açın.
3. **Networking > Tunnels > Create Tunnel**. Ad olarak `buro` yazın, yeniden **Create Tunnel** deyin.
4. **Setup Environment** altında Windows'u seçin. Büro bilgisayarına Cloudflare'in indirme sayfasından `cloudflared` kurun.
5. Başlat menüsünde "Komut İstemi"ne sağ tıklayıp **Yönetici olarak çalıştır** deyin. Ekrandaki `cloudflared.exe service install ...` komutunu yapıştırın. Bu komuttaki uzun kod **gizlidir**, kimseye göndermeyin. Tünel bundan sonra bilgisayarla birlikte açılır.
6. Tünelin durumu **Healthy** olunca **Continue** deyin.
7. Tüneli açın, **Routes > Add route > Published application**. Hostname: örneğin `muhasebe` + alan adınız. Service URL: `http://localhost:47821`. **Add route** deyin.
   Bu adres programda **Telefon > Büro dışından erişim** menüsünde yazar ve kopyalanır.

## Deneme
1. Telefonun Wi-Fi'ını kapatın, mobil internetle `https://muhasebe.ALANADINIZ/m` adresini açın. Giriş ekranı gelmeli.
2. `https://muhasebe.ALANADINIZ/` adresini açın. **Açılmamalı** ("yalnız programın çalıştığı bilgisayardan" yazmalı). Açılırsa tüneli hemen durdurun.
3. Telefon uygulamasında sunucu adresi olarak `muhasebe.ALANADINIZ` yazın.

## Kapatma
Cloudflare'de tüneli silin. Bir telefonu kapatmak için panelde **Müşteri telefonu > Oturumu kapat**.

Takılırsa: tünel Healthy değilse güvenlik duvarında dışarıya 7844 numaralı bağlantı noktası açık olmalı.

Kaynak: [Cloudflare Tunnel kurulumu](https://developers.cloudflare.com/tunnel/setup/) (29 Aralık 2026'da okundu). Bu adımlar gerçek bir Cloudflare hesabında denenmedi.
