"""
What the tool loop does with each kind of reply from the model.

Each handler returns "done" (the turn is over), "force" (stop and write an
answer from what we have) or "again" (ask the model once more).
"""

import json

from backend.agent import react_prompts as words
from backend.agent.common import answer, done
from backend.mcp.guard import needs_approval
from backend.mcp.mcp_server import list_tool_names


def on_final(run, raw, step):
    if run.tools_run:
        yield answer(step["text"].strip() or "Done.")
        yield done()
        return "done"
    # A job on the computer cannot be answered from imagination.
    run.early_finals += 1
    if run.early_finals >= 3:
        yield answer(words.GIVE_UP)
        yield done()
        return "done"
    run.remind(raw, words.NO_TOOL_YET)
    return "again"


def on_text(run, raw, step):
    text = (step.get("text") or "").strip()
    if text and run.tools_run and not words.ACTION_LINE.search(raw):
        yield answer(text)  # a plain reply after real work
        yield done()
        return "done"
    run.bad_replies += 1
    if run.bad_replies >= 3:
        return "force"
    run.remind(raw, words.NOT_A_STEP.format(names=", ".join(list_tool_names())))
    return "again"


def on_tool(run, raw, step):
    name, args = step["name"], step.get("args") or {}
    key = f"{name}:{json.dumps(args, sort_keys=True, default=str)}"
    run.calls[key] += 1
    if run.calls[key] >= 3:
        return "force"  # stuck in a loop: write the answer from what we have
    if run.calls[key] == 2:
        run.observe(raw, name, "You already did exactly this. Try something different or write the Final Answer.")
        return "again"
    reason = needs_approval(name, args)
    if reason:
        run.pending = {"raw": raw, "name": name, "args": args}
        yield {"type": "approval_needed", "name": name, "args": args, "reason": reason}
        yield done()
        return "done"
    yield from run.execute(raw, name, args)
    return "again"


HANDLERS = {"final": on_final, "text": on_text, "tool": on_tool}
