import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gemini_medya as g  # noqa: E402

KEY = "TEST-anahtar-123"
UPLOAD = g.HOST + "/upload/v1beta/files?upload_id=1"
OK = {"candidates": [{"finishReason": "STOP", "content": {"parts": [
    {"text": "düşünce", "thought": True}, {"text": "cevap"}]}}]}
INFO = {"name": "files/abc", "uri": g.HOST + "/v1beta/files/abc", "state": "PROCESSING"}


def reply(status=200, body=None, headers=None):
    raw = body if isinstance(body, bytes) else json.dumps(body or {}).encode()
    return status, headers or {}, raw


class Fake:
    """Adıma göre yanıt veren sahte sunucu; her adım için kuyruk verilebilir."""

    def __init__(self, **queues):
        self.queues, self.calls, self.waits, self.now = queues, [], [], 0.0
        self.defaults = {
            "start": reply(headers={"x-goog-upload-url": UPLOAD}),
            "bytes": reply(body={"file": INFO}),
            "get": reply(body={**INFO, "state": "ACTIVE"}),
            "ask": reply(body=OK),
            "delete": reply(),
        }

    def transport(self, method, url, headers, body, timeout):
        step = ("delete" if method == "DELETE" else "get" if method == "GET" else
                "ask" if url.endswith(":generateContent") else "bytes" if "upload_id" in url else "start")
        sent = body.read() if hasattr(body, "read") else body
        self.calls.append((step, url, headers, sent))
        queue = self.queues.get(step)
        item = queue.pop(0) if queue else self.defaults[step]
        if isinstance(item, BaseException):
            raise item
        return item

    def sleep(self, seconds):
        self.waits.append(seconds)
        self.now += seconds

    def client(self, key):
        return g.Client(key, self.transport, self.sleep, lambda: self.now)

    def steps(self):
        return [c[0] for c in self.calls]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)


@pytest.fixture
def env(tmp_path):
    path = tmp_path / ".env"
    path.write_text(f"GEMINI_API_KEY={KEY}\n", encoding="utf-8")
    return path


@pytest.fixture
def media(tmp_path):
    path = tmp_path / "ses kaydı ş.mp3"
    path.write_bytes(b"x" * 10)
    return path


def go(fake, env, media, *extra):
    return g.run([str(media), *extra], fake.client, env)


def test_happy_path(env, media, capsys):
    fake = Fake()
    assert go(fake, env, media) == 0
    assert capsys.readouterr().out == "cevap\n"
    assert fake.steps() == ["start", "bytes", "get", "ask", "delete"]
    assert json.loads(fake.calls[0][3])["file"]["display_name"] == media.name
    assert fake.calls[1][3] == b"x" * 10
    assert g.DEFAULT_PROMPT in json.loads(fake.calls[3][3])["contents"][0]["parts"][1]["text"]
    assert all(KEY not in c[1] for c in fake.calls)


def test_bad_files(env, tmp_path):
    empty, text, big = tmp_path / "a.mp3", tmp_path / "a.txt", tmp_path / "b.mp4"
    empty.touch()
    text.write_text("x")
    with big.open("wb") as f:
        f.truncate(g.MAX_BYTES + 1)
    for bad in (empty, text, big, env, tmp_path, tmp_path / "yok.mp3"):
        fake = Fake()
        assert go(fake, env, bad) == 2
        assert fake.calls == []


def test_file_shrinks(env, media):
    fake = Fake()
    original = fake.transport

    def shrink(method, url, *rest):
        result = original(method, url, *rest)
        if fake.steps()[-1] == "start":
            media.write_bytes(b"x")
        return result

    fake.transport = shrink
    assert go(fake, env, media) == 1
    assert "bytes" not in fake.steps()


def test_processing_failed(env, media):
    fake = Fake(get=[reply(body={**INFO, "state": "FAILED"})])
    assert go(fake, env, media) == 1
    assert fake.steps()[-1] == "delete" and "ask" not in fake.steps()


def test_processing_timeout(env, media):
    fake = Fake()
    fake.defaults["get"] = reply(body=INFO)
    assert go(fake, env, media, "--timeout", "10") == 1
    assert fake.now <= 15 and fake.steps()[-1] == "delete"


