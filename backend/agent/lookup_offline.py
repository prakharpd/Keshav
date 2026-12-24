"""When search or page reading failed completely: say so, then answer from memory."""

from backend.agent.common import answer, done, thought

SYSTEM = (
    "Today is {today}. Answer briefly. You could not check the web, so say that "
    "your answer may be out of date and do not state anything you are unsure of as fact."
)


def answer_offline(turn, note=""):
    yield thought("The web gave nothing usable. Answering from my own knowledge.")
    messages = [
        {"role": "system", "content": SYSTEM.format(today=turn.today)},
        *turn.history[-2:],
        {"role": "user", "content": turn.message},
    ]
    try:
        text = turn.llm.chat(messages, max_tokens=turn.profile.answer_tokens)
    except Exception as exc:
        text = f"I could not reach the web and the model also failed: {exc}"
    yield answer("I could not get live results, so this comes from my own memory and may be out of date.\n\n" + text + ("\n\n" + note if note else ""))
    yield done()
