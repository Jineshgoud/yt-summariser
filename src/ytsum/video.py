"""Video id extraction and transcript fetching.

URL parsing is pure stdlib and has no network access. The transcript fetch
wraps ``youtube-transcript-api`` and translates its exceptions into the
typed errors in :mod:`ytsum.errors`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

from .errors import BadInputError, BlockedError, IpBlockedError, NoCaptionsError

ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
PATH_PREFIX_RE = re.compile(r"^/(?:shorts|embed|live|v)/([A-Za-z0-9_-]{11})(?:[/?#]|$)")
WATCH_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
SHORT_HOSTS = {"youtu.be", "www.youtu.be"}


def extract_video_id(value: str) -> str:
    """Return the 11 character video id from a URL or a bare id.

    Accepts watch URLs, youtu.be short links, shorts/embed/live/v paths and a
    raw id. Raises :class:`BadInputError` for anything else.
    """
    text = (value or "").strip()
    if not text:
        raise BadInputError("empty input: pass a YouTube URL or an 11 character id")

    if ID_RE.match(text):
        return text

    if "://" not in text:
        text = "https://" + text

    parsed = urlparse(text)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"}:
        raise BadInputError("not an http(s) URL: %s" % value)

    if host in SHORT_HOSTS:
        candidate = parsed.path.lstrip("/").split("/")[0]
        if ID_RE.match(candidate):
            return candidate
        raise BadInputError("no video id in short link: %s" % value)

    if host not in WATCH_HOSTS and not host.endswith(".youtube.com"):
        raise BadInputError("not a YouTube host: %s" % (host or value))

    if parsed.path in {"/watch", "/watch/"}:
        ids = parse_qs(parsed.query).get("v") or []
        if ids and ID_RE.match(ids[0]):
            return ids[0]
        raise BadInputError("watch URL without a valid v= id: %s" % value)

    match = PATH_PREFIX_RE.match(parsed.path)
    if match:
        return match.group(1)

    raise BadInputError("could not find a video id in: %s" % value)


@dataclass(frozen=True)
class Snippet:
    text: str
    start: float
    duration: float


@dataclass(frozen=True)
class Transcript:
    video_id: str
    language: str
    is_generated: bool
    snippets: tuple[Snippet, ...]
    source: str = "youtube-transcript-api"

    @property
    def duration_seconds(self) -> float:
        if not self.snippets:
            return 0.0
        last = self.snippets[-1]
        return float(last.start) + float(last.duration)

    def as_text(self) -> str:
        return " ".join(s.text for s in self.snippets)


def _exception_types():
    """Return the youtube-transcript-api exception namespace, or None.

    Version 1.x exports its exceptions from the package root; older releases
    kept them in ``youtube_transcript_api.exceptions``. Both are supported.
    """
    try:
        import youtube_transcript_api as yta
    except Exception:  # pragma: no cover - only when the dependency is missing
        return None
    if hasattr(yta, "CouldNotRetrieveTranscript"):
        return yta
    try:
        from youtube_transcript_api import exceptions as ex

        return ex
    except Exception:  # pragma: no cover - defensive
        return None


def _translate_error(exc: BaseException) -> "object":
    """Map a youtube-transcript-api exception to one of our typed errors."""
    ex = _exception_types()
    if ex is None:
        return BlockedError("transcript fetch failed: %s" % exc)

    name = type(exc).__name__
    ip_blocked = getattr(ex, "IpBlocked", None)
    if ip_blocked is not None and isinstance(exc, ip_blocked):
        return IpBlockedError("YouTube blocked this IP address: %s" % exc)

    blocked_names = {"RequestBlocked", "YouTubeRequestFailed", "PoTokenRequired"}
    if name in blocked_names:
        return BlockedError("YouTube blocked the transcript request: %s" % exc)

    invalid = getattr(ex, "InvalidVideoId", None)
    if invalid is not None and isinstance(exc, invalid):
        return BadInputError("video id rejected by YouTube: %s" % exc)

    no_caption_names = {
        "TranscriptsDisabled",
        "NoTranscriptFound",
        "VideoUnavailable",
        "AgeRestricted",
        "NotTranslatable",
        "TranslationLanguageNotAvailable",
    }
    if name in no_caption_names:
        return NoCaptionsError("no captions available: %s" % exc)

    if isinstance(exc, getattr(ex, "CouldNotRetrieveTranscript", Exception)):
        return BlockedError("could not retrieve transcript: %s" % exc)

    return BlockedError("transcript fetch failed: %s" % exc)


def fetch_transcript(video_id: str, languages=("en",)) -> Transcript:
    """Fetch the best available caption track for a video id."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise BadInputError(
            "youtube-transcript-api is not installed: %s" % exc
        ) from exc

    api = YouTubeTranscriptApi()
    try:
        listing = api.list(video_id)
        transcript = None
        try:
            transcript = listing.find_transcript(list(languages))
        except Exception:
            for candidate in listing:
                transcript = candidate
                break
        if transcript is None:
            raise NoCaptionsError("no caption tracks listed for %s" % video_id)
        fetched = transcript.fetch()
    except Exception as exc:
        if isinstance(exc, NoCaptionsError):
            raise
        raise _translate_error(exc) from exc

    snippets = []
    raw = getattr(fetched, "snippets", fetched)
    for item in raw:
        if isinstance(item, dict):
            text = item.get("text", "")
            start = item.get("start", 0.0)
            duration = item.get("duration", 0.0)
        else:
            text = getattr(item, "text", "")
            start = getattr(item, "start", 0.0)
            duration = getattr(item, "duration", 0.0)
        snippets.append(Snippet(text=text, start=float(start or 0.0), duration=float(duration or 0.0)))

    if not snippets:
        raise NoCaptionsError("caption track for %s is empty" % video_id)

    return Transcript(
        video_id=video_id,
        language=getattr(transcript, "language_code", "unknown"),
        is_generated=bool(getattr(transcript, "is_generated", False)),
        snippets=tuple(snippets),
    )
