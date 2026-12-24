"""
The free-form tool loop (ReAct) for jobs on the computer: files, shell,
screenshots, clicking through a website.

Every model uses the same plain-text format (Thought / Action / Action
Input / Final Answer), so no model needs native tool-calling. Safety
built in:
  - a loop guard stops the model repeating the same call,
  - a bad reply gets a corrective hint instead of a crash,
  - dangerous commands pause for the user's OK,
  - when the step budget ends, the model must still write a real answer.
"""

import re
from collections import Counter

from backend.agent import react_prompts as words
from backend.agent.common import answer, browser_frame, done, error, thought, tool_call, tool_result
from backend.agent.react_handlers import HANDLERS
from backend.agent.react_tools import parse_react, parsed_to_step
from backend.mcp.mcp_server import dispatch, tools_prompt
from backend.web.text import clip

BROWSER_TOOLS = frozenset(
    {"open_page", "snapshot_page", "click_element", "type_text", "press_enter",
     "download_item", "read_page", "list_links", "close_browser"}
)


class ReactRun:
    """One tool-loop job. Can pause for approval and continue later."""

    def __init__(self, turn):
        self.turn = turn
        system = words.SYSTEM.format(today=turn.today, tools=tools_prompt())
        self.messages = [{"role": "system", "content": system}, *turn.history[-4:], {"role": "user", "content": turn.message}]
        self.steps = 0
        self.calls = Counter()
        self.bad_replies = 0
        self.tools_run = 0
        self.early_finals = 0
        self.pending = None  # a dangerous call that waits for the user's OK

    def run(self):
        yield from self._loop()

    def resume(self, approved):
        pending, self.pending = self.pending, None
        if not pending:
            yield error("Nothing is waiting for approval.")
            yield done()
        elif not approved:
            yield answer("Okay, I did not run that command.")
            yield done()
        else:
            yield from self.execute(pending["raw"], pending["name"], pending["args"])
            yield from self._loop()

    def _loop(self):
        while self.steps < self.turn.profile.max_steps:
            self.steps += 1
            try:
                raw = words.cut_made_up_results(self._ask_model())
            except Exception as exc:
                yield error(f"The model failed: {exc}")
                yield done()
                return
            step = parsed_to_step(parse_react(raw), raw_text=raw)
            if (step.get("thought") or "").strip():
                yield thought(step["thought"].strip())
            handler = HANDLERS.get(step["kind"], HANDLERS["tool"])
            verdict = yield from handler(self, raw, step)
            if verdict == "done":
                return
            if verdict == "force":
                break
        yield from self._force_final()

    def _ask_model(self):
        profile = self.turn.profile
        return self.turn.llm.chat(self.messages, temperature=0.1, max_tokens=profile.answer_tokens, stop=["Observation:", "\nObservation"])

    def execute(self, raw, name, args):
        yield tool_call(name, args)
        self.tools_run += 1
        result = dispatch(name, args, approved=True)
        yield tool_result(name, result)
        frame = browser_frame() if name in BROWSER_TOOLS else None
        if frame:
            yield frame
        self.observe(raw, name, clip(result, 2500 if self.turn.profile.tier == "small" else 6000))

    def remind(self, raw, hint):
        self.messages += [{"role": "assistant", "content": raw}, {"role": "user", "content": hint}]

    def observe(self, raw, name, result):
        self.remind(raw, f"Observation ({name}):\n{result}\n\n{words.CONTINUE}")

    def _force_final(self):
        messages = self.messages + [{"role": "user", "content": words.FORCE_FINAL}]
        try:
            text = self.turn.llm.chat(messages, temperature=0.2, max_tokens=self.turn.profile.answer_tokens)
        except Exception as exc:
            text = f"I stopped before finishing, and the model failed too: {exc}"
        text = re.sub(r"^\s*(Thought:.*\n)?\s*Final Answer:\s*", "", text, flags=re.IGNORECASE).strip()
        yield answer(text or "I could not finish that task.")
        yield done()