@pytest.mark.parametrize("payload", [
    {}, {"candidates": []}, {"promptFeedback": {"blockReason": "SAFETY"}},
    {"candidates": [{"finishReason": "SAFETY"}]},
    {"candidates": [{"finishReason": "STOP", "content": {"parts": []}}]},
    {"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": "yarım"}]}}]},
])
def test_bad_responses(env, media, capsys, payload):
    fake = Fake(ask=[reply(body=payload)])
    assert go(fake, env, media) == 1
    out = capsys.readouterr()
    assert out.out == "" and "HATA" in out.err and fake.steps()[-1] == "delete"
    if "yarım" in json.dumps(payload, ensure_ascii=False):
        assert "KISMİ" in out.err


def test_invalid_json(env, media):
    fake = Fake(ask=[reply(body=b"<html>"), reply(body=b"[1]")])
    assert go(fake, env, media) == 0
    assert fake.steps().count("ask") == 3


def test_retry_then_success(env, media):
    fake = Fake(start=[ConnectionResetError("koptu")], bytes=[reply(503)],
                ask=[TimeoutError(), reply(500)], get=[reply(502)])
    assert go(fake, env, media) == 0
    assert fake.steps().count("ask") == 3 and fake.steps().count("bytes") == 2
    assert fake.calls[-2][0] == "ask"


def test_retry_gives_up(env, media):
    fake = Fake(ask=[reply(503)] * 9)
    assert go(fake, env, media) == 1
    assert fake.steps().count("ask") == 3 and fake.steps()[-1] == "delete"


def test_retry_after(env, media):
    body = {"error": {"message": "yavaş", "details": [{"retryDelay": "17s"}]}}
    fake = Fake(ask=[reply(429, body)])
    assert go(fake, env, media) == 0
    assert 17 in fake.waits
    assert g.server_delay({"retry-after": "-5"}, {}) is None
    assert g.server_delay({"retry-after": "nan"}, {"error": {"details": [1]}}) is None


def test_long_quota_stops(env, media):
    fake = Fake(ask=[reply(429, headers={"retry-after": "3600"})])
    assert go(fake, env, media) == 1
    assert fake.steps().count("ask") == 1


@pytest.mark.parametrize("status,hint", [(400, ""), (401, "kaynak"), (403, "kaynak"), (404, "GEMINI_MODEL")])
def test_no_retry_on_4xx(env, media, capsys, status, hint):
    fake = Fake(ask=[reply(status, {"error": {"message": "olmaz"}})])
    assert go(fake, env, media) == 1
    err = capsys.readouterr().err
    assert "olmaz" in err and hint in err and fake.steps().count("ask") == 1


def test_no_redirect():
    assert g.NoRedirect().redirect_request(None, None, 302, "", {}, "https://kotu.example") is None


def test_foreign_upload_url(env, media):
    fake = Fake(start=[reply(headers={"x-goog-upload-url": "https://kotu.example/x"})])
    assert go(fake, env, media) == 1
    assert fake.steps() == ["start"]


def test_key_never_printed(env, media, capsys):
    fake = Fake(ask=[reply(400, {"error": {"message": f"bad {KEY}"}})], delete=[OSError(KEY)] * 3)
    assert go(fake, env, media) == 1
    out = capsys.readouterr()
    assert KEY not in out.out + out.err


def test_interrupt_deletes(env, media):
    fake = Fake(ask=[KeyboardInterrupt()])
    assert go(fake, env, media) == 130
    assert fake.steps()[-1] == "delete"


def test_env_parsing():
    text = "\ufeffexport GEMINI_API_KEY=\"abc\"\r\n# yorum\r\nGEMINI_MODEL = 'gemini-x'\r\n"
    assert g.parse_env(text) == {"GEMINI_API_KEY": "abc", "GEMINI_MODEL": "gemini-x"}


def test_env_priority(env, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "ortam")
    assert g.load_setting("GEMINI_API_KEY", env) == ("ortam", "ortam değişkeni")


def test_bad_settings(env, media, tmp_path):
    for extra in (["--model", "../x"], ["--timeout", "0"], ["--timeout", "-1"],
                  ["--timeout", "nan"], ["--timeout", "inf"], ["  "]):
        assert go(Fake(), env, media, *extra) == 2
    for content in ("GEMINI_API_KEY=\n", "GEMINI_API_KEY=a b\n", "GEMINI_API_KEY=ş\n"):
        env.write_text(content, encoding="utf-8")
        assert go(Fake(), env, media) == 2
    assert go(Fake(), tmp_path / "yok.env", media) == 2


def test_env_ignored():
    root = g.find_env_file().parent
    assert subprocess.run(["git", "check-ignore", "-q", ".env"], cwd=root).returncode == 0
