"""LLM transport: one OpenAI compatible chat call over urllib.

No SDK, no requests, no retries beyond a single attempt. Every failure is
raised as :class:`ytsum.errors.LlmFailedError` so the pipeline can fall back
to the offline extractive summary.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

from .errors import LlmFailedError

DEFAULT_TIMEOUT = 90.0


@dataclass(frozen=True)
class LlmConfig:
    base_url: str
    model: str
    api_key: str
    timeout: float = DEFAULT_TIMEOUT

    @property
    def endpoint(self) -> str:
        base = self.base_url.strip().rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        return base + "/chat/completions"


def config_from_env(env=None) -> "LlmConfig | None":
    """Build a config from LLM_BASE_URL, LLM_MODEL and LLM_API_KEY.

    Returns ``None`` when any of the three is missing, which means "no LLM
    configured" and sends the pipeline straight to the extractive summary.
    """
    env = os.environ if env is None else env
    base_url = (env.get("LLM_BASE_URL") or "").strip()
    model = (env.get("LLM_MODEL") or "").strip()
    api_key = (env.get("LLM_API_KEY") or "").strip()
    if not (base_url and model and api_key):
        return None
    timeout = DEFAULT_TIMEOUT
    raw_timeout = (env.get("LLM_TIMEOUT") or "").strip()
    if raw_timeout:
        try:
            timeout = float(raw_timeout)
        except ValueError:
            timeout = DEFAULT_TIMEOUT
    return LlmConfig(base_url=base_url, model=model, api_key=api_key, timeout=timeout)


def chat(config: LlmConfig, messages, temperature: float = 0.2, max_tokens: int = 900) -> str:
    """POST a chat completion and return the assistant text."""
    body = json.dumps(
        {
            "model": config.model,
            "messages": list(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        config.endpoint,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + config.api_key,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=config.timeout) as response:
            payload = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:200] if exc.fp else ""
        raise LlmFailedError("LLM endpoint returned HTTP %s %s" % (exc.code, detail)) from exc
    except urllib.error.URLError as exc:
        raise LlmFailedError("LLM endpoint unreachable: %s" % exc.reason) from exc
    except TimeoutError as exc:
        raise LlmFailedError("LLM endpoint timed out after %ss" % config.timeout) from exc

    try:
        data = json.loads(payload)
    except ValueError as exc:
        raise LlmFailedError("LLM endpoint returned invalid JSON") from exc

    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LlmFailedError("LLM response has no choices[0].message.content") from exc

    text = (content or "").strip()
    if not text:
        raise LlmFailedError("LLM returned an empty message")
    return text
