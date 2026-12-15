"""ytsum: summarise a YouTube video from its captions.

Public functions are re-exported here so the package can be used as a
library without knowing the module layout.
"""

from __future__ import annotations

from .errors import (
    BadInputError,
    BlockedError,
    IpBlockedError,
    LlmFailedError,
    NoCaptionsError,
    YtsumError,
)
from .backends import fetch_transcript
from .summarise import Summary, extractive_summary, parse_summary, summarise_transcript
from .text import CHUNK_SIZE, chunk_text, clean_text
from .video import extract_video_id

__version__ = "1.0.0"

__all__ = [
    "BadInputError",
    "BlockedError",
    "CHUNK_SIZE",
    "IpBlockedError",
    "LlmFailedError",
    "NoCaptionsError",
    "Summary",
    "YtsumError",
    "chunk_text",
    "clean_text",
    "extract_video_id",
    "extractive_summary",
    "fetch_transcript",
    "parse_summary",
    "summarise_transcript",
    "__version__",
]
