"""
Writes the final answer. What code already wrote (file changes, weather,
prices) is shown as it is. Only reading and chatting go to the model.
"""

from backend.agent import events
from backend.agent.citations import NO_WORDS, cleaned, source_list
from backend.agent.verify import check_answer
from backend.llm.think import strip_think
from backend.web.text import clip

CHARS_PER_TOKEN = 3
OTHER_TEXT = 1500  # tokens for the instructions, the question and the chat before

CHAT = ("You are Keshav, a helpful assistant on the user's computer. Today is {today}. Answer simply and briefly. "
        "You used no tool for this message, so never say that you opened, saved, changed, searched or checked "
        "anything. If you are not sure of a fact, say so. If the message is unclear, ask what they mean.{extra}")
FROM_SOURCES = ("Today is {today}. Answer the user using ONLY the sources given. Give the direct answer first and "
                "only what was asked: no extra history or dates. Put the source number like [1] after a fact. If the "
                "sources do not contain the answer, say that plainly. Never fill gaps from memory. For news or a "
                "list of things, give the main items as short bullet points.{extra}")


def evidence_of(turn):
    found = [result.evidence for _name, _args, result in turn.steps if result.evidence]
    room = (turn.limits.num_ctx - turn.limits.answer_tokens - OTHER_TEXT) * CHARS_PER_TOKEN
    if sum(len(text) for text in found) > room:  # many pages: a smaller piece of each, so all of them fit
        found = [clip(text, room // len(found)) for text in found]
    return "\n\n".join(found)


def compose(turn):
    """A checked answer from the sources, written in one go (to be saved to a file)."""
    evidence = evidence_of(turn)
    messages = source_messages(turn, evidence)
    text = check_answer(turn, messages, turn.llm.write(messages), evidence)
    return cleaned(turn, text) or ask_again(turn, evidence)


def ask_again(turn, evidence):
    """A small model copied the source list instead of answering: once more, asked another way."""
    content = f"Sources:\n{evidence}\n\nUsing the sources, answer in a sentence: {turn.request}"
    system = FROM_SOURCES.format(today=turn.today, extra=turn.extra)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": content}]
    return cleaned(turn, turn.llm.write(messages)) or NO_WORDS


def write_answer(turn):
    results = [result for name, _args, result in turn.steps if result.ok or name not in turn.used()]
    evidence = evidence_of(turn)
    replies = without_repeats([result.reply for result in results if result.reply])
    text = ""
    if turn.stop.is_set():
        text = "Stopped."
    elif evidence:
        text = turn.draft
        if not text:
            messages = source_messages(turn, evidence)
            text = yield from streamed(turn, messages)
            text = cleaned(turn, check_answer(turn, messages, text, evidence)) or ask_again(turn, evidence)
        text += source_list(turn, text)
    elif not replies:
        messages = [{"role": "system", "content": CHAT.format(today=turn.today, extra=turn.extra)}]
        messages += turn.session.history(turn.limits.history_turns)
        messages.append({"role": "user", "content": turn.message})
        text = yield from streamed(turn, messages)
    full = "\n\n".join(part for part in (text, replies) if part).strip() or "I have nothing to add."
    yield events.answer(full)
    remember_turn(turn, full)


def without_repeats(replies):
    """A reply that shows up again inside a later one (saved to a file) is left out."""
    kept = [reply for i, reply in enumerate(replies) if not any(reply in later for later in replies[i + 1:])]
    return "\n\n".join(kept)


def source_messages(turn, evidence):
    question = turn.question or turn.message
    if not turn.question and turn.request.strip().lower() != question.strip().lower():
        question += f"\n(In full: {turn.request})"
    system = FROM_SOURCES.format(today=turn.today, extra=turn.extra)
    # asked twice: after pages of text, small models have forgotten the question
    content = f"{question}\n\nSources:\n{evidence}\n\nQuestion: {question}"
    return [{"role": "system", "content": system}] + turn.session.history(2) + [{"role": "user", "content": content}]


def streamed(turn, messages):
    text = ""
    for piece in turn.llm.stream(messages):
        if turn.stop.is_set():
            break
        if piece:
            text += piece
            yield events.token(piece)
    return strip_think(text)


def remember_turn(turn, reply):
    results = [result for _name, _args, result in turn.steps]
    newest = [result for result in reversed(results) if result.listed]
    # a list the person saw wins over pages that were only read
    listed = next((result.listed for result in newest if result.reply), newest[0].listed if newest else [])
    turn.session.add(turn.message, reply, listed, any(result.reply and result.listed for result in results),
                     [name for result in results for name in result.files],
                     [change for result in results for change in result.undo])
