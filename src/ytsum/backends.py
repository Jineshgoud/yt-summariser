"""Transcript backends: youtube-transcript-api first, Piped second.

The primary backend keeps the old behaviour and its typed errors. If it fails
for any reason, Piped is tried with its configurable instance list. When both
fail the primary error is re-raised, so the documented exit codes stay the
same: 2 for no captions, 3 for a blocked request and 4 for an IP block.
"""

from __future__ import annotations

from . import piped, video
from .errors import BlockedError, YtsumError


def fetch_transcript(video_id, languages=("en",), instances=None, timeout=piped.DEFAULT_TIMEOUT):
    """Fetch a transcript, falling back from YouTube to Piped."""
    primary_error = None
    try:
        return video.fetch_transcript(video_id, languages=languages)
    except YtsumError as exc:
        primary_error = exc
    except Exception as exc:  # keep the fallback available on surprises
        primary_error = BlockedError("transcript fetch failed: %s" % exc)

    try:
        return piped.fetch_transcript(video_id, instances=instances, timeout=timeout)
    except YtsumError as exc:
        piped_error = exc
    except Exception as exc:
        piped_error = BlockedError("Piped transcript fetch failed: %s" % exc)

    if primary_error is not None:
        raise primary_error
    raise piped_error
