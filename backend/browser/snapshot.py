"""
The numbered list of things you can click or type into on a page.

The agent says "click 5" and means item 5 of the last list we made.
"""

# Small models drown in a 200-row list, so we stop after this many.
MAX_ITEMS = 30
BOX_TOO_SMALL = 80  # pixels. Smaller pictures on an image page are icons.
NOT_PICTURE_WORDS = ("favicon", "logo")


def is_image_search_page(page):
    url = (getattr(page, "url", "") or "").lower()
    return "bing.com/images" in url or "/images/search" in url


def visible_elements(page):
    """Every visible link, button, input and picture, including those inside iframes."""
    found = []
    for frame in page.frames:  # image previews often open inside an iframe
        try:
            elements = frame.query_selector_all("a, button, input, textarea, img")
        except Exception:
            continue  # a closed or other-site frame, skip it
        for element in elements:
            try:
                if element.is_visible():
                    found.append((element, element.evaluate("el => el.tagName.toLowerCase()")))
            except Exception:
                continue
    return found


def describe_picture(element, image_page):
    """The label for a picture, or None if it is not worth listing."""
    src = element.get_attribute("src") or element.get_attribute("data-src") or element.get_attribute("data-lazy-src")
    if not src:
        return None  # a spinner, nothing to save
    label = element.get_attribute("alt") or element.get_attribute("title") or "(image)"
    if not image_page:  # on normal pages only named pictures matter
        return None if label.strip().lower() in ("(image)", "image", "") else label
    low = src.lower()
    if any(word in low for word in NOT_PICTURE_WORDS) or low.startswith("data:image/svg"):
        return None
    try:
        box = element.bounding_box()
        if box and (box["width"] < BOX_TOO_SMALL or box["height"] < BOX_TOO_SMALL):
            return None
    except Exception:
        pass
    return label


def describe(element, tag, image_page):
    """What to call this element in the list. None means leave it out."""
    if tag == "img":
        return describe_picture(element, image_page)
    if tag == "input":
        kind = (element.get_attribute("type") or "text").lower()
        if kind == "hidden":
            return None
        return (
            element.get_attribute("placeholder")
            or element.get_attribute("aria-label")
            or element.get_attribute("value")
            or f"({kind} input)"
        )
    if tag == "textarea":
        return element.get_attribute("placeholder") or "(text area)"
    text = (element.inner_text() or "").strip().replace("\n", " ")
    return text or element.get_attribute("aria-label") or element.get_attribute("title") or "(icon button)"


def build_page_snapshot(page):
    """Returns (items, text). Items are what "click 5" looks up. Text is what the model reads."""
    tagged = visible_elements(page)
    image_page = is_image_search_page(page)
    if image_page:
        tagged.sort(key=lambda pair: 0 if pair[1] == "img" else 1)  # pictures are the point here
    items, lines = [], []
    for element, tag in tagged:
        label = describe(element, tag, image_page)
        if label is None:
            continue
        lines.append(f'[{len(items)}] {tag} "{label[:80]}"')
        items.append({"element": element, "tag": tag, "text": label})
        if len(items) >= MAX_ITEMS:
            break
    return items, "\n".join(lines) or "(no interactive elements found)"
