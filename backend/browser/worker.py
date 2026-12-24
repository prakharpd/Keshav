"""
The one thread that owns the browser.

Playwright (the sync kind) only works on the thread that started it. So the
browser lives on a thread of its own. Everyone else (web requests, the
agent) hands work to it through a queue.

When there is no work, this thread keeps nudging Playwright. That is what
lets Chrome's live pictures flow even while nobody is asking for anything.
"""

import queue
import threading

IDLE_WAIT_MS = 5
WORK_TIMEOUT = 180  # seconds one caller will wait for its job

jobs = queue.Queue()
state = {"thread": None, "page": None}
start_lock = threading.Lock()


def nudge_this_page(page):
    """The page to nudge while idle. Use None when there is no page."""
    state["page"] = page


def run_in_browser(work):
    """Runs work() on the browser thread and returns what it returns."""
    if threading.current_thread() is state["thread"]:
        return work()
    box = {"done": threading.Event()}
    queue_job(work, box)
    if not box["done"].wait(WORK_TIMEOUT):
        raise TimeoutError("The browser took too long to answer.")
    if "error" in box:
        raise box["error"]
    return box["result"]


def send_to_browser(work):
    """Queues work and does not wait. Used for mouse and keyboard input."""
    queue_job(work, {"quiet": True})


def queue_job(work, box):
    with start_lock:
        if state["thread"] is None:
            state["thread"] = threading.Thread(target=loop, daemon=True, name="browser")
            state["thread"].start()
    jobs.put((work, box))


def loop():
    while True:
        job = next_job()
        if job:
            run_job(*job)


def next_job():
    page = state["page"]
    try:
        if page is None:
            return jobs.get(timeout=0.2)
        return jobs.get_nowait()
    except queue.Empty:
        pass
    if page is not None:
        try:
            page.wait_for_timeout(IDLE_WAIT_MS)
        except Exception:
            state["page"] = None  # the page is gone
    return None


def run_job(work, box):
    try:
        box["result"] = work()
    except Exception as error:
        box["error"] = error
        if box.get("quiet"):
            print(f"[browser] input failed: {error}", flush=True)
    if "done" in box:
        box["done"].set()
