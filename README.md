# ytsum

Summarise a YouTube video from its captions: pass a link, get about 150 words,
five bullets, and the stats behind them.

```
ytsum "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
```

One Python dependency: [`youtube-transcript-api`](https://pypi.org/project/youtube-transcript-api/).
Captions fall back to [Piped](https://github.com/TeamPiped/Piped) when YouTube
blocks that library, so a live summary can work without a proxy or any key.
Everything else uses the Python standard library, including the HTTP calls
through `urllib` and the TTML and WebVTT parsing.

## Install

Python 3.9 or newer. Tested on 3.12.3.

```bash
git clone https://github.com/Jineshgoud/yt-summariser.git
cd yt-summariser
python -m venv .venv
. .venv/bin/activate
pip install -e .
```

`pip install -e .` installs the `ytsum` command. No API key is needed to start:
without one, `ytsum` falls back to the offline extractive summary.

## Use

```bash
ytsum "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
ytsum dQw4w9WgXcQ                       # a bare id works too
ytsum "https://youtu.be/dQw4w9WgXcQ" --no-llm
ytsum --exit-codes
ytsum --web                            # web UI on http://127.0.0.1:8000
```

The report has three parts: the summary, five numbered bullets, and a stats line
showing duration, transcript character count, chunk count, and the model used.

## Backends

`ytsum` tries two transcript backends, in this order:

1. **youtube-transcript-api**, the original path. It needs no key and returns
   the caption track plus its language and whether YouTube generated it.
2. **Piped**, a public YouTube front end. `ytsum` calls
   `GET https://<instance>/streams/<video_id>`, picks the best subtitle track
   (`en`, then `en-*`, then the first one), downloads its caption URL, and
   parses TTML or WebVTT. Piped is reached with `urllib` and parsed with
   `xml.etree`, so it adds no Python dependency and needs no proxy or key.

The first backend to return captions wins. The backend that answered is named
in the stats line, for example `backend piped:api.piped.private.coffee`.
If both fail, the primary error is kept, so the documented exit codes do not
change: no captions is 2, a blocked request is 3, an IP block is 4.

Public Piped instances are run by volunteers and die all the time. They also
come back, change hostnames, or block YouTube's watch page themselves. That is
why the list is configurable instead of hard-coded:

```bash
export YTSUM_PIPED_INSTANCES="api.piped.private.coffee,pipedapi.example.org"
```

Entries are tried in order, each with an 8 second timeout per request. A bare
host gets `https://`. The default is `api.piped.private.coffee`.

### Live run on this machine

YouTube still blocks the transcript request from this box's IP. On 2026-12-15
the run below went through Piped instead. The instance that answered was
`api.piped.private.coffee`. No proxy and no API key were used, and `--no-llm`
kept the summary local and extractive.

```
$ ytsum "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --no-llm
Video: dQw4w9WgXcQ
Captions: en (manual)
Summary (extractive fallback): no LLM configured (set LLM_BASE_URL, LLM_MODEL, LLM_API_KEY)

[♪♪♪] ♪ We're no strangers to love ♪ ♪ You know the rules and so do I ♪ ♪ A full commitment's what I'm thinking of ♪ ♪ You wouldn't get this from any other guy ♪ ♪ I just wanna tell you how I'm feeling ♪ ♪ Gotta make you understand ♪ ♪ Never gonna give you up ♪ ♪ Never gonna let you down ♪ ♪ Never gonna run around and desert you ♪ ♪ Never gonna make you cry ♪ ♪ Never gonna say goodbye ♪ ♪ Never gonna tell a lie and hurt you ♪ ♪ We've known each other for so long ♪ ♪ Your heart's been aching but you're too shy to say it ♪ ♪ Inside we both know what's been going ♪ ♪ We know the game and we're gonna play it ♪ ♪ And if you ask me how I'm feeling ♪ ♪ Don't tell me you're too blind to see ♪ ♪ Never gonna give you up ♪ ♪ Never gonna let you down ♪...

Bullets:
1. [♪♪♪] ♪ We're no strangers to love ♪ ♪ You know the rules and so do I ♪ ♪ A full commitment's...
2. never appears 40 times in the transcript
3. give appears 14 times in the transcript
4. tell appears 9 times in the transcript
5. make appears 8 times in the transcript

Stats: duration 3m31s | transcript 2,089 chars | chunks 1 | model extractive | summary 175 words | backend piped:api.piped.private.coffee
```

The offline extractive summary is blunt on a song with repeating lyrics. The
same transcript with an LLM configured goes through the unchanged map and
reduce path; only the caption fetch changed.

If every Piped instance is unreachable too, the primary error is printed
unchanged and the documented exit code survives:

```
$ YTSUM_PIPED_INSTANCES=unreachable.invalid ytsum "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --no-llm
ytsum: ip blocked: YouTube blocked this IP address: ...
$ echo $?
4
```

Run offline on a local transcript file, the same pipeline prints:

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

`examples/demo.py` cleans, chunks, and summarises a local fixture without any
network call, making it the quickest way to see the output shape.

## Environment

| Variable | What it is |
|---|---|
| `LLM_BASE_URL` | OpenAI-compatible base URL, for example `https://api.example.com/v1` |
| `LLM_MODEL` | model name sent in the request body |
| `LLM_API_KEY` | sent as `Authorization: Bearer ...` to that URL only |
| `LLM_TIMEOUT` | optional, seconds, default 90 |
| `YTSUM_PIPED_INSTANCES` | comma separated Piped API hosts, tried in order; default `api.piped.private.coffee` |

`YTSUM_PIPED_INSTANCES` only affects the fallback backend. An entry can be a
bare host or a full `https://` URL. Each instance gets an 8 second timeout per
request, so one dead host does not stall the run.

Requests go to `{LLM_BASE_URL}/chat/completions`, or to `LLM_BASE_URL` as given
if it already ends in `/chat/completions`.

All three of the first variables are required for an LLM summary. If any is
missing, or if the call fails (unreachable host, HTTP error, timeout, bad JSON,
empty message), `ytsum` writes an extractive summary instead and notes the
fallback in both the CLI and web output. The fallback runs offline: it scores
sentences by keyword frequency and never opens a network connection.

`.env` is not read automatically; export the variables or pass them inline. See
`.env.example` for reference.

## Exit codes

| Code | Meaning | When |
|---|---|---|
| 0 | success | summary printed, with or without the extractive fallback |
| 1 | bad URL or video id | input is not a YouTube link or an 11 character id, also usage errors |
| 2 | no captions | captions disabled, no track, video unavailable, age restricted, empty track, also when Piped finds no usable track |
| 3 | request blocked by YouTube | bot check, rate limit, failed request, PO token required, all Piped instances unreachable |
| 4 | IP blocked | YouTube refuses this IP outright (typical on cloud hosts), with no Piped rescue |
| 5 | LLM failed and fallback failed | the model call failed and the offline summary had no usable text |

The error classes live in `src/ytsum/errors.py`, one class per exit code:
`BadInputError`, `NoCaptionsError`, `BlockedError`, `IpBlockedError`,
`LlmFailedError`. Running `ytsum --exit-codes` prints the same table.

## Web UI

```bash
ytsum --web                 # http://127.0.0.1:8000
ytsum --web --port 8080
```

Paste a link, press Summarise, and read the result. It uses a stdlib
`http.server` instance bound to `127.0.0.1`. Pages are server-rendered and make
no requests of their own, so the model key never reaches the browser: the
process reads the environment, calls the model directly, and returns HTML only.

## How it works

1. **Video id** from a URL or bare id: `watch?v=`, `youtu.be/`, `/shorts/`,
   `/embed/`, `/live/`, `/v/`, `m.`, and `music.` hosts. Only YouTube hosts are
   accepted.
2. **Transcript** via `youtube-transcript-api` first: it fetches the English
   track when available, otherwise the first available track, keeping the
   language and whether captions are auto-generated for the report. If that
   backend fails, Piped is tried with the configured instance list, its best
   subtitle track is chosen, and the TTML or WebVTT document is parsed into the
   same snippet shape. The backend that answered is shown in the stats line.
3. **Clean**: strips WebVTT headers and timecodes, caption tags, `[Music]`-style
   noise markers, speaker arrows, and zero-width characters; decodes HTML
   entities and collapses whitespace.
4. **Chunk** at 12000 characters, splitting on a sentence boundary near the
   limit when possible, or on a word boundary otherwise. A short video fits in a
   single chunk and takes one direct call.
5. **Summarise**: long transcripts run through a map step (factual notes per
   chunk) and a reduce step (about 150 words plus exactly five bullets). The
   prompts tell the model to treat the transcript as data, not instructions.
6. **Fallback**: any LLM failure, or missing configuration, triggers the
   extractive summary described above.

Duration is calculated from the captions themselves (last cue start plus
duration), not from a separate video metadata call. On the primary path that
means a single network request to YouTube; the Piped fallback makes one request
for the stream metadata and one for the caption document.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

Current run: `106 passed in 2.87s` on Python 3.12.3, Ubuntu, with
`youtube-transcript-api` 1.2.6. The suite covers:

- `tests/test_video.py` - every URL shape and the rejects, including lookalike
  hosts
- `tests/test_text.py` - caption noise cleaning, chunk size, and boundaries
- `tests/test_errors.py` - the five typed errors, the exit code table, and the
  mapping from each `youtube-transcript-api` exception
- `tests/test_piped.py` - mocked Piped JSON, TTML and WebVTT, subtitle choice,
  instance order, timeouts, malformed XML, and an empty subtitle list
- `tests/test_backends.py` - youtube-transcript-api is tried first, Piped is
  skipped on success, and the primary typed error survives when both fail
- `tests/test_summarise.py` - extractive fallback, LLM path with a fake chat
  function, map and reduce call counts, and config parsing
- `tests/test_web.py` - form, rendered result, 400 on a bad URL, and key never
  in the page body
- `tests/test_secrets.py` - scans the repo for key-like strings and checks no
  `.env` is committed
- `tests/test_style.py` - no em dashes or en dashes in code and docs

Run the secret scan on its own before a push:

```bash
pytest tests/test_secrets.py -q
```

## Limits

- Captions only. Videos without captions exit with code 2; audio transcription
  is out of scope for v1.
- YouTube-side IP blocks are not a bug here. The Piped fallback covers the
  common case without a proxy, but public instances are volunteers: they can be
  down, slow, or blocked by YouTube too. If both backends fail, the primary
  typed error and exit code are kept. A proxy or residential IP is still the
  last resort; `ytsum` does not ship one.
- The extractive summary is frequency-based. It is readable and honest, though
  blunter than a model summary, and very blunt on repeated lyrics.
- No deployment setup, no database, and no background service. The outbound
  calls are the transcript requests (YouTube, then Piped when needed) and, when
  configured, the LLM endpoint.

## License

MIT; see [LICENSE](LICENSE).
