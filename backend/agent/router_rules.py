"""
Safety rules on top of the model's plan.

A small model sometimes picks the wrong flow. These rules catch the cases
that must never go wrong: a time-sensitive question answered from memory,
a picture flow with no picture words, a shop that the user never named.
"""

import re

from backend.agent.common import Route
from backend.agent.router_query import clean_query, comes_from_message, with_topic_and_year
from backend.agent.router_words import (
    COMPUTER_JOB,
    IMAGE_WORDS,
    NUMBER_WORDS,
    RESEARCH_WORDS,
    SEARCH_WORDS,
    SECOND_JOB,
    STORE_WORDS,
    TIME_WORDS,
    WEATHER_PLACE,
    WEATHER_WORDS,
)

NEEDS_QUERY = ("lookup", "research", "images", "weather", "shop")


def picture_count(message, guess):
    """How many pictures the user asked for. The words in the message win over the model."""
    found = re.search(r"\b(\d|a|an|one|two|a couple of|three|a few|four)\s+(?:\w+\s+){0,2}?(?:pictures?|photos?|images?|pics?)", message, re.I)
    if found:
        word = found.group(1).lower().replace("a couple of", "couple").replace("a few", "few")
        number = int(word) if word.isdigit() else NUMBER_WORDS.get(word, 0)
        if number:
            return min(number, 4)
    return max(0, min(guess or 0, 4))


def fix_mode(step, message):
    """Change the flow when the words of the message clearly say something else."""
    if step.mode in ("chat", "agent") and RESEARCH_WORDS.search(message):
        step.mode, step.how = "research", "asked for research"
    elif step.mode in ("chat", "lookup") and WEATHER_PLACE.search(message):
        step.mode, step.how = "weather", "weather in a place"
        step.query = WEATHER_PLACE.search(message).group(1).strip()
    elif step.mode == "chat" and COMPUTER_JOB.search(message):
        step.mode, step.how = "agent", "computer job"
    elif step.mode == "chat" and (TIME_WORDS.search(message) or SEARCH_WORDS.search(message)):
        step.mode, step.how = "lookup", "time-sensitive words"
    if step.mode == "weather" and not WEATHER_WORDS.search(message):
        step.mode, step.how = "lookup", "no weather words"
    if step.mode == "images" and not IMAGE_WORDS.search(message):
        step.mode, step.query, step.how = "agent", "", "no picture words"


def fix_query(step, turn):
    message = turn.message
    if step.query and step.mode in NEEDS_QUERY and not comes_from_message(step.query, turn):
        step.query = ""
    if step.mode in NEEDS_QUERY and not step.query:
        step.query = clean_query(message)
    if step.mode in ("lookup", "research"):
        step.query = with_topic_and_year(step.query, turn)
    if step.mode == "images":
        step.count = picture_count(message, step.count)
    if step.mode == "shop":
        # The shop must be named by the user. A model that picks one by itself is guessing.
        named = next((name for name in STORE_WORDS if name in message.lower()), "")
        step.store = named
        if not named:
            step.mode = "lookup"


def add_missing_steps(steps, message):
    """A weak model often misses the second job. Add it when the words are plain."""
    modes = [step.mode for step in steps]
    first = steps[0]
    if "images" not in modes and IMAGE_WORDS.search(message) and first.mode in ("lookup", "research", "chat"):
        subject = first.query or clean_query(message)
        steps.append(Route("images", subject, f"Show pictures of {subject}.", count=picture_count(message, 0) or 3, how="pictures asked too"))
    if modes == ["images"] and SECOND_JOB.search(message):
        steps.append(Route("lookup", clean_query(message), message, how="question asked too"))
    return steps[:3]


def fallback(message):
    """The model gave no usable plan: use simple rules."""
    if RESEARCH_WORDS.search(message):
        return Route("research", clean_query(message), how="rules")
    if TIME_WORDS.search(message) or SEARCH_WORDS.search(message):
        return Route("lookup", clean_query(message), how="rules")
    if re.match(r"\s*(who|when|where|which|how\s+many|how\s+much)\b", message, re.I):
        return Route("lookup", clean_query(message), how="rules")
    return Route("chat", how="rules")
