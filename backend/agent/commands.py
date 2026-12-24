"""Slash commands. Code handles them, so they work the same with every model."""

from backend.agent import events, memory, skills
from backend.agent.check_model import run_check
from backend.llm import get_llm
from backend.tools.paths import safe_path
from backend.tools.registry import all_tools

HELP = """**Commands**
- `/new` forget this chat
- `/undo` take back the last message and put changed files back
- `/retry` answer the last message again
- `/research <topic>` deep research with a written report
- `/remember <fact>` keep a fact for every chat
- `/memory` show remembered facts, `/forget <number>` drop one
- `/skills` list skills; use one with `/name your request`
- `/tools` list the tools
- `/check` test how well the current model picks tools"""


def undo(session):
    turn = session.drop_last()
    if not turn:
        return "There is nothing to undo."
    restored = []
    for name, old in reversed(turn["undo"]):
        path = safe_path(name)
        if old is None:
            path.unlink(missing_ok=True)
        else:
            path.write_text(old, encoding="utf-8")
        restored.append(name)
    note = f" Put back: {', '.join(dict.fromkeys(restored))}." if restored else ""
    return f"Took back “{turn['user']}”.{note}"


def listing(word):
    if word == "tools":
        return "**Tools**\n" + "\n".join(f"- {tool.name}: {tool.about}" for tool in all_tools())
    if word == "skills":
        found = skills.all_skills()
        if not found:
            return f"No skills yet. Add a folder with a SKILL.md file in `{skills.FOLDER}`."
        return "**Skills**\n" + "\n".join(f"- /{s['name']}: {s['description']}" for s in found)
    facts = memory.facts()
    return "**Remembered**\n" + "\n".join(f"{i}. {f}" for i, f in enumerate(facts, 1)) if facts \
        else "Nothing remembered yet."


def run(message, session):
    """Yields events. Returns a message to answer as usual (retry, skill), or None."""
    word, _, rest = message[1:].partition(" ")
    word, rest = word.lower(), rest.strip()
    if word == "retry":
        last = session.drop_last()
        if last:
            return last["user"]
        text = "There is nothing to retry."
    elif word == "new":
        session.clear()
        text = "Started a new chat."
    elif word == "undo":
        text = undo(session)
    elif word == "remember" and rest:
        memory.remember(rest)
        text = f"I will remember this: {rest}"
    elif word == "forget" and rest.isdigit():
        gone = memory.forget(int(rest))
        text = f"Forgot: {gone}" if gone else "There is no fact with that number."
    elif word in ("memory", "tools", "skills"):
        text = listing(word)
    elif word == "check":
        yield events.thought("Testing the model on sample messages…")
        text = run_check(get_llm())
    else:
        text = HELP
    yield events.answer(text)
    return None
