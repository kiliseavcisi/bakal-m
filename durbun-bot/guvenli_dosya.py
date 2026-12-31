"""Windows'ta güvenli (atomik) dosya yazma.

Algoritma:
  1. Metni hedefle aynı klasörde, bu sürece özel geçici dosyaya yaz (pid + rastgele ek; iki pencere çakışmaz).
  2. Diske tam yazılsın (flush + fsync): elektrik/çökmede yarım dosya kalmaz.
  3. os.replace ile hedefin yerine koy. Windows'ta hedef o an başka program tarafından açıksa (panel okuyor,
     antivirüs/OneDrive tarıyor) PermissionError gelir -> artan bekleme ile tekrar dene (toplam ~3 sn).
  4. Yine olmazsa geçici dosyayı sil ve OSError yükselt; çağıran karar verir (bot turu çökmez, sonra tekrar dener).
"""
from __future__ import annotations

import os
import secrets
import time
from pathlib import Path


def atomik_yaz(yol: Path, metin: str, deneme: int = 8, bekle=time.sleep) -> None:
    yol = Path(yol)
    tmp = yol.with_name(f"{yol.name}.{os.getpid()}.{secrets.token_hex(3)}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(metin)
            f.flush()
            os.fsync(f.fileno())
        for i in range(deneme):
            try:
                os.replace(tmp, yol)
                return
            except PermissionError:
                if i == deneme - 1:
                    raise
                bekle(min(0.05 * 2 ** i, 1.0))
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def eski_tmp_temizle(klasor: Path, ad: str) -> None:
    """Önceki çökmelerden kalan '<ad>.*.tmp' ve eski '<kök>.tmp' dosyalarını sil (başarısız olursa sessizce geç)."""
    klasor = Path(klasor)
    adaylar = list(klasor.glob(f"{ad}.*.tmp")) + [klasor / (Path(ad).stem + ".tmp")]
    for p in adaylar:
        try:
            if p.exists() and time.time() - p.stat().st_mtime > 60:
                p.unlink()
        except OSError:
            pass
