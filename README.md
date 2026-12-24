# Keshav — a local agent harness that works with any model

A small assistant that **searches the web, reads pages, does deep research, fetches pictures,
reads shop prices, shows the weather and works on your files** — with any language model:
a tiny local one (Ollama, LM Studio) or a cloud API (OpenAI, Anthropic, Gemini, Groq,
OpenRouter, Hugging Face, Together, Mistral, DeepSeek, or any OpenAI-compatible server).

## The idea

Small models are bad at running a long, open-ended tool loop. So this harness does **not** ask
the model to drive. The code owns the workflow; the model only does small, safe jobs.

```
your message
   │
   ▼
 router  ── one short JSON call turns it into a plan of 1 to 3 jobs ───────┐
   │       ("tell me about X and show 2 pictures" = lookup + images)       │
   │                                                                      │
   ├─ chat      answer from the model's own knowledge                     │
   ├─ lookup    search → read the best pages → answer with [1][2] sources │
   ├─ research  plan questions → search → read → notes → check → report   │
   ├─ images    find and download real pictures                           │
   ├─ shop      open the store, read real prices from the page            │
   ├─ weather   real forecast from Open-Meteo (no key)                    │
   └─ agent     tool loop for files, shell, screenshots, clicking around ◄┘
```

Each job runs in turn and the answers are joined into ONE reply.

What the code (not the model) is responsible for: search results, page text, prices, file names,
weather numbers, and the **Sources list with real links**. The model only writes sentences from
the evidence it is handed, so it cannot invent a link or a price.

### How research works

Deep research follows the way a careful researcher works, in plain code that any model can run:

1. **Ask from several angles.** The model suggests questions. Code always adds a "what is the
   criticism or the limits?" question.
2. **Use different sites.** Pages are picked from different sites. Copies of Wikipedia count as one site.
3. **Skip off-topic pages.** A page must really be about the topic before it gives any note.
4. **Check weak answers.** A question answered by one site gets a second search for a second site.
5. **Show disagreement.** If two sites give different numbers for the same thing, the report says so.
6. **Honest report.** The model writes only the bottom line and the key findings. Code adds
   "✔ 3 independent sites" or "⚠ one source only" badges, the sources with a kind label
   (official, reference, news, general web), what was not found, and the method used.

### Model sizes

`backend/llm/profile.py` sorts the active model into **small / medium / large** (from the
provider and the model name, e.g. `qwen3:1.7b` → small, `llama3:8b` → medium, any cloud API →
large). The tier sets how much text is shown to the model, how many pages are read, how many
tool steps are allowed and how big a research job is. Override with `MODEL_TIER=small|medium|large`.

## Project layout

```
Open Claw Clone/
├── app.py                  # run this: `python app.py`
├── .env                    # model + provider settings
├── requirements.txt
├── support/                # browser profile, downloads, screenshots, voice cache (git-ignored)
├── frontend/               # chat UI; server-sent events: thought / tool_call / answer / ...
├── tests/                  # python -m unittest discover -s tests -t .
├── legacy/                 # the old code, kept only for reference; nothing imports it
└── backend/
    ├── llm/                # one adapter per API style (Ollama, OpenAI-compatible, Anthropic, Gemini)
    ├── web/                # search (ddgs → Bing → browser → Wikipedia), page reader, passage ranking
    ├── agent/              # core.py (DesktopAgent), router_*.py (the plan), lookup_*, research_*, react_*
    ├── browser/            # the Playwright browser: live picture (screencast), clicks, page reading
    ├── mcp/                # tools for the agent loop: files, shell, web, screen, browser
    ├── memory/             # conversation history
    ├── voice_mode/         # Kokoro text-to-speech (optional)
    └── flask_app/          # HTTP + SSE routes (routes_chat, routes_browser, ...)
```

The new code is written as one job per file, about 100 lines or less, so it is easy to read.

### The live browser panel

The picture of the page is a video. Chrome pushes a new JPEG each time the page changes
(`Page.startScreencast`), the server sends them as an MJPEG stream (`/browser/stream`), and a
plain `<img>` plays it. Clicks, scrolling and typing go back through `/browser/input`.
Fast scrolling is added up on the server so the browser gets one wheel call, not hundreds.

