from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth
from urllib.parse import urlparse, parse_qs, unquote, urljoin, urlencode, urlunparse
import time
import random
import os
import base64
import uuid

COOKIE_DIR = "./cookies"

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

    def __init__(self, headless=False, download_dir="./downloads"):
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
        """
        List every visible clickable or typeable thing on the page.

        Includes <input>/<textarea> so search boxes are usable, shows
        icon-only buttons (no visible text) as "(icon button)" so popup
        close buttons can still be found, and skips invisible/hidden
        elements so the list isn't full of duplicate mobile-menu items.
        """
        # Look in the main page AND inside every iframe on it. Sites like
        # Bing Images open their big preview panel inside an <iframe>, and
        # without this the snapshot looks identical before and after the
        # click - so the model thinks nothing happened and starts guessing.
        elements = []
        for frame in self.page.frames:
            try:
                elements += frame.query_selector_all("a, button, input, textarea, img")
            except Exception:
                continue  # cross-origin or closed frame - just skip it
        self.last_snapshot = []

        lines = []
        for el in elements:
            try:
                if not el.is_visible():
                    continue
            except Exception:
                continue

            tag = el.evaluate("el => el.tagName.toLowerCase()")

            if tag == "input":
                input_type = (el.get_attribute("type") or "text").lower()
                if input_type in ("hidden",):
                    continue
                text = (
                    el.get_attribute("placeholder")
                    or el.get_attribute("aria-label")
                    or el.get_attribute("value")
                    or f"({input_type} input)"
                )
            elif tag == "textarea":
                text = el.get_attribute("placeholder") or "(text area)"
            elif tag == "img":
                src = (
                    el.get_attribute("src")
                    or el.get_attribute("data-src")
                    or el.get_attribute("data-lazy-src")
                )
                if not src:
                    continue  # placeholder/spinner image, nothing to download
                text = el.get_attribute("alt") or el.get_attribute("title") or "(image)"
            else:
                text = (el.inner_text() or "").strip().replace("\n", " ")
                if not text:
                    text = (
                        el.get_attribute("aria-label")
                        or el.get_attribute("title")
                        or "(icon button)"
                    )

            index = len(self.last_snapshot)
            self.last_snapshot.append({"element": el, "tag": tag, "text": text})
            lines.append(f"[{index}] {tag} \"{text[:80]}\"")

        return "\n".join(lines) if lines else "(no interactive elements found)"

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
        if index >= len(self.last_snapshot):
            return f"Error: index {index} does not exist. Run snapshot first."

        entry = self.last_snapshot[index]
        target = entry["element"]
        label = entry["text"]
        tag = entry["tag"]

        os.makedirs(self.download_dir, exist_ok=True)

        if tag == "img":
            src = (
                target.get_attribute("src")
                or target.get_attribute("data-src")
                or target.get_attribute("data-lazy-src")
            )
            if not src:
                return f"Error: image [{index}] has no src to download."

            if src.startswith("data:"):
                try:
                    header, encoded = src.split(",", 1)
                    mime = header.split(":")[1].split(";")[0]
                    ext = mime.split("/")[-1] if "/" in mime else "jpg"
                    image_bytes = base64.b64decode(encoded)
                except Exception:
                    return f"Error: image [{index}] has an unreadable data URL."
                filename = f"image_{index}_{uuid.uuid4().hex[:8]}.{ext}"
                save_path = os.path.join(self.download_dir, filename)
                with open(save_path, "wb") as f:
                    f.write(image_bytes)
                return f"Downloaded image \"{label}\" to {save_path}. Exact filename to use in markdown: {filename}"

            full_url = urljoin(self.page.url, src)
            parsed = urlparse(full_url)
            query = parse_qs(parsed.query)
            if "w" in query or "h" in query:
                query["w"] = ["1024"]
                query["h"] = ["1024"]
                full_url = urlunparse(parsed._replace(query=urlencode(query, doseq=True)))

            response = self.page.context.request.get(full_url)
            raw_name = full_url.split("/")[-1].split("?")[0] or "image"
            name_part, dot, ext_part = raw_name.rpartition(".")
            known_exts = {"jpg", "jpeg", "png", "gif", "webp"}

            unique = uuid.uuid4().hex[:8]
            if dot and ext_part.lower() in known_exts:
                filename = f"{unique}_{raw_name}"
            else:
                content_type = response.headers.get("content-type", "").split(";")[0].strip()
                ext_map = {
                    "image/jpeg": "jpg",
                    "image/png": "png",
                    "image/gif": "gif",
                    "image/webp": "webp",
                }
                ext = ext_map.get(content_type, "jpg")
                base_name = name_part if dot else raw_name
                filename = f"image_{index}_{unique}_{base_name}.{ext}" if base_name else f"image_{index}_{unique}.{ext}"

            save_path = os.path.join(self.download_dir, filename)
            with open(save_path, "wb") as f:
                f.write(response.body())
            return f"Downloaded image \"{label}\" to {save_path}. Exact filename to use in markdown: {filename}"

        self._human_delay()
        with self.page.expect_download() as download_info:
            target.click()

        dl = download_info.value
        save_path = os.path.join(self.download_dir, dl.suggested_filename)
        dl.save_as(save_path)
        return f"Downloaded \"{label}\" to {save_path}"

    def read_text(self):
        """Grab the visible text of the page — useful for the LLM to 'read' a result."""
        text = self.page.inner_text("body")
        return text[:PAGE_TEXT_LIMIT]  # keep it short; we don't want to flood the model

    def list_links(self, limit=60):
        """
        Every visible link on the page WITH its real URL.

        snapshot() shows link text but hides the URL, so the model had no
        way to quote a real link - and a model with no real link tends to
        invent one that looks right and 404s. This is the fix for that.

        Unlike get_links() (used by research mode) this keeps links to the
        current site and resolves relative ones like "/dp/B0..." , which is
        exactly how shop product links are written.
        """
        elements = self.page.query_selector_all("a")
        seen = {}  # url -> best text seen for it

        for el in elements:
            try:
                if not el.is_visible():
                    continue
            except Exception:
                continue

            href = el.get_attribute("href")
            text = (el.inner_text() or "").strip().replace("\n", " ")
            if not href or not text:
                continue

            href = _clean_href(href, self.page.url)
            if not href:
                continue

            # Several links can point at the same product ("See options",
            # "(36.1K)", the title). Keep whichever has the longest text,
            # since that is nearly always the real product name.
            if href in seen:
                if len(text) > len(seen[href]):
                    seen[href] = text
                continue

            seen[href] = text
            if len(seen) >= limit:
                break

        lines = ['[%d] "%s" -> %s' % (i, t[:70], u)
                 for i, (u, t) in enumerate(seen.items())]

        if not lines:
            return "(no links with real URLs found on this page)"

        header = (
            "Real URLs from the page. Copy them EXACTLY - do not edit, "
            "shorten or guess any part of them.\n"
        )
        return header + "\n".join(lines)

    def get_links(self):
        """Grab visible links with real URLs — used by research mode to find sources."""
        elements = self.page.query_selector_all("a")
        results = []
        seen = set()
        for el in elements:
            try:
                if not el.is_visible():
                    continue
            except Exception:
                continue
            href = el.get_attribute("href")
            text = (el.inner_text() or "").strip().replace("\n", " ")
            if not href or not text:
                continue

            if href.startswith("//"):
                href = "https:" + href

            if "duckduckgo.com/l/" in href:
                query = parse_qs(urlparse(href).query)
                real_url = query.get("uddg")
                if not real_url:
                    continue
                href = unquote(real_url[0])

            elif "bing.com/ck/a" in href:
                unwrapped = _unwrap_bing_redirect(href)
                if not unwrapped:
                    continue
                href = unwrapped

            if not href.startswith("http"):
                continue
            if "duckduckgo.com" in href or "bing.com" in href:
                continue
            if href in seen:
                continue
            seen.add(href)

            results.append({"text": text[:100], "url": href})
        return results


