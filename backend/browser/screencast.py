"""
The live picture of the page.

Chrome pushes a new JPEG whenever the page changes (this is called a
screencast). We keep only the newest one. Any number of viewers can read it
as a video stream, and a slow viewer simply skips old pictures.
"""

import base64
import threading

QUALITY = 60
EVERY_NTH = 1  # every change. Chrome sends nothing while the page is still
BOUNDARY = b"--frame\r\n"

latest = {"jpeg": None, "count": 0, "round": 0, "cdp": None}
changed = threading.Condition()


def start_screencast(context, page):
    """Starts the live picture on this page (and stops it on the old one)."""
    stop_screencast()
    cdp = context.new_cdp_session(page)
    cdp.on("Page.screencastFrame", lambda frame: on_frame(cdp, frame))
    cdp.send(
        "Page.startScreencast",
        {"format": "jpeg", "quality": QUALITY, "maxWidth": 1920, "maxHeight": 1400, "everyNthFrame": EVERY_NTH},
    )
    latest["cdp"] = cdp


def stop_screencast():
    cdp, latest["cdp"] = latest["cdp"], None
    if cdp is None:
        return
    try:
        cdp.send("Page.stopScreencast")
        cdp.detach()
    except Exception:
        pass  # the page is already gone


def on_frame(cdp, frame):
    try:
        # Chrome sends the next picture only after we say we got this one
        cdp.send("Page.screencastFrameAck", {"sessionId": frame["sessionId"]})
    except Exception:
        return
    with changed:
        latest["jpeg"] = base64.b64decode(frame["data"])
        latest["count"] += 1
        changed.notify_all()


def forget_picture():
    """The browser closed. Ends every open video stream."""
    stop_screencast()
    with changed:
        latest["jpeg"] = None
        latest["round"] += 1
        changed.notify_all()


def video_stream():
    """Yields the live picture as a motion-JPEG stream for an <img> tag."""
    my_round, seen = latest["round"], 0
    yield BOUNDARY
    while latest["round"] == my_round:
        with changed:
            changed.wait_for(lambda: latest["count"] != seen or latest["round"] != my_round, timeout=10)
            jpeg, seen = latest["jpeg"], latest["count"]
        if jpeg and latest["round"] == my_round:
            head = b"Content-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(jpeg)
            # The boundary goes right after the picture. Chrome shows a
            # picture only when it sees the line that ends it.
            yield head + jpeg + b"\r\n" + BOUNDARY
