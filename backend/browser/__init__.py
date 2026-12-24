"""
The live browser: one Chromium that the agent drives and the person can watch
and use in the chat page.

    worker.py      the one thread that owns the browser
    screencast.py  Chrome pushes a live picture; we stream it
    session.py     the open browser and the page we look at
    api.py         what the tools call (open, fetch, run on the browser thread)
    elements.py    the links, buttons and boxes on a page
    ui_api.py      what the live-view panel calls
"""

from backend.browser.api import browser_close, browser_fetch, browser_open, browser_run
from backend.browser.screencast import video_stream
from backend.browser.ui_api import browser_input, browser_state, page_address, panel_state
