"""
Search services made for programs. Each one is used only when you put its
key (or address) in .env. They do not show bot checks, so they are the most
reliable way to search.
"""

import os

import requests

from backend.web.hit import Hit, clean_snippet
from backend.web.text import clean_ws

TIMEOUT = 15


def hits_from(rows, engine, link_key, text_key):
    return [Hit(clean_ws(row.get("title") or ""), row.get(link_key) or "", clean_snippet(row.get(text_key) or ""), engine)
            for row in rows or [] if row.get(link_key) and row.get("title")]


def from_searxng(query):
    reply = requests.get(os.environ["SEARXNG_URL"].rstrip("/") + "/search",
                         params={"q": query, "format": "json"}, timeout=TIMEOUT)
    reply.raise_for_status()
    return hits_from(reply.json().get("results"), "searxng", "url", "content")


def from_tavily(query):
    reply = requests.post("https://api.tavily.com/search", json={"query": query, "max_results": 10},
                          headers={"Authorization": f"Bearer {os.environ['TAVILY_API_KEY']}"}, timeout=TIMEOUT)
    reply.raise_for_status()
    return hits_from(reply.json().get("results"), "tavily", "url", "content")


def from_brave(query):
    reply = requests.get("https://api.search.brave.com/res/v1/web/search", params={"q": query},
                         headers={"X-Subscription-Token": os.environ["BRAVE_API_KEY"]}, timeout=TIMEOUT)
    reply.raise_for_status()
    return hits_from((reply.json().get("web") or {}).get("results"), "brave", "url", "description")


def from_serper(query):
    reply = requests.post("https://google.serper.dev/search", json={"q": query},
                          headers={"X-API-KEY": os.environ["SERPER_API_KEY"]}, timeout=TIMEOUT)
    reply.raise_for_status()
    return hits_from(reply.json().get("organic"), "serper", "link", "snippet")


SERVICES = (("SEARXNG_URL", "searxng", from_searxng), ("TAVILY_API_KEY", "tavily", from_tavily),
            ("BRAVE_API_KEY", "brave", from_brave), ("SERPER_API_KEY", "serper", from_serper))


def chosen_services():
    return tuple((name, engine) for setting, name, engine in SERVICES if os.environ.get(setting))
