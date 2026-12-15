"""Typed errors: every class maps to one documented exit code."""

from __future__ import annotations

import pytest

from ytsum import errors
from ytsum.cli import main
from ytsum.errors import (
    BadInputError,
    BlockedError,
    IpBlockedError,
    LlmFailedError,
    NoCaptionsError,
    YtsumError,
    exit_code_for,
)
from ytsum.video import _translate_error, fetch_transcript

yta = pytest.importorskip("youtube_transcript_api")


def test_exit_code_table_is_complete():
    assert errors.EXIT_CODES == {
        1: "Bad URL or video id",
        2: "No captions available for this video",
        3: "Request blocked by YouTube",
        4: "IP blocked by YouTube",
        5: "LLM call failed and the extractive fallback also failed",
    }


@pytest.mark.parametrize(
    "error_class,code",
    [
        (BadInputError, 1),
        (NoCaptionsError, 2),
        (BlockedError, 3),
        (IpBlockedError, 4),
        (LlmFailedError, 5),
    ],
)
def test_error_classes_carry_exit_codes(error_class, code):
    assert error_class("x").exit_code == code
    assert exit_code_for(error_class("x")) == code


@pytest.mark.parametrize(
    "exc,expected",
    [
        (yta.InvalidVideoId("nope"), BadInputError),
        (yta.TranscriptsDisabled("id"), NoCaptionsError),
        (yta.VideoUnavailable("id"), NoCaptionsError),
        (yta.NoTranscriptFound("id", ["en"], []), NoCaptionsError),
        (yta.AgeRestricted("id"), NoCaptionsError),
        (yta.RequestBlocked("id"), BlockedError),
        (yta.YouTubeRequestFailed("id", "429"), BlockedError),
        (yta.PoTokenRequired("id"), BlockedError),
        (yta.IpBlocked("id"), IpBlockedError),
    ],
)
def test_youtube_exceptions_map_to_typed_errors(exc, expected):
    assert isinstance(_translate_error(exc), expected)


def test_ip_blocked_is_checked_before_request_blocked():
    assert IpBlockedError.exit_code == 4
    mapped = _translate_error(yta.IpBlocked("id"))
    assert mapped.exit_code == 4


def _run_cli_with_fetch_error(monkeypatch, exc):
    def boom(_video_id):
        raise exc

    monkeypatch.setattr("ytsum.cli.fetch_transcript", boom)
    monkeypatch.setattr("ytsum.cli.llm.config_from_env", lambda env=None: None)
    return main(["https://www.youtube.com/watch?v=dQw4w9WgXcQ"])


@pytest.mark.parametrize(
    "exc,code",
    [
        (BadInputError("x"), 1),
        (NoCaptionsError("x"), 2),
        (BlockedError("x"), 3),
        (IpBlockedError("x"), 4),
        (LlmFailedError("x"), 5),
    ],
)
def test_cli_returns_the_error_exit_code(monkeypatch, exc, code):
    assert _run_cli_with_fetch_error(monkeypatch, exc) == code


def test_cli_bad_url_exits_1(monkeypatch):
    monkeypatch.setattr("ytsum.cli.llm.config_from_env", lambda env=None: None)
    assert main(["https://example.com/not-a-video"]) == 1


def test_unexpected_exception_exits_1(monkeypatch):
    def boom(_video_id):
        raise RuntimeError("boom")

    monkeypatch.setattr("ytsum.cli.fetch_transcript", boom)
    assert main(["dQw4w9WgXcQ"]) == 1


def test_ytsum_error_is_the_base_class():
    for cls in (BadInputError, NoCaptionsError, BlockedError, IpBlockedError, LlmFailedError):
        assert issubclass(cls, YtsumError)


def test_fetch_transcript_maps_real_exception(monkeypatch):
    """The whole fetch path, not just the translator, maps a blocked request."""

    class FakeApi:
        def list(self, _video_id):
            raise yta.RequestBlocked("id")

    monkeypatch.setattr(yta, "YouTubeTranscriptApi", FakeApi)
    with pytest.raises(BlockedError):
        fetch_transcript("dQw4w9WgXcQ")
