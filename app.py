import os
import json
import requests
from flask import Flask, request, jsonify, render_template, send_from_directory, send_file

from browser_tool import browser_action
from research_tool import run_research

# Voice (Kokoro TTS) is an OPTIONAL extra. If the package or its model
# files are missing, this import fails, VOICE_ENABLED stays False, and
# every other feature carries on exactly as before. The frontend asks
# /voice/status and simply hides the speaker button when it's off.
try:
    import voice_tool
    VOICE_ENABLED = True
except Exception as _voice_err:  # noqa: F841
    voice_tool = None
    VOICE_ENABLED = False
    print(f"[voice] disabled: {_voice_err}", flush=True)

app = Flask(__name__)

# --- Setup ---------------------------------------------------
# Requires a local Ollama server with gemma4:31b-cloud pulled, and
# Playwright with Chromium installed (pip install playwright &&
# playwright install chromium). See the project README for full
# install steps.
#
# Override the model or host without editing code:
#   export OLLAMA_MODEL="gemma4:31b-cloud"
#   export OLLAMA_HOST="http://localhost:11434"
MODEL = os.environ.get("OLLAMA_MODEL", "gemma4:31b-cloud")
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
API_URL = f"{OLLAMA_HOST}/api/chat"

BASE_PROMPT = (
    "You are a friendly, helpful personal assistant running locally "
    "on the user's own computer. Keep replies concise and useful."
)

BROWSER_INSTRUCTIONS = (
    "You have a browser_action tool that controls a real web browser — "
    "use it whenever the user asks you to look something up, visit a "
    "site, click something, search, or download a file. To search on a "
    "site: snapshot the page, 'type' the query into the search box, then "
    "'press_enter'. If a login or signup popup appears, snapshot to find "
    "its close (X) button — it may show as '(icon button)' — and click "
    "it before continuing. Always snapshot right after 'open', 'click', "
    "or closing a popup, since element indexes come from the most recent "
    "snapshot. Never click Buy, Add to Cart, Place Order, or anything "
    "that spends money or submits a purchase unless the user explicitly "
    "asks you to. "
    "NEVER write a URL from memory and never guess one. A link you did "
    "not read off the page will almost always be a dead 404. If the user "
    "asks for links, call browser_action with action='links' on the "
    "results page and copy the URLs from that list character for "
    "character. If you do not have a real URL for something, say you "
    "could not get the link instead of making one up, and never label a "
    "guess as an 'estimated link'."
)

IMAGE_INSTRUCTIONS = (
    "If the user asks about a topic where a picture would help, or "
    "explicitly asks for an image, open exactly this URL with your query "
    "filled in: https://www.bing.com/images/search?q=YOUR_QUERY — do not "
    "use a plain Google search for this, image results there often fail "
    "to download. Snapshot the page, pick an image a few rows into the "
    "results (skip index 0-2, those are usually logos or icons), and "
    "click it (do not download it yet) — this opens a larger preview "
    "panel. Snapshot again, and download an image from this new snapshot "
    "instead of the one you clicked, since the preview is much higher "
    "resolution than the small grid thumbnail. If a download fails, try "
    "one or two other image indexes from the same snapshot before giving "
    "up. Downloaded images are served from /downloads/<filename> — the "
    "download tool result always ends with 'Exact filename to use in "
    "markdown: ...', copy that filename exactly, do not guess or add "
    "your own file extension. After a successful download, include the "
    "image in your reply using this markdown format: "
    "![description](/downloads/EXACT_FILENAME) so it shows up in the "
    "app, in addition to your normal text answer — never reply with only "
    "the markdown line by itself, always include at least one sentence "
    "of real text with it."
)

SYSTEM_PROMPT = " ".join([BASE_PROMPT, BROWSER_INSTRUCTIONS, IMAGE_INSTRUCTIONS])

# This list is the assistant's "memory" of the conversation.
# NOTE: it's just a plain Python list in server memory, so it resets
# whenever you restart the server, and it's shared by anyone using
# this app (fine for a personal, single-user beginner project).
conversation_history = []

