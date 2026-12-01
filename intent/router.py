import re
from intent.rules import keyword_intent

FOLLOW_START = re.compile(r"^\s*(and|what about|how about|same (for|question)|also|then)\b", re.I)
PRONOUN = re.compile(r"\b(he|she|him|his|her|they|their|that race|there)\b", re.I)
SLOTS = ("driver", "driver2", "constructor", "circuit", "race", "year", "year_from", "year_to")

def is_followup(message, ent):
    if keyword_intent(message):                 # it names a new intent -> not a follow-up
        return False
    names_something = any(ent[s] for s in SLOTS) or ent["ambiguous"]
    short = len(message.split()) <= 4
    return bool((names_something and (FOLLOW_START.match(message) or short))
                or PRONOUN.search(message))

def route(message, ent, cached_intent, classifier):
    """classifier(message) -> intent label or None (None = ask to rephrase)."""
    if cached_intent and is_followup(message, ent):
        return cached_intent, "followup"
    intent = classifier(message)
    return (intent, "classified") if intent else (None, "rephrase")