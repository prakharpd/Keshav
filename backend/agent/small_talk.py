"""
Hello, thanks and goodbye, answered by code. A small model sometimes refuses
"yooooo", and these need no thinking anyway. Stretched words are fine:
"yooooo" is "yo" and "thankssss" is "thanks".
"""

import re

HELLO = {"hi", "hello", "hey", "hiya", "howdy", "yo", "hola", "namaste", "namaskar", "bonjour"}
FILLER = {"there", "bro", "buddy", "man", "dude", "mate", "friend", "everyone", "all", "keshav", "boss", "sir"}
THANKS = {"thanks", "thank", "thx", "ty", "thankyou"}
BYE = {"bye", "goodbye", "cya", "later", "see"}
EXTRA = {"you", "u", "so", "much", "a", "lot", "soon"}  # "thank you so much", "see you soon"
# said as one word after the phrases below are replaced
HOW_ARE_YOU = "howru"
PHRASES = [("how are you doing", HOW_ARE_YOU), ("how are you", HOW_ARE_YOU), ("how r u", HOW_ARE_YOU),
           ("how is it going", HOW_ARE_YOU), ("what is up", HOW_ARE_YOU), ("whats up", HOW_ARE_YOU),
           ("what up", HOW_ARE_YOU), ("wassup", HOW_ARE_YOU), ("wazzup", HOW_ARE_YOU), ("sup", HOW_ARE_YOU),
           ("good morning", "goodmorning"), ("good afternoon", "goodafternoon"), ("good evening", "goodevening"),
           ("good night", "goodnight")]
TIMES = {"goodmorning": "Good morning!", "goodafternoon": "Good afternoon!", "goodevening": "Good evening!"}
ASK = "What can I do for you?"


def squeezed(word):
    """"yooooo" -> "yo", "hello" -> "helo": a stretched word looks like the plain one."""
    return re.sub(r"(\w)\1+", r"\1", word)


KNOWN = HELLO | FILLER | THANKS | BYE | EXTRA | {"how", "are", "you", "doing", "r", "is", "it", "going", "what", "up",
                                                   "whats", "wassup", "wazzup", "sup", "good", "morning", "afternoon",
                                                   "evening", "night"}
PLAIN = {squeezed(word): word for word in KNOWN}


def words_of(message):
    """The words of a message with stretched ones made plain and the phrases made one word."""
    tokens = re.findall(r"[a-z]+", message.lower().replace("'", ""))
    text = " ".join(PLAIN.get(squeezed(token), token) for token in tokens)
    for phrase, word in PHRASES:
        text = re.sub(rf"\b{phrase}\b", word, text)
    return text.split()


def greeting(words):
    hello = next((word for word in words if word in HELLO), "")
    opener = next((TIMES[word] for word in words if word in TIMES), f"{hello.capitalize()}!" if hello else "")
    how = "I'm doing well, thanks." if HOW_ARE_YOU in words else ""
    return " ".join(part for part in (opener, how, ASK) if part)


def small_talk_reply(message):
    """The reply, or "" when the message is more than hello, thanks or goodbye."""
    words = words_of(message)
    if not words:
        return ""
    if words[0] in THANKS and set(words) <= THANKS | EXTRA | FILLER:
        return "You're welcome! Tell me if you need anything else."
    if words[0] in BYE and set(words) <= BYE | EXTRA | FILLER:
        return "Bye! Come back any time."
    if words == ["goodnight"]:
        return "Good night!"
    markers = {HOW_ARE_YOU} | set(TIMES)
    if set(words) <= HELLO | FILLER | markers and set(words) & (HELLO | markers):
        return greeting(words)
    return ""
