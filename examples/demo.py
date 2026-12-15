"""Run the summary pipeline offline on the sample transcript.

Useful on a machine where YouTube blocks the IP: it exercises clean, chunk,
extractive summary and the printed report without any network call.

    python examples/demo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from ytsum.cli import render  # noqa: E402
from ytsum.summarise import summarise_transcript  # noqa: E402
from ytsum.video import Transcript, Snippet  # noqa: E402


class LocalTranscript:
    """A transcript built from a text file instead of a YouTube fetch."""

    video_id = "local-fixture"
    language = "en"
    is_generated = False

    def __init__(self, text: str, seconds: float = 372.0):
        self._text = text
        self._seconds = seconds

    @property
    def duration_seconds(self) -> float:
        return self._seconds

    def as_text(self) -> str:
        return self._text


def main() -> int:
    text = (HERE / "sample_transcript.txt").read_text(encoding="utf-8")
    transcript = LocalTranscript(text)
    summary = summarise_transcript(transcript, config=None)
    print(render(summary, transcript))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
