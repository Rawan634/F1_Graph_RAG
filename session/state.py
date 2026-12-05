#"""Session state and the entity cache.
#Pure Python on purpose (Streamlit is only imported inside get_state) 
# so the logic can be unit-tested.
#"""
from dataclasses import dataclass, field

SLOTS = ("driver", "driver2", "constructor", "circuit", "race", "year", "year_from", "year_to")
ID_SLOTS = ("driver", "driver2", "constructor", "circuit")


def empty_cache():
    c = {s: None for s in SLOTS}
    c["years"] = []
    return c


def merge_cache(cache, ent):
    """A follow-up keeps the cache and replaces ONLY the slots the new message names.

    Returns (new_cache, changed_slots). 'changed_slots' lets the UI highlight what the follow-up replaced.
    """
    new, changed = dict(cache), []

    def mark(s):
        if s not in changed:
            changed.append(s)

    for s in ID_SLOTS:
        v = ent.get(s)
        if v is not None and v != new.get(s):
            new[s] = v
            mark(s)

    race = ent.get("race") if (ent.get("race") or {}).get("name") else None
    y, yf, yt = ent.get("year"), ent.get("year_from"), ent.get("year_to")

    if race:
        r = dict(race)
        if r.get("year") is None:                     # "What about the Italian Grand Prix?" keeps the cached season
            r["year"] = y or new.get("year") or (new.get("race") or {}).get("year")
        if r != new.get("race"):
            new["race"] = r
            mark("race")
        if ent.get("circuit") is None and new.get("circuit") is not None:
            new["circuit"] = None                     # a named Grand Prix supersedes an old circuit
            mark("circuit")
    elif ent.get("circuit") is not None and new.get("race"):
        new["race"] = None                            # a newly named circuit supersedes an old Grand Prix
        mark("race")

    if yf or yt:                                      # a range replaces any single year
        if (yf, yt) != (new.get("year_from"), new.get("year_to")):
            mark("years")
        new.update(year_from=yf, year_to=yt, year=None, years=[])
    else:
        yy = y or (race or {}).get("year")
        if yy:
            if yy != new.get("year") or new.get("year_from") or new.get("year_to"):
                mark("year")
            new.update(year=yy, years=list(ent.get("years") or [yy]), year_from=None, year_to=None)
            if new.get("race") and not race and new["race"].get("year") != yy:
                new["race"] = {"name": new["race"]["name"], "year": yy}   # "And in 2020?" -> same Grand Prix, new season
                mark("race")
    return new, changed


def describe_entities(ent, info):
    """Readable {label: text} for the cache panel and the retrieval trace. `info` is entities.extract.INFO."""
    out = {}

    def name(kind, i):
        v = info[kind].get(str(i))
        return v["name"] if isinstance(v, dict) else v

    if ent.get("driver") is not None:
        out["Driver"] = name("drivers", ent["driver"])
    if ent.get("driver2") is not None:
        out["Driver 2"] = name("drivers", ent["driver2"])
    if ent.get("constructor") is not None:
        out["Team"] = name("constructors", ent["constructor"])
    if ent.get("circuit") is not None:
        out["Circuit"] = name("circuits", ent["circuit"])
    race = ent.get("race")
    if race and race.get("name"):
        out["Race"] = f'{race["name"]} {race.get("year") or ""}'.strip()
    if ent.get("year_from") or ent.get("year_to"):
        out["Seasons"] = f'{ent.get("year_from") or "…"} to {ent.get("year_to") or "…"}'
    elif ent.get("year"):
        out["Season"] = str(ent["year"])
    return out


@dataclass
class SessionState:
    cache: dict = field(default_factory=empty_cache)       # last identified entities (shown in the sidebar)
    intent: str = None                                      # cached intent (kept by follow-ups)
    last_question: str = None                               # last full question (a follow-up refers to it)
    last_template: str = None
    last_changed: list = field(default_factory=list)       # slots the last message replaced
    pending: dict = None                                    # an open "which driver?" question
    awaiting: dict = None                                   # an open missing-slot question
    history: list = field(default_factory=list)
    prefill: dict = None                                    # prediction view pre-fill from the chat
    prefill_id: int = 0
    next_view: str = None
    last_prediction: dict = None


def get_state():
    import streamlit as st
    if "S" not in st.session_state:
        st.session_state["S"] = SessionState()
    return st.session_state["S"]