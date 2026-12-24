"""
When answering from the model's own memory would be wrong. The model then has
to pick a tool.
"""

import re

from backend.tools.words import words
from backend.web.shop_words import SHOP_BRANDS

# facts that change after a model was trained
CHANGES_OVER_TIME = re.compile(
    r"\bwho(\s+is|'s|\s+are)\s+(the\s+)?(current\s+|new\s+|present\s+)?(prime minister|president|chief minister|"
    r"ceo|captain|chairman|chairperson|governor|king|queen|pope|mayor|finance minister|champion|owner|head)\b|"
    r"\b(latest|newest|current)\s+(version|release|price|news|update|model|score|rate|ceo|prime minister|"
    r"president)\b|\bhow old\s+(is|are)\b|\bprice of\b|\bwho won\b|\bthis (week|month)\b|"
    r"\b(stock|share) price\b", re.IGNORECASE)
# "and who held the job before them?" right after something was looked up
FOLLOW_UP = re.compile(r"^\W*(and\s+)?(who|when|where|which|how (old|many|much|long|tall|big)|what (is|are|was|were))\b"
                       r"[^?]*\b(he|she|they|them|him|her|it|that|his|its|their)\b|^\W*and (its|his|her|their)\b",
                       re.IGNORECASE)
ABOUT_US = words("you|your|my|mean|said|say|file")
WEATHER_ASKED = re.compile(r"\b(weather|temperature|forecast)\b.*\b(in|at|for|of|like|today|tomorrow|now)\b|"
                           r"\b(in|at|for|today'?s|tomorrow'?s)\b.*\b(weather|temperature|forecast)\b|\bwill it rain\b",
                           re.IGNORECASE)
NOT_A_FORECAST = words("poem|story|song|essay|explain|news|headlines")
STORE = words("|".join(SHOP_BRANDS))
PRICE = words(r"price|prices|cost|cheap\w*|buy|deal")
SHOP_SEARCH = words(rf"search\s.*\b(?:on|in)\s+(?:{'|'.join(SHOP_BRANDS)})|search\s+(?:{'|'.join(SHOP_BRANDS)})\s+for")


def shopping(turn):
    """A store is named and prices are what we are talking about."""
    before = turn.session.turns[-1]["user"] if turn.session.turns else ""
    about_prices = PRICE.search(turn.message) or PRICE.search(before) or SHOP_SEARCH.search(turn.message)
    return bool(STORE.search(turn.message) and about_prices)


def weather_asked(turn):
    return bool(WEATHER_ASKED.search(turn.message)) and not NOT_A_FORECAST.search(turn.message)


def follow_up(turn):
    """A question about "them" or "it", when the last answer came from the web."""
    last = turn.session.turns[-1] if turn.session.turns else {}
    return bool(last.get("listed") and FOLLOW_UP.search(turn.message) and not ABOUT_US.search(turn.message))


def only_tool(turn):
    """The one tool that fits, or "" when the model should choose."""
    if weather_asked(turn):
        return "weather"
    return "shop_price" if shopping(turn) else ""


def has_to_look_up(turn):
    return bool(only_tool(turn) or CHANGES_OVER_TIME.search(turn.message) or follow_up(turn))
