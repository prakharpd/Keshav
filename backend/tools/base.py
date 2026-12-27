"""What a tool is, and what it gives back."""

from dataclasses import dataclass, field


@dataclass
class Result:
    text: str  # what happened, for the trace and the model
    reply: str = ""  # an answer written by code, shown exactly as it is
    evidence: str = ""  # text the model must write the answer from
    listed: list = field(default_factory=list)  # (title, link) shown, for "open the first one"
    ok: bool = True
    blocked_url: str = ""  # a page that needs the person to pass a human check
    try_elsewhere: str = ""  # a site that gave nothing to read (its name): other sites are tried
    files: list = field(default_factory=list)  # files read or changed
    undo: list = field(default_factory=list)  # (file, its old text or None)


@dataclass
class Tool:
    name: str
    about: str  # one line the model reads
    run: callable  # run(args, turn) -> Result
    offer: callable = None  # offer(turn) -> True when this message could need it
    fields: dict = None  # several inputs: asked for in a second question
    ask_first: callable = None  # ask_first(args, turn) -> why the person must agree, or ""
    browser: bool = False  # the browser picture changes when it runs
    optional: set = field(default_factory=set)  # inputs that may be left out
