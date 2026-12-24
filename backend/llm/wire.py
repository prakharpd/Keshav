"""Claude and Gemini want the system text apart, and turns that alternate."""


def split_system(messages):
    """(system text, user/assistant turns). Starts with the user and never repeats a role."""
    system, turns = [], []
    for message in messages:
        role = message.get("role") or "user"
        content = str(message.get("content") or "").strip()
        if not content:
            continue
        if role == "system":
            system.append(content)
        elif turns and turns[-1]["role"] == role:
            turns[-1]["content"] += "\n\n" + content
        else:
            turns.append({"role": "assistant" if role == "assistant" else "user", "content": content})
    if not turns or turns[0]["role"] != "user":
        turns.insert(0, {"role": "user", "content": "(conversation start)"})
    return "\n\n".join(system), turns
