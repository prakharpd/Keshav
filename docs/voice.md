# Voice guide

Voice has two separate parts. Both are optional, and the app works fine without them.

| Part | Uses | Needs internet |
|---|---|---|
| Speaking (text to speech) | Kokoro, an 82M model that runs on the CPU | No |
| Listening (speech to text) | The speech support built into Chrome and Edge | Yes |

## Speaking

### Setup

1. `pip install -r requirements.txt` already installs the `kokoro-onnx` package.
2. Download two files from the
   [Kokoro release page](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0)
   and put them in `support/voice_models/`:

| File | Size |
|---|---|
| `kokoro-v1.0.onnx` | about 310 MB |
| `voices-v1.0.bin` | about 27 MB |

3. Restart the app. The voice switch appears in the **Options** menu.

### Use

- Turn on **Voice** to have every new reply read out loud.
- Or click the speaker button under a reply. Click again to stop.

### Voices

| Name | Voice |
|---|---|
| `af_heart` | American, female, warm (default) |
| `af_bella` | American, female, brighter |
| `am_michael` | American, male |
| `bf_emma` | British, female |
| `bm_george` | British, male |
| `hf_alpha` | Hindi, female |
| `hm_omega` | Hindi, male |

To add more, edit `VOICES` in `backend/voice_mode/voice_config.py`.

### Good to know

- The first reply takes a few seconds, because the model has to load.
- The same text is only made once. Replaying it is instant.
- Long replies are cut to about 1500 characters (`MAX_CHARS` in the same file).

## Listening

### Use

1. Open the page in Chrome or Edge on `localhost` or an `https` address.
2. Click the microphone next to **Send** and allow access when the browser asks.
3. Speak. When you stop, the message sends by itself.

If you blocked the microphone by mistake, click the icon next to the web address and allow it again.

### Hands-free mode

Turn on **Hands-free** and **Voice** in the Options menu to talk without the keyboard. The
microphone opens again after each reply. It stays closed while the assistant is speaking or
working, so it does not hear itself.

### Language

Choose it in the Options menu: `en-IN`, `en-US`, `en-GB` or `hi-IN`. To add another one, edit the
`mic-lang` list in `frontend/templates/index.html`. For example, `mr-IN` or `ta-IN`.

### Privacy

The browser sends your speech to its own online service. For Chrome, that is Google.

## Where the code is

| Part | File |
|---|---|
| Settings and voice list | `backend/voice_mode/voice_config.py` |
| Making the sound | `backend/voice_mode/voice_tool.py` |
| Cleaning text before speaking | `backend/voice_mode/text_cleaning.py` |
| Web routes | `backend/flask_app/routes_voice.py` |
| Speaker button | `frontend/static/js/voice.js` |
| Microphone | `frontend/static/mic.js` |

## Licences

`kokoro-onnx` uses the MIT licence. The Kokoro-82M model uses Apache 2.0.
