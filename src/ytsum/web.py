"""Local web UI: paste a link, read the summary.

The server binds to localhost only. The LLM key never leaves the process: the
browser gets HTML and nothing else, and the page makes no requests of its own.
"""

from __future__ import annotations

import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from . import llm
from .backends import fetch_transcript
from .errors import YtsumError
from .format import format_duration
from .summarise import summarise_transcript
from .text import CHUNK_SIZE, word_count
from .video import extract_video_id

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ytsum</title>
<style>
  :root {{
    --paper: #faf8f2;
    --surface: #ffffff;
    --ink: #161611;
    --rule: #d6d0be;
    --marker: #f5e68c;
    --quiet: #5a5748;
    --alert: #8c2f1f;
    --mono: ui-monospace, "SF Mono", "Cascadia Mono", Menlo, Consolas, monospace;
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
    padding: 2.75rem 1.25rem 4.5rem;
  }}
  header {{
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: .25rem 1rem;
    border-bottom: 2px solid var(--ink);
    padding-bottom: .55rem;
  }}
  .wordmark {{
    font-family: var(--mono);
    font-size: .95rem;
    font-weight: 600;
    letter-spacing: .04em;
    text-transform: lowercase;
  }}
  .tagline {{
    font-family: var(--mono);
    font-size: .8rem;
    color: var(--quiet);
    margin: 0;
    text-align: right;
  }}
  mark {{
    background: var(--marker);
    color: var(--ink);
    padding: .05em .28em;
  }}
  h1 {{
    font-size: clamp(1.65rem, 4vw, 2.3rem);
    line-height: 1.18;
    font-weight: 600;
    margin: 2.2rem 0 .75rem;
    max-width: 24ch;
  }}
  .lede {{
    margin: 0 0 2rem;
    color: var(--quiet);
    max-width: 48ch;
    font-size: 1rem;
  }}
  form {{
    display: flex;
    flex-wrap: wrap;
    gap: .6rem;
    margin: 0 0 2.5rem;
    padding-top: 1.25rem;
    border-top: 1px solid var(--rule);
  }}
  label.sr {{
    position: absolute; width: 1px; height: 1px; overflow: hidden;
    clip: rect(0 0 0 0); white-space: nowrap;
  }}
  input[type=url], input[type=text] {{
    flex: 1 1 16rem;
    min-width: 0;
    width: 100%;
    font-family: var(--mono);
    font-size: .95rem;
    color: var(--ink);
    background: var(--surface);
    border: 1px solid var(--ink);
    border-bottom-width: 3px;
    border-radius: 0;
    appearance: none;
    -webkit-appearance: none;
    padding: .72rem .85rem;
  }}
  button {{
    font-family: var(--mono);
    font-size: .95rem;
    padding: .72rem 1.35rem;
    color: var(--paper);
    background: var(--ink);
    border: 1px solid var(--ink);
    border-radius: 0;
    appearance: none;
    -webkit-appearance: none;
    cursor: pointer;
    white-space: nowrap;
  }}
  button:hover {{ background: #2d2d22; }}
  a {{
    color: var(--ink);
    text-decoration-thickness: 1px;
    text-underline-offset: .22em;
  }}
  a:hover {{ background: var(--marker); }}
  input:focus-visible, button:focus-visible, a:focus-visible {{
    outline: 2px solid var(--ink);
    outline-offset: 3px;
  }}
  .result-head {{
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: .25rem 1rem;
    margin: 1.6rem 0 .7rem;
  }}
  .result-head h1 {{
    font-family: var(--mono);
    font-size: 1.15rem;
    font-weight: 600;
    margin: 0;
    max-width: none;
    overflow-wrap: anywhere;
  }}
  .cue-note {{
    font-family: var(--mono);
    font-size: .78rem;
    color: var(--quiet);
  }}
  .cue {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1px;
    background: var(--rule);
    border-top: 1px solid var(--ink);
    border-bottom: 1px solid var(--ink);
    margin: 0 0 2rem;
  }}
  .cue div {{
    background: var(--paper);
    padding: .5rem .65rem;
    min-width: 0;
  }}
  .cue dt, .cue .k {{
    display: block;
    font-family: var(--mono);
    font-size: .72rem;
    letter-spacing: .04em;
    color: var(--quiet);
    margin-bottom: .1rem;
  }}
  .cue .v {{
    display: block;
    font-family: var(--mono);
    font-size: .86rem;
    line-height: 1.35;
    overflow-wrap: anywhere;
  }}
  .fallback {{
    border: 1px solid var(--rule);
    border-left: 3px solid var(--ink);
    padding: .55rem .85rem;
    font-size: .92rem;
    color: var(--quiet);
    margin: 0 0 1.8rem;
    max-width: 58ch;
  }}
  .summary-hero {{
    margin: 0 0 2.4rem;
    padding-bottom: 2rem;
    border-bottom: 1px solid var(--rule);
  }}
  .cue-label {{
    font-family: var(--mono);
    font-size: .8rem;
    font-weight: 600;
    letter-spacing: .04em;
    margin: 0 0 .85rem;
    color: var(--ink);
  }}
  p.overview {{
    margin: 0;
    max-width: 54ch;
    font-size: clamp(1.18rem, 2.5vw, 1.35rem);
    line-height: 1.62;
    color: var(--ink);
  }}
  .points-block {{ margin: 0 0 2.2rem; }}
  .points-block .cue-label {{
    color: var(--quiet);
    font-weight: 400;
    margin-bottom: .65rem;
  }}
  ol.points {{ margin: 0; padding: 0; list-style: none; counter-reset: point; }}
  ol.points li {{
    counter-increment: point;
    display: grid;
    grid-template-columns: 2.1rem 1fr;
    gap: .75rem;
    padding: .6rem 0;
    border-top: 1px solid var(--rule);
    font-size: 1rem;
    line-height: 1.55;
  }}
  ol.points li:last-child {{ border-bottom: 1px solid var(--rule); }}
  ol.points li::before {{
    content: counter(point) ".";
    font-family: var(--mono);
    font-size: .82rem;
    color: var(--quiet);
    padding-top: .22rem;
  }}
  .error {{
    border-left: 4px solid var(--alert);
    padding: .25rem 0 .25rem 1rem;
    margin: 0 0 2rem;
    max-width: 54ch;
  }}
  .error strong {{
    display: block;
    font-family: var(--mono);
    font-size: .8rem;
    color: var(--alert);
    margin-bottom: .35rem;
  }}
  .error p {{ margin: 0; }}
  .stats {{
    font-family: var(--mono);
    font-size: .78rem;
    color: var(--quiet);
    border-top: 2px solid var(--ink);
    border-bottom: 1px solid var(--rule);
    padding: .6rem 0;
    display: flex;
    flex-wrap: wrap;
    gap: .4rem 1.2rem;
  }}
  .action {{
    margin: 1.4rem 0 0;
    font-family: var(--mono);
    font-size: .88rem;
  }}
  footer {{
    margin-top: 3rem;
    padding-top: .75rem;
    border-top: 1px solid var(--rule);
    font-size: .82rem;
    color: var(--quiet);
  }}
  footer code {{ font-family: var(--mono); }}
  @media (max-width: 34rem) {{
    .sheet {{ padding: 1.8rem 1rem 3.5rem; }}
    .tagline {{ text-align: left; }}
    button {{ width: 100%; }}
    .cue {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    ol.points li {{ grid-template-columns: 1.65rem 1fr; gap: .55rem; }}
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
<p class="lede">Captions are fetched, cleaned, and summarised locally. Long talks are split into 12000-character chunks and stitched back together.</p>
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
    source = getattr(transcript, "source", "")
    if source:
        rows.append(("backend", source))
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
    body = """<div class="result-head"><h1>%s</h1><span class="cue-note">caption cue sheet</span></div>
<div class="cue">%s</div>
%s
<section class="summary-hero" aria-label="Summary">
  <h2 class="cue-label"><mark>summary</mark></h2>
  <p class="overview">%s</p>
</section>
<section class="points-block" aria-label="Key points">
  <h2 class="cue-label">key points</h2>
  <ol class="points">%s</ol>
</section>
<div class="stats"><span>%d words</span><span>%d bullets</span><span>summary by %s</span></div>
<p class="action"><a href="/">Summarise another video</a></p>""" % (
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
<div class="error"><strong>exit %d, %s</strong><p>%s</p></div>
<p class="action"><a href="/">Try another link</a></p>""" % (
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
