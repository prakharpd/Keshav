"""Playwright browser actions, exposed as MCP tools (no LangChain wrappers)."""

from __future__ import annotations

from backend.browser import browser_action


def open_page(url: str) -> str:
    return browser_action("open", url=url)


def snapshot_page() -> str:
    return browser_action("snapshot")


def click_element(index: int) -> str:
    return browser_action("click", index=int(index))


def type_text(index: int, text: str) -> str:
    return browser_action("type", index=int(index), text=text)


def press_enter() -> str:
    return browser_action("press_enter")


def download_item(index: int) -> str:
    return browser_action("download", index=int(index))


def read_page() -> str:
    return browser_action("read")


def list_links() -> str:
    return browser_action("links")


def close_browser() -> str:
    return browser_action("close")
