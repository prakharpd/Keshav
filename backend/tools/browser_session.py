"""
One real browser session that the LLM's browser_action tool drives.

Everything here is about *driving* the browser: opening pages, waiting
for them to settle, clicking, typing, and remembering what was on the
last snapshot so "click 5" means the right thing. Reading page content
(browser_page_helpers.py) and saving downloaded files
(browser_downloads.py) live in their own files.
"""

from pathlib import Path
from urllib.parse import urlparse
import time
import random
import os

from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth

from backend.tools.browser_page_helpers import build_page_snapshot, list_links_on_page, get_links_on_page
from backend.tools.browser_downloads import download_image, download_generic_file

# This file lives at backend/tools/browser_session.py, so going up two
# folders lands on the project root no matter where the app is launched
# from — using a relative path like "./cookies" would instead depend on
# the current working directory, which breaks once this file moved.
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
COOKIE_DIR = str(_PROJECT_ROOT / "support" / "cookies")
DOWNLOAD_DIR = str(_PROJECT_ROOT / "support" / "downloads")

COOLDOWN_SECONDS = 20
HUMAN_DELAY_MIN = 1.0
HUMAN_DELAY_MAX = 2.0
DOM_READY_TIMEOUT_MS = 8000
PAGE_LOAD_TIMEOUT_MS = 25000
RETRY_DELAY_SECONDS = 5
PAGE_TEXT_LIMIT = 3000

_research_mode = False  # when True, skip the polite per-domain cooldown entirely


def set_research_mode(enabled):
    global _research_mode
    _research_mode = enabled


