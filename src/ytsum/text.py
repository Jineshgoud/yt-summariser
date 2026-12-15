"""Text handling: clean the captions, split into chunks.

Everything here is pure stdlib and works on plain strings so it can be
tested without a network.
"""

from __future__ import annotations

import html
import re

CHUNK_SIZE = 12000

TAG_RE = re.compile(r"<[^>]{1,80}>")
BRACKET_RE = re.compile(r"[\[\(]\s*(?:music|applause|laughter|silence|inaudible|noise|sound effect)[^\]\)]*[\]\)]", re.I)
SPEAKER_RE = re.compile(r"^>>\s*")
TIMECODE_RE = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3}\s*-->")
VTT_HEADER_RE = re.compile(r"^(?:WEBVTT|Kind:|Language:)", re.I)
SPACE_RE = re.compile(r"\s+")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")


def clean_text(raw: str) -> str:
    """Normalise a transcript body into readable prose.

    Removes WebVTT headers and timecodes, caption tags, noise markers like
    ``[Music]``, speaker arrows and extra whitespace, and decodes HTML
    entities.
    """
    if not raw:
        return ""
    text = raw.replace("\ufeff", " ")
    text = html.unescape(text)
    text = TAG_RE.sub(" ", text)
    text = BRACKET_RE.sub(" ", text)
    text = text.replace("&nbsp;", " ").replace("\u200b", " ")
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line or VTT_HEADER_RE.match(line) or TIMECODE_RE.match(line):
            continue
        line = SPEAKER_RE.sub("", line)
        line = line.strip()
        if line:
            lines.append(line)
    text = " ".join(lines)
    text = SPACE_RE.sub(" ", text).strip()
    return text


def split_sentences(text: str):
    """Split cleaned prose into sentences, keeping terminal punctuation."""
    if not text:
        return []
    parts = SENTENCE_RE.split(text)
    return [p.strip() for p in parts if p.strip()]


def chunk_text(text: str, size: int = CHUNK_SIZE):
    """Split text into chunks of at most ``size`` characters.

    Cuts on a sentence or word boundary when one is close to the limit so a
    chunk rarely starts mid-sentence. Never returns an empty chunk.
    """
    if size < 200:
        raise ValueError("chunk size must be at least 200 characters")
    text = (text or "").strip()
    if not text:
        return []

    chunks = []
    remaining = text
    while len(remaining) > size:
        window = remaining[:size]
        cut = _best_cut(window)
        chunks.append(remaining[:cut].strip())
        remaining = remaining[cut:].lstrip()
    if remaining:
        chunks.append(remaining)
    return [c for c in chunks if c]


def _best_cut(window: str) -> int:
    """Pick a cut point in ``window``: sentence end, else word, else hard cut."""
    for stop in (". ", "? ", "! ", "; "):
        idx = window.rfind(stop)
        if idx >= int(len(window) * 0.55):
            return idx + len(stop)
    idx = window.rfind(" ")
    if idx >= int(len(window) * 0.55):
        return idx + 1
    return len(window)


def words(text: str):
    """Lowercase word tokens, letters and digits only."""
    return re.findall(r"[a-z0-9']+", (text or "").lower())


def word_count(text: str) -> int:
    return len((text or "").split())
