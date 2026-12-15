"""Command line entry point: ``ytsum <url>``."""

from __future__ import annotations

import argparse
import sys

from . import llm
from .backends import fetch_transcript
from .errors import YtsumError
from .format import format_duration
from .summarise import summarise_transcript
from .text import CHUNK_SIZE, word_count
from .video import extract_video_id

EXIT_ORDER = (
    ("1", "Bad URL or video id"),
    ("2", "No captions available for this video"),
    ("3", "Request blocked by YouTube"),
    ("4", "IP blocked by YouTube"),
    ("5", "LLM call failed and the offline fallback also failed"),
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ytsum",
        description="Summarise a YouTube video from its captions.",
        epilog="Exit codes: 1 bad url/id, 2 no captions, 3 blocked by youtube, "
        "4 ip blocked, 5 llm failed and fallback failed. See --exit-codes.",
    )
    parser.add_argument("url", nargs="?", help="YouTube URL or 11 character video id")
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=CHUNK_SIZE,
        help="characters per chunk sent to the model (default: %(default)s)",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="skip the LLM and use the offline extractive summary",
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="serve the web UI instead of summarising one URL",
    )
    parser.add_argument("--host", default="127.0.0.1", help="web UI host (default: %(default)s)")
    parser.add_argument("--port", type=int, default=8000, help="web UI port (default: %(default)s)")
    parser.add_argument(
        "--exit-codes",
        action="store_true",
        help="print the exit code table and exit",
    )
    return parser


def render(summary, transcript) -> str:
    """Plain text report: summary, five bullets, then the stats line."""
    lines = []
    lines.append("Video: %s" % transcript.video_id)
    lines.append(
        "Captions: %s (%s)"
        % (transcript.language, "auto-generated" if transcript.is_generated else "manual")
    )
    if summary.used_fallback:
        lines.append("Summary (extractive fallback): %s" % (summary.fallback_reason or "LLM not used"))
    else:
        lines.append("Summary (model: %s):" % summary.stats.model)
    lines.append("")
    lines.append(summary.overview)
    lines.append("")
    lines.append("Bullets:")
    for index, bullet in enumerate(summary.bullets, 1):
        lines.append("%d. %s" % (index, bullet))
    lines.append("")
    stats = (
        "Stats: duration %s | transcript %s chars | chunks %d | model %s | summary %d words"
        % (
            format_duration(summary.stats.duration_seconds),
            format(summary.stats.chars, ","),
            summary.stats.chunks,
            summary.stats.model,
            word_count(summary.overview),
        )
    )
    source = getattr(transcript, "source", "")
    if source:
        stats += " | backend %s" % source
    lines.append(stats)
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.exit_codes:
        print("Exit codes:")
        for code, text in EXIT_ORDER:
            print("  %s  %s" % (code, text))
        return 0

    if args.web:
        from .web import serve

        serve(host=args.host, port=args.port, chunk_size=args.chunk_size)
        return 0

    if not args.url:
        parser.print_usage(sys.stderr)
        print("ytsum: pass a YouTube URL or use --web", file=sys.stderr)
        return 1

    config = None if args.no_llm else llm.config_from_env()
    try:
        video_id = extract_video_id(args.url)
        transcript = fetch_transcript(video_id)
        summary = summarise_transcript(transcript, chunk_size=args.chunk_size, config=config)
    except YtsumError as exc:
        print("ytsum: %s: %s" % (exc.label, exc), file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        print("ytsum: interrupted", file=sys.stderr)
        return 1
    except Exception as exc:  # unexpected failures still get a stable message
        print("ytsum: unexpected error: %s" % exc, file=sys.stderr)
        return 1

    print(render(summary, transcript))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
