"""Cleaning and chunking."""

from __future__ import annotations

import pytest

from ytsum.text import CHUNK_SIZE, chunk_text, clean_text, split_sentences, word_count


def test_clean_removes_noise_markers():
    raw = "[Music] hello there [Applause] and welcome (inaudible)"
    assert clean_text(raw) == "hello there and welcome"


def test_clean_strips_caption_tags_and_entities():
    raw = "<c.colorE5E5E5>Tom &amp; Jerry</c> say&#39; hi"
    assert clean_text(raw) == "Tom & Jerry say' hi"


def test_clean_strips_webvtt_headers_and_timecodes():
    raw = (
        "WEBVTT\nKind: captions\nLanguage: en\n\n"
        "00:00:01.000 --> 00:00:03.000\nfirst line\n\n"
        "00:00:03.000 --> 00:00:05.000\nsecond line\n"
    )
    assert clean_text(raw) == "first line second line"


def test_clean_drops_speaker_arrows_and_blank_runs():
    raw = ">> ALICE:  so\n\n\n>> BOB:   yes"
    assert clean_text(raw) == "ALICE: so BOB: yes"


def test_clean_collapses_whitespace_and_zero_width():
    assert clean_text("a \u200b  b\n\tc") == "a b c"


def test_clean_empty():
    assert clean_text("") == ""
    assert clean_text(None) == ""


def test_chunk_default_size_is_12k():
    assert CHUNK_SIZE == 12000


def test_chunks_never_exceed_size(long_text):
    chunks = chunk_text(long_text, 500)
    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)


def test_chunks_cover_all_words(long_text):
    chunks = chunk_text(long_text, 500)
    assert word_count(" ".join(chunks)) == word_count(long_text)


def test_chunk_splits_on_sentence_boundary():
    text = ("First sentence here. " * 30).strip()
    chunks = chunk_text(text, 400)
    assert len(chunks) > 1
    assert all(c.rstrip().endswith(".") for c in chunks[:-1])


def test_chunk_short_text_is_single_chunk():
    assert chunk_text("one short line", 12000) == ["one short line"]


def test_chunk_empty_text():
    assert chunk_text("", 12000) == []
    assert chunk_text("   ", 12000) == []


def test_chunk_rejects_tiny_size():
    with pytest.raises(ValueError):
        chunk_text("abc", 10)


def test_split_sentences():
    parts = split_sentences("One thing. Another thing! A third? Yes.")
    assert len(parts) == 4
