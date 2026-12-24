"""
The web server. It serves the chat page and wires web requests to the
agent. The routes live in the routes_*.py files next to this one.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, render_template, send_from_directory

from backend.agent import config
from backend.flask_app.routes_browser import browser
from backend.flask_app.routes_chat import chat
from backend.flask_app.routes_models import models
from backend.flask_app.routes_voice import voice

load_dotenv()

# This file is at backend/flask_app/app.py, so two folders up is the project root.
ROOT = Path(__file__).resolve().parents[2]

app = Flask(
    __name__,
    template_folder=str(ROOT / "frontend" / "templates"),
    static_folder=str(ROOT / "frontend" / "static"),
)
for part in (chat, models, browser, voice):
    app.register_blueprint(part)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/downloads/<path:filename>")
def serve_download(filename):
    """Pictures and files the agent saved."""
    return send_from_directory(config.DOWNLOADS_DIR, filename)


def main():
    # threaded=True lets the live video, the chat and the buttons all work at
    # the same time. The browser is safe with that: it runs on its own thread
    # (see backend/browser/worker.py).
    #
    # use_reloader=False is also needed: the reloader sees Playwright's files
    # change, restarts the server in the middle of a download, and the chat
    # shows "network error".
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # a ₹ in a log line must never crash a request
    port = int(os.environ.get("FLASK_PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "1").lower() not in ("0", "false")
    app.run(debug=debug, port=port, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
