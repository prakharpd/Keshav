"""
Checks an answer against the pages it was written from.

A name or date that is in none of them was made up. The model gets one more
try with a plain warning. If it is still there, code removes it.
Large models rarely do this, so they are left alone.
"""

from backend.agent.date_check import drop_dates, hide_dates, unsupported_dates
from backend.agent.name_check import SENTENCES, unknown_names, without_sentences_with
from backend.tools.words import words

NOTHING = "The pages I read do not say."
HIDDEN = "(date not found in the pages)"
ASKS_WHEN = words("when|dates?|day|year|old|since")


def without_hidden(text):
    """A sentence with a hidden date is mostly noise. Drop it when the answer stays whole."""
    lines = []
    for number, line in enumerate(text.split("\n")):
        sentences = SENTENCES.split(line)
        kept = [sentence for sentence in sentences if HIDDEN not in sentence]
        if number == 0 and kept[:1] != sentences[:1]:
            return text  # the direct answer itself: better hidden than gone
        lines.append(" ".join(kept))
    return "\n".join(lines).strip()


def problems(text, evidence, turn):
    question = f"{turn.message} {turn.request}"
    return unknown_names(text, evidence, question), unsupported_dates(text, evidence, question, turn.today)


def warning(names, dates):
    parts = []
    if names:
        parts.append("These names are NOT in the sources, do not use them: " + ", ".join(names) + ".")
    if dates:
        parts.append("These dates are NOT in the sources, do not use them: " + ", ".join(d.text for d in dates) + ".")
    return " ".join(parts) + " Answer again using only names and dates written in the sources."


def check_answer(turn, messages, text, evidence):
    if turn.limits.tier == "large" or turn.stop.is_set():
        return text
    names, dates = problems(text, evidence, turn)
    if not (names or dates):
        return text
    retry = messages + [{"role": "assistant", "content": text}, {"role": "user", "content": warning(names, dates)}]
    text = turn.llm.write(retry)
    names, dates = problems(text, evidence, turn)
    if names:
        text = without_sentences_with(text, names) or NOTHING
    if not ASKS_WHEN.search(turn.message):
        text = drop_dates(text, dates)
    return without_hidden(hide_dates(text, dates))
