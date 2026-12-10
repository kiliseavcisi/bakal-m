"""Disk uzerinde donen log dosyasi + yakalanmamis hatalari kaydet (pencere modunda konsol yok)."""
from __future__ import annotations
import logging, sys, threading
from logging.handlers import RotatingFileHandler
from config import APP_DIR

LOG_PATH = APP_DIR / "kutubot.log"
_done = False


def setup():
    global _done
    if _done:
        return logging.getLogger("kutubot")
    log = logging.getLogger("kutubot"); log.setLevel(logging.INFO)
    h = RotatingFileHandler(LOG_PATH, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(h)

    def hook(et, ev, tb):
        log.error("Yakalanmamis hata", exc_info=(et, ev, tb))
    sys.excepthook = hook
    threading.excepthook = lambda a: log.error("Is parcacigi hatasi", exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    _done = True
    return log


def get():
    return logging.getLogger("kutubot")
