# Çalışma kuralı: önce algoritma, önce hata kataloğu

Bu repodaki her proje ve her yeni özellik için kod yazmadan ÖNCE:

1. **Algoritma**: adım adım, numaralı akış yaz (girdi → her adım → çıktı). Her adımın
   girdisi, çıktısı ve "bu adım başarısız olursa ne olur" sorusunun cevabı olsun.
2. **Hata kataloğu**: karşılaşılabilecek her hatayı önceden listele (veri, ağ, limit/ban,
   zaman/saat, ayar, kullanıcı girdisi, yeniden başlatma, eşzamanlılık, test ↔ canlı farkı).
   Her hata için: belirti → önlem (kodda nerede) → hangi test yakalıyor → durum.
3. **Kural**: hata durumunda sistem güvenli tarafa düşer (fail-closed): veri yoksa işlem yok,
   şüphe varsa emir yok, kullanıcıya açık mesaj.
4. **Test**: katalogdaki her önlemin en az bir otomatik testi olur; test yoksa durum "EKSİK".
5. Kod bu belgeye göre yazılır; değişiklikte belge ve testler birlikte güncellenir.

Şablon: `ALGORITMA_SABLONU.md`. Örnek uygulama: `durbun-bot/SADE_ALGORITMA.md`.

Diğer kalıcı kurallar:
- Yanıt dili Türkçe, kısa ve veriye dayalı.
- Repo PUBLIC: grup sohbeti, ekran görüntüsü, alıntı, token/anahtar asla commit edilmez.
