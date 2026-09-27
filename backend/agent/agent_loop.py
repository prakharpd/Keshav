"""
The "agent loop": ask the model for its next move, run any tool it
asks for, hand back the result, and repeat until it gives a plain
text answer (or we hit the safety step limit).
"""

import json

from backend.agent.config import MAX_TOOL_STEPS
from backend.agent.llm_client import call_llm
from backend.agent.prompts import SYSTEM_PROMPT
from backend.tools.registry import AVAILABLE_TOOLS
from backend.memory.conversation_memory import add_user_message, add_assistant_message, get_history


def ask_assistant(user_message: str) -> str:
    """
    Send the user's message to the model and let it use tools as needed.

      1. Ask the model for its next move.
      2. If it wants to call a tool, run the tool and hand back the result.
      3. Repeat until the model gives a plain text answer instead of a
         tool call, or we hit MAX_TOOL_STEPS as a safety net.
    """
    add_user_message(user_message)

    # `messages` is the working list for this turn only — it can grow
    # with tool calls and tool results without cluttering the long-term
    # conversation history, which only ever gets the final reply. The
    # `+` below makes a fresh list, so appending to `messages` doesn't
    # touch the stored history.
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + get_history()

    for step in range(MAX_TOOL_STEPS):
        print(f"[agent] step {step + 1}/{MAX_TOOL_STEPS}: asking model...", flush=True)
        assistant_message = call_llm(messages)
        messages.append(assistant_message)

        tool_calls = assistant_message.get("tool_calls")
        if not tool_calls:
            # No tool call — the model is giving its final answer.
            reply_text = assistant_message.get("content", "")
            add_assistant_message(reply_text)
            return reply_text

        # The model wants to use one or more tools. Run each one and
        # feed the result back as a "tool" message so the model can
        # see what happened and decide what to do next.
        for call in tool_calls:
            fn_name = call["function"]["name"]
            fn_args = call["function"].get("arguments", {})
            call_id = call.get("id")

            # Ollama sometimes sends arguments as a JSON string instead
            # of a dict, depending on the model — handle both.
            if isinstance(fn_args, str):
                fn_args = json.loads(fn_args) if fn_args else {}

            tool_fn = AVAILABLE_TOOLS.get(fn_name)
            if tool_fn is None:
                result = f"Error: unknown tool {fn_name!r}"
            else:
                try:
                    result = tool_fn(**fn_args)
                except Exception as e:
                    result = f"Error running {fn_name}: {e}"

            # Cloud providers need this id to know which call a result
            # answers (Ollama doesn't use it, but every provider now
            # supplies one — see providers/ollama_provider.py).
            tool_message = {"role": "tool", "content": str(result)}
            if call_id is not None:
                tool_message["tool_call_id"] = call_id
            messages.append(tool_message)

    # If we get here, the model used tools MAX_TOOL_STEPS times without
    # ever giving a final answer — stop instead of looping forever.
    fallback = "I wasn't able to finish that after several tool steps — could you rephrase or narrow the request?"
    add_assistant_message(fallback)
    return fallback
