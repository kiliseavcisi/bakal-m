#!/usr/bin/env python3
"""Bir video/ses dosyasını Gemini Flash'a gönderip cevabı yazar. Tasarım: ../TASARIM.md"""
import argparse
import http.client
import json
import math
import os
import re
import signal
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HOST = "https://generativelanguage.googleapis.com"
DEFAULT_MODEL = "gemini-3.8-flash"
DEFAULT_PROMPT = "Bu kaydı Türkçe özetle, ardından konuşulanların dökümünü zaman damgalarıyla ver."
MAX_BYTES = 2 * 1024**3
ATTEMPTS = 3
MAX_WAIT = 60
RETRY_CODES = {429, 500, 502, 503, 504}
MIME = {
    ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm",
    ".mpeg": "video/mpeg", ".mpg": "video/mpeg", ".avi": "video/x-msvideo", ".wmv": "video/wmv",
    ".flv": "video/x-flv", ".3gp": "video/3gpp", ".mp3": "audio/mpeg", ".wav": "audio/wav",
    ".m4a": "audio/mp4", ".aac": "audio/aac", ".ogg": "audio/ogg", ".opus": "audio/ogg",
    ".flac": "audio/flac", ".aiff": "audio/aiff", ".aif": "audio/aiff",
}


class UserError(Exception):
    """Kullanıcı/ayar hatası (çıkış 2)."""


class ApiError(Exception):
    """Ağ/API/model hatası (çıkış 1)."""


def parse_env(text):
    values = {}
    for line in text.lstrip("\ufeff").splitlines():
        line = line.strip()
        if line.startswith("export "):
            line = line[7:].lstrip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        value = value.strip()
        if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[name.strip()] = value
    return values


def find_env_file():
    # Yalnız skill'in bulunduğu proje kökü: <kök>/.claude/skills/gemini-medya/scripts/
    return Path(__file__).resolve().parents[4] / ".env"


def load_setting(name, env_file):
    if os.environ.get(name, "").strip():
        return os.environ[name].strip(), "ortam değişkeni"
    try:
        return parse_env(env_file.read_text(encoding="utf-8")).get(name, ""), str(env_file)
    except FileNotFoundError:
        return "", str(env_file)
    except (OSError, UnicodeDecodeError) as e:
        raise UserError(f"{env_file} okunamadı: {e}")


def check_file(path):
    if not path.is_file():
        raise UserError(f"Dosya yok ya da normal dosya değil: {path}")
    mime = MIME.get(path.suffix.lower())
    if not mime:
        raise UserError(f"Desteklenmeyen uzantı '{path.suffix}'. Desteklenenler: {' '.join(MIME)}")
    size = path.stat().st_size
    if not 0 < size <= MAX_BYTES:
        raise UserError(f"Dosya boş ya da 2 GB'tan büyük ({size} bayt).")
    return mime, size


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def urllib_transport(method, url, headers, body, timeout):
    """(durum, başlıklar, gövde) döner; ağ hatasında OSError/HTTPException fırlatır."""
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()


def server_delay(headers, payload):
    """Sunucunun istediği bekleme (sn) ya da None."""
    raw = [headers.get("retry-after")]
    try:
        raw += [d.get("retryDelay", "").rstrip("s") for d in payload["error"]["details"]]
    except (KeyError, TypeError, AttributeError):
        pass
    delays = []
    for value in raw:
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number) and number >= 0:
            delays.append(number)
    return max(delays) if delays else None


