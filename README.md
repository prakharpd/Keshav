# Keshav

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Local first](https://img.shields.io/badge/Runs%20on-your%20own%20PC-6D4AFF)
![Providers](https://img.shields.io/badge/Model%20providers-12-2E7D32)

**An AI assistant for your own computer that works with almost any model, small or large.**

Ask for something in plain words. Keshav can search the web, use websites, do research, work on
your files and speak its answers. You can watch each step in your browser.

## Why it exists

Most AI agents need a large model. With a small one they pick the wrong tool, lose track or make
things up. Keshav is built so that a 1.7B model on a basic laptop can still do useful work, and a
large model gets more freedom.

## How it works

The model makes small choices. Normal code does the rest.

```mermaid
flowchart LR
    A[Your<br>message] --> B[Code lists<br>tools that fit]
    B --> C[Model<br>picks one]
    C --> D[Code<br>runs it]
    D -->|more to do| B
    D -->|done| E[Model writes<br>the answer]
    E --> F[Code checks<br>names and dates]
```

- **Works the same with every model.** The model fills in one small JSON object. On qwen3:1.7b
  this picked the right tool 20 out of 20 times. The model's built-in tool calling got 8 out of 20.
- **Code handles what small models get wrong**, such as sums, ages, prices and file edits.
- **You stay in control.** Keshav asks before it replaces a file, runs a command that could change
  something, or clicks a button like Buy or Send.

## What you can ask

| You say | What happens |
|---|---|
| `who won the last fifa world cup` | Searches the web and shows its sources |
| `open wikipedia, search alan turing and tell me when he was born` | Uses the site's own search box and reads the page |
| `price of iphone 16 on amazon` | Reads live prices from the shop |
| `search the weather in Delhi and save it to delhi.txt` | Gets the forecast, then writes the file |
| `show me 2 pictures of red pandas` | Finds and shows them |
| `/research solid state batteries` | Reads 10 websites and writes a report with sources |

You can also write in Hindi, Hinglish, Spanish, French or German.

## Quick start

You need [Python 3.11](https://www.python.org/downloads/) and [Ollama](https://ollama.com).

```powershell
git clone https://github.com/prakharpd/Keshav.git
cd Keshav
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
ollama pull qwen3:1.7b
python app.py
```

Open http://localhost:5000 and say hello. All settings are optional and listed in
[.env.example](.env.example).

## Choose a model

Switch models at any time in the **Options** menu, then type `/check` to test the new one.

| Where it runs | Providers |
|---|---|
| Your computer | Ollama, LM Studio, or any server that uses the OpenAI format |
| Cloud | OpenAI, Anthropic, Gemini, Groq, OpenRouter, Hugging Face, Together, Mistral, DeepSeek |

For a 4 GB graphics card, start with `qwen3:1.7b`. API keys you paste in the page are kept in
memory only and are never saved.

## Commands

| Command | What it does |
|---|---|
| `/research <topic>` | Writes a report with sources |
| `/undo` | Takes back the last message and restores changed files |
| `/retry` | Answers the last message again |
| `/remember <fact>` | Keeps a fact for every chat |
| `/check` | Tests how well the current model picks tools |
| `/help` | Shows all commands |

## Voice

- **Speaking:** put two files from the
  [Kokoro release page](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0),
  `kokoro-v1.0.onnx` and `voices-v1.0.bin`, in `support/voice_models/`. It runs on your computer.
- **Listening:** click the microphone in Chrome or Edge. The browser sends your speech to an online
  service to turn it into text.

More in the [voice guide](docs/voice.md).

## Add your own tools

- **Skills:** add a folder with a `SKILL.md` file to `support/skills/` and call it with `/its-name`.
  See [skills/compare](skills/compare/SKILL.md) for an example.
- **MCP servers:** list them in `support/mcp.json`. They ask before they run.

```json
{"servers": {"notes": {"command": "npx", "args": ["-y", "some-mcp-server"]}}}
```

## Project layout

```
app.py          start here
backend/
  agent/        the loop, tool choices and answer checks
  llm/          connections to model providers
  tools/        one job per file
  web/          search and page reading
  research/     the research steps
  browser/      the live browser
frontend/       the chat page
tests/          no internet or model needed
```

Run the tests with `python -m unittest discover -s tests -t .`

## Good to know

- **Speed:** on a GTX 1650 laptop, a web question takes about 15 to 45 seconds with a small model.
  Research reads 10 websites, so it takes about 10 minutes.
- **Mistakes:** small models can still misread a page, so check the sources for anything important.
- **Blocked sites:** some sites, such as Zomato, cut the connection on automated browsers. Keshav
  says so in one line and looks for the answer on other sites. It does not solve "Verify you are
  human" pages: it waits for you to tick the box. The browser does still load `playwright-stealth`,
  which makes it look less automated.
- **Tested so far:** real chats ran on local models from 0.6B to 8B. Cloud providers are tested
  against a fake server only, not the live services.
