"""
Asks the model for one decision: the request in full words, a tool, its input.

This wording and the chat history as real turns gave 20 of 20 right choices
on qwen3:1.7b. Native tool calling gave 8 of 20.
"""

import json

from backend.agent.seen import after_a_step

PROMPT = ("Today is {today}. For the user's last message, choose ONE tool.\n\nTools:\n{tools}\n\n"
          "First write the request in full words (real names, no 'it' or 'they'), then the tool, then its input.{extra}")


def schema(names):
    return {"type": "object", "additionalProperties": False, "required": ["request", "tool", "input"],
            "properties": {"request": {"type": "string"}, "tool": {"type": "string", "enum": names},
                           "input": {"type": "string"}}}


def done_note(turn):
    """What already happened, so the model only picks what is still missing."""
    if not turn.steps:
        return ""
    done = "; ".join(f"{name} {json.dumps(args)[:80]} -> {'worked' if result.ok else 'failed: ' + result.text[:120]}"
                     for name, args, result in turn.steps)
    return f"\n\n(Already done: {done}. Choose a tool only for the part that is still missing, otherwise reply.)" \
        + after_a_step(turn)


def ask(turn, tools):
    lines = "\n".join(f"- {tool.name}: {tool.about}" for tool in tools)
    system = PROMPT.format(today=turn.today, tools=lines, extra=turn.extra)
    messages = [{"role": "system", "content": system}]
    messages += turn.session.history(turn.limits.history_turns)
    messages.append({"role": "user", "content": turn.message + done_note(turn)})
    return turn.llm.choose(messages, schema([tool.name for tool in tools]))
