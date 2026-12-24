"""
Finding sources on the web and pulling their text, for research mode.
"""

from urllib.parse import quote_plus

from backend.tools.browser_tool import browser_action, browser_links, browser_read

MAX_SOURCES_PER_QUESTION = 3
SOURCE_TEXT_LIMIT = 1500
MIN_PAGE_TEXT_LENGTH = 50

BLOCK_MARKERS = [
    "just a moment",
    "checking your browser",
    "verify you are human",
    "enable javascript",
    "access denied",
    "are you a robot",
    "one moment, please",
]


def looks_blocked(text):
    lowered = text.lower()
    return any(marker in lowered for marker in BLOCK_MARKERS)


def search_web(query):
    """Search DuckDuckGo first. If it's blocked or returns nothing, fall
    back to Bing so research mode still works on networks where
    DuckDuckGo is unreachable."""
    ddg_url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    result = browser_action("open", url=ddg_url)
    if not result.startswith("Error"):
        links = browser_links()
        if links:
            return links

    bing_url = f"https://www.bing.com/search?q={quote_plus(query)}"
    result = browser_action("open", url=bing_url)
    if result.startswith("Error"):
        return []
    return browser_links()


def scout_and_harvest(topic, question, visited, max_sources=MAX_SOURCES_PER_QUESTION):
    """Search for the question, open a handful of new results, and keep
    the ones that actually have readable content (not blocked, not tiny)."""
    findings = []
    links = search_web(f"{topic} {question}")

    collected = 0
    for link in links:
        if collected >= max_sources:
            break
        url = link["url"]
        if "duckduckgo" in url or "bing.com" in url:
            continue
        if url in visited:
            continue
        visited.add(url)
        open_result = browser_action("open", url=url)
        if open_result.startswith("Error"):
            continue
        text = browser_read()
        if text and len(text.strip()) > MIN_PAGE_TEXT_LENGTH and not looks_blocked(text):
            findings.append({
                "question": question,
                "url": url,
                "title": link["text"],
                "text": text[:SOURCE_TEXT_LIMIT],
            })
            collected += 1

    return findings