## Setup

```powershell
pip install -r requirements.txt
python -m playwright install chromium
ollama pull qwen3:1.7b        # or any model you like
python app.py                 # then open http://localhost:5000
```

Switch models from the **Options** menu: pick a local Ollama model, or **other provider…**,
choose the provider, type a model name if you want a non-default one, and paste an API key.
Keys stay in the server's memory only; they are never written to disk. For a custom
OpenAI-compatible server set `CUSTOM_LLM_BASE_URL` and `CUSTOM_LLM_MODEL` in `.env`.

Turn on **research mode** (Options) to force the deep-research flow for the next message.

## Honest limits

- A 1.7B model on a laptop takes about **25–40 s per lookup** and **2–3 min for deep research**.
  Most of that is reading pages.
- Small models can still misread a page or fumble multi-step questions ("how old is the winning
  captain" needs two searches). When the exact figure is not found, the answer says so instead of guessing.
- Some sites stop automated readers with a bot check ("Verify you are human") or a 403. The harness
  **never tries to get past those checks**. It skips the site, remembers it for 10 minutes, names it in the
  answer, and uses other sites. If you want that site, open it in the browser panel, tick the box
  yourself, and ask again.
- Dates are checked by code: a date or a name in an answer must stand in the pages next to what the
  sentence is about, or it is replaced by "(date not found in the pages)". For "the latest ..." questions
  code sorts the dated lines of the pages itself, because small models often pick an old row.
- The Anthropic and Gemini adapters are covered by request-shape tests but have not been run
  against the live APIs. The Ollama and OpenAI-compatible adapters were run live.
- Search uses free engines through the `ddgs` package and plain Bing. They can be rate-limited.
- Dangerous shell commands and file deletes ask for your approval first.

# Voice feature (Kokoro TTS)

This is an **add-on**. If you skip it, the app runs exactly as
it did before — the speaker button simply never appears.

## What it does

Reads the assistant's replies out loud using
[Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), an 82M-parameter
neural TTS model that runs on the CPU. No GPU, no internet, no account.

## Setup — two steps

### 1. Install the package

```bash
pip install kokoro-onnx
```

This pulls in `onnxruntime` and a bundled copy of espeak, so there is
nothing else to install on Windows.

### 2. Download the two model files

They are **not** included with pip. Put both in `support/voice_models/`:

| File | Size |
|---|---|
| `kokoro-v1.0.onnx` | ~310 MB |
| `voices-v1.0.bin` | ~27 MB |

Both come from the kokoro-onnx GitHub release page:
<https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0>

Your folder should end up looking like this:

```
Open Claw Clone/
  app.py
  backend/voice_mode/voice_tool.py
  support/voice_models/
    kokoro-v1.0.onnx
    voices-v1.0.bin
```

Restart the app. The **voice** checkbox and voice picker appear in the
top bar automatically.

## How to use it

- **voice checkbox** — when ticked, every new reply is spoken automatically.
- **voice picker** — choose the voice. Both settings are remembered.
- **🔊 button** — appears under every assistant reply. Click to hear it
  again, click again to stop.

## Voices included

| Name | Description |
|---|---|
| `af_heart` | American female, warm (default) |
| `af_bella` | American female, brighter |
| `am_michael` | American male |
| `bf_emma` | British female |
| `bm_george` | British male |
| `hf_alpha` | Hindi female |
| `hm_omega` | Hindi male |

Kokoro ships more voices than these — add them to the `VOICES` list in
`backend/voice_mode/voice_config.py` if you want them.

## How it is wired in

| Piece | Where |
|---|---|
| Model config & voice list | `backend/voice_mode/voice_config.py` |
| Text cleanup before speaking | `backend/voice_mode/text_cleaning.py` |
| Loading Kokoro + synthesis | `backend/voice_mode/voice_tool.py` |
| Server routes | `/voice/status` and `/speak` in `backend/flask_app/app.py` |
| UI controls | `frontend/templates/index.html` |
| Browser logic | the "Voice" section in `frontend/static/app.js` |
| Styling | the "voice" block at the bottom of `frontend/static/style.css` |

The import in `backend/flask_app/app.py` is inside a `try/except`. If Kokoro is missing,
`VOICE_ENABLED` becomes `False`, `/voice/status` reports why, and the
frontend hides the controls. Nothing else notices.

## Things worth knowing

- **First click is slow.** Loading the model takes a few seconds. Every
  request after that is fast.
- **Audio is cached.** The same text and voice produce the same file, so
  replaying a message is instant. `support/voice_cache/` is cleared by **reset**.
- **Long replies are trimmed.** `MAX_CHARS` in `backend/voice_mode/voice_config.py` is 1500.
  A full research report would otherwise take several minutes to read
  and would block the server the whole time.
- **Markdown is stripped before speaking.** Without this it would read
  image links out character by character. See `clean_for_speech()` in
  `backend/voice_mode/text_cleaning.py`.
- **The server is single-threaded** (`threaded=False` in `backend/flask_app/app.py`'s
  `main()`, needed for Playwright). Synthesis blocks other requests while it runs. Fine
  for one user, not for many.

## Removing it

Delete `backend/voice_mode/` and the `support/voice_models/` folder. The app keeps
working — the controls just stop appearing.

---

# Speech to text (the ears)

Separate from Kokoro, and **nothing to install**. This uses the
microphone support already built into Chrome and Edge, so it costs no
disk space and no RAM.

## Requirements

- Chrome or Edge. Firefox has no speech recognition and the mic button
  simply will not appear.
- The page must be on `localhost` or `https`. `http://127.0.0.1:5000` is
  fine — browsers treat localhost as secure.
- You must allow microphone access when the browser asks. If you block
  it by accident, click the padlock in the address bar and re-allow.

## How to use it

| Control | Where | What it does |
|---|---|---|
| 🎤 | next to Send | Click to talk. Click again to stop. |
| **hands-free** | top bar | Keeps the conversation going by itself |
| **language** | top bar | `en-IN`, `en-US`, `en-GB` or `hi-IN` |

Your words appear in the message box as you speak. When you stop
talking, the message sends by itself.

## Hands-free mode

This is the part that makes it a real conversation:

```
you speak -> it sends -> assistant replies -> Kokoro speaks it
     ^                                                |
     +------------- mic opens again -----------------+
```

Tick **hands-free** and **voice** together and you can talk without
touching the keyboard.

The microphone is deliberately kept shut while:

- the assistant is speaking (otherwise it hears itself and answers its
  own voice in a loop)
- a reply is still being worked on
- you start typing instead

## Changing the language

Pick it in the top bar — the choice is remembered. To add more options,
edit the `<select id="mic-lang">` list in `frontend/templates/index.html`. Any
BCP-47 tag Chrome supports works, for example `mr-IN` or `ta-IN`.

## Files

| Piece | Where |
|---|---|
| All the mic logic | `frontend/static/mic.js` (its own file) |
| Mic button + controls | `frontend/templates/index.html` |
| Styling | the "microphone" block in `frontend/static/style.css` |

`mic.js` loads **after** `app.js` because it calls `sendMessage()` from
it. If you reorder the script tags, the mic stops working.

## Removing it

Delete `frontend/static/mic.js` and its `<script>` tag in `index.html`. Typing
still works exactly as before.

## Things worth knowing

- **Recognition is not offline.** Chrome sends the audio to Google's
  servers. Kokoro (the speaking half) is fully local, but the listening
  half needs internet. You already need internet for the cloud model, so
  in practice this costs you nothing.
- **One sentence at a time.** `continuous = false` in `mic.js`, which
  means the browser handles the "has he stopped talking" problem for
  you. Set it to `true` for longer dictation.
- **Accents.** `en-IN` handles Indian English noticeably better than
  `en-US`. That is the default.

## Licences

- `kokoro-onnx` — MIT
- Kokoro-82M model — Apache 2.0
- Speech recognition — built into the browser, nothing to licence
