"""
What the agent can do on a page: look at it, click, type, read, save.
Each one gives back plain text for the model.
"""

import random

from backend.browser.downloads import download_file, download_image
from backend.browser.junk_text import clean_visible_text
from backend.browser.links import list_links_on_page
from backend.browser.navigate import settle
from backend.browser.page_text import query_from_url, read_relevant_page
from backend.browser.shop_page import shop_results_text
from backend.browser.snapshot import build_page_snapshot, is_image_search_page

PAGE_TEXT_LIMIT = 3000
NO_ITEM = "Error: index {} does not exist. Run snapshot first."


def human_pause(session):
    session.wait(random.randint(1000, 2000))


def take_snapshot(session):
    page = session.page
    if is_image_search_page(page):
        try:
            page.wait_for_selector("img.mimg, img[src*='th?id='], img[src*='http']", timeout=8000)
        except Exception:
            pass
        try:
            page.mouse.wheel(0, 1400)  # the picture grid fills in as you scroll
            session.wait(600)
        except Exception:
            pass
    session.items, text = build_page_snapshot(page)
    return text


def click_item(session, index):
    if index >= len(session.items):
        return NO_ITEM.format(index)
    human_pause(session)
    item = session.items[index]
    try:
        item["element"].scroll_into_view_if_needed(timeout=5000)  # lazy grids hide things off screen
    except Exception:
        pass
    try:
        item["element"].click(timeout=8000)
    except Exception:
        # Something covers it, often an overlay. A click made inside the page still works.
        item["element"].evaluate("el => el.click()")
    settle(session.page)
    return f'Clicked [{index}] "{item["text"]}". Now on: {session.page.title()!r}'


def type_into_item(session, index, text):
    if index >= len(session.items):
        return NO_ITEM.format(index)
    human_pause(session)
    item = session.items[index]
    item["element"].fill(text)
    return f'Typed {text!r} into [{index}] "{item["text"]}". Use \'press_enter\' to submit if needed.'


def press_enter(session):
    human_pause(session)
    session.page.keyboard.press("Enter")
    settle(session.page)
    return f"Pressed Enter. Now on: {session.page.title()!r}"


def download_item(session, index):
    if index >= len(session.items):
        return NO_ITEM.format(index)
    if session.items[index]["tag"] == "img":
        return download_image(session, index)
    human_pause(session)
    return download_file(session, index)


def read_page(session):
    """The visible text of the page, or the product list on a shop page."""
    page = session.page
    listings = shop_results_text(page)
    if listings:
        return listings
    query = session.seek_query or query_from_url(page.url or "")
    text = read_relevant_page(page, query, scrolls=3, limit=PAGE_TEXT_LIMIT)
    if text:
        return text
    raw = page.inner_text("body")
    return clean_visible_text(raw, PAGE_TEXT_LIMIT) or raw[:PAGE_TEXT_LIMIT]


def list_links(session):
    return list_links_on_page(session.page)
