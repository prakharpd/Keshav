"""
Fix an answer that holds names or dates which no page gives.

The model gets one more try with a plain warning. If the problem is still
there, code removes it: a sentence with an invented name is cut, an
invented date is replaced by a note. A wrong fact never reaches the user.
"""

from backend.agent.answer_check import unknown_names, without_sentences_with
from backend.agent.date_check import hide_dates, unsupported_dates

NOTHING = "The pages I read do not say."


def find_problems(text, evidence, question, today):
    names = unknown_names(text, evidence, question)
    dates = unsupported_dates(text, evidence, question, today)
    return names, dates


def warning(names, dates):
    parts = []
    if names:
        parts.append("These names are NOT in the sources, do not use them: " + ", ".join(names) + ".")
    if dates:
        parts.append("These dates are NOT in the sources, do not use them: " + ", ".join(d.text for d in dates) + ".")
    return " ".join(parts) + " Use only names and dates written in the sources. If a date is missing, say the sources do not give it."


def repair_answer(turn, messages, text, evidence, question):
    names, dates = find_problems(text, evidence, question, turn.today)
    if not (names or dates):
        return text
    retry = messages + [{"role": "user", "content": warning(names, dates)}]
    text = turn.llm.chat(retry, temperature=0.2, max_tokens=turn.profile.answer_tokens)
    names, dates = find_problems(text, evidence, question, turn.today)
    if names:
        text = without_sentences_with(text, names) or NOTHING
    return hide_dates(text, dates)
