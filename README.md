- Trying to understand how harness for Open Claw and Hermese agent works.
- Trying to improve Research capabilities of it.
- Codes are AI assisted.
- Adding voice conversation feature
- Added model switching capabilities including Open AI, ANthropic, Gemini, Groq and Ollama Models.
## Project layout

```
Open Claw Clone/
├── app.py                  # run this: `python app.py`
├── .env                    # OLLAMA_MODEL, OLLAMA_HOST, FLASK_PORT, FLASK_DEBUG
├── requirements.txt
├── support/                # runtime data — browser profiles, downloads, voice cache/models
├── frontend/                # everything the browser loads
│   ├── templates/index.html
│   └── static/{app.js, mic.js, style.css}
└── backend/
    ├── agent/               # system prompt, Ollama config, the tool-calling loop
    ├── tools/                # the browser_action tool the agent calls
    ├── research/             # research mode's plan/search/verify/write pipeline
    ├── voice_mode/            # Kokoro text-to-speech
    ├── memory/                # the conversation history
    └── flask_app/             # the Flask app and all its routes
```

Setup: `pip install -r requirements.txt`, install a Chromium browser for Playwright (`playwright install chromium`), and have a local Ollama server running with the model from `.env` pulled. Then `python app.py` from the project root.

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

---

# Manually testing the browser tool

`backend/tools/browser_tool.py` has a small command-line tester (no AI
involved — just you typing commands like `open <url>`, `snapshot`,
`click <index>`). Because it now imports from other files under
`backend/`, run it as a module from the project root:

```bash
python -m backend.tools.browser_tool
```

(Running `python backend/tools/browser_tool.py` directly won't find the
`backend` package — the `-m` form is what makes that work.)
