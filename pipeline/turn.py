#One conversational turn:  message -> intent -> entities/cache -> clarify | refuse | predict | retrieve -> two LLM answers -> log.
#All stages are injected through `deps`, so the function is testable without Neo4j, the models or Streamlit.
#
import functools
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from session.state import SLOTS, merge_cache

PRONOUN = re.compile(r"\b(he|she|him|his|her|they|their)\b", re.I)

REFUSAL = ("I don't have the knowledge to answer that. I can answer questions about Formula 1 drivers, teams, races, "
           "circuits, qualifying, pit stops and seasons from my knowledge graph (1950-2024), and I can predict whether "
           "a driver finishes on the podium.")
REPHRASE = ("I'm not sure what you are asking. Could you rephrase it? For example: \"How many podiums did Leclerc get in 2022?\", "
            "\"Who won the 2019 German Grand Prix?\" or \"Predict Norris at the 2024 Miami Grand Prix\".")
NO_DATA = "The knowledge graph has no data for that question."
PREDICT_ASK = ("Which driver should I predict? For example: \"Predict Norris at the 2024 Miami Grand Prix\". "
               "You can add pre-race details such as \"starts 5th\" or \"qualified P3\".")
ASK = {"driverId": "which driver", "driver2Id": "which second driver", "constructorId": "which team",
       "circuitId": "which circuit", "raceYear": "which year", "raceName or circuitId": "which Grand Prix or circuit",
       "year": "which season", "yearA": "which two seasons", "yearB": "which two seasons"}
ZERO_ANSWER = {"text": None, "model": "none", "prompt": None, "few_shot": None, "latency": 0.0,
               "input_tokens": 0, "output_tokens": 0, "error": None}


@functools.lru_cache(maxsize=1)
def real_deps():
    from entities.extract import extract_entities, INFO
    from intent.router import route
    from intent.embed import classify_hybrid
    from retrieval.retrieve import retrieve
    from llm.answer import answer_question
    from llm.log import log_turn
    from intent.rules import keyword_intent
    from prediction.lookup import find_race, build_prefill
    return SimpleNamespace(extract_entities=extract_entities, route=route,
                           classify=lambda m: classify_hybrid(m)["intent"], retrieve=retrieve,
                           answer_question=answer_question, log_turn=log_turn,
                           find_race=find_race, build_prefill=build_prefill, info=INFO,
                           keyword_intent=keyword_intent)


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join("".join(c if c.isalnum() else " " for c in s).split())


def resolve_choice(message, pending):
    """The user's answer to 'which driver?': a number, a full name or a distinguishing word such as the forename."""
    m, cands = _norm(message), pending["candidates"]
    if not m:
        return None
    if m.isdigit():
        i = int(m)
        return cands[i - 1]["id"] if 1 <= i <= len(cands) else None
    for c in cands:
        if m == _norm(c["name"]):
            return c["id"]
    toks = m.split()
    hits = [c for c in cands if all(t in _norm(c["name"]).split() for t in toks)]
    return hits[0]["id"] if len(hits) == 1 else None


def _slots(ent):
    keys = ("driver", "driver2", "constructor", "circuit", "race", "year", "year_from", "year_to")
    out = {k: ent.get(k) for k in keys}
    out["years"] = list(ent.get("years") or [])
    out["ambiguous"] = []
    return out


def _names_something(ent):
    return any(ent.get(k) for k in ("driver", "driver2", "constructor", "circuit", "race", "year", "year_from", "year_to")) \
        or bool(ent.get("ambiguous"))


def _cache_of(used):
    c = {k: used.get(k) for k in SLOTS}
    c["years"] = list(used.get("years") or [])
    return c


def _changed(old, new):
    out = [k for k in ("driver", "driver2", "constructor", "circuit", "race", "year") if old.get(k) != new.get(k)]
    if (old.get("year_from"), old.get("year_to")) != (new.get("year_from"), new.get("year_to")):
        out.append("years")
    return out


