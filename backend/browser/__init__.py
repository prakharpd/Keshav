"""
The live browser: one Chromium that the agent drives and the person can watch
and use in the chat page.

    worker.py      the one thread that owns the browser
    screencast.py  Chrome pushes a live picture; we stream it
    session.py     the open browser and the page we look at
    api.py         tools for the agent (open, click, read ...)
    ui_api.py      what the live-view panel calls
"""

from backend.browser.api import browser_action, browser_close, browser_fetch
from backend.browser.screencast import video_stream
from backend.browser.ui_api import browser_frame_event, browser_input, browser_state
