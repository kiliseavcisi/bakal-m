# TradingView göstergesi: Dürbün / At Nalı + ChoCh Setup

Botun `MODEL=mustafa` kurallarını TradingView grafiğine çizer:
- **Formasyon kutusu:** Üst zaman dilimindeki dürbün ya da at nalı (▲ / ▼).
- **ChoCh ✓ etiketi ve limit emir çizgisi:** Kesik çizgi, Fibonacci 0,618. Fiyat yeni tepe/dip yaptıkça kayar.
- **Pozisyon kutuları:** Emir dolunca kırmızı stop ve yeşil kâr kutuları, TP1 ve TP2 noktalı çizgileri.
- **Sonuç etiketleri:** TP1 ✅ (stop girişe), TP2 ✅, TP3 ✅ / "Tamamlandı +xR" / "STOP -1R" / "Girişte kapandı".

## Kurulum
1. TradingView'da grafiğin altındaki **Pine Düzenleyici** (Pine Editor) sekmesini aç.
2. İçindekileri sil ve `durbun_setup.pine` dosyasının tamamını yapıştır.
3. **Kaydet**, sonra **Grafiğe ekle**'ye bas.
4. Grafiği **onay zaman dilimine** al: formasyon 4h ise grafik 15m, formasyon 1h ise grafik 5m.
5. Göstergenin ayarlarından (⚙️) **Formasyon zaman dilimi**ni seç (varsayılan 4 saat).

## Alarm
Grafikte sağ üstten **Alarm oluştur** → Koşul: **Dürbün Setup** → **Herhangi bir alert() fonksiyon çağrısı**.
Bu alarm emir, dolum ve iptal anlarında tetiklenir.

## Not
- Bot birden fazla kurulumu aynı anda izleyebilir, gösterge ise aynı anda tek kurulum ve tek pozisyon izler.
- At nalı göstergede "hemen" modunda çalışır: oluşur oluşmaz ChoCh aranır.
