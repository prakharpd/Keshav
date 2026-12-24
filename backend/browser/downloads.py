"""
Saving things from the page for the agent's "download" action:
pictures (by screenshot or from their link) and normal download links.
"""

import base64
import os
import uuid
from urllib.parse import parse_qs, urlencode, urljoin, urlparse, urlunparse

PICTURE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/gif": "gif", "image/webp": "webp"}
KNOWN_ENDINGS = {"jpg", "jpeg", "png", "gif", "webp"}


def saved_message(label, path, filename):
    return f'Downloaded image "{label}" to {path}. Exact filename to use in markdown: {filename}'


def save_bytes(session, data, filename):
    path = os.path.join(session.download_dir, filename)
    with open(path, "wb") as file:
        file.write(data)
    return path


def picture_by_screenshot(session, element, index):
    """The picture is already drawn on the page, so photograph that element.
    (Image servers often refuse a second request for the same file.)"""
    filename = f"image_{index}_{uuid.uuid4().hex[:8]}.png"
    path = os.path.join(session.download_dir, filename)
    try:
        element.screenshot(path=path, timeout=8000)
        if os.path.isfile(path) and os.path.getsize(path) > 800:
            return filename, path
    except Exception:
        pass
    return None


def picture_from_data_link(session, src, index):
    try:
        header, encoded = src.split(",", 1)
        mime = header.split(":")[1].split(";")[0]
        ending = mime.split("/")[-1] if "/" in mime else "jpg"
        data = base64.b64decode(encoded)
    except Exception:
        return None
    filename = f"image_{index}_{uuid.uuid4().hex[:8]}.{ending}"
    return filename, save_bytes(session, data, filename)


def picture_from_link(session, src, index):
    full = urljoin(session.page.url, src)
    parsed = urlparse(full)
    query = parse_qs(parsed.query)
    if "w" in query or "h" in query:  # ask for a bigger version
        query["w"] = query["h"] = ["1024"]
        full = urlunparse(parsed._replace(query=urlencode(query, doseq=True)))
    response = session.page.context.request.get(full, timeout=8000)
    raw_name = full.split("/")[-1].split("?")[0] or "image"
    name, dot, ending = raw_name.rpartition(".")
    unique = uuid.uuid4().hex[:8]
    if dot and ending.lower() in KNOWN_ENDINGS:
        filename = f"{unique}_{raw_name}"
    else:
        kind = response.headers.get("content-type", "").split(";")[0].strip()
        filename = f"image_{index}_{unique}.{PICTURE_TYPES.get(kind, 'jpg')}"
    return filename, save_bytes(session, response.body(), filename)


def download_image(session, index):
    entry = session.items[index]
    element, label = entry["element"], entry["text"]
    try:
        element.scroll_into_view_if_needed(timeout=3000)
    except Exception:
        pass
    saved = picture_by_screenshot(session, element, index)
    if not saved:
        src = element.get_attribute("src") or element.get_attribute("data-src") or element.get_attribute("data-lazy-src")
        if not src:
            return f"Error: image [{index}] has no src to download."
        try:
            saved = picture_from_data_link(session, src, index) if src.startswith("data:") else picture_from_link(session, src, index)
        except Exception as error:
            return f"Error: could not save image [{index}]: {str(error).splitlines()[0][:200]}"
        if not saved:
            return f"Error: image [{index}] has an unreadable data URL."
    return saved_message(label, saved[1], saved[0])


def download_file(session, index):
    """Clicks a normal download link and saves what the browser downloads."""
    entry = session.items[index]
    with session.page.expect_download() as info:
        entry["element"].click()
    download = info.value
    path = os.path.join(session.download_dir, download.suggested_filename)
    download.save_as(path)
    return f'Downloaded "{entry["text"]}" to {path}'
