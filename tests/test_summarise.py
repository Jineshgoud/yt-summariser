"""Extractive fallback and the LLM path, with no network anywhere."""

from __future__ import annotations

import pytest

from ytsum.errors import LlmFailedError
from ytsum.llm import LlmConfig, config_from_env
from ytsum.summarise import (
    BULLET_COUNT,
    TARGET_WORDS,
    extractive_summary,
    parse_summary,
    summarise_transcript,
)
from ytsum.text import word_count

GOOD_REPLY = (
    "SUMMARY: Retrieval augmented generation splits documents into chunks, embeds "
    "them, and pastes the nearest chunks into the prompt so the model answers from "
    "context instead of memory. The video stresses that chunk size and retrieval "
    "quality decide the final answer, and that evaluation has to cover both stages."
    "\nBULLETS:\n"
    "- Chunk size trades context against signal.\n"
    "- Embeddings are stored in a vector database.\n"
    "- Queries fetch the nearest chunks first.\n"
    "- Context in the prompt cuts invented facts.\n"
    "- Evaluate retrieval as well as the answer.\n"
)

CONFIG = LlmConfig(base_url="http://127.0.0.1:9/v1", model="test-model", api_key="test-key")


def test_extractive_summary_is_about_150_words(transcript):
    overview, bullets = extractive_summary(transcript.as_text())
    assert 60 <= word_count(overview) <= TARGET_WORDS + 30
    assert len(bullets) == BULLET_COUNT
    assert all(bullets)


def test_extractive_summary_is_deterministic(transcript):
    first = extractive_summary(transcript.as_text())
    second = extractive_summary(transcript.as_text())
    assert first == second


def test_extractive_summary_needs_text():
    with pytest.raises(LlmFailedError):
        extractive_summary("")


def test_no_llm_configured_falls_back_and_says_so(transcript):
    summary = summarise_transcript(transcript, config=None)
    assert summary.used_fallback is True
    assert "LLM_BASE_URL" in summary.fallback_reason
    assert summary.stats.model == "extractive"
    assert len(summary.bullets) == BULLET_COUNT


def test_llm_failure_falls_back_to_extractive(transcript):
    def broken_chat(*_args, **_kwargs):
        raise LlmFailedError("endpoint down")

    summary = summarise_transcript(transcript, config=CONFIG, chat_fn=broken_chat)
    assert summary.used_fallback is True
    assert "endpoint down" in summary.fallback_reason
    assert summary.stats.model == "extractive"


def test_llm_success_uses_the_model(transcript):
    def fake_chat(*_args, **_kwargs):
        return GOOD_REPLY

    summary = summarise_transcript(transcript, config=CONFIG, chat_fn=fake_chat)
    assert summary.used_fallback is False
    assert summary.stats.model == "test-model"
    assert summary.overview.startswith("Retrieval augmented generation")
    assert len(summary.bullets) == BULLET_COUNT


def test_llm_failure_and_empty_text_raises_exit_5(transcript):
    class Empty:
        video_id = "dQw4w9WgXcQ"
        language = "en"
        is_generated = True

        @property
        def duration_seconds(self):
            return 0.0

        def as_text(self):
            return "..."

    def broken_chat(*_args, **_kwargs):
        raise LlmFailedError("endpoint down")

    with pytest.raises(LlmFailedError):
        summarise_transcript(Empty(), config=CONFIG, chat_fn=broken_chat)


def test_long_transcript_is_chunked_and_reduced(long_text):
    calls = []

    def fake_chat(config, messages, **_kwargs):
        calls.append(messages[-1]["content"])
        if "notes" in messages[-1]["content"].lower():
            return "note one\nnote two"
        if "CHUNK" in messages[-1]["content"]:
            return "note from chunk"
        return GOOD_REPLY

    class Big:
        video_id = "dQw4w9WgXcQ"
        language = "en"
        is_generated = False

        @property
        def duration_seconds(self):
            return 3600.0

        def as_text(self):
            return long_text

    summary = summarise_transcript(Big(), chunk_size=12000, config=CONFIG, chat_fn=fake_chat)
    assert summary.stats.chunks > 1
    assert len(calls) == summary.stats.chunks + 1
    assert all(len(c) < 14000 for c in calls)
    assert summary.used_fallback is False


def test_config_from_env_requires_all_three():
    assert config_from_env({}) is None
    assert config_from_env({"LLM_BASE_URL": "http://x/v1"}) is None
    assert config_from_env({"LLM_BASE_URL": "http://x/v1", "LLM_MODEL": "m"}) is None
    config = config_from_env(
        {"LLM_BASE_URL": "http://x/v1", "LLM_MODEL": "m", "LLM_API_KEY": "k"}
    )
    assert config is not None
    assert config.endpoint == "http://x/v1/chat/completions"


def test_endpoint_accepts_full_path():
    config = LlmConfig(base_url="http://x/v1/chat/completions", model="m", api_key="k")
    assert config.endpoint == "http://x/v1/chat/completions"


def test_parse_summary_handles_headings_and_numbered_bullets():
    overview, bullets = parse_summary(
        "Summary: one line of prose.\nBullets:\n1. first\n2. second\n3. third\n4. fourth\n5. fifth"
    )
    assert overview == "one line of prose."
    assert bullets == ["first", "second", "third", "fourth", "fifth"]


def test_parse_summary_without_headings():
    overview, bullets = parse_summary("A paragraph of text here.\n- one\n- two")
    assert overview == "A paragraph of text here."
    assert bullets[:2] == ["one", "two"]


def test_parse_summary_empty():
    assert parse_summary("") == ("", [])
