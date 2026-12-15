"""Secret scan: nothing in the package, tests or docs looks like a key.

This is the same check to run before every push:
    pytest tests/test_secrets.py -q
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".py", ".toml", ".md", ".cfg", ".ini", ".txt", ".yml", ".yaml", ".html", ".js", ".css", ".example"}
SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "dist", "build", ".pytest_cache", "*.egg-info"}

PATTERNS = {
    "openai style key": re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"),
    "anthropic key": re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{10,}"),
    "github classic token": re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    "github fine grained token": re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    "github oauth token": re.compile(r"\bgho_[A-Za-z0-9]{20,}"),
    "aws access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"),
    "google api key": re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
    "private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "bearer literal": re.compile(r"Bearer\s+[A-Za-z0-9._\-]{20,}"),
    "hardcoded key assignment": re.compile(
        r"(?i)(api_key|apikey|secret|token|password)\s*=\s*['\"][A-Za-z0-9._\-]{16,}['\"]"
    ),
}


def _files():
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in path.parts):
            continue
        if path.suffix.lower() in TEXT_SUFFIXES or path.name in {"LICENSE"}:
            yield path


def test_no_key_like_strings_anywhere():
    findings = []
    for path in _files():
        text = path.read_text(encoding="utf-8", errors="replace")
        for label, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                findings.append("%s: %s -> %s" % (path.relative_to(ROOT), label, match.group(0)[:40]))
    assert findings == [], "key-like strings found:\n" + "\n".join(findings)


def test_no_env_file_is_committed():
    assert not (ROOT / ".env").exists()
    names = {p.name for p in ROOT.iterdir()}
    assert ".env" not in names


def test_gitignore_covers_env():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
    assert "__pycache__" in gitignore
