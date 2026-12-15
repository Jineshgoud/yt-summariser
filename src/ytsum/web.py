"""Local web UI: paste a link, read the summary.

The server binds to localhost only. The LLM key never leaves the process: the
browser gets HTML and nothing else, and the page makes no requests of its own.
"""

from __future__ import annotations

import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from . import llm
from .errors import YtsumError
from .format import format_duration
from .summarise import summarise_transcript
from .text import CHUNK_SIZE, word_count
from .video import extract_video_id, fetch_transcript

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ytsum</title>
<style>
  :root {{
    --paper: #fbfaf5;
    --ink: #17170f;
    --rule: #d8d3c2;
    --marker: #f0e29a;
    --quiet: #5d5b4d;
    --alert: #8c2f1f;
    --mono: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, monospace;
    --serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font-family: var(--serif);
    font-size: 18px;
    line-height: 1.6;
    -webkit-font-smoothing: antialiased;
  }}
  .sheet {{
    max-width: 44rem;
    margin: 0 auto;
    padding: 3.5rem 1.5rem 5rem;
  }}
  header {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 1rem;
    border-bottom: 2px solid var(--ink);
    padding-bottom: .6rem;
  }}
  .wordmark {{
    font-family: var(--mono);
    font-size: 1rem;
    letter-spacing: .08em;
    text-transform: lowercase;
  }}
  .tagline {{ font-size: .95rem; color: var(--quiet); margin: 0; text-align: right; }}
  h1 {{
    font-size: clamp(1.7rem, 4vw, 2.4rem);
    line-height: 1.15;
    font-weight: 600;
    margin: 2.2rem 0 .6rem;
    max-width: 24ch;
  }}
  .lede {{ margin: 0 0 2rem; color: var(--quiet); max-width: 46ch; }}
  form {{ display: flex; flex-wrap: wrap; gap: .6rem; margin: 0 0 2.5rem; }}
  label.sr {{
    position: absolute; width: 1px; height: 1px; overflow: hidden;
    clip: rect(0 0 0 0); white-space: nowrap;
  }}
  input[type=url], input[type=text] {{
    flex: 1 1 20rem;
    font-family: var(--mono);
    font-size: .95rem;
    color: var(--ink);
    background: #fff;
    border: 1px solid var(--rule);
    border-bottom: 3px solid var(--ink);
    padding: .7rem .8rem;
  }}
  button {{
    font-family: var(--mono);
    font-size: .95rem;
    padding: .7rem 1.2rem;
    color: var(--paper);
    background: var(--ink);
    border: 1px solid var(--ink);
    cursor: pointer;
  }}
  button:hover {{ background: #2d2d1f; }}
  input:focus-visible, button:focus-visible {{
    outline: 2px solid var(--ink);
    outline-offset: 3px;
  }}
  .cue {{ margin: 0 0 2rem; border-top: 1px solid var(--rule); }}
  .cue div {{
    display: grid;
    grid-template-columns: 7.5rem 1fr;
    gap: 1rem;
    padding: .45rem 0;
    border-bottom: 1px solid var(--rule);
  }}
  .cue dt, .cue .k {{
    font-family: var(--mono);
    font-size: .78rem;
    letter-spacing: .06em;
    color: var(--quiet);
    padding-top: .2rem;
  }}
  .cue .v {{ font-size: 1rem; overflow-wrap: anywhere; }}
  p.overview {{ margin: 0 0 2.2rem; max-width: 62ch; }}
  ol.points {{ margin: 0 0 2.2rem; padding: 0; list-style: none; counter-reset: point; }}
  ol.points li {{
    counter-increment: point;
    display: grid;
    grid-template-columns: 2.2rem 1fr;
    gap: .9rem;
    padding: .55rem 0;
    border-top: 1px solid var(--rule);
  }}
  ol.points li:last-child {{ border-bottom: 1px solid var(--rule); }}
  ol.points li::before {{
    content: counter(point) ".";
    font-family: var(--mono);
    font-size: .85rem;
    color: var(--quiet);
    padding-top: .25rem;
  }}
  .fallback {{
    background: var(--marker);
    padding: .7rem .9rem;
    font-size: .95rem;
    margin: 0 0 1.6rem;
    max-width: 56ch;
  }}
  .error {{
    border-left: 4px solid var(--alert);
    padding: .2rem 0 .2rem 1rem;
    margin: 0 0 2rem;
  }}
  .error strong {{ display: block; font-family: var(--mono); font-size: .8rem; color: var(--alert); }}
  .stats {{
    font-family: var(--mono);
    font-size: .8rem;
    color: var(--quiet);
    border-top: 2px solid var(--ink);
    padding-top: .6rem;
    display: flex;
    flex-wrap: wrap;
    gap: .4rem 1.2rem;
  }}
  footer {{ margin-top: 3rem; font-size: .82rem; color: var(--quiet); }}
  footer code {{ font-family: var(--mono); }}
  @media (max-width: 34rem) {{
    .cue div {{ grid-template-columns: 1fr; gap: .1rem; }}
  }}
  @media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; }} }}
