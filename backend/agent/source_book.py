"""
The pages an answer is built from. The list of sources at the bottom of an
answer is made from these real pages, so a link can never be invented.
"""


import re
from dataclasses import dataclass, field

from backend.web.rank import format_evidence, select_evidence
from backend.web.text import clip


@dataclass
class Source:
    title: str
    url: str
    text: str
    snippet: str = ""

    @property
    def label(self) -> str:
        host = re.sub(r"^https?://(www\.)?", "", self.url).split("/")[0]
        return f"{clip(self.title or host, 90)} ({host})"


@dataclass
class SourceBook:
    sources: list[Source] = field(default_factory=list)
    blocked: list = field(default_factory=list)  # sites that stopped us with a bot check or a block

    def add(self, title: str, url: str, text: str, snippet: str = "") -> int:
        for index, existing in enumerate(self.sources, start=1):
            if existing.url == url:
                return index
        self.sources.append(Source(title, url, text, snippet))
        return len(self.sources)

    def __len__(self) -> int:
        return len(self.sources)

    def full_text(self):
        """Every page in full, each after its "[n] title (host)" line."""
        return "\n".join(f"[{i}] {s.label}\n{s.snippet}\n{s.text}" for i, s in enumerate(self.sources, start=1))

    def evidence(self, query: str, budget: int, recent_years=()) -> str:
        pages = [
            (s.label, (s.snippet + "\n" if s.snippet else "") + s.text) for s in self.sources
        ]
        chosen = select_evidence(pages, query, budget, recent_years=recent_years)
        return format_evidence(chosen, [label for label, _ in pages])

    def evidence_for(self, index: int, query: str, budget: int) -> str:
        """The best passages of ONE source (used for note taking)."""
        source = self.sources[index - 1]
        text = (source.snippet + "\n" if source.snippet else "") + source.text
        chosen = select_evidence([(source.label, text)], query, budget)
        return "\n".join(p.text for p in chosen)