class BrowserSession:
    """
    Holds one browser + one page open across many actions, and
    remembers the last snapshot so "click 5" always means whatever
    was at index 5 the last time we looked at the page.
    """

    def __init__(self, headless=False, download_dir=DOWNLOAD_DIR):
        self.headless = headless
        self.download_dir = download_dir
        self.playwright = None
        self.context = None
        self.current_domain = None
        self.page = None
        self.last_snapshot = []  # list of {tag, text, element}
        self.last_visit_time = {}  # domain -> last time we opened it

    def start(self):
        self.playwright = sync_playwright().start()

    def close(self):
        if self.context:
            self.context.close()
        if self.playwright:
            self.playwright.stop()

    # --- individual actions -------------------------------------------

    def _domain_of(self, url):
        """Full host name (minus 'www.'), used for both cookie profile
        folders and cooldown bucketing. Using the full host instead of
        guessing a 2-part domain avoids unrelated sites sharing a
        profile just because they end in the same suffix, like .co.uk."""
        netloc = urlparse(url).netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        return netloc or "unknown"

    def _switch_profile(self, domain):
        if self.context is not None and domain == self.current_domain:
            return
        if self.context is not None:
            self.context.close()

        profile_dir = os.path.join(COOKIE_DIR, domain)
        os.makedirs(profile_dir, exist_ok=True)

        self.context = self.playwright.chromium.launch_persistent_context(
            profile_dir,
            headless=self.headless,
            viewport={"width": 1920, "height": 1080},
        )
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        Stealth().apply_stealth_sync(self.page)
        self.current_domain = domain
        self.last_snapshot = []  # old snapshot belonged to the previous page/context

    def _settle(self):
        """
        Wait briefly for the page to finish loading, but never hang.

        Real sites like Flipkart/Amazon keep background network traffic
        (ads, trackers, analytics) running indefinitely, so
        wait_for_load_state("networkidle") can wait forever. This waits
        for the DOM to be ready with a short timeout and moves on if it
        doesn't settle.
        """
        try:
            self.page.wait_for_load_state("domcontentloaded", timeout=DOM_READY_TIMEOUT_MS)
        except Exception:
            pass  # page is probably usable anyway — don't block the whole action on this

    def _human_delay(self):
        time.sleep(random.uniform(HUMAN_DELAY_MIN, HUMAN_DELAY_MAX))

    def _cooldown_for(self, url):
        domain = self._domain_of(url)
        if _research_mode or "duckduckgo" in domain or "bing" in domain:
            self.last_visit_time[domain] = time.time()
            return
        last_time = self.last_visit_time.get(domain)
        if last_time is not None:
            elapsed = time.time() - last_time
            wait_needed = COOLDOWN_SECONDS - elapsed
            if wait_needed > 0:
                time.sleep(wait_needed)
        self.last_visit_time[domain] = time.time()

    def open(self, url):
        domain = self._domain_of(url)
        self._cooldown_for(url)
        self._switch_profile(domain)
        for attempt in range(2):
            try:
                # wait_until="domcontentloaded" instead of the default "load":
                # "load" waits for every image and ad, which on some sites
                # (fandom, tumblr) never finishes and burns the whole timeout.
                self.page.goto(url, timeout=PAGE_LOAD_TIMEOUT_MS, wait_until="domcontentloaded")
                self._settle()

                title = self.page.title()

                # Cloudflare / bot-wall pages load fine but contain no real
                # content. Say so plainly so the model picks another source
                # instead of "reading" a challenge screen.
                low = title.lower()
                if "checking your browser" in low or "just a moment" in low:
                    return f"Blocked: {url!r} showed a bot check page ({title!r}). Try a different source."

                return f"Opened {url!r}. Page title: {title!r}"
            except Exception:
                if attempt == 0:
                    time.sleep(RETRY_DELAY_SECONDS)
                    continue
                raise

    def snapshot(self):
        """List every visible clickable or typeable thing on the page.
        The actual scanning logic lives in browser_page_helpers.py."""
        self.last_snapshot, lines = build_page_snapshot(self.page)
        return lines

    def click(self, index):
        if index >= len(self.last_snapshot):
            return f"Error: index {index} does not exist. Run snapshot first."

        self._human_delay()
        target = self.last_snapshot[index]["element"]
        label = self.last_snapshot[index]["text"]
        # 1) bring it on screen (lazy grids put elements outside the viewport)
        try:
            target.scroll_into_view_if_needed(timeout=5000)
        except Exception:
            pass

        # 2) normal click, then a JavaScript click as a backup
        try:
            target.click(timeout=8000)
        except Exception:
            # Something is covering it - usually an overlay iframe. A plain
            # click is refused, but calling .click() inside the page works.
            target.evaluate("el => el.click()")

        self._settle()
        return f"Clicked [{index}] \"{label}\". Now on: {self.page.title()!r}"

    def type_text(self, index, text):
        """Type into an input/textarea — e.g. a search box — found in the last snapshot."""
        if index >= len(self.last_snapshot):
            return f"Error: index {index} does not exist. Run snapshot first."

        self._human_delay()
        target = self.last_snapshot[index]["element"]
        label = self.last_snapshot[index]["text"]
        target.fill(text)
        return f"Typed {text!r} into [{index}] \"{label}\". Use 'press_enter' to submit if needed."

    def press_enter(self):
        """Press Enter on whatever is currently focused — usually submits a search."""
        self._human_delay()
        self.page.keyboard.press("Enter")
        self._settle()
        return f"Pressed Enter. Now on: {self.page.title()!r}"

    def download(self, index):
        """Save a link or image from the last snapshot. The actual saving
        logic (data: URLs, remote images, plain files) lives in
        browser_downloads.py — this just picks which one applies."""
        if index >= len(self.last_snapshot):
            return f"Error: index {index} does not exist. Run snapshot first."

        os.makedirs(self.download_dir, exist_ok=True)
        tag = self.last_snapshot[index]["tag"]
        if tag == "img":
            return download_image(self, index)
        return download_generic_file(self, index)

    def read_text(self):
        """Grab the visible text of the page — useful for the LLM to 'read' a result."""
        text = self.page.inner_text("body")
        return text[:PAGE_TEXT_LIMIT]  # keep it short; we don't want to flood the model

    def list_links(self, limit=60):
        """Every visible link on the page WITH its real URL — used so the
        model can quote a real link instead of guessing one. The actual
        scanning logic lives in browser_page_helpers.py."""
        return list_links_on_page(self.page, limit)

    def get_links(self):
        """Grab visible links with real URLs — used by research mode to
        find sources. The actual scanning logic lives in
        browser_page_helpers.py."""
        return get_links_on_page(self.page)