</style>
</head>
<body>
<main class="sheet">
  <header>
    <span class="wordmark">ytsum</span>
    <p class="tagline">captions in, summary out</p>
  </header>
  {body}
  <footer>Runs locally. The model key stays on this machine and is never sent to the page.</footer>
</main>
</body>
</html>
"""

FORM_BODY = """<h1>Paste a YouTube link. Get 150 words and five bullets.</h1>
<p class="lede">The video's captions are fetched, cleaned and summarised. Long talks are split into 12000 character chunks and stitched back together.</p>
<form method="post" action="/summarise">
  <label class="sr" for="url">YouTube URL or video id</label>
  <input id="url" type="text" name="url" placeholder="https://www.youtube.com/watch?v=..." autocomplete="off" required>
  <button type="submit">Summarise</button>
</form>"""


def render_page(body: str) -> str:
    return PAGE.format(body=body)


def render_result(video_id: str, transcript, summary) -> str:
    rows = [
        ("video", video_id),
        ("captions", "%s, %s" % (transcript.language, "auto-generated" if transcript.is_generated else "manual")),
        ("model", summary.stats.model),
        ("duration", format_duration(summary.stats.duration_seconds)),
        ("chars", format(summary.stats.chars, ",")),
        ("chunks", str(summary.stats.chunks)),
    ]
    cue = "".join(
        '<div><span class="k">%s</span><span class="v">%s</span></div>' % (html.escape(k), html.escape(v))
        for k, v in rows
    )
    bullets = "".join("<li>%s</li>" % html.escape(b) for b in summary.bullets)
    fallback = ""
    if summary.used_fallback:
        fallback = '<p class="fallback">Used the offline extractive summary. %s</p>' % html.escape(
            summary.fallback_reason or "LLM not used"
        )
    body = """<h1>%s</h1>
<div class="cue">%s</div>
%s
<p class="overview">%s</p>
<ol class="points">%s</ol>
<div class="stats"><span>%d words</span><span>%d bullets</span><span>summary by %s</span></div>
<p><a href="/">Summarise another video</a></p>""" % (
        html.escape(video_id),
        cue,
        fallback,
        html.escape(summary.overview),
        bullets,
        word_count(summary.overview),
        len(summary.bullets),
        html.escape(summary.stats.model),
    )
    return render_page(body)


def render_error(exc: YtsumError) -> str:
    body = """<h1>That did not work</h1>
<div class="error"><strong>exit %d, %s</strong>%s</div>
<p><a href="/">Try another link</a></p>""" % (
        exc.exit_code,
        html.escape(exc.label),
        html.escape(str(exc)),
    )
    return render_page(body)


class Handler(BaseHTTPRequestHandler):
    server_version = "ytsum-web/1.0"
    chunk_size = CHUNK_SIZE

    def do_GET(self):  # noqa: N802 - stdlib naming
        if self.path.split("?")[0] not in {"/", "/index.html"}:
            self.send_error(404, "not found")
            return
        self._send(200, render_page(FORM_BODY))

    def do_POST(self):  # noqa: N802 - stdlib naming
        if self.path.split("?")[0] not in {"/", "/summarise"}:
            self.send_error(404, "not found")
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > 8192:
            self._send(400, render_page(FORM_BODY))
            return
        form = parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
        url = (form.get("url") or [""])[0].strip()
        if not url:
            self._send(400, render_page(FORM_BODY))
            return
        try:
            video_id = extract_video_id(url)
            transcript = fetch_transcript(video_id)
            summary = summarise_transcript(
                transcript, chunk_size=self.chunk_size, config=llm.config_from_env()
            )
        except YtsumError as exc:
            self._send(_status_for(exc), render_error(exc))
            return
        except Exception as exc:  # keep the page usable on surprises
            fallback = YtsumError("unexpected error: %s" % exc)
            self._send(500, render_error(fallback))
            return
        self._send(200, render_result(video_id, transcript, summary))

    def _send(self, status: int, body: str):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):  # quieter console, one line per request
        print("web: " + fmt % args)


def _status_for(exc: YtsumError) -> int:
    return {1: 400, 2: 422, 3: 502, 4: 403, 5: 502}.get(exc.exit_code, 500)


def make_server(host: str = "127.0.0.1", port: int = 8000, chunk_size: int = CHUNK_SIZE) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"chunk_size": chunk_size})
    return ThreadingHTTPServer((host, port), handler)


def serve(host: str = "127.0.0.1", port: int = 8000, chunk_size: int = CHUNK_SIZE) -> None:
    server = make_server(host, port, chunk_size)
    real_port = server.server_address[1]
    print("ytsum web UI on http://%s:%d" % (host, real_port))
    print("the LLM key stays in this process; the page never sees it")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("")
        print("stopped")
    finally:
        server.server_close()