def _round6(res):
    """Floating-point noise (7.1000000000000005) is removed before the rows reach the language models."""
    out = dict(res)
    out["rows"] = [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in row.items()} for row in (res.get("rows") or [])]
    return out


def _ask_text(missing):
    parts = []
    for m in missing:
        p = ASK.get(m, m)
        if p not in parts:
            parts.append(p)
    return "I need a bit more information to answer that: " + " and ".join(parts) + "?"


def _reply(S, d, message, kind, text, intent=None, how=None, used=None, retrieval=None, **extra):
    result = {"kind": kind, "text": text, "intent": intent, "how": how, "entities": used or {},
              "retrieval": retrieval, "answers": [], "models": [], "prefill": None, "pending": S.pending, **extra}
    d.log_turn(message, intent, used or {}, retrieval or {}, {**ZERO_ANSWER, "text": text})
    return result


def _retrieve(d, intent, used, message, template):
    try:
        return d.retrieve(intent, used, message, template=template)
    except TypeError:                      # retrieve() not patched with the `template` argument yet
        return d.retrieve(intent, used, message)


def process_turn(message, S, models, few_shot=False, deps=None):
    d = deps or real_deps()

    # 1. is this the answer to an open "which driver?" question?
    if S.pending:
        pend, S.pending = S.pending, None
        choice = resolve_choice(message, pend)
        if choice is not None:
            ent = dict(pend["ent"])
            ent[pend["slot"]] = choice
            S.cache, S.last_changed = merge_cache(S.cache, {pend["slot"]: choice})
            chosen = next(c["name"] for c in pend["candidates"] if c["id"] == choice)
            return _continue(pend["message"], pend["intent"], pend["how"], ent, pend["ambiguous"], S, models, few_shot, d,
                             pend["message"], resolved_from=chosen)
        # otherwise the user moved on: treat the message as a new one

    ent_raw = d.extract_entities(message)
    aw, S.awaiting = S.awaiting, None

    # 2. intent. A reply that names entities after "which year / which race?" completes the open question.
    slot_fill = False
    if aw and _names_something(ent_raw) and not d.keyword_intent(message):
        intent, how, slot_fill = aw["intent"], "followup", True
    else:
        intent, how = d.route(message, ent_raw, S.intent, d.classify)
        if how == "followup" and len(message.split()) > 4:       # a full sentence that merely contains "he": trust the classifier
            alt = d.classify(message)
            if alt and alt != intent:
                intent, how = alt, "classified"
    if intent is None:
        S.awaiting = aw
        return _reply(S, d, message, "rephrase", REPHRASE, how="rephrase")
    if intent == "out_of_scope":                                   # refused: no retrieval, cache, intent and open questions untouched
        S.awaiting = aw
        return _reply(S, d, message, "refuse", REFUSAL, intent=intent, how=how)

    # 3. entities. Follow-up: reuse the cache and replace only what the message names.
    #    New question: only its own entities (a pronoun may supply the driver / team); the cache becomes these entities.
    if how == "followup":
        new_cache, changed = merge_cache(S.cache, ent_raw)
        used = _slots(new_cache)
    else:
        used = _slots(ent_raw)
        low = message.lower()
        if used["driver"] is None and re.search(r"\b(he|him|his|she|her)\b", low):
            used["driver"] = S.cache.get("driver")
        if used["constructor"] is None and re.search(r"\b(they|their)\b", low):
            used["constructor"] = S.cache.get("constructor")
        new_cache = _cache_of(used)
        changed = _changed(S.cache, new_cache)
    S.cache, S.last_changed = new_cache, changed
    q_llm = S.last_question if (slot_fill and S.last_question) else message
    return _continue(message, intent, how, used, list(ent_raw.get("ambiguous") or []), S, models, few_shot, d, q_llm,
                     slot_fill=slot_fill)


