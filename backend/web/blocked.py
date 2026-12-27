"""
Pages that stop a program instead of showing the article: "Verify you are
human", "Just a moment...", HTTP 403 and so on.

We never try to get past these checks. We notice them, skip the page,
remember the site for a few minutes (so we do not knock again and again)
and tell the user why. The user can solve a check by hand in the browser
panel, and that clears the memory for the site.
"""

import re
import time

REMEMBER_SECONDS = 600
SHORT_PAGE = 2500  # a long article that only mentions "captcha" is not a check page

CHECK_WORDS = re.compile(
    r"just a moment|checking your browser|checking if the site connection is secure|"
    r"verify you are (?:a )?human|are you a (?:robot|human)|not a robot|performing security verification|"
    r"protect against malicious bots|enable javascript and cookies|unusual traffic|captcha|"
    r"request blocked|attention required|access denied|pardon our interruption|press & hold|ddos protection",
    re.IGNORECASE,
)

BOT_CHECK_ERROR = "The site asked to verify I am human (a bot check)."
REFUSES = "refuses automated browsers"
# what the browser says when a site cuts the connection on it. A dead network says something else.
CUT_OFF = ("ERR_HTTP2_PROTOCOL_ERROR", "ERR_HTTP_RESPONSE_CODE_FAILURE", "ERR_CONNECTION_RESET",
           "ERR_CONNECTION_CLOSED", "ERR_EMPTY_RESPONSE", "chrome-error://", REFUSES)
REASONS = [
    ("bot check", "asked to verify I am human"),
    ("HTTP 403", "blocks automated readers (HTTP 403)"),
    ("HTTP 429", "is limiting how fast I can read (HTTP 429)"),
] + [(words, REFUSES) for words in CUT_OFF]

blocked = {}  # host -> (time, reason)


def bot_check_in(title, text):
    """True when the page is a check page and not the article."""
    head = f"{title} {(text or '')[:600]}"
    return bool(CHECK_WORDS.search(head)) and len(text or "") < SHORT_PAGE


def block_reason(error):
    """The reader's error text in plain words, or "" when it is not a block."""
    return next((reason for key, reason in REASONS if key in (error or "")), "")


def remember_block(host, reason):
    blocked[host] = (time.time(), reason)


def block_for(host):
    """Why the site is blocked (said recently), or ""."""
    when, reason = blocked.get(host, (0, ""))
    return reason if time.time() - when < REMEMBER_SECONDS else ""


def forget_block(host):
    blocked.pop(host, None)


CHECK_ADVICE = "I do not try to get past such checks. If you need that site, open it in your own browser."


def blocked_note(hosts):
    hosts = list(dict.fromkeys(hosts))[:4]
    if not hosts:
        return ""
    return "These sites stopped me with a bot check or a block: " + ", ".join(hosts) + ". " + CHECK_ADVICE
