"""After a tool has run: is the job done, or is something asked for still missing?"""

import re

from backend.tools.words import FILE, changes, words

CHANGERS = {"write_file", "edit_file"}
# "search ... and save it": the finding comes first, the saving after
FIND_THEN_SAVE = re.compile(r"\b(search|find|look up|check|get|weather|read|open|summari[sz]e)\b.*"
                            r"\b(and|then)\s+(save|write|put|store|add|copy|note)\s+(it|that|this|them|the)\b",
                            re.IGNORECASE)
ALSO = re.compile(r"(?<=[\w.,] )(then|after that|also|and (open|save|write|search|add|create|make|click|type|"
                  r"remember|run|note))\b", re.IGNORECASE)
# the tools that do what each word asks for
DONE_BY = dict.fromkeys(("save", "write", "add", "create", "make", "note"), CHANGERS)
DONE_BY.update(open={"open_page", "search_site"}, search={"web_search", "search_site"}, click={"click_on"}, type={"type_into"},
               remember={"remember"}, run={"run_command"})
# things only one tool can do
WANTED = {"find_images": words("pictures?|images?|photos?|pics?|wallpapers?"),
          "weather": words("weather|temperature|forecast")}
MOST_FAILURES = 2
MOST_EXTRA_STEPS = 3


def second_job(turn):
    """"... and save it", "... then open it": asked for, and not done yet."""
    for match in ALSO.finditer(turn.message):
        verb = (match.group(2) or "").lower()
        if verb in DONE_BY and not DONE_BY[verb] & turn.used():
            return True
        if not verb and len(turn.steps) < 2:  # a bare "then": one more step
            return True
    return False


def more_to_do(turn):
    if turn.limits.tier == "large":
        return True  # it will choose "reply" when it is finished
    if not turn.steps[-1][2].ok:
        return sum(not result.ok for _name, _args, result in turn.steps) < MOST_FAILURES
    saved = bool(CHANGERS & turn.used())
    if changes(turn.message) and FILE.search(turn.message) and not saved:
        return True
    if saved and FIND_THEN_SAVE.search(turn.message):
        return False  # saving was the last thing asked for
    missing = any(said.search(turn.message) and name not in turn.used() for name, said in WANTED.items())
    return (missing or second_job(turn)) and len(turn.steps) < MOST_EXTRA_STEPS
