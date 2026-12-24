"""The screen tool: the name of the active window and a screenshot."""

from backend.tools.base import Result
from backend.tools.screen_actions import read_active_window, take_screenshot


def look_at_screen(args, turn):
    window, shot = read_active_window(), take_screenshot()
    saved = shot.split(". ")[0]
    ok = not shot.startswith("Error")
    return Result(f"{window}\n{saved}", reply=f"{window}\n\n{saved}.", ok=ok)
