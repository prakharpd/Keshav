"""Research papers from OpenAlex, a free index of academic work that is made for programs."""

import requests

from backend.web.text import clean_ws

ADDRESS = "https://api.openalex.org/works"
TIMEOUT = 15
SHORTEST = 200  # an abstract shorter than this says too little
RESEARCH = ("article", "review")  # not books or book reviews: their text is about the book


def abstract_of(work):
    """OpenAlex stores an abstract as word -> positions."""
    index = work.get("abstract_inverted_index") or {}
    words = sorted((position, word) for word, positions in index.items() for position in positions)
    return clean_ws(" ".join(word for _position, word in words))


def papers(query, count=2):
    """[(title, link, abstract)], or [] when the service cannot be reached."""
    try:
        reply = requests.get(ADDRESS, params={"search": query, "per-page": 8}, timeout=TIMEOUT)
        works = reply.json().get("results", [])
    except (requests.RequestException, ValueError):
        return []
    found = []
    for work in works:
        text = abstract_of(work)
        link = (work.get("primary_location") or {}).get("landing_page_url") or work.get("doi") or work.get("id")
        if work.get("type") in RESEARCH and len(text) >= SHORTEST and link:
            found.append((work.get("title") or "Paper", link, text))
    return found[:count]
