"""
Routes for the live browser panel: the video, its state, and the person's input.
"""

from flask import Blueprint, Response, jsonify, request

from backend.browser import browser_input, browser_state, video_stream

browser = Blueprint("browser", __name__)


@browser.route("/browser/stream")
def stream():
    """The live picture as a motion-JPEG video. An <img> tag can play it directly."""
    headers = {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}
    return Response(video_stream(), mimetype="multipart/x-mixed-replace; boundary=frame", headers=headers)


@browser.route("/browser/state")
def state():
    """The address, window size and whether a page is open. It is cheap to ask often."""
    return jsonify(browser_state())


@browser.route("/browser/input", methods=["POST"])
def send_input():
    """A click, scroll, key press or new address from the person. Answers at once."""
    data = request.get_json(silent=True)
    if data is None:
        return jsonify({"ok": False, "error": "Expected JSON"}), 400
    return jsonify(browser_input(data))
