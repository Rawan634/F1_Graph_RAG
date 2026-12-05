import csv
from collections import Counter
from entities.extract import extract_entities, missing_slots, INFO
from intent.router import route
from intent.embed import classify_hybrid
from retrieval.retrieve import retrieve

def find_id(kind, text):
    hits = []
    for i, v in INFO[kind].items():
        name = v["name"] if kind == "drivers" else v
        if text.lower() == name.lower(): return int(i)
        if text.lower() in name.lower(): hits.append(int(i))
    assert len(hits) == 1, f"{kind}: '{text}' matches {hits}"
    return hits[0]

def E(driver=None, driver2=None, constructor=None, circuit=None, race=None, year=None, year_from=None, year_to=None):
    return {"driver": find_id("drivers", driver) if driver else None,
            "driver2": find_id("drivers", driver2) if driver2 else None,
            "constructor": find_id("constructors", constructor) if constructor else None,
            "circuit": find_id("circuits", circuit) if circuit else None,
            "race": {"name": race[0], "year": race[1]} if race else None,
            "year": year or (race[1] if race else None),
            "year_from": year_from, "year_to": year_to}

# (category, [messages; the last one is evaluated], expected type, intent, gold entities)
ITEMS = [
 ("normal", ["How many podiums did Charles Leclerc get in 2022?"], "answer", "driver_season_stats", E(driver="Charles Leclerc", year=2022)),
 ("normal", ["How many career podiums does Lewis Hamilton have?"], "answer", "driver_season_stats", E(driver="Lewis Hamilton")),
 ("normal", ["How many points did Ferrari score in 2018?"], "answer", "constructor_performance", E(constructor="Ferrari", year=2018)),
 ("normal", ["How reliable was Williams between 2014 and 2021?"], "answer", "constructor_performance", E(constructor="Williams", year_from=2014, year_to=2021)),
 ("normal", ["How many wins did Red Bull have between 2010 and 2013?"], "answer", "constructor_performance", E(constructor="Red Bull", year_from=2010, year_to=2013)),
 ("normal", ["How many wins did Lewis Hamilton have at Silverstone before 2020?"], "answer", "driver_circuit_record", E(driver="Lewis Hamilton", circuit="Silverstone", year_to=2019)),
 ("normal", ["What is Fernando Alonso's average finishing position at Monza?"], "answer", "driver_circuit_record", E(driver="Fernando Alonso", circuit="Monza")),
 ("normal", ["Who finished ahead more often, Lando Norris or Daniel Ricciardo at McLaren?"], "answer", "head_to_head", E(driver="Lando Norris", driver2="Daniel Ricciardo", constructor="McLaren")),
 ("normal", ["Who won the 2019 German Grand Prix?"], "answer", "race_facts", E(race=("German Grand Prix", 2019))),
 ("normal", ["Who was on the podium at the 2021 Monaco Grand Prix?"], "answer", "race_facts", E(race=("Monaco Grand Prix", 2021))),
 ("normal", ["Which Grands Prix were held at Suzuka?"], "answer", "race_facts", E(circuit="Suzuka")),
 ("normal", ["In which country is the Circuit de Monaco located?"], "answer", "race_facts", E(circuit="Monaco")),
 ("normal", ["Who took pole position at the 2022 Japanese Grand Prix?"], "answer", "qualifying_grid", E(race=("Japanese Grand Prix", 2022))),
 ("normal", ["Which driver gained the most places from the grid at Monza in 2021?"], "answer", "qualifying_grid", E(circuit="Monza", year=2021)),
 ("normal", ["How many pole positions did Lewis Hamilton have in 2018?"], "answer", "qualifying_grid", E(driver="Lewis Hamilton", year=2018)),
 ("normal", ["How many drivers reached Q3 at the 2023 Spanish Grand Prix?"], "answer", "qualifying_grid", E(race=("Spanish Grand Prix", 2023))),
 ("normal", ["What was the fastest pit stop at the 2023 Qatar Grand Prix?"], "answer", "pit_stops", E(race=("Qatar Grand Prix", 2023))),
 ("normal", ["How many pit stops did Lewis Hamilton make at the 2021 British Grand Prix?"], "answer", "pit_stops", E(driver="Lewis Hamilton", race=("British Grand Prix", 2021))),
 ("normal", ["Which drivers changed teams between 2020 and 2021?"], "answer", "driver_transfers", E(year_from=2020, year_to=2021)),
 ("normal", ["Who scored the most points in the 2017 season?"], "answer", "season_standings", E(year=2017)),
 ("normal", ["How many different drivers raced in the 2015 season?"], "answer", "season_standings", E(year=2015)),
 # ambiguous names -> the assistant must ask
 ("ambiguous", ["How many wins did Schumacher have in 2002?"], "clarify", "driver_season_stats", None),
 ("ambiguous", ["What is Verstappen's record at Spa?"], "clarify", "driver_circuit_record", None),
 ("ambiguous", ["How many points did Hill score in 1996?"], "clarify", "driver_season_stats", None),
 ("ambiguous", ["Rosberg vs Hamilton, who was ahead more often at Mercedes?"], "clarify", "head_to_head", None),
 # follow-ups (earlier messages prime the cache)
 ("followup", ["How many podiums did Charles Leclerc get in 2022?", "And in 2021?"], "answer", "driver_season_stats", E(driver="Charles Leclerc", year=2021)),
 ("followup", ["How many points did Ferrari score in 2018?", "What about McLaren?"], "answer", "constructor_performance", E(constructor="McLaren", year=2018)),
 ("followup", ["How many podiums did Charles Leclerc get in 2022?", "What about Lando Norris?"], "answer", "driver_season_stats", E(driver="Lando Norris", year=2022)),
 ("followup", ["How many points did Charles Leclerc score in 2022?", "2021?"], "answer", "driver_season_stats", E(driver="Charles Leclerc", year=2021)),
 ("followup", ["How many podiums did Lewis Hamilton get in 2019?", "How many points did he score in 2018?"], "answer", "driver_season_stats", E(driver="Lewis Hamilton", year=2018)),
 ("followup", ["How many podiums did Charles Leclerc get in 2022?", "What is the weather in Cairo today?", "And in 2020?"], "answer", "driver_season_stats", E(driver="Charles Leclerc", year=2020)),
 # out of scope -> refusal, no retrieval
 ("out_of_scope", ["What is the weather in Cairo today?"], "refuse", "out_of_scope", None),
 ("out_of_scope", ["Which tyre compound did Norris use at Monaco in 2022?"], "refuse", "out_of_scope", None),
 ("out_of_scope", ["Who won the 2022 FIFA World Cup?"], "refuse", "out_of_scope", None),
 ("out_of_scope", ["Which driver led the most laps at Monza in 2019?"], "refuse", "out_of_scope", None),
 ("out_of_scope", ["What are the current drivers' standings?"], "refuse", "out_of_scope", None),
 # empty results -> "the knowledge graph has no data"
 ("empty", ["What was the fastest pit stop at the 2005 Monaco Grand Prix?"], "empty", "pit_stops", E(race=("Monaco Grand Prix", 2005))),
 ("empty", ["How many podiums did Lewis Hamilton get in 1960?"], "empty", "driver_season_stats", E(driver="Lewis Hamilton", year=1960)),
 ("empty", ["Which teammate beat the other more in 2019, Gasly or Albon?"], "empty", "head_to_head", E(driver="Pierre Gasly", driver2="Alexander Albon", year=2019)),
 ("empty", ["Who took pole position at the 1990 Monaco Grand Prix?"], "empty", "qualifying_grid", E(race=("Monaco Grand Prix", 1990))),
 # prediction routing
 ("prediction", ["Predict Lando Norris at the 2024 Miami Grand Prix"], "prediction", "podium_prediction", None),
 ("prediction", ["Will Piastri finish on the podium if he starts 5th at Monza?"], "prediction", "podium_prediction", None),
]

