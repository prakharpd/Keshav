"""
What is remembered between messages: the chat, the last list that was shown
(so "open the first one" works), files that were touched and a paused task.
The chat is saved, so a restart does not forget it.
"""

import json

from backend import config

SAVE_FILE = config.SUPPORT_DIR / "session.json"
KEEP_TURNS = 30
SHORT_REPLY = 400
SHOWN = 6


class Session:
    def __init__(self, path=SAVE_FILE):
        self.path = path  # None keeps everything in memory
        self.turns = []
        self.paused = None  # a task waiting for the person
        self.load()

    def load(self):
        if not self.path:
            return
        try:
            self.turns = json.loads(self.path.read_text(encoding="utf-8"))["turns"]
        except (OSError, ValueError, KeyError):
            self.turns = []

    def save(self):
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"turns": self.turns}), encoding="utf-8")

    def add(self, user, reply, listed=(), shown=False, files=(), undo=()):
        """shown: the list was part of the answer, not just pages that were read."""
        self.turns.append({"user": user, "reply": reply, "listed": [list(item) for item in listed], "shown": shown,
                           "files": list(files), "undo": [list(item) for item in undo]})
        del self.turns[:-KEEP_TURNS]
        self.save()

    def listed(self):
        """The newest list of links that was shown."""
        return next((turn["listed"] for turn in reversed(self.turns[-4:]) if turn["listed"]), [])

    def files(self):
        """Files touched lately, the newest last."""
        names = []
        for turn in self.turns[-6:]:
            for name in turn["files"]:
                if name in names:
                    names.remove(name)
                names.append(name)
        return names

    def history(self, count):
        """The last turns as real chat messages."""
        messages = []
        for turn in self.turns[-count:]:
            messages.append({"role": "user", "content": turn["user"]})
            messages.append({"role": "assistant", "content": short(turn)})
        return messages

    def drop_last(self):
        if not self.turns:
            return None
        turn = self.turns.pop()
        self.save()
        return turn

    def clear(self):
        self.turns, self.paused = [], None
        self.save()


def short(turn):
    """An old answer in a few words, plus the list it showed."""
    text = " ".join(turn["reply"].split("\n**Sources**")[0].split())[:SHORT_REPLY]
    if turn["listed"] and turn.get("shown"):
        rows = "; ".join(f"{i}. {title[:60]} <{url}>" for i, (title, url) in enumerate(turn["listed"][:SHOWN], 1))
        text += f"\n(Listed: {rows})"
    return text
