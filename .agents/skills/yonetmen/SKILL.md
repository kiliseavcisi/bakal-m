---
name: yonetmen
description: Tek cümlelik bir fikri, ilk kareyi çizmeden önce yönetilmiş (hareket, ışık, kamera ve ses kararı verilmiş) kısa bir animasyona çevirir. Kullanıcı "yönetmen kullan", "animasyon yap", "bunu sinematik yap", "ucuz duruyor, düzelt" dediğinde ya da kodla çizilen bir video, film veya hareketli sahne istediğinde kullan. Çıktı tek bir HTML dosyası ve sesli bir MP4'tür.
---

# Yönetmen

Kodla yapılan animasyonlar çoğu zaman aynı sebepten ucuz durur: kimse karar vermemiştir. Her şey aynı hızda kayar, her yer aynı parlaklıktadır, kamera sebepsiz gezer, ses yoktur.
Bu skill'de **önce dört karar verilir, sonra çizilir.** Kararları yazmadan kod yazma.

Kullanıcıyla Türkçe konuş. Fikir eksikse soru sormadan en görsel yorumu seç ve devam et.

## 1. Yönetmen notunu yaz

Çalışma klasörüne `yonetmen-notu.md` yaz ve kullanıcıya göster. Onay bekleme, devam et.

- **Fikir:** tek cümle. Bir kahraman, bir olay, bir sonuç. Bir filmde tek olay olur.
- **An tablosu:** 8 ile 12 saniye arası. En fazla 5 an. Her satırda: saniye, ne oluyor, hareket, ışık, kamera, ses.
- **Zirve:** izleyicinin hatırlayacağı tek kare. Saniyesini yaz. Bütün kararlar o kareye hizmet eder.

Tabloda boş hücre kalmaz. "Yok" da bir karardır, ama sebebini yaz.

## 2. Dört karar

### Hareket
- Sabit hız yasak. Her hareket yavaş başlar, yavaş durur (`yumusak`). Yalnızca makine ve yağmur gibi gerçekten sabit şeyler düz gider.
- Fırlayan, zıplayan, vuran her şey önce ters yöne biraz çekilir (`gerilFirla`). Çekilme, hareketin yolunun %8 ile %15'i kadardır ve izleyicinin göreceği kadar sürer: en az 0,2 saniye. `gerilFirla` sürenin %35'ini çekilmeye ayırır; hareket 0,6 saniyeden kısaysa `pay` değerini büyüt. Kare sayfasında çekilme görünmüyorsa payı da yolu da artır.
- Gövde durunca bağlı parçalar durmaz. Kuyruk, saç, kol, kumaş gövdeyi gecikmeyle izler ve sönerek sallanır (`takip`, `salinim`).
- Ağır şey geç kalkar ve az seker. Hafif şey çabuk kalkar ve uzun süzülür.
- Hiçbir şey tamamen donmaz. Bekleyen kahraman nefes alır.

### Işık
- Her anda **tek** bir en parlak nokta olur, o da kahramandır. Kalan her şey onun en fazla yarısı kadar parlaktır. Kahraman sönüyorsa o sırada gözü taşıyacak küçük ışığı da yaz.
- Hikâye başka yere geçecekse önce ışık geçer, hareket 0,15 ile 0,3 saniye sonra gelir.
- Zemin düz siyah ya da düz renk değildir: koyu bir geçiş ve kenarlarda hafif kararma kullan.
- Renk sayısı az olsun: zemin ailesi, kahraman rengi, tek vurgu.

### Kamera
- Her an için üç şeyi yaz: nerede başlar, nerede biter, **neden** hareket eder. Sebep yoksa kamera durur.
- Kamera olaydan önce varmaz, 0,1 ile 0,2 saniye sonra yetişir.
- Aynı anda tek kamera hareketi: ya yaklaş, ya kay, ya sars. Sarsıntı yalnızca ağır bir çarpmada, en fazla 0,3 saniye.
- Ön, orta ve arka katman farklı hızda kayar; derinlik buradan gelir.

### Ses
- Her büyük harekete bir ses. Ses, temasın olduğu karede başlar; erken ya da geç değil.
- Sesi malzemeye göre seç: metal çınlar, kumaş hışırdar, ağır şey tok düşer.
- Zirveden hemen önce 0,3 ile 0,6 saniye **gerçek sessizlik** bırak. Zirvenin sesi bu boşluktan çıkar.
- Altta çok kısık bir ortam sesi olsun. Sessizlikte o da susar.

## 3. Filmi kur

