"""Scans a contract file, or pasted text, for risky clauses."""

from backend.tools.base import Result
from backend.tools.contract_tool import contract_check
from backend.tools.paths import pick_file
from backend.tools.words import FILE_NAME

PASTED = 300  # a message this long is the contract itself


def check_contract(args, turn):
    text, name = turn.message, ""
    if FILE_NAME.search(turn.message) or len(turn.message) < PASTED:
        path = pick_file(args["input"], turn)
        if not path.is_file():
            return Result("No contract", ok=False, reply="Paste the contract text, or name the file it is in.")
        text, name = path.read_text(encoding="utf-8", errors="replace"), path.name
    report = contract_check(text)
    return Result(report, reply=report, files=[name] if name else [])