class Client:
    def __init__(self, key, transport=urllib_transport, sleep=time.sleep, clock=time.monotonic):
        self.key, self.transport, self.sleep, self.clock = key, transport, sleep, clock

    def redact(self, text):
        return str(text).replace(self.key, "***")

    def request(self, method, url, headers=None, body=None, timeout=60, attempts=ATTEMPTS):
        """Başarılıysa (başlıklar, JSON). body çağrılabilirse her denemede yeniden üretilir."""
        if not url.startswith(HOST + "/"):
            raise ApiError("Beklenmeyen sunucu adresi; anahtar gönderilmedi.")
        for attempt in range(1, attempts + 1):
            wait = 2 ** attempt
            data = body() if callable(body) else body
            try:
                status, resp_headers, raw = self.transport(
                    method, url, {**(headers or {}), "x-goog-api-key": self.key}, data, timeout)
            except (OSError, http.client.HTTPException) as e:
                error = f"Ağ hatası: {self.redact(e)}"
            else:
                try:
                    payload = json.loads(raw) if raw.strip() else {}
                    valid = isinstance(payload, dict)
                except ValueError:
                    payload, valid = {}, False
                if 200 <= status < 300 and valid:
                    return resp_headers, payload
                try:
                    detail = payload["error"]["message"]
                except (KeyError, TypeError):
                    detail = "geçersiz yanıt" if 200 <= status < 300 else raw[:200].decode("utf-8", "replace")
                error = self.redact(f"HTTP {status}: {detail}")
                if not (status in RETRY_CODES or 200 <= status < 300):
                    raise ApiError(error)
                asked = server_delay(resp_headers, payload)
                if asked is not None:
                    if asked > MAX_WAIT:
                        raise ApiError(f"{error}\nKota: {asked:.0f} sn sonra tekrar dene.")
                    wait = max(wait, asked)
            finally:
                if hasattr(data, "close"):
                    data.close()
            if attempt < attempts:
                self.sleep(wait)
        raise ApiError(error)

    def upload(self, path, mime, size):
        last = None
        for attempt in range(1, ATTEMPTS + 1):
            headers, _ = self.request("POST", f"{HOST}/upload/v1beta/files", {
                "X-Goog-Upload-Protocol": "resumable",
                "X-Goog-Upload-Command": "start",
                "X-Goog-Upload-Header-Content-Length": str(size),
                "X-Goog-Upload-Header-Content-Type": mime,
                "Content-Type": "application/json",
            }, json.dumps({"file": {"display_name": path.name[:100]}}).encode())
            url = headers.get("x-goog-upload-url", "")
            if path.stat().st_size != size:
                raise ApiError("Dosya yükleme sırasında değişti.")
            try:
                # Aynı URL'ye kör tekrar yapılmaz; hata olursa baştan başlanır.
                _, payload = self.request("POST", url, {
                    "Content-Length": str(size),
                    "X-Goog-Upload-Offset": "0",
                    "X-Goog-Upload-Command": "upload, finalize",
                }, lambda: path.open("rb"), timeout=600, attempts=1)
                info = payload["file"]
                if not re.fullmatch(r"files/[a-z0-9-]+", info["name"]) or not info["uri"]:
                    raise ApiError("Yükleme yanıtında dosya bilgisi geçersiz.")
                return info
            except (KeyError, TypeError):
                raise ApiError("Yükleme yanıtında dosya bilgisi yok.")
            except ApiError as e:
                last = e
                if not str(e).startswith(("Ağ hatası", "HTTP 429", "HTTP 5")) or attempt == ATTEMPTS:
                    raise
                self.sleep(2 ** attempt)
        raise last

    def wait_active(self, info, limit):
        deadline = self.clock() + limit
        while info.get("state") != "ACTIVE":
            if info.get("state") == "FAILED":
                raise ApiError("Gemini dosyayı işleyemedi (bozuk ya da desteklenmeyen kodek).")
            if self.clock() >= deadline:
                raise ApiError(f"Dosya {limit:.0f} sn içinde işlenmedi.")
            self.sleep(3)
            _, info = self.request("GET", f"{HOST}/v1beta/{info['name']}")

    def ask(self, model, uri, mime, prompt, limit):
        body = {"contents": [{"parts": [
            {"file_data": {"mime_type": mime, "file_uri": uri}}, {"text": prompt}]}]}
        _, payload = self.request("POST", f"{HOST}/v1beta/models/{model}:generateContent",
                                  {"Content-Type": "application/json"},
                                  json.dumps(body).encode(), timeout=limit)
        return payload

    def delete(self, name):
        try:
            self.request("DELETE", f"{HOST}/v1beta/{name}", timeout=30)
        except ApiError as e:
            print(f"UYARI: {name} silinemedi (48 saatte kendiliğinden silinir): {e}", file=sys.stderr)


def extract_text(payload):
    try:
        blocked = (payload.get("promptFeedback") or {}).get("blockReason")
        if blocked:
            raise ApiError(f"İstek engellendi: {blocked}")
        candidate = payload["candidates"][0]
        reason = candidate.get("finishReason")
        parts = (candidate.get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    except (KeyError, IndexError, TypeError, AttributeError):
        raise ApiError("Modelden cevap gelmedi.")
    if reason != "STOP":
        partial = f"\n--- KISMİ cevap (eksik) ---\n{text}" if text else ""
        raise ApiError(f"Cevap tamamlanmadı: {reason}{partial}")
    if not text:
        raise ApiError("Model boş cevap döndü.")
    return text


def run(argv, client_factory=Client, env_file=None):
    parser = argparse.ArgumentParser(description="Video/ses dosyasını Gemini'ye sor.")
    parser.add_argument("dosya", type=Path)
    parser.add_argument("soru", nargs="?", default=DEFAULT_PROMPT)
    parser.add_argument("--model")
    parser.add_argument("--timeout", type=float, default=600, help="işleme ve cevap süresi sınırı (sn)")
    args = parser.parse_args(argv)
    env_file = env_file or find_env_file()
    try:
        key, source = load_setting("GEMINI_API_KEY", env_file)
        if not key or not key.isascii() or not key.isprintable() or " " in key:
            raise UserError(f"GEMINI_API_KEY boş ya da geçersiz (kaynak: {source}).")
        model = args.model or load_setting("GEMINI_MODEL", env_file)[0] or DEFAULT_MODEL
        if not re.fullmatch(r"gemini-[a-z0-9.-]+", model):
            raise UserError(f"Geçersiz model adı: {model}")
        if not (math.isfinite(args.timeout) and 0 < args.timeout <= 3600):
            raise UserError("--timeout 0 ile 3600 arasında olmalı.")
        if not args.soru.strip():
            raise UserError("Soru boş.")
        mime, size = check_file(args.dosya)
    except UserError as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 2
    client = client_factory(key)
    info = None
    try:
        info = client.upload(args.dosya, mime, size)
        uri, name = info["uri"], info["name"]
        client.wait_active(info, args.timeout)
        print(extract_text(client.ask(model, uri, mime, args.soru, args.timeout)))
        return 0
    except (ApiError, OSError) as e:
        hint = ""
        if str(e).startswith(("HTTP 401", "HTTP 403")) or "API key" in str(e):
            hint = f"\nAnahtarı kontrol et (kaynak: {source})."
        elif str(e).startswith("HTTP 404"):
            hint = "\nModel kaldırılmış olabilir: --model ya da GEMINI_MODEL ile değiştir."
        print(client.redact(f"HATA: {e}{hint}"), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Kesildi.", file=sys.stderr)
        return 130
    finally:
        if info:
            client.delete(info["name"])


def _interrupt(*_):
    raise KeyboardInterrupt


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    signal.signal(signal.SIGTERM, _interrupt)
    sys.exit(run(sys.argv[1:]))