def _clean_href(href, base_url):
    """Turn a raw href into a real absolute URL, or None if it's not usable."""
    if href.startswith("//"):
        href = "https:" + href

    # "/dp/B0..." and "product.html" are relative - join them to the page
    href = urljoin(base_url, href)

    if not href.startswith("http"):
        return None  # mailto:, javascript:, etc.

    # search engines wrap results in tracking redirects - unwrap to the real target
    if "duckduckgo.com/l/" in href:
        query = parse_qs(urlparse(href).query)
        real_url = query.get("uddg")
        if not real_url:
            return None
        href = unquote(real_url[0])
    elif "bing.com/ck/a" in href:
        href = _unwrap_bing_redirect(href) or href

    # Shops bolt a huge tracking tail onto every link. Everything from
    # "/ref=" onward is tracking, and cutting it does three good things:
    # the url becomes short enough to read, it stops eating the model's
    # context, and the four different links to the SAME product collapse
    # into one so the list isn't full of duplicates.
    marker = href.find("/ref=")
    if marker != -1:
        href = href[:marker]

    return href


def _unwrap_bing_redirect(href):
    """Bing wraps result links in a tracking redirect with the real URL
    base64-encoded in the 'u' query param, prefixed with 'a1'."""
    query = parse_qs(urlparse(href).query)
    u_param = query.get("u")
    if not u_param:
        return None
    encoded = u_param[0]
    if encoded.startswith("a1"):
        encoded = encoded[2:]
    encoded += "=" * (-len(encoded) % 4)  # restore base64 padding
    try:
        return base64.urlsafe_b64decode(encoded).decode("utf-8", errors="ignore")
    except Exception:
        return None


