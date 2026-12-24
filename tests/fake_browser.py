"""A pretend browser with a few linked pages, so page steps can be tested without Playwright."""

from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

USERS = ("page_actions", "page_reading", "site_search")  # modules in backend/tools that use the browser
FILLER = " This sentence is only here so that the page is long enough to count as a real article." * 3


class Page:
    """pages: address -> {"title", "text", "links": {words: address}}."""

    def __init__(self, pages, address):
        self.pages, self.url, self.past = pages, address, []

    @property
    def now(self):
        return self.pages[self.url]

    def title(self):
        return self.now["title"]

    def content(self):
        return f"<html><body><article><p>{self.now['text']}{FILLER}</p></article></body></html>"

    def aria_snapshot(self, mode):
        # after the first page the refs get a longer name, as in the real browser
        front = "f1" if self.past else ""
        return "\n".join(f'- link "{words}" [ref={front}e{i}]' for i, words in enumerate(self.now.get("links", {})))

    def locator(self, name):
        place = int(name.rsplit("e", 1)[1])
        target = list(self.now["links"].values())[place]
        return SimpleNamespace(click=lambda timeout: self.move(target))

    def move(self, address):
        self.past.append(self.url)
        self.url = address

    def go_back(self, **_how):
        self.url = self.past.pop()

    def query_selector_all(self, _what):
        return []

    def wait_for_url(self, *_args, **_how):
        pass

    wait_for_load_state = wait_for_timeout = wait_for_url


def browser_with(pages, address):
    """(page, a "with" block in which the tools use it)."""
    page = Page(pages, address)
    session = SimpleNamespace(page=page)
    inside = ExitStack()
    for name in USERS:
        inside.enter_context(patch(f"backend.tools.{name}.browser_run", lambda work: work(session)))
    for module in ("tools.when", "tools.page_actions", "agent.seen"):
        inside.enter_context(patch(f"backend.{module}.page_address", lambda: page.url))
    inside.enter_context(patch("backend.agent.seen.browser_run", lambda work: work(session)))
    return page, inside
