"""Ask the model to plan the message. One short JSON call."""

from backend.agent.common import Route, recent_context
from backend.agent.router_prompt import MODES, PLAN_SCHEMA, PROMPT
from backend.agent.router_query import clean_query
from backend.llm.base import LLMError
from backend.web.text import tokens


def plan_with_model(turn):
    """Returns a list of Route, or None when the model gave nothing usable."""
    context = recent_context(turn.history)
    user = (f"Earlier conversation:\n{context}\n\n" if context else "") + f"Last message: {turn.message}"
    messages = [
        {"role": "system", "content": PROMPT.format(today=turn.today)},
        {"role": "user", "content": user},
    ]
    try:
        data = turn.llm.json(messages, PLAN_SCHEMA, max_tokens=420)
    except LLMError:
        raise  # the model is unreachable (bad key, no credits, server down): stop now and say so
    except Exception:
        return None
    steps = [read_step(row, turn) for row in (data or {}).get("steps") or [] if isinstance(row, dict)]
    steps = [step for step in steps if step]
    return steps[:3] or None


def read_step(row, turn):
    mode = str(row.get("mode") or "").strip().lower()
    if mode not in MODES:
        return None
    try:
        count = int(row.get("count") or 0)
    except (TypeError, ValueError):
        count = 0
    return Route(
        mode=mode,
        query=clean_query(str(row.get("query") or "")),
        ask=trusted_ask(str(row.get("ask") or ""), turn),
        store=str(row.get("store") or "").strip().lower(),
        count=count,
        how="model",
    )


def trusted_ask(text, turn):
    """The model's full-sentence version of the job, only if it is about this
    conversation (a small model may invent a topic)."""
    text = " ".join(text.split())[:200]
    seen = set(tokens(turn.message)) | set(tokens(recent_context(turn.history)))
    return text if set(tokens(text)) & seen else ""
