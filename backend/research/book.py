"""The pages a report is built from. Its source list comes from these, so a link is never invented."""

from dataclasses import dataclass

from backend.web.rank import select_evidence


@dataclass
class Source:
    title: str
    url: str
    text: str


class Book:
    def __init__(self):
        self.sources = []
        self.blocked = []  # sites that stopped us with a bot check or a block

    def __len__(self):
        return len(self.sources)

    def add(self, title, url, text):
        """The number of this page in the report."""
        for number, known in enumerate(self.sources, 1):
            if known.url == url:
                return number
        self.sources.append(Source(title, url, text))
        return len(self.sources)

    def passages(self, number, question, budget):
        """The best passages of one page, for taking notes."""
        source = self.sources[number - 1]
        chosen = select_evidence([(source.title, source.text)], question, budget, per_source_share=1.0)
        return "\n".join(passage.text for passage in chosen)
