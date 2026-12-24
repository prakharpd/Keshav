"""The inputs of the chosen tool. Tools with several inputs get a second, small question."""

import re

from backend.agent.writer import compose
from backend.tools.lines import nth_line
from backend.tools.paths import pick_file, shown, typed_name
from backend.tools.words import words

PROMPT = ("Today is {today}. The user asked for something and the tool \"{name}\" ({about}) was chosen. "
          "Fill in its inputs as JSON. Take facts from the earlier results when the request needs them.{extra}")
# "save that", "write it to x.txt", "save the weather": the earlier answer itself. Not "add bread to it".
SAVE_THAT = re.compile(r"\b(save|write|put|store|copy|add|note)\s+(down\s+)?(it|that|this|them|these|"
                       r"(the|that|this)\s+(answer|result|results|weather|list|summary|headlines|report))\b",
                       re.IGNORECASE)
TEXT_FIELD = {"write_file": "content", "edit_file": "text"}
REMOVE = words("delete|remove|drop|take out|strike")
MOST_EARLIER = 3000


def earlier_text(turn):
    """What "save that" means: what this turn just found, or the last answer."""
    if turn.steps:
        result = turn.steps[-1][2]
        if not result.reply and result.evidence:
            turn.draft = turn.draft or compose(turn)  # save the answer, not the raw pages
        return result.reply or turn.draft
    return turn.session.turns[-1]["reply"] if turn.session.turns else ""


def tidy(value):
    """Small models sometimes leave a stray } or ] from the JSON inside a text."""
    for opened, closed in ("{}", "[]"):
        while isinstance(value, str) and value.endswith(closed) and value.count(closed) > value.count(opened):
            value = value[:-1].rstrip()
    return value


def without_folder(text, name):
    """"... with call mom in notes/mine" is not part of the text to write."""
    folder = name.rpartition("/")[0]
    if not folder:
        return text
    tail = rf"\s+(?:in|inside|into|under|to)\s+(?:the\s+)?(?:folder\s+)?{re.escape(folder)}/?(\s+folder)?[\s.]*$"
    return re.sub(tail, "", text or "", flags=re.IGNORECASE)


def ask_model(turn, tool, earlier):
    message = turn.message
    if turn.steps:
        message += f"\n\nEarlier results:\n{earlier[:MOST_EARLIER]}"
    system = PROMPT.format(today=turn.today, name=tool.name, about=tool.about, extra=turn.extra)
    messages = [{"role": "system", "content": system}]
    messages += turn.session.history(turn.limits.history_turns) + [{"role": "user", "content": message}]
    schema = {"type": "object", "properties": tool.fields, "required": list(tool.fields),
              "additionalProperties": False}
    args = turn.llm.choose(messages, schema, max_tokens=turn.limits.answer_tokens)
    # small models invent a value for every box: keep an optional one only if the person typed it
    typed = turn.message.lower()
    return {key: tidy(value) for key, value in args.items()
            if key not in tool.optional or str(value).lower() in typed}


def line_to_remove(turn):
    """"delete the second one": the edit in full, or None when it is not that simple."""
    if turn.steps or not REMOVE.search(turn.message) or not (typed_name(turn.message) or turn.session.files()):
        return None
    path = pick_file("", turn)
    line = nth_line(turn.message, path.read_text(encoding="utf-8", errors="replace")) if path.is_file() else ""
    return {"path": shown(path), "how": "remove", "text": line, "old": line} if line else None


def fill(turn, tool, choice):
    if tool.name == "edit_file" and line_to_remove(turn):
        return line_to_remove(turn)
    if not tool.fields:
        return {"input": str(choice.get("input") or turn.request)}
    key, name = TEXT_FIELD.get(tool.name), typed_name(turn.message)
    earlier = earlier_text(turn) if key else ""
    save_that = bool(earlier and SAVE_THAT.search(turn.message))
    if save_that and name:  # everything is known: no need to ask
        return {"path": name, key: earlier, **({"how": "add", "old": ""} if key == "text" else {})}
    args = ask_model(turn, tool, earlier)
    if save_that:
        args[key] = earlier  # copy it exactly, never let the model retype it
    if name and "path" in tool.fields:
        args["path"] = name
    if key in args and not save_that:
        args[key] = without_folder(args[key], name)
    return args
