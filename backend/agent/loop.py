"""
The loop: pick a tool, run it, look at what happened, repeat.

Code decides what can be picked and when to stop. The model only picks and
writes. A task can pause for the person's OK or for a human check.
"""

import traceback

from backend.agent import events, picker
from backend.agent.enough import more_to_do
from backend.agent.fill import fill
from backend.agent.gate import offered
from backend.agent.obvious import obvious_choice
from backend.agent.other_sites import other_sites
from backend.agent.stopping import wait_for
from backend.agent.writer import write_answer
from backend.tools.base import Result
from backend.tools.refused import failed
from backend.web.text import host_of

HUMAN_CHECK = ("{host} wants to check that you are human. I don't get past such checks. Please do it in the "
               "browser panel, then press Continue.")


def run(turn):
    yield from steps(turn)
    if not turn.session.paused:
        yield from write_answer(turn)


def steps(turn):
    while len(turn.steps) < turn.limits.max_steps and not turn.stop.is_set():
        choice = next_step(turn)
        if not choice:
            return
        tool, data = choice
        args = fill(turn, tool, data)
        if any(name == tool.name and old == public(args) for name, old, _result in turn.steps):
            return  # the same call again would give the same result
        reason = tool.ask_first(args, turn) if tool.ask_first else ""
        if reason:
            turn.session.paused = {"why": "approval", "turn": turn, "tool": tool, "args": args}
            yield events.approval(tool.name, public(args), reason)
            return
        yield from run_tool(turn, tool, args)
        if turn.session.paused or not more_to_do(turn):
            return


def next_step(turn):
    """(tool, the model's choice), or None when it is time to answer."""
    other = other_sites(turn)  # a site said no: other sites are tried, the model is not asked
    if other:
        return other
    tools = offered(turn)
    if [tool.name for tool in tools] == ["reply"]:
        return None
    obvious = obvious_choice(turn, tools)
    if obvious:
        return obvious
    choice = picker.ask(turn, tools)
    if not turn.steps:
        turn.request = str(choice.get("request") or turn.message)
    tool = next((tool for tool in tools if tool.name == choice.get("tool")), None)
    return None if tool is None or tool.name == "reply" else (tool, choice)


def public(args):
    return {key: value for key, value in args.items() if key != "control"}


def run_tool(turn, tool, args):
    yield events.tool_call(tool.name, public(args))
    try:
        result = wait_for(turn.stop, lambda: tool.run(args, turn))
    except Exception as problem:
        result = failed(tool, problem)
        if not result.try_elsewhere:  # a site saying no is not a bug: no traceback
            traceback.print_exc()
    yield events.tool_result(tool.name, result.text)
    if tool.browser and events.browser_frame():
        yield events.browser_frame()
    if result.blocked_url:
        turn.session.paused = {"why": "human", "turn": turn, "tool": tool, "args": args}
        yield events.needs_you(HUMAN_CHECK.format(host=host_of(result.blocked_url)), result.blocked_url)
        return
    turn.steps.append((tool.name, public(args), result))


def resume(session, approved):
    """Carries on after the person answered a pause."""
    paused, session.paused = session.paused, None
    if not paused:
        yield events.error("Nothing is waiting for you.")
        return
    turn, tool, args = paused["turn"], paused["tool"], paused["args"]
    turn.stop.clear()
    if approved:
        yield from run_tool(turn, tool, args)
        if not session.paused and turn.steps and more_to_do(turn):
            yield from steps(turn)
    else:
        said_no = Result("The person said no.", ok=False, reply="Okay, I did not do that.")
        turn.steps.append((tool.name, public(args), said_no))
    if not session.paused:
        yield from write_answer(turn)
