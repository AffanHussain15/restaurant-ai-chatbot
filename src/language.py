"""Guess the language of a message: English ("en"), Roman Urdu ("roman_ur") or Urdu script ("ur").

A word list is enough here: it decides which language the bot is asked to reply in.
"""

import re

# Common in Roman Urdu, rare in English. Words that exist in both ("main", "do", "to") are left out.
ROMAN_URDU_WORDS = frozenset("""
    hai hain kya kia kyun chahiye chahye mein aur bhai bhi nahi nahin mujhe mera meri mere apka apki aapka aapki
    aap kitna kitne kitni kaise kaisa kab kahan kaun konsa konsi batao bataen bataiye batayein dena dein dijiye karo
    karein acha accha theek haan jee yaar abhi khana lekin magar bohat bahut zyada sath saath wala wali wale hoga
    hogi sakta sakti milega milegi milta milti shukriya kuch sab salam salaam assalam alaikum aoa dikhao dikhayein
    dikhaiye dikhado pasand lena sirf sasta sasti mehnga teekha meetha thanda garam iski iska uski uska
""".split())

ENGLISH_WORDS = frozenset("""
    i the want would like please yes my is are what how where when can could you your and for with have need thanks
    hello hi it that this does much many any of in on at a an not which show tell
""".split())


def detect_language(text: str, previous: str | None = None) -> str:
    """A message without a clear sign ("Chicken Karahi?") keeps the conversation's language."""
    if re.search(r"[؀-ۿ]", text):
        return "ur"
    words = set(re.findall(r"[a-z]+", text.lower()))
    if words & ROMAN_URDU_WORDS:
        return "roman_ur"
    if words & ENGLISH_WORDS:
        return "en"
    return previous or "en"
