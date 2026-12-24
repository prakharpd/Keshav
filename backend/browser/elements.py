"""
The links, buttons and boxes on a page, from Playwright's page snapshot.

Each one has a short ref like "e12" ("f1e12" after moving to another page or
inside a frame), so it can be clicked without guessing a selector. Call these on the browser thread.
"""

import re

from backend.browser.navigate import settle

LINE = re.compile(
    r'^\s*- (link|button|textbox|searchbox|combobox|checkbox|radio|tab|menuitem)'
    r'(?: "((?:[^"\\]|\\.)*)")?[^\n]*?\[ref=(\w+)\]', re.MULTILINE)
CLICK_TIMEOUT_MS = 8000
MOVE_TIMEOUT_MS = 3000
LATE_SCRIPTS_MS = 700


def controls(page):
    tree = page.aria_snapshot(mode="ai")
    return [{"role": role, "name": name.replace('\\"', '"'), "ref": ref}
            for role, name, ref in LINE.findall(tree)]


def wait_for_change(page, address):
    """A click or Enter often leads to another address, a moment later."""
    try:
        page.wait_for_url(lambda now: now != address, timeout=MOVE_TIMEOUT_MS, wait_until="commit")
    except Exception:
        pass  # the page changed in place, or nothing happened
    settle(page)
    page.wait_for_timeout(LATE_SCRIPTS_MS)


def click(page, ref):
    address = page.url
    page.locator(f"aria-ref={ref}").click(timeout=CLICK_TIMEOUT_MS)
    wait_for_change(page, address)


def fill(page, ref, text, press_enter):
    address, box = page.url, page.locator(f"aria-ref={ref}")
    box.fill(text, timeout=CLICK_TIMEOUT_MS)
    if press_enter:
        box.press("Enter")
        wait_for_change(page, address)
