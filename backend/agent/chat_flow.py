"""Chat: the model answers from its own knowledge."""

from backend.agent import config
from backend.agent.common import answer, done

CHAT_SYSTEM = (
    "You are Keshav, a friendly local desktop assistant. Today is {today}. "
    "Answer clearly and briefly in plain language. "
    "You cannot see live information in this reply. If the user needs something recent or "
    "changing, say you can look it up on the web instead of guessing."
)


def soul_text():
    """The assistant's own notes about itself (a small text file the user can edit)."""
    try:
        if config.SOUL_PATH.is_file():
            return config.SOUL_PATH.read_text(encoding="utf-8", errors="replace")[:1500]
    except OSError:
        pass
    return ""


def run_chat(turn):
    system = CHAT_SYSTEM.format(today=turn.today)
    soul = soul_text()
    if soul:
        system += "\n\nAbout you:\n" + soul
    messages = [{"role": "system", "content": system}, *turn.history, {"role": "user", "content": turn.message}]
    text = turn.llm.chat(messages, temperature=0.5, max_tokens=turn.profile.answer_tokens * 2)
    yield answer(text or "I have no answer for that.")
    yield done()
