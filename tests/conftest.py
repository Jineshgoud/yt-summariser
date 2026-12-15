"""Shared test fixtures: a fake transcript and a fake chat function."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

SAMPLE_TEXT = (
    "Welcome back to the channel. Today we are looking at how retrieval augmented "
    "generation actually works in practice. The first step is chunking the documents, "
    "and the chunk size matters more than most people expect. If chunks are too small "
    "you lose context, and if they are too large you dilute the signal. Next we embed "
    "each chunk with an embedding model and store the vectors in a database. At query "
    "time we embed the question, fetch the nearest chunks, and paste them into the "
    "prompt. The model then answers using that context, which cuts down on invented "
    "facts. One caveat: retrieval quality decides the answer quality, so evaluation "
    "has to happen on retrieval as well as on the final text. We close with a short "
    "demo and a look at the numbers from last week's test run."
)


class FakeTranscript:
    def __init__(self, text: str = SAMPLE_TEXT, video_id: str = "dQw4w9WgXcQ"):
        self.video_id = video_id
        self.language = "en"
        self.is_generated = True
        self._text = text

    @property
    def duration_seconds(self) -> float:
        return 754.0

    def as_text(self) -> str:
        return self._text


@pytest.fixture
def transcript():
    return FakeTranscript()


@pytest.fixture
def long_text():
    sentence = (
        "Chunking and retrieval decide the quality of a summariser, so measure both "
        "before tuning the model or the prompt. "
    )
    return sentence * 320
