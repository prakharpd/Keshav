"""Everything about the message being worked on right now."""

import threading
from datetime import datetime


class Turn:
    def __init__(self, message, session, llm, stop=None):
        self.message = message
        self.request = message  # the model rewrites it so it makes sense alone
        self.question = ""  # what the answer is about, when the message is only an order ("go to ...")
        self.session = session
        self.llm = llm
        self.limits = llm.limits
        self.today = datetime.now().strftime("%A, %d %B %Y")
        self.stop = stop or threading.Event()
        self.extra = ""  # instructions from memory and skills
        self.steps = []  # (tool name, inputs, result)
        self.sources = []  # (title, address), numbered from 1
        self.draft = ""  # an answer already written, because it had to be saved to a file

    def add_source(self, title, url):
        for number, (_title, known) in enumerate(self.sources, 1):
            if url and known == url:
                return number
        self.sources.append((title, url))
        return len(self.sources)

    def used(self):
        """Names of the tools that already worked in this turn."""
        return {name for name, _args, result in self.steps if result.ok}