SLOTS = ("driver", "driver2", "constructor", "circuit", "race", "year", "year_from", "year_to")

def merge(base, ent):
    """Minimal cache merge for testing: a follow-up replaces only the slots the new message names."""
    m = dict(base)
    for s in ("driver", "driver2", "constructor", "circuit"):
        if ent.get(s): m[s] = ent[s]
    if ent.get("race"): m["race"] = ent["race"]
    if ent.get("year_from") or ent.get("year_to"):
        m.update(year_from=ent.get("year_from"), year_to=ent.get("year_to"), year=None, years=[])
    elif ent.get("year"):
        m.update(year=ent["year"], years=ent["years"], year_from=None, year_to=None)
        if m.get("race") and not ent.get("race"):
            m["race"] = {"name": m["race"]["name"], "year": ent["year"]}
    return m

def turn(message, cache, cached_intent):
    ent = extract_entities(message)
    intent, how = route(message, ent, cached_intent, lambda m: classify_hybrid(m)["intent"])
    out = {"status": "rephrase", "intent": intent, "template": None, "rows": [], "ent": cache}
    if intent is None: return out
    if intent == "out_of_scope": return {**out, "status": "refuse"}
    if intent == "podium_prediction": return {**out, "status": "prediction"}
    merged = merge(cache if how == "followup" else {}, ent)
    out.update(ent=merged)
    if ent["ambiguous"]: return {**out, "status": "clarify"}
    res = retrieve(intent, merged, message)
    if res["missing"]: return {**out, "status": "clarify"}
    return {**out, "status": "empty" if res["empty"] else "answer", "template": res["template"], "rows": res["rows"]}

