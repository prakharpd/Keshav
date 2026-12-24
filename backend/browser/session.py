"""
One open browser: Chromium, the page we are looking at, and what the agent
remembers about it ("click 3" means item 3 of the last snapshot).

Create and use it only on the browser thread (see worker.py).
"""

from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth

from backend.agent import config
from backend.browser.launch import launch_chromium
from backend.browser.screencast import forget_picture, start_screencast
from backend.browser.worker import nudge_this_page



def clamp_size(width, height):
    """A window size the browser can really use."""
    return {"width": max(360, min(1920, int(width))), "height": max(280, min(1400, int(height)))}


class BrowserSession:
    def __init__(self, headless, viewport):
        self.viewport = dict(viewport)
        self.items = []  # numbered things from the last snapshot
        self.seek_query = ""  # what the user is looking for, used to pick page text
        self.last_visit = {}  # site -> time of the last visit
        self.download_dir = str(config.DOWNLOADS_DIR)
        self.closing = False
        self.page = None
        self.playwright = sync_playwright().start()
        self.context = launch_chromium(self.playwright, headless, self.viewport)
        Stealth().apply_stealth_sync(self.context)
        self.context.on("page", self.use_page)  # a link that opens a new tab
        first = self.context.pages[0] if self.context.pages else self.context.new_page()
        self.use_page(first)

    def use_page(self, page):
        """Look at (and stream) this page from now on."""
        self.page = page
        self.items = []
        page.on("close", lambda: self.page_closed(page))
        page.set_viewport_size(self.viewport)
        start_screencast(self.context, page)
        nudge_this_page(page)

    def page_closed(self, page):
        if self.closing or page is not self.page:
            return
        left = [p for p in self.context.pages if not p.is_closed()]
        self.use_page(left[-1] if left else self.context.new_page())

    def wait(self, milliseconds):
        """A pause that keeps the live picture flowing (time.sleep would freeze it)."""
        self.page.wait_for_timeout(milliseconds)

    def set_viewport(self, width, height):
        size = clamp_size(width, height)
        if size != self.viewport:
            self.viewport = size
            self.page.set_viewport_size(size)

    def close(self):
        self.closing = True  # closing the last tab must not open a new one
        nudge_this_page(None)
        forget_picture()
        try:
            self.context.close()
        finally:
            self.playwright.stop()