# --- Tool definitions ---------------------------------------------

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "browser_action",
            "description": (
                "Control a real web browser to look things up, click "
                "things, type into search boxes, or download files. "
                "Actions: 'open' (needs url) loads a page; 'snapshot' "
                "lists every visible clickable/typeable element with "
                "an index number, including icon-only buttons like a "
                "popup's close (X) button; 'click' (needs index) clicks "
                "an element from the last snapshot; 'type' (needs index "
                "and text) types into an input box from the last "
                "snapshot — use this for search boxes; 'press_enter' "
                "submits whatever was just typed; 'download' (needs "
                "index) clicks a link or an image and saves the file; "
                "snapshot also lists images as '(image)' entries, so "
                "you can download a product photo or thumbnail the same "
                "way as a download link; 'read' returns "
                "the page's visible text; 'links' lists every visible link "
                "on the page together with its REAL url — use this whenever "
                "the user wants links, and copy the urls exactly as shown; "
                "'close' shuts the browser down. "
                "If a login/signup popup covers the page, snapshot first "
                "to find its close button (often shown as an icon "
                "button) and click it before doing anything else."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": [
                            "open",
                            "snapshot",
                            "click",
                            "type",
                            "press_enter",
                            "download",
                            "read",
                            "links",
                            "close",
                        ],
                        "description": "Which browser action to perform.",
                    },
                    "url": {
                        "type": "string",
                        "description": "The URL to open. Required only when action is 'open'.",
                    },
                    "index": {
                        "type": "integer",
                        "description": (
                            "The element index from the most recent snapshot. "
                            "Required only when action is 'click', 'type', or 'download'."
                        ),
                    },
                    "text": {
                        "type": "string",
                        "description": "The text to type. Required only when action is 'type'.",
                    },
                },
                "required": ["action"],
            },
        },
    },
]

# Map tool names to the actual Python function that runs them.
AVAILABLE_TOOLS = {
    "browser_action": browser_action,
}

MAX_TOOL_STEPS = 14  # safety limit so a confused model can't loop forever


# --- Talking to the AI model ----------------------------------

def call_ollama(messages):
    """One request to Ollama's /api/chat, with tools attached."""
    response = requests.post(
        API_URL,
        json={
            "model": MODEL,
            "messages": messages,
            "tools": TOOLS,
            "stream": False,  # get one full reply back instead of a token stream
        },
        timeout=120,  # local models + browser actions can take a while
    )
    response.raise_for_status()
    return response.json()["message"]


