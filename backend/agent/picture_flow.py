"""
The pictures flow.

Real picture files are saved by code, then shown in the chat. The model
only chose the subject and how many, so it can never invent a file name.
"""

from backend.agent.common import answer, done, thought, tool_call, tool_result
from backend.agent.picture_browser import save_from_browser
from backend.web.pictures import MAX_PICTURES, save_pictures


def run_images(turn, subject, count):
    count = max(1, min(count or 2, MAX_PICTURES))
    yield thought(f"Looking for {count} picture(s) of {subject}.")
    yield tool_call("image_search", {"query": subject, "count": count})
    names = save_pictures(subject, count)
    yield tool_result("image_search", f"Saved {len(names)} picture(s).")
    if not names:
        yield thought("Image search found nothing, so I will try the browser.")
        names = yield from save_from_browser(subject, count)
    if not names:
        yield answer(f"I could not save a picture of {subject}. Please try again.")
    else:
        pictures = "\n".join(f"![{subject}](/downloads/{name})" for name in names)
        yield answer(f"Here are pictures of {subject}:\n\n{pictures}")
    yield done()
