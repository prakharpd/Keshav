"""
Saving files to disk for the "download" browser action.

Split out of browser_session.py because it's a different kind of work
than driving the browser (parsing data: URLs, guessing file extensions,
resizing lazy-loaded image query params) — a beginner reading
browser_session.py shouldn't have to wade through this to understand
how clicking or typing works.
"""

from urllib.parse import urlparse, parse_qs, urlencode, urlunparse, urljoin
import base64
import os
import uuid


def download_image(session, index):
    """Save an <img> element's picture — either an embedded data: URL
    (small icons) or a normal remote image URL."""
    entry = session.last_snapshot[index]
    target = entry["element"]
    label = entry["text"]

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
        save_path = os.path.join(session.download_dir, filename)
        with open(save_path, "wb") as f:
            f.write(image_bytes)
        return f"Downloaded image \"{label}\" to {save_path}. Exact filename to use in markdown: {filename}"

    full_url = urljoin(session.page.url, src)
    parsed = urlparse(full_url)
    query = parse_qs(parsed.query)
    if "w" in query or "h" in query:
        query["w"] = ["1024"]
        query["h"] = ["1024"]
        full_url = urlunparse(parsed._replace(query=urlencode(query, doseq=True)))

    response = session.page.context.request.get(full_url)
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

    save_path = os.path.join(session.download_dir, filename)
    with open(save_path, "wb") as f:
        f.write(response.body())
    return f"Downloaded image \"{label}\" to {save_path}. Exact filename to use in markdown: {filename}"


def download_generic_file(session, index):
    """Click a normal download link and save whatever the browser downloads."""
    entry = session.last_snapshot[index]
    target = entry["element"]
    label = entry["text"]

    session._human_delay()
    with session.page.expect_download() as download_info:
        target.click()

    dl = download_info.value
    save_path = os.path.join(session.download_dir, dl.suggested_filename)
    dl.save_as(save_path)
    return f"Downloaded \"{label}\" to {save_path}"