1. `sablon/yonetmen.js` dosyasını oku. Yardımcı fonksiyonlar ve ses üretici orada. İçeriğini HTML'in içine **aynen göm**, dışarıdan dosya yükleme.
2. Aynı klasöre `film.html` yaz. Kullanıcı başka ölçü istemediyse sahne 1080 x 1920. Sahne kodun uzunsa onu ayrı dosyaya yazıp yardımcılarla küçük bir betikle birleştir; tek dev kabuk komutu Windows'ta kesilir.
3. Her kare yalnızca zamana bağlıdır. `Math.random()`, `Date`, CSS geçişi ve CSS animasyonu kullanma; rastgelelik için `rastgele(tohum)` kullan. Geçmiş kareye bağlı değişken tutma: aynı `t` her zaman aynı kareyi çizer.
4. İskelet şudur; tarayıcıda da ekrana sığar:

```html
<!doctype html><html lang="tr"><meta charset="utf-8">
<style>body{margin:0;background:#000;display:grid;place-items:center;height:100vh;overflow:hidden}canvas{max-width:100vw;max-height:100vh}</style>
<canvas id="c" width="1080" height="1920"></canvas>
<script>/* yonetmen.js buraya, altına sahne kodun */</script></html>
```

5. Sonda şunu çağır:

```js
Yonetmen.baslat({
  sure: 10,                       // saniye
  ciz: (t) => { /* t anını çiz */ },
  sesler: [                       // t: temas anı
    { t: 2.4, ses: 'tok', guc: 0.9, ton: 55 },
    { t: 5.1, ses: 'parilti', guc: 0.6 },
  ],
  ortam: { ton: 70, guc: 0.05 },  // istemiyorsan yazma
  sessizlik: [[4.6, 5.1]],        // ortam ve kuyruklar burada susar
});
```

Sesler: `tok` (ağır düşüş), `vurus` (kısa sert temas), `esinti` (hızlı geçiş), `parilti` (ışık, büyü), `cinlama` (metal, cam), `yukselis` (gerilim, `sure` ile uzar), `damla` (su, küçük pop), `dalga` (kabarıp dağılan su), `yagmur` ve `ruzgar` (sürekli, `sure` ile uzar). Hepsinde `ton` (Hz), `guc` (0 ile 1), `sure` (saniye) ayarlanır. Filmin başında zaten süren bir ses için `t` eksi olabilir. Sessizlikten önce başlayan ses, sessizlikten sonra **geri gelmez**: yağmur sürecekse ikinci kez ekle. `ortam` kendiliğinden döner.

### Çizim niteliği
- Kahraman tanınmalı: önce büyük silueti kur, sonra iç ayrıntıyı ekle. Düz tek renk şekil bırakma; gölge tarafı, ışık tarafı ve kenar ışığı olsun.
- Parlama için `globalCompositeOperation = 'lighter'` ve yumuşak radyal geçişler kullan. Bulanıklık filtresini her karede büyük alanlara uygulama, yavaşlar.
- Yazı gerekiyorsa en fazla 5 kelime ve ekranın orta üçte ikisinde olsun.
- Gerçek marka, logo ve tanınmış karakter çizme.

## 4. Kaydet ve kontrol et

```
node <skill klasörü>/arac/kaydet.mjs film.html --kareler
node <skill klasörü>/arac/kaydet.mjs film.html --anlar 2.4,2.6,4.5,7.2
node <skill klasörü>/arac/kaydet.mjs film.html
```

İlki filmin geneline yayılmış 12 kareyle `kareler.jpg` çıkarır. İkincisi yalnızca verdiğin saniyeleri çeker: an tablosundaki geri çekilmeleri, çarpmaları ve **zirveyi** ver. **Her iki resmi de aç ve bak.** Üçüncüsü sesli `film.mp4` üretir (saniyede 60 kare). Sona `--kucuk` eklersen dosya 10 MB'ın altında kalır. Node 22 ve üzeri, Chrome ya da Edge, ffmpeg gerekir. Biri yoksa kullanıcıya söyle ve `film.html` dosyasını teslim et: tarayıcıda tıklayınca sesli oynar.

MP4'ü vermeden önce kare sayfasında bunlara bak, tutmayan varsa düzelt ve yeniden çek:

- Zirve karesi tek başına bakınca anlaşılıyor mu? Olaydaki herkes tam kadrajda mı?
- Her karede gözün gittiği yer kahraman mı?
- Geri çekilme karesi gerçekten görünüyor mu, yoksa çok mu kısa?
- İki kare birbirinin aynısı mı? Aynıysa orada bir şey ölmüş demektir.
- Kahraman kesiliyor, bir şeyin içinden geçiyor ya da havada asılı kalıyor mu?

## 5. Teslim et

Dosyaların yerini söyle ve tek cümleyle zirveyi anlat. Sonra kullanıcıdan iki izleme iste: bir kez sesi kapalı, bir kez gözleri kapalı. Neyin yanlış geldiğini söylerse ilgili kararı notta değiştir, sonra kodu düzelt.

İlk sürümün kusursuz olduğunu söyleme. Bakmadığın bir şeyi kontrol ettim deme.
