"""Loads the small JavaScript files in the js/ folder, so Python files stay Python."""

from pathlib import Path

JS_FOLDER = Path(__file__).parent / "js"


def load_js(name):
    """The script text, without the comment lines at the top (Playwright wants a bare function)."""
    lines = (JS_FOLDER / name).read_text(encoding="utf-8").splitlines()
    while lines and lines[0].startswith("//"):
        lines.pop(0)
    return "\n".join(lines)
