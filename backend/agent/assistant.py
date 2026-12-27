"""The way in: one message comes in, events come out. Nothing here ever raises."""

import threading
import traceback

from backend.agent import commands, events, loop, memory, skills
from backend.agent.language import ANSWER_IN, in_english, is_foreign
from backend.agent.quick import quick_reply
from backend.agent.session import Session
from backend.agent.stopping import StoppableModel, Stopped, wait_for
from backend.agent.turn import Turn
from backend.llm import LLMError, get_llm
from backend.research.run import research

session = Session()
stop_flag = threading.Event()


def new_turn(message):
    turn = Turn(message, session, get_llm(), stop_flag)
    turn.llm = StoppableModel(turn.llm, turn)
    turn.extra = memory.as_notes() + skills.notes_for(message)
    return turn


def forget_paused():
    """A new message means the waiting step is dropped. Keep a note, so "it" still has a meaning."""
    paused, session.paused = session.paused, None
    if paused:
        name = paused["args"].get("path", "")
        note = f"I did not do it: I was waiting for your OK to use {paused['tool'].name} {name}."
        session.add(paused["turn"].message, note, files=[name] if name else [])


def answer_message(message, mode):
    chosen = None
    if message.startswith("/"):
        name, _, rest = message[1:].partition(" ")
        chosen = skills.find(name.lower())
        if name.lower() == "research" and rest.strip():
            message, mode = rest.strip(), "research"
        elif chosen:
            message = rest.strip() or chosen["description"]
        else:
            message = yield from commands.run(message, session)
            if not message:
                return
    forget_paused()
    if quick_reply(message):
        yield events.answer(quick_reply(message))
        return
    said = message
    if is_foreign(message):
        message = wait_for(stop_flag, lambda: in_english(get_llm(), said))
        yield events.thought(f"In English: {message}")
    turn = new_turn(message)
    if message != said and turn.limits.tier != "small":  # small models write other languages badly
        turn.extra += ANSWER_IN.format(message=said)
    if chosen:
        turn.extra += skills.as_notes(chosen)
    yield from research(turn) if mode == "research" else loop.run(turn)


def safely(work):
    try:
        yield from work
    except Stopped:
        yield events.answer("Stopped.")
    except LLMError as problem:
        yield events.error(str(problem))
    except Exception as problem:
        traceback.print_exc()
        yield events.error(f"Something went wrong: {problem}")
    yield events.done()


def handle(message, mode=""):
    global stop_flag
    stop_flag = threading.Event()  # a new one each time, so work left behind by Stop stays stopped
    return safely(answer_message(message, mode))


def resume(approved):
    stop_flag.clear()
    return safely(loop.resume(session, approved))


def stop():
    stop_flag.set()


def reset():
    session.clear()
