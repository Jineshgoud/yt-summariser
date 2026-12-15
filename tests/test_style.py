"""House style: plain hyphens only, no em dashes in code or docs."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUFFIXES = {".py", ".toml", ".md", ".txt", ".html", ".css", ".js", ".yml", ".yaml", ".example"}
SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", ".pytest_cache", "build", "dist"}
DASHES = {"\u2014": "em dash", "\u2013": "en dash", "\u2015": "horizontal bar"}


def _files():
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in path.parts):
            continue
        if path.suffix.lower() in SUFFIXES or path.name == "LICENSE":
            yield path


def test_no_em_or_en_dashes():
    findings = []
    for path in _files():
        text = path.read_text(encoding="utf-8", errors="replace")
        for char, label in DASHES.items():
            for number, line in enumerate(text.splitlines(), 1):
                if char in line:
                    findings.append("%s:%d %s" % (path.relative_to(ROOT), number, label))
    assert findings == [], "curly dashes found:\n" + "\n".join(findings)
