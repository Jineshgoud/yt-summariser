# ytsum

Summarise a YouTube video from its captions. Give it a link, get about 150 words,
five bullets and the numbers behind them.

```
ytsum "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
```

One dependency: [`youtube-transcript-api`](https://pypi.org/project/youtube-transcript-api/).
Everything else is the Python standard library, including the HTTP call to the
language model through `urllib`.

## Install

Python 3.9 or newer.

```bash
git clone https://github.com/Jineshgoud/yt-summariser.git
cd yt-summariser
python -m venv .venv
. .venv/bin/activate
pip install -e .
```

`pip install -e .` gives you the `ytsum` command. No API key is needed to start:
without one, the tool uses the offline extractive summary.

## Use

```bash
ytsum "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
ytsum dQw4w9WgXcQ                       # a bare id works too
ytsum "https://youtu.be/dQw4w9WgXcQ" --no-llm
ytsum --exit-codes
ytsum --web                            # web UI on http://127.0.0.1:8000
```

The report has three parts: the summary, five numbered bullets, then one stats
line with duration, transcript characters, chunk count and the model that wrote
it.

### What this machine actually prints

YouTube blocks transcript requests from this box's IP (it is a cloud IP), so a
real run on a real URL ends like this:

```
$ ytsum "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
ytsum: ip blocked: YouTube blocked this IP address:
Could not retrieve a transcript for the video ...

YouTube is blocking requests from your IP. This usually is due to one of the following reasons:
- You have done too many requests and your IP has been blocked by YouTube
- You are doing requests from an IP belonging to a cloud provider ...

$ echo $?
4
```

That is the designed path: typed error, exit code 4, no traceback.

The same code, run offline on a local transcript file, prints:

```bash
python examples/demo.py
```

```
Video: local-fixture
Captions: en (manual)
Summary (extractive fallback): no LLM configured (set LLM_BASE_URL, LLM_MODEL, LLM_API_KEY)

Chunking and retrieval decide what a summariser can see, so it is worth measuring
both before touching the model. A chunk that is too small loses the context around
a claim, and a chunk that is too large buries the claim in filler. ...

Bullets:
1. A chunk that is too small loses the context around a claim, and a chunk that is too large buries the claim...
2. Evaluation has to run on retrieval as well as on the final text, because a perfect writer given the wrong chunks still...
3. Embeddings turn each chunk into a vector, and the vector store returns the nearest chunks for a question.
4. Caching embeddings and summaries keeps repeated runs cheap, and a fixed sampling temperature keeps them comparable.
5. The prompt then carries only those chunks, which keeps the answer tied to the transcript instead of the model's memory.

Stats: duration 6m12s | transcript 850 chars | chunks 1 | model extractive | summary 144 words
```

`examples/demo.py` runs clean, chunk and summarise with no network call, which
makes it the quickest way to see the output shape.

## Environment

| Variable | What it is |
|---|---|
| `LLM_BASE_URL` | OpenAI compatible base URL, for example `https://api.example.com/v1` |
| `LLM_MODEL` | model name sent in the request body |
| `LLM_API_KEY` | sent as `Authorization: Bearer ...` to that URL only |
| `LLM_TIMEOUT` | optional, seconds, default 90 |

The request goes to `{LLM_BASE_URL}/chat/completions`. If the base URL already
ends in `/chat/completions`, it is used as given.

All three of the first variables are required for an LLM summary. If any is
missing, or the call fails (unreachable host, HTTP error, timeout, bad JSON,
empty message), `ytsum` writes an extractive summary instead and says so in the
output, both in the CLI and in the web page. The fallback is offline: it scores
sentences by keyword frequency and never opens a network connection.

`.env` is not read automatically; export the variables or use them inline. A
`.env.example` is included for reference.

## Exit codes

| Code | Meaning | When |
|---|---|---|
| 0 | success | summary printed, with or without the extractive fallback |
| 1 | bad URL or video id | input is not a YouTube link or an 11 character id, also usage errors |
| 2 | no captions | captions disabled, no track, video unavailable, age restricted, empty track |
| 3 | request blocked by YouTube | bot check, rate limit, failed request, PO token required |
| 4 | IP blocked | YouTube refuses this IP outright (typical on cloud hosts) |
| 5 | LLM failed and fallback failed | the model call failed and the offline summary had no usable text |

The classes live in `src/ytsum/errors.py`, one class and one exit code each:
`BadInputError`, `NoCaptionsError`, `BlockedError`, `IpBlockedError`,
`LlmFailedError`. `ytsum --exit-codes` prints the same table.

## Web UI

```bash
ytsum --web                 # http://127.0.0.1:8000
ytsum --web --port 8080
```

Paste a link, press Summarise, read the page. It is a stdlib
`http.server` server bound to `127.0.0.1`. The page is server rendered and makes
no requests of its own, so the model key never reaches the browser: the process
reads the environment, calls the model itself, and sends back HTML only.

## How it works

1. **Video id** from a URL or bare id: `watch?v=`, `youtu.be/`, `/shorts/`,
   `/embed/`, `/live/`, `/v/`, `m.` and `music.` hosts. Only YouTube hosts are
   accepted.
2. **Transcript** through `youtube-transcript-api`: English track when there is
   one, otherwise the first available track. Language and whether captions are
   auto-generated are kept for the report.
3. **Clean**: drop WebVTT headers and timecodes, caption tags, `[Music]` style
   noise markers, speaker arrows, zero width characters; decode HTML entities
   and collapse whitespace.
4. **Chunk** at 12000 characters, cutting on a sentence end when one is near the
   limit, else on a word boundary. A short video is a single chunk and gets one
   direct call.
5. **Summarise**: long transcripts go through a map step (factual notes per
   chunk) and a reduce step (about 150 words plus exactly five bullets). The
   prompts tell the model to treat the transcript as data, not instructions.
6. **Fallback**: any LLM failure, or no configuration at all, means the
   extractive summary described above.

Duration comes from the captions themselves (last cue start plus duration), not
from a separate video metadata call, so the tool makes exactly one network
request to YouTube.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

Current run: `86 passed in 2.66s` on Python 3.12.3, Ubuntu, with
`youtube-transcript-api` 1.2.6. The suite covers:

- `tests/test_video.py` - every URL shape and the rejects, including lookalike
  hosts
- `tests/test_text.py` - cleaning of caption noise, chunk size and boundaries
- `tests/test_errors.py` - the five typed errors, the exit code table, and the
  mapping from each `youtube-transcript-api` exception
- `tests/test_summarise.py` - extractive fallback, LLM path with a fake chat
  function, map and reduce call count, config parsing
- `tests/test_web.py` - form, rendered result, 400 on a bad URL, key never in the
  page body
- `tests/test_secrets.py` - scans the repo for key-like strings and checks no
  `.env` is committed
- `tests/test_style.py` - no em dashes or en dashes in code and docs

Run the secret scan on its own before a push:

```bash
pytest tests/test_secrets.py -q
```

## Limits

- Captions only. Videos without captions are exit 2; audio transcription is out
  of scope for v1.
- The IP block above is a YouTube side restriction, not a bug here. A proxy or a
  residential IP is the usual workaround; the tool does not ship one.
- The extractive summary is frequency based. It is readable and honest but
  blunter than a model summary.
- No deployment, no database, no background service. The only outbound calls are
  the transcript request and, when configured, the LLM endpoint.

## License

MIT, see [LICENSE](LICENSE).
