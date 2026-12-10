"""Gizli degerleri (API secret, token) diskte sifreli saklar.
Windows: DPAPI (sadece bu kullanici + bu bilgisayar cozebilir). Diger sistemler: sifrelenmez (acik yazilir)."""
from __future__ import annotations
import base64, sys

PREFIX = "ENC1:"


def _dpapi(data: bytes, protect: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    src = BLOB(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    out = BLOB()
    f = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    ok = f(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out))
    if not ok:
        raise OSError("DPAPI hatasi")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def available() -> bool:
    return sys.platform == "win32"


def encrypt(value: str) -> str:
    if not value or value.startswith(PREFIX) or not available():
        return value
    try:
        return PREFIX + base64.b64encode(_dpapi(value.encode("utf-8"), True)).decode()
    except Exception:
        return value                      # sifrelenemezse acik yaz (kullanici kilitlenmesin)


def decrypt(value: str) -> str:
    if not isinstance(value, str) or not value.startswith(PREFIX):
        return value
    try:
        return _dpapi(base64.b64decode(value[len(PREFIX):]), False).decode("utf-8")
    except Exception:
        return ""                         # baska bilgisayar/kullanici: yeniden girilmeli
