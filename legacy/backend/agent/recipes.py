"""
Recipe table — first match wins, then the model may talk.

Every provider and every capability tier runs these Python jobs. Switching
qwen3:1.7b → a 7B Ollama tag → Groq/OpenAI must not skip shop, weather,
images, identity, or live facts.
"""

from __future__ import annotations

from typing import Any, Callable, Iterator

from backend.agent.browse_targets import shop_search_url
from backend.agent.encyclopedia_reply import is_encyclopedia_query, iter_encyclopedia
from backend.agent.image_reply import finish_answer, iter_image_fetch
from backend.agent.live_fact_reply import is_live_fact_query, iter_live_fact
from backend.agent.need_web import classify_need, is_identity_query
from backend.agent.shop_reply import iter_shop_search
from backend.agent.weather_reply import is_weather_query, iter_weather_lookup

RecipeFn = Callable[[str], Iterator[dict[str, Any]]]
RecipePred = Callable[[str], bool]

_IDENTITY_LINE = (
    "I am Keshav, a local desktop assistant on your computer. "
    "I help with files, the web, and tasks on this machine."
)


def _wants_images(text: str) -> bool:
    return classify_need(text).needs_images


def _wants_shop(text: str) -> bool:
    return bool(shop_search_url(text))


def iter_identity_reply(_user_message: str) -> Iterator[dict[str, Any]]:
    """Stay in chat. Never search, never call complete()."""
    yield {"type": "answer", "text": finish_answer(_IDENTITY_LINE)}
    yield {"type": "done"}


def _recipes() -> tuple[tuple[RecipePred, RecipeFn], ...]:
    # Order is the contract. Do not put identity before live facts:
    # "who is the prime minister" is not "who are you".
    return (
        (_wants_images, iter_image_fetch),
        (_wants_shop, iter_shop_search),
        (is_weather_query, iter_weather_lookup),
        (is_live_fact_query, iter_live_fact),
        (is_encyclopedia_query, iter_encyclopedia),
        (is_identity_query, iter_identity_reply),
    )


def match_recipe(user_message: str) -> RecipeFn | None:
    """Return the first matching recipe runner, or None for the model loop."""
    for pred, run in _recipes():
        if pred(user_message):
            return run
    return None
