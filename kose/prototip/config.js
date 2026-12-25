window.TUANAS = window.TUANAS || {
  /* Sunucu adresi (Supabase Edge Function; gizli bilgi değildir). Boşken site "test modu"nda çalışır: kod ekranda görünür, mesaj gitmez.
     Örnek: "https://PROJE-KODU.supabase.co/functions/v1/api" — kurulum: kose/sunucu/KURULUM.md */
  api: "https://ubprodgudxblejbijjtg.supabase.co/functions/v1/api",
  /* Cloudflare Turnstile site anahtarı (isteğe bağlı, önerilir): doğrulama kodu isteklerini robotlara karşı korur.
     Doluysa sunucuda TURNSTILE_SECRET de girilmeli. Kurulum: kose/sunucu/KURULUM.md */
  turnstile: "0x4AAAAAAG9qCVES111IdwH7"
};
