# Mehmet modeli: formül

Gruptaki işlemlerin (yazılı emirler, "kapanış + pullback" planları, ekran görüntüleri; toplam 26 işlem) giriş ve
stop seviyeleri o anki grafiklerdeki formasyonlarla karşılaştırılarak çıkarıldı. Girişler formasyon gövde
çizgisine, aynı aralıktaki rastgele fiyatlara göre 2-3 kat daha yakın (medyan uzaklık %0,12'ye karşı %0,40;
%0,15 içinde olanlar %54'e karşı %28). Konuşma içeriği bu depoda tutulmaz.

## Kurallar (short; long için tersi)

1. **Çizgi:** 15m, 30m, 45m, 1h, 2h, 4h ya da 6h grafikte düşüş yönlü dürbün veya at nalı formasyonu. Gövde çizgisi
   (kutunun alt kenarı) seviyedir. Formasyon 2 güne kadar eski olabilir. Çoğu işlem 30m-1h formasyonundan; birden fazla
   zaman diliminin çizgisi aynı seviyedeyse (ör. 30m + 45m + 4h) daha güçlü kabul edilir ama şart değildir.
2. **Dönüş:** Fiyat kutuya geri girer (çizginin üstüne çıkar), kutudaki tepe izlenir.
3. **Onay:** 15m mum çizginin altında kapanır (kırılım). Kırılım mumunun hacmi ortalamanın en az 1,5 katı.
4. **Giriş:** Çizgiye pullback limit emri.
5. **Stop:** Kutunun üst kenarının ya da kutudaki tepenin hemen üstü (%0,1 pay). Mustafa genelde ikisinden yakın
   olanı kullanıyor (ortanca stop %0,6); kutunun üst kenarı daha geniş (ortanca %1,4).
6. **Yönetim:** TP 1R / 2R / 3R, her birinde üçte bir; TP1 gelince stop girişe.
7. Kutunun üst kenarı kapanışla kırılırsa kurulum iptal.

## Geri test (`TEK=1 GIRIS=kenar TFS=15min,30min,45min,1h,2h,4h,6h python cakisma.py`, 100 coin, 2020-2026)

İşlem başı, %0,1 gidiş-dönüş ücret dahil, TP 1/2/3R:

| Stop | Sonuç | Aynı riskle rastgele | Ortanca stop |
|---|---|---|---|
| Kutunun üst kenarı | −0,04R | −0,09R | %1,4 |
| Yakın olanı (Mustafa gibi) | −0,17R | −0,20R | %0,6 |

Kural rastgele girişten 0,04-0,05R iyi, ama ücretten sonra eksi. Kısa stopta ücret tek başına ~0,17R.
