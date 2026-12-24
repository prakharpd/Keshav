"""
The optional "also fetch some pictures" side-quest for research mode.

Kept separate from the main research pipeline because it's a distinct
concern (deciding if/how many images were asked for, then finding and
downloading them) that run_research() only calls once, at the very end.
"""

import re
from urllib.parse import quote_plus

from backend.tools.browser_tool import browser_action

IMAGE_KEYWORDS = ["image", "images", "picture", "pictures", "photo", "photos", "pic", "pics"]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
BAD_ALT_STARTERS = ["why", "does", "is", "when", "how", "what", "who", "are", "did"]

IMAGE_SKIP_COUNT = 3
MAX_IMAGES = 4
DEFAULT_IMAGE_COUNT = 2

# Whole-word match, not "contains" — a plain substring check would trip on
# any word that happens to contain one of these as a fragment, e.g.
# "anthropic" contains "pic" and "topic" contains "pic" too. \b is a word
# boundary, so this only matches "pic" as its own word.
_IMAGE_WORD_PATTERN = re.compile(r"\b(" + "|".join(IMAGE_KEYWORDS) + r")\b")


def mentions_images(text):
    return bool(_IMAGE_WORD_PATTERN.search(text.lower()))


def wants_images(topic):
    return mentions_images(topic)


def strip_image_request(topic):
    """Remove sentences mentioning images, so search queries for the actual
    research questions aren't polluted with 'show me images' phrasing
    (which drags in image galleries instead of analysis content)."""
    sentences = re.split(r"(?<=[.!?])\s+", topic)
    kept = [s for s in sentences if not mentions_images(s)]
    cleaned = " ".join(kept).strip()
    return cleaned if cleaned else topic


def extract_image_count(topic):
    """Pick how many images the user asked for. Only trusts short (1-2
    digit) numbers as a count, so things like a year ("2020") don't get
    misread as "give me 2020 images"."""
    lowered = topic.lower()
    for word in lowered.split():
        if word.isdigit() and len(word) <= 2:
            return min(int(word), MAX_IMAGES)
        if word in NUMBER_WORDS:
            return NUMBER_WORDS[word]
    return DEFAULT_IMAGE_COUNT


def build_image_query(topic, ask_llm):
    prompt = (
        "Turn this request into a short image search query. "
        "Reply with ONLY the search query, 3 to 6 words, nothing else. "
        "Keep the exact subject name. If the request mentions manga, "
        "include the word 'manga panel' in the query.\n\n"
        f"Request: {topic}"
    )
    reply = ask_llm(prompt).strip().strip('"')
    return reply if reply else topic


def looks_like_blog_thumbnail(alt_text):
    words = alt_text.lower().split()
    if not words:
        return True
    return words[0] in BAD_ALT_STARTERS


def fetch_images(topic, ask_llm, count=DEFAULT_IMAGE_COUNT):
    query = build_image_query(topic, ask_llm)
    downloaded = []

    open_result = browser_action("open", url=f"https://www.bing.com/images/search?q={quote_plus(query)}")
    if open_result.startswith("Error"):
        return downloaded

    snapshot_text = browser_action("snapshot")
    candidates = []
    for line in snapshot_text.splitlines():
        match = re.match(r"\[(\d+)\]\s+img\s+\"(.*)\"", line)
        if match:
            index = int(match.group(1))
            alt_text = match.group(2)
            candidates.append((index, alt_text))

    candidates = candidates[IMAGE_SKIP_COUNT:]
    candidates = [c for c in candidates if not looks_like_blog_thumbnail(c[1])]

    for index, alt_text in candidates:
        if len(downloaded) >= count:
            break
        result = browser_action("download", index=index)
        marker = "Exact filename to use in markdown: "
        if result.startswith("Downloaded") and marker in result:
            filename = result.split(marker, 1)[1].strip()
            if filename not in downloaded:
                downloaded.append(filename)

    return downloaded
