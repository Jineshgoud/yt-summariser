"""Web UI: serves the form, summarises a posted URL, never leaks the key."""

from __future__ import annotations

import threading
import urllib.error
import urllib.parse
import urllib.request

import pytest

from ytsum.web import make_server

SECRET = "-".join(["test", "dummy", "not", "a", "real", "key"])


class FakeTranscript:
    video_id = "dQw4w9WgXcQ"
    language = "en"
    is_generated = True

    @property
    def duration_seconds(self):
        return 754.0

    def as_text(self):
        return (
            "Retrieval augmented generation embeds chunks of documents and fetches the "
            "nearest ones at query time. Chunk size changes how much context the model "
            "gets. Retrieval quality decides answer quality, so evaluate both stages. "
            "The demo shows a small vector store and a prompt built from the top hits. "
            "Caching embeddings keeps the cost down on repeat questions."
        )


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setattr("ytsum.web.fetch_transcript", lambda _video_id: FakeTranscript())
    monkeypatch.setattr("ytsum.web.llm.config_from_env", lambda env=None: None)
    httpd = make_server("127.0.0.1", 0, chunk_size=12000)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield "http://127.0.0.1:%d" % httpd.server_address[1]
    finally:
        httpd.shutdown()
        thread.join(timeout=5)
        httpd.server_close()


def _post(base, url):
    data = urllib.parse.urlencode({"url": url}).encode()
    request = urllib.request.Request(base + "/summarise", data=data, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


def test_form_loads(server):
    with urllib.request.urlopen(server + "/", timeout=15) as response:
        body = response.read().decode("utf-8")
    assert response.status == 200
    assert 'name="url"' in body
    assert "Summarise" in body


def test_summary_renders(server):
    status, body = _post(server, "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert status == 200
    assert "dQw4w9WgXcQ" in body
    assert "12000" not in body  # chunk size is internal, not page copy noise
    assert body.count("<li>") == 5
    assert "extractive" in body


def test_bad_url_returns_400(server):
    status, body = _post(server, "https://example.com/nope")
    assert status == 400
    assert "bad input" in body


def test_key_never_reaches_the_page(server, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", SECRET)
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    for path in ("/",):
        with urllib.request.urlopen(server + path, timeout=15) as response:
            assert SECRET not in response.read().decode("utf-8")
    _status, body = _post(server, "https://youtu.be/dQw4w9WgXcQ")
    assert SECRET not in body
    assert "Authorization" not in body


def test_unknown_path_404(server):
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        urllib.request.urlopen(server + "/nope", timeout=15)
    assert excinfo.value.code == 404


def test_web_does_not_bind_public_by_default():
    from ytsum.web import serve
    import inspect

    signature = inspect.signature(serve)
    assert signature.parameters["host"].default == "127.0.0.1"
    assert signature.parameters["port"].default == 8000
