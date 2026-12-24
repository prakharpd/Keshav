"""
"Did anything big happen in AI this month?" is a news question. A news search
for "AI" answers it far better than a web search for the whole sentence.
"""

import re

ASKS_NEWS = re.compile(r"\bnews\b|\bheadlines\b|\bwhat'?s new\b", re.IGNORECASE)
HAPPENED = re.compile(r"\b(happen|announce|launch|unveil)(s|d|ed|ing)?\b", re.IGNORECASE)
LATELY = re.compile(r"this (month|week)|today|recent(ly)?|latest|lately", re.IGNORECASE)
FILLER = re.compile(r"\b(what|whats|did|does|has|have|anything|something|big|major|new|happen|happens|happened|"
                    r"happening|announce[sd]?|announcements?|launch(ed|es)?|unveil(ed|s)?|by|in|on|of|the|is|are|there|any|this|month|week|year|today|recent|recently|latest|lately|news|"
                    r"headlines|top|me|tell|about|s|january|february|march|april|may|june|july|august|september|"
                    r"october|november|december|20\d\d)\b|[?'\"]", re.IGNORECASE)


def news_topic(query, message):
    """What to look up in the news, or "" when this is not a news question."""
    recent_event = HAPPENED.search(message) and LATELY.search(message)
    if not (ASKS_NEWS.search(message) or recent_event):
        return ""
    return " ".join(FILLER.sub(" ", query).split()) or "top stories"
