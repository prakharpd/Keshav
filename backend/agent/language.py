"""
Messages in another language. The rules in this app read English, so the
message is put into English first. A bigger model then answers in the person's
language. A small one answers in English: it gets facts wrong when it writes Hindi.
"""

import re

# short everyday words of Hindi in Latin letters, Spanish, French and German
OTHER_WORDS = set("hai hain kya kaun kaise kaisa kaisi kahan kab kyu kyun kitna kitne kitni mujhe mera meri batao bataiye "
                  "karo nahi aaj ka ki ke ko mausam hoga quien quién que qué cual cuál es el los las una por para como "
                  "cómo dónde está est le les une qui où quel quelle pour dans der das und ist wer wie was ein eine "
                  "nicht".split())
ENOUGH_WORDS = 2
PROMPT = ("Translate the message into simple English. Keep names, numbers, file names and links as they are. "
          "Do not answer it.\n\nMessage: {message}")
SCHEMA = {"type": "object", "properties": {"english": {"type": "string"}}, "required": ["english"],
          "additionalProperties": False}
ANSWER_IN = "\n\nWrite your answer in the same language and letters as this message: {message}"


def is_foreign(message):
    letters = [c for c in message if c.isalpha()]
    if sum(not c.isascii() for c in letters) * 3 > len(letters):
        return True  # another alphabet
    return len(set(re.findall(r"[^\W\d_]+", message.lower())) & OTHER_WORDS) >= ENOUGH_WORDS


def in_english(llm, message):
    """The message in English, or as it was when the model cannot do it."""
    asked = [{"role": "user", "content": PROMPT.format(message=message)}]
    return str(llm.choose(asked, SCHEMA).get("english") or "").strip() or message
