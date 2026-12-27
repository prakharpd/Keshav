"""
Answering with no tool: just chatting. Greetings, slang and jokes are normal
talk. A small model sometimes refuses a harmless short message ("yooooo bruh"),
so a short answer that refuses gets one more try.
"""

import re

from backend.llm.think import strip_think

CHAT = ("You are Keshav, a helpful assistant on the user's computer. Today is {today}. Answer simply and briefly. "
        "You used no tool for this message, so never say that you opened, saved, changed, searched or checked "
        "anything. If you are not sure of a fact, say so. If the message is unclear, ask what they mean. "
        "Greetings, slang and jokes are normal talk: answer them in a friendly, short way. "
        "Never say you cannot help with a harmless message.{extra}")
REFUSAL = re.compile(r"\b(sorry|apologi[sz]e)\b.{0,40}\b(can['’]?t|cannot|unable|not able)\b|"
                     r"^\W*i (can['’]?t|cannot) (assist|help|do that|provide)", re.IGNORECASE)
SHORT_MESSAGE = 5  # words
AGAIN = "\n\n(This is friendly small talk. Reply warmly in one short sentence.)"


def chat_messages(turn):
    messages = [{"role": "system", "content": CHAT.format(today=turn.today, extra=turn.extra)}]
    messages += turn.session.history(turn.limits.history_turns)
    return messages + [{"role": "user", "content": turn.message}]


def is_short(message):
    return len(message.split()) <= SHORT_MESSAGE


def short_answer(turn, messages):
    """A short message answered in one go, with one more try if the model refuses it."""
    text = strip_think(turn.llm.write(messages))
    if REFUSAL.search(text[:150]):
        again = messages[:-1] + [{"role": "user", "content": turn.message + AGAIN}]
        text = strip_think(turn.llm.write(again)) or text
    return text