# --- THE TOOL: this is what the LLM will eventually call --------------

_session = None  # one shared browser session for the whole app


def browser_action(action, url=None, index=None, text=None):
    """
    The single entry point for all browser actions.

    action: one of "open", "snapshot", "click", "type", "press_enter",
            "download", "read", "close"
    url:    required for "open"
    index:  required for "click", "type", and "download"
    text:   required for "type"

    Returns a plain text string describing what happened — this is
    exactly what gets sent back to the LLM so it can decide what to
    do next.
    """
    global _session

    print(f"[browser_action] action={action!r} url={url!r} index={index!r} text={text!r}", flush=True)

    try:
        result = _run_action(action, url, index, text)
    except Exception as e:
        # Print the REAL error to the terminal so a crash inside
        # browser_action doesn't just look like a vague apology.
        import traceback
        print("[browser_action] ERROR:", flush=True)
        traceback.print_exc()
        # Only the first line matters to the model. The full Playwright
        # "Call log: - retrying click action - waiting 500ms..." wall teaches
        # it nothing and eats the context window.
        short = str(e).splitlines()[0][:200] if str(e) else repr(e)
        result = f"Error: {type(e).__name__}: {short}"

        if action == "open":
            try:
                if _session:
                    _session.close()
            except Exception:
                pass
            _session = None

    print(f"[browser_action] result: {str(result)[:200]}", flush=True)
    return result


def _run_action(action, url, index, text):
    global _session

    if action == "open":
        if _session is None:
            _session = BrowserSession(headless=False)
            _session.start()
        return _session.open(url)

    if _session is None:
        return "Error: no page is open yet. Call action='open' with a url first."

    if action == "snapshot":
        return _session.snapshot()
    if action == "click":
        return _session.click(int(index))
    if action == "type":
        return _session.type_text(int(index), text)
    if action == "press_enter":
        return _session.press_enter()
    if action == "download":
        return _session.download(int(index))
    if action == "read":
        return _session.read_text()
    if action == "links":
        return _session.list_links()
    if action == "close":
        _session.close()
        _session = None
        return "Browser closed."

    return f"Error: unknown action {action!r}"


# --- Plain helpers for research mode (no LLM tool-calling involved) ---

def browser_links():
    if _session is None:
        return []
    return _session.get_links()


def browser_read():
    if _session is None:
        return ""
    return _session.read_text()


def browser_close():
    global _session
    if _session:
        _session.close()
        _session = None


# --- Manual test loop (no AI — just you typing commands) --------------

if __name__ == "__main__":
    import functools
    print = functools.partial(print, flush=True)  # force immediate output on Windows terminals

    print("Manual browser_action tester. Commands:", flush=True)
    print("  open <url>", flush=True)
    print("  snapshot", flush=True)
    print("  click <index>", flush=True)
    print("  type <index> <text>", flush=True)
    print("  press_enter", flush=True)
    print("  download <index>", flush=True)
    print("  read", flush=True)
    print("  close  (also quits)", flush=True)
    print(flush=True)

    while True:
        raw = input("> ").strip()
        if not raw:
            continue

        parts = raw.split(maxsplit=1)
        cmd = parts[0]
        arg = parts[1] if len(parts) > 1 else None

        if cmd == "open":
            print(browser_action("open", url=arg), flush=True)
        elif cmd == "snapshot":
            print(browser_action("snapshot"), flush=True)
        elif cmd == "click":
            print(browser_action("click", index=arg), flush=True)
        elif cmd == "type":
            idx, _, txt = (arg or "").partition(" ")
            print(browser_action("type", index=idx, text=txt), flush=True)
        elif cmd == "press_enter":
            print(browser_action("press_enter"), flush=True)
        elif cmd == "download":
            print(browser_action("download", index=arg), flush=True)
        elif cmd == "read":
            print(browser_action("read"), flush=True)
        elif cmd == "close":
            print(browser_action("close"), flush=True)
            break
        else:
            print(f"Unknown command: {cmd!r}", flush=True)