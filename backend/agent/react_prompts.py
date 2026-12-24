"""The words the tool loop says to the model, and a fix for a common model habit."""

import re

SYSTEM = """\
You are Keshav, a local desktop assistant working on the user's computer. Today is {today}.
Work step by step with the tools. Reply in exactly ONE of these two formats.

To use a tool:
Thought: <short reason>
Action: <tool name>
Action Input: <JSON object>

When you are finished:
Thought: <short reason>
Final Answer: <answer for the user>

Rules:
- One tool per step. Use only the tools listed below. Never invent tool names, file names, web addresses or results.
- The Final Answer must be based on tool results you actually received.
- After open_page or click_element, call read_page or snapshot_page before answering.
- Never click Buy, Place Order or anything that spends money unless the user asked.
- Files and shell commands stay inside the workspace folder.

Example (the names here are only an illustration; never reuse them as results):
Thought: I need to see which files exist.
Action: ls_list
Action Input: {{"path": "."}}
Observation: (the real tool result appears here)
Thought: Now I have the real list.
Final Answer: <describe exactly what the Observation showed>

{tools}"""

CONTINUE = "Continue. Use one tool, or write the Final Answer using only the tool results above."
FORCE_FINAL = (
    "Stop using tools now. Write the Final Answer for the user using only the tool results above. "
    "If the task was not completed, say what was done and what is still missing. Reply with plain text."
)
NO_TOOL_YET = (
    "You have not used any tool yet, so you cannot know the result. "
    "Do the task with a tool now. Reply with Thought, Action and Action Input."
)
NOT_A_STEP = "That was not a valid step. Tool names are: {names}. Reply with Action + Action Input, or Final Answer."
GIVE_UP = "I could not do that: the model did not manage to run any tool. Try again, or pick a larger model."

ACTION_LINE = re.compile(r"^\s*Action\s*:", re.IGNORECASE | re.MULTILINE)
MADE_UP = re.compile(r"\n\s*(?:Observation|Thought|Final Answer)\s*:", re.IGNORECASE)


def cut_made_up_results(raw):
    """Small models often keep writing after their tool call: a fake Observation, a second Thought,
    even a fake Final Answer. Keep only the first step (up to the end of the Action Input)."""
    action = ACTION_LINE.search(raw)
    if not action:
        return raw
    after = MADE_UP.search(raw[action.end():])
    return raw[: action.end() + after.start()].rstrip() if after else raw
