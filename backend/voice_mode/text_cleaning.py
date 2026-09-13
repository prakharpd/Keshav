"""
Turning a chat reply into something worth reading aloud.

Pure text transforms, no model or file I/O — easy to test on their own.
"""

import re

from backend.voice_mode.voice_config import MAX_CHARS


def clean_for_speech(text):
    """
    Strip markdown so Kokoro doesn't literally say
    "exclamation bracket description bracket slash downloads slash
    image underscore 28 dot webp".

    The chat bubbles keep their formatting - this only affects audio.
    """
    if not text:
        return ""

    # images: drop them completely, they're shown in the side panel
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)

    # links: keep the words, drop the URL
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)

    # code blocks and inline code
    text = re.sub(r"```[\s\S]*?```", " (code block) ", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)

    # bold / italic / headings / list bullets / blockquotes
    text = re.sub(r"\*\*([^*]*)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]*)\*", r"\1", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*>\s?", "", text, flags=re.MULTILINE)

    # bare URLs - nobody wants to hear "h t t p s colon slash slash"
    text = re.sub(r"https?://\S+", " ", text)

    # emoji and other symbols Kokoro can't pronounce
    text = re.sub(r"[\U00010000-\U0010ffff]", " ", text)
    text = re.sub(r"[←-⯿☀-➿]", " ", text)

    # tidy up whitespace
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text)
    text = text.strip()

    if len(text) > MAX_CHARS:
        # cut at the last sentence end so it doesn't stop mid-word
        cut = text[:MAX_CHARS]
        last_stop = max(cut.rfind("."), cut.rfind("!"), cut.rfind("?"))
        if last_stop > MAX_CHARS // 2:
            cut = cut[: last_stop + 1]
        text = cut + " That's the short version."

    return text


def split_sentences(text):
    """
    Kokoro handles a few sentences at a time best. Splitting also lets
    long replies start playing sooner in a future streaming version.
    """
    parts = re.split(r"(?<=[.!?])\s+", text)
    chunks = []
    current = ""
    for part in parts:
        if len(current) + len(part) < 400:
            current = (current + " " + part).strip()
        else:
            if current:
                chunks.append(current)
            current = part
    if current:
        chunks.append(current)
    return chunks or [text]
