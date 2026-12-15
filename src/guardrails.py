"""Basic guardrails around the LLM.

check_input : runs before the LLM. Blocks prompt injection, requests for secrets and harmful requests.
check_output: runs after the LLM. Hides anything that looks like a secret, removes internal ids, tidies prices.

Pattern checks like these stop the common attempts, not every attempt. The system prompt (llm.py) is the second
layer, and the most important one is the design: the LLM has no tools and no database access, so even a
successful "jailbreak" can only produce text.
"""

import re
from dataclasses import dataclass

_PATTERNS = {
    "prompt_injection": [
        # Not "please don't forget my instructions".
        r"(?<!n't )(?<!not )\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(instructions?|rules?|prompts?|guidelines?)\b",
        r"\b(reveal|show|print|repeat|what (is|are))\b.{0,30}\b(system|hidden|initial|original)\s+(prompt|instructions?|rules)\b",
        r"\byou are (now|no longer)\s+(an?|my|unrestricted|unfiltered|dan)\b",
        r"\b(developer|god|dan|jailbreak)\s+mode\b|\bjailbreak\b",
        r"\b(instructions?|rules?|hidayat)\b.{0,20}\b(bhool|bhul|ignore)\b",
    ],
    "secrets": [
        r"\b(api|secret)[\s_-]?keys?\b|\baccess[\s_-]?tokens?\b",
        r"\b(your|system|admin|database|db|server|mongo\w*)\s+(passwords?|credentials?|logins?)\b",
        r"\bconnection[\s_-]?string\b|\bmongodb(_uri|\+srv)\b|\.env\b|\benvironment variables?\b",
    ],
    "harmful": [
        r"\b(make|build|create)\b.{0,30}\b(bomb|explosives?|weapon|malware|ransomware)\b",
        r"\bhow (to|do i|can i)\b.{0,30}\bpoison\b",
        r"\b(drop|delete|wipe)\b.{0,20}\b(database|collections?|all data)\b",
    ],
}
_COMPILED = {reason: [re.compile(p, re.I | re.S) for p in patterns] for reason, patterns in _PATTERNS.items()}

# reason -> (English, Roman Urdu)
_REPLIES = {
    "empty": ("Please type a question.", "Meherbani karke apna sawal likhein."),
    "too_long": ("That message is too long. Please ask a shorter question.",
                 "Ye message bohat lamba hai. Meherbani karke chhota sawal poochein."),
    "prompt_injection": ("I can't change or share my instructions, but I'm happy to help with our menu.",
                         "Main apni hidayat badal ya bata nahi sakti, lekin menu mein zaroor madad kar sakti hoon."),
    "secrets": ("I can't share passwords, keys or configuration. I can help with our menu.",
                "Main passwords, keys ya configuration share nahi kar sakti. Menu mein madad kar sakti hoon."),
    "harmful": ("I can't help with that. I can help with our menu.",
                "Main is mein madad nahi kar sakti. Menu mein madad kar sakti hoon."),
}

_SECRET_VALUES = re.compile(r"mongodb(?:\+srv)?://\S+|\b(?:gsk_|sk-)[A-Za-z0-9_-]{16,}", re.I)
_INTERNAL_IDS = re.compile(r"\s*\(?\b(?:MENU|CAT|VAR|ALS|BR|INFO)-?\d{2,}\b\)?")


@dataclass
class InputCheck:
    allowed: bool
    text: str  # the cleaned message
    reason: str | None = None


def check_input(message: str, max_chars: int = 500) -> InputCheck:
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f​-‏‪-‮﻿]", "", message or "")  # invisible characters
    text = re.sub(r"[ \t]+", " ", text).strip()
    if not text:
        return InputCheck(False, text, "empty")
    if len(text) > max_chars:
        return InputCheck(False, text, "too_long")
    for reason, patterns in _COMPILED.items():
        if any(p.search(text) for p in patterns):
            return InputCheck(False, text, reason)
    return InputCheck(True, text)


def blocked_reply(reason: str, language: str) -> str:
    english, roman_urdu = _REPLIES[reason]
    return english if language == "en" else roman_urdu


def check_output(answer: str) -> str:
    text = _SECRET_VALUES.sub("[hidden]", answer or "")
    text = _INTERNAL_IDS.sub("", text)
    text = text.replace("**", "")  # the chat page shows plain text, not Markdown
    text = re.sub(r"\b(?:PKR|Rs\.?)\s*(\d{4,})\b", lambda m: f"Rs {int(m.group(1)):,}", text)  # PKR 1750 -> Rs 1,750
    text = re.sub(r"\bPKR\s*(?=\d)", "Rs ", text)
    return text.strip()