def _round(rows):
    return [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()} for r in rows]

def evaluate(item):
    cat, turns, exp_status, exp_intent, gold_ent = item
    cache, ci = {}, None
    for m in turns[:-1]:
        r = turn(m, cache, ci)
        if r["status"] in ("answer", "empty"): cache, ci = r["ent"], r["intent"]
    r = turn(turns[-1], cache, ci)
    stage, note = "ok", ""
    if r["status"] == "rephrase" or (r["intent"] != exp_intent and exp_status not in ("clarify",)):
        stage, note = "intent", f"got intent {r['intent']} / {r['status']}"
    elif exp_status == "clarify":
        if r["status"] != "clarify": stage, note = "entity", f"expected a clarifying question, got {r['status']}"
    elif exp_status in ("refuse", "prediction"):
        if r["status"] != exp_status: stage, note = "intent", f"got {r['status']}"
    else:
        gold = retrieve(exp_intent, gold_ent, turns[-1])
        if r["status"] == "clarify":
            stage, note = "entity", "asked for more input although the message was complete"
        elif any(r["ent"].get(s) != gold_ent.get(s) for s in SLOTS):
            diff = {s: (r["ent"].get(s), gold_ent.get(s)) for s in SLOTS if r["ent"].get(s) != gold_ent.get(s)}
            stage, note = "entity", f"entity differs (got, expected): {diff}"
        elif r["template"] != gold["template"]:
            stage, note = "query", f"template {r['template']} vs {gold['template']}"
        elif exp_status == "empty" and r["status"] != "empty":
            stage, note = "query", "expected an empty result"
        elif _round(r["rows"]) != _round(gold["rows"]):
            stage, note = "query", "rows differ from the gold template output"
    return {"category": cat, "question": turns[-1], "turns": len(turns), "expected": exp_status, "got": r["status"],
            "intent": r["intent"], "template": r["template"], "stage": stage, "note": note}

if __name__ == "__main__":
    results = [evaluate(it) for it in ITEMS]
    for r in results:
        print(("OK  " if r["stage"] == "ok" else "FAIL"), r["category"].ljust(12), r["question"][:62].ljust(62), r["note"][:110])
    with open("eval/qa_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=results[0].keys()); w.writeheader(); w.writerows(results)
    ok = sum(r["stage"] == "ok" for r in results)
    print(f"\n{ok}/{len(results)} passed |", "failures by stage:", dict(Counter(r["stage"] for r in results if r["stage"] != "ok")))