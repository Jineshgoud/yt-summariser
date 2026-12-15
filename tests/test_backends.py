"""Backend order: youtube-transcript-api first, Piped only after a failure."""

from __future__ import annotations

import pytest

from ytsum import backends
from ytsum.errors import BlockedError, IpBlockedError, NoCaptionsError


class FakeTranscript:
    def __init__(self, source):
        self.source = source


def _install(monkeypatch, primary, fallback, calls):
    def primary_fn(video_id, languages=("en",)):
        calls.append("youtube")
        if isinstance(primary, BaseException):
            raise primary
        return primary

    def fallback_fn(video_id, instances=None, timeout=None):
        calls.append("piped")
        if isinstance(fallback, BaseException):
            raise fallback
        return fallback

    monkeypatch.setattr(backends.video, "fetch_transcript", primary_fn)
    monkeypatch.setattr(backends.piped, "fetch_transcript", fallback_fn)


def test_youtube_is_tried_first_and_piped_is_skipped(monkeypatch):
    calls = []
    primary = FakeTranscript("youtube-transcript-api")
    _install(monkeypatch, primary, AssertionError("Piped must not run"), calls)

    assert backends.fetch_transcript("dQw4w9WgXcQ") is primary
    assert calls == ["youtube"]


def test_ip_blocked_falls_back_to_piped(monkeypatch):
    calls = []
    fallback = FakeTranscript("piped:piped.test")
    _install(monkeypatch, IpBlockedError("cloud ip"), fallback, calls)

    result = backends.fetch_transcript("dQw4w9WgXcQ")

    assert result is fallback
    assert calls == ["youtube", "piped"]


@pytest.mark.parametrize(
    "primary,piped_error,expected_code",
    [
        (IpBlockedError("cloud ip"), BlockedError("piped down"), 4),
        (NoCaptionsError("disabled"), BlockedError("piped down"), 2),
        (BlockedError("bot check"), NoCaptionsError("none"), 3),
    ],
)
def test_both_backends_failing_keeps_the_primary_typed_error(
    monkeypatch, primary, piped_error, expected_code
):
    calls = []
    _install(monkeypatch, primary, piped_error, calls)

    with pytest.raises(type(primary)) as excinfo:
        backends.fetch_transcript("dQw4w9WgXcQ")

    assert excinfo.value.exit_code == expected_code
    assert calls == ["youtube", "piped"]


def test_unexpected_youtube_failure_still_tries_piped(monkeypatch):
    calls = []
    fallback = FakeTranscript("piped:piped.test")
    _install(monkeypatch, RuntimeError("boom"), fallback, calls)

    assert backends.fetch_transcript("dQw4w9WgXcQ") is fallback
    assert calls == ["youtube", "piped"]