def ask_llm_plain(prompt: str) -> str:
    """A plain, tool-free LLM call used by research mode's planning and report writing steps."""
    response = requests.post(
        API_URL,
        json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["message"]["content"]


def ask_llm_verify(prompt: str) -> str:
    """A second LLM call used only for research mode's verify steps. Kept
    as a separate function from ask_llm_plain because it does a different
    job (judging a source, not writing prose) — but it uses the same
    model, gemma4:31b-cloud, as everything else in the app."""
    response = requests.post(
        API_URL,
        json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["message"]["content"]


def ask_assistant(user_message: str) -> str:
    """
    Send the user's message to the model and let it use tools as needed.

    This is the "agent loop":
      1. Ask the model for its next move.
      2. If it wants to call a tool, run the tool and hand back the result.
      3. Repeat until the model gives a plain text answer instead of a
         tool call, or we hit MAX_TOOL_STEPS as a safety net.
    """
    conversation_history.append({"role": "user", "content": user_message})

    # `messages` is the working list for this turn only — it can grow
    # with tool calls and tool results without cluttering the long-term
    # conversation_history, which only ever gets the final reply.
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + conversation_history

    for step in range(MAX_TOOL_STEPS):
        print(f"[agent] step {step + 1}/{MAX_TOOL_STEPS}: asking model...", flush=True)
        assistant_message = call_ollama(messages)
        messages.append(assistant_message)

        tool_calls = assistant_message.get("tool_calls")
        if not tool_calls:
            # No tool call — the model is giving its final answer.
            reply_text = assistant_message.get("content", "")
            conversation_history.append({"role": "assistant", "content": reply_text})
            return reply_text

        # The model wants to use one or more tools. Run each one and
        # feed the result back as a "tool" message so the model can
        # see what happened and decide what to do next.
        for call in tool_calls:
            fn_name = call["function"]["name"]
            fn_args = call["function"].get("arguments", {})

            # Ollama sometimes sends arguments as a JSON string instead
            # of a dict, depending on the model — handle both.
            if isinstance(fn_args, str):
                fn_args = json.loads(fn_args) if fn_args else {}

            tool_fn = AVAILABLE_TOOLS.get(fn_name)
            if tool_fn is None:
                result = f"Error: unknown tool {fn_name!r}"
            else:
                try:
                    result = tool_fn(**fn_args)
                except Exception as e:
                    result = f"Error running {fn_name}: {e}"

            messages.append({"role": "tool", "content": str(result)})

    # If we get here, the model used tools MAX_TOOL_STEPS times without
    # ever giving a final answer — stop instead of looping forever.
    fallback = "I wasn't able to finish that after several tool steps — could you rephrase or narrow the request?"
    conversation_history.append({"role": "assistant", "content": fallback})
    return fallback


# --- Routes (our tiny "Gateway") -------------------------------

@app.route("/")
def home():
    """Serve the chat webpage — our one and only 'channel'."""
    return render_template("index.html")


@app.route("/status")
def status():
    """Check whether the local Ollama server is reachable and the model is pulled.

    The frontend polls this once on load to show a real connection indicator
    instead of just assuming everything is set up correctly.
    """
    try:
        r = requests.get(f"{OLLAMA_HOST}/api/tags", timeout=5)
        r.raise_for_status()
        installed_models = [m["name"] for m in r.json().get("models", [])]
        return jsonify(
            {
                "connected": True,
                "host": OLLAMA_HOST,
                "model": MODEL,
                "model_available": MODEL in installed_models,
            }
        )
    except Exception as e:
        return jsonify(
            {
                "connected": False,
                "host": OLLAMA_HOST,
                "model": MODEL,
                "model_available": False,
                "error": str(e),
            }
        )


@app.route("/chat", methods=["POST"])
def chat():
    """Receive a message from the frontend, ask the AI, send back the reply."""
    data = request.get_json(silent=True)
    if data is None:
        print("[chat] rejected request: body was not valid JSON", flush=True)
        return jsonify({"error": "Invalid request — message was empty or not proper JSON"}), 400

    user_message = data.get("message", "").strip()
    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    try:
        reply = ask_assistant(user_message)
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/research", methods=["POST"])
def research():
    """Research mode: plan, scout, harvest, verify, synthesize."""
    data = request.get_json(silent=True)
    if data is None:
        print("[research] rejected request: body was not valid JSON", flush=True)
        return jsonify({"error": "Invalid request — topic was empty or not proper JSON"}), 400

    topic = data.get("topic", "").strip()
    if not topic:
        return jsonify({"error": "Empty topic"}), 400

    try:
        report = run_research(topic, ask_llm_plain, ask_llm_verify)
        conversation_history.append({"role": "user", "content": f"[Research mode] {topic}"})
        conversation_history.append({"role": "assistant", "content": report})
        return jsonify({"reply": report})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/downloads/<path:filename>")
def serve_download(filename):
    return send_from_directory("downloads", filename)


# --- Voice routes (optional feature, safe to fail) -----------------

@app.route("/voice/status")
def voice_status():
    """
    The frontend calls this once on load. If it says available=false the
    speaker button never appears, so a missing Kokoro install can't break
    the page.
    """
    if not VOICE_ENABLED:
        return jsonify(
            {
                "available": False,
                "reason": "voice_tool.py could not be imported",
                "voices": [],
                "default_voice": None,
            }
        )
    return jsonify(voice_tool.voice_status())


@app.route("/speak", methods=["POST"])
def speak():
    """Turn a piece of text into a .wav file and send it back to the browser."""
    if not VOICE_ENABLED:
        return jsonify({"error": "Voice is not enabled on this server."}), 503

    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"error": "Invalid request — expected JSON"}), 400

    text = (data.get("text") or "").strip()
    if not text:
        return jsonify({"error": "Nothing to speak"}), 400

    voice = data.get("voice") or voice_tool.DEFAULT_VOICE
    try:
        speed = float(data.get("speed", voice_tool.DEFAULT_SPEED))
    except (TypeError, ValueError):
        speed = voice_tool.DEFAULT_SPEED

    try:
        wav_path = voice_tool.speak_to_file(text, voice=voice, speed=speed)
    except Exception as e:
        print(f"[voice] speak failed: {type(e).__name__}: {e}", flush=True)
        return jsonify({"error": str(e)}), 500

    return send_file(wav_path, mimetype="audio/wav")


@app.route("/reset", methods=["POST"])
def reset():
    """Clear the conversation memory and start fresh."""
    conversation_history.clear()

    # Cached audio belongs to the old conversation — drop it too, so the
    # voice_cache folder doesn't grow forever. Wrapped in try/except so a
    # voice problem can never stop a reset from working.
    if VOICE_ENABLED:
        try:
            voice_tool.clear_cache()
        except Exception as e:
            print(f"[voice] cache clear failed: {e}", flush=True)

    return jsonify({"status": "ok"})


if __name__ == "__main__":
    # threaded=False is required here, not optional: Playwright's sync API
    # is bound to whatever OS thread it was started on, and Flask's dev
    # server threads requests by default. Without this, a second request
    # can land on a different thread than the one holding the browser
    # session, and every browser call after that fails with:
    #   greenlet.error: cannot switch to a different thread (which happens
    #   to have exited)
    app.run(debug=True, port=5000, threaded=False)