def _continue(message, intent, how, used, ambiguous, S, models, few_shot, d, q_llm, resolved_from=None, slot_fill=False):
    extra = {"resolved_from": resolved_from} if resolved_from else {}

    # 4. ambiguous name -> ask, never guess
    if ambiguous:
        first, rest = ambiguous[0], ambiguous[1:]
        slot = "driver" if (used.get("driver") is None or (how == "followup" and intent != "head_to_head")) else "driver2"
        S.pending = {"message": message, "intent": intent, "how": how, "ent": dict(used), "slot": slot,
                     "candidates": first["candidates"], "ambiguous": rest, "text": first["text"]}
        lines = [f'**{first["text"].title()}** matches more than one driver. Which one do you mean?']
        lines += [f'{i}. {c["name"]} ({c["entries"]} race entries)' for i, c in enumerate(first["candidates"], 1)]
        return _reply(S, d, message, "clarify", "\n\n".join(lines), intent=intent, how=how, used=used, **extra)

    # 5a. podium prediction -> open the prediction view with the extracted details pre-filled
    if intent == "podium_prediction":
        return _prediction(message, how, used, S, d, extra)

    # 5b. graph retrieval (the template decides which entities are required)
    template = S.last_template if (how == "followup" and S.intent == intent) else None
    res = _retrieve(d, intent, used, message, template)
    if res.get("template") is None:
        return _reply(S, d, message, "refuse", REFUSAL, intent=intent, how=how, used=used, **extra)
    S.intent, S.last_template = intent, res["template"]
    if how != "followup":
        S.last_question = message
    if res.get("missing"):
        S.awaiting = {"intent": intent}                            # the next reply that names entities completes this question
        return _reply(S, d, message, "clarify", _ask_text(res["missing"]), intent=intent, how=how, used=used,
                      retrieval=res, **extra)
    if res.get("empty"):                                           # say so; the LLM never fills the gap
        return _reply(S, d, message, "empty", NO_DATA, intent=intent, how=how, used=used, retrieval=res, **extra)

    # 6. two models answer from the SAME retrieved rows
    prev = S.last_question if (how == "followup" and not slot_fill) else None
    res_llm = _round6(res)

    def ask(model):
        return d.answer_question(q_llm, intent, used, res_llm, model, few_shot=few_shot,
                                 prompt_version="v2", previous_question=prev, max_tokens=800)

    with ThreadPoolExecutor(max_workers=max(1, len(models))) as ex:
        answers = list(ex.map(ask, models))
    for a in answers:
        d.log_turn(message, intent, used, res, a)
    return {"kind": "answer", "text": None, "intent": intent, "how": how, "entities": used, "retrieval": res,
            "answers": answers, "models": list(models), "prefill": None, "pending": None, **extra}


def _prediction(message, how, used, S, d, extra):
    driver, race = used.get("driver"), used.get("race") or {}
    if driver is None:
        S.intent, S.awaiting = "podium_prediction", {"intent": "podium_prediction"}
        return _reply(S, d, message, "clarify", PREDICT_ASK, intent="podium_prediction", how=how, used=used, **extra)
    year = race.get("year") or used.get("year")
    found = d.find_race(race["name"], year) if (race.get("name") and year) else None
    race_id = found["raceId"] if found else None
    values, source = d.build_prefill(driver, race_id, message)
    dname = d.info["drivers"][str(driver)]["name"]
    S.prefill_id += 1
    S.last_prediction = None                                       # never show the previous driver's result under a new form
    S.prefill = {"driver_id": driver, "driver_name": dname, "race_name": race.get("name"), "race_year": year,
                 "race_id": race_id, "race_date": found["date"] if found else None, "values": values,
                 "source": source, "message": message, "found": bool(found)}
    S.next_view, S.intent = "Prediction", "podium_prediction"
    where = f'the {year} {race["name"]}' if (race.get("name") and year) else "an unspecified race"
    note = "" if (found or not race.get("name")) else " I could not find that race in the data, so the race-based details use typical values."
    text = (f"Opening the prediction view for **{dname}** at {where}. Details from your message are filled in; "
            f"values I could not infer are shown in gray as typical defaults you can edit.{note}")
    result = _reply(S, d, message, "prediction", text, intent="podium_prediction", how=how, used=used, **extra)
    result["prefill"] = S.prefill
    return result