"""Typed errors and their exit codes.

Every failure the tool can produce maps to one class here, and every class
carries the process exit code the CLI and the web UI use. The mapping is
documented in README.md and printed by ``ytsum --exit-codes``.
"""

from __future__ import annotations

EXIT_BAD_INPUT = 1
EXIT_NO_CAPTIONS = 2
EXIT_BLOCKED = 3
EXIT_IP_BLOCKED = 4
EXIT_LLM_FAILED = 5

EXIT_CODES = {
    EXIT_BAD_INPUT: "Bad URL or video id",
    EXIT_NO_CAPTIONS: "No captions available for this video",
    EXIT_BLOCKED: "Request blocked by YouTube",
    EXIT_IP_BLOCKED: "IP blocked by YouTube",
    EXIT_LLM_FAILED: "LLM call failed and the extractive fallback also failed",
}


class YtsumError(Exception):
    """Base class for every error this tool raises on purpose."""

    exit_code = 1
    label = "error"


class BadInputError(YtsumError):
    """The URL or id could not be turned into an 11 character video id."""

    exit_code = EXIT_BAD_INPUT
    label = "bad input"


class NoCaptionsError(YtsumError):
    """The video exists but has no captions we can fetch."""

    exit_code = EXIT_NO_CAPTIONS
    label = "no captions"


class BlockedError(YtsumError):
    """YouTube refused the transcript request (bot check, rate limit)."""

    exit_code = EXIT_BLOCKED
    label = "blocked by youtube"


class IpBlockedError(YtsumError):
    """YouTube blocked the requesting IP outright."""

    exit_code = EXIT_IP_BLOCKED
    label = "ip blocked"


class LlmFailedError(YtsumError):
    """The LLM call failed and the offline extractive summary failed too."""

    exit_code = EXIT_LLM_FAILED
    label = "llm failed"


def exit_code_for(exc: BaseException) -> int:
    """Return the documented exit code for an exception."""
    if isinstance(exc, YtsumError):
        return exc.exit_code
    return EXIT_BAD_INPUT
