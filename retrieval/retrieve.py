import re
from common.db import run_query, run_graph
from retrieval.templates import TEMPLATES, SCOPE, GRAPH
from entities.extract import INFO

FAMILIES = [["Team Lotus", "Lotus", "Lotus F1"]]

def family_ids(cid):
    if cid is None:
        return None
    name = INFO["constructors"].get(str(cid))
    for fam in FAMILIES:
        if name in fam:
            return [int(i) for i, n in INFO["constructors"].items() if n in fam]
    return [cid]

PARAM_KEYS = ["driverId", "driver2Id", "constructorId", "circuitId", "raceName", "raceYear",
              "constructorIds", "year", "yearFrom", "yearTo", "yearA", "yearB"]

def build_params(ent):
    """Entity dict from Part 1 -> a COMPLETE parameter dict (Neo4j errors on a missing $param)."""
    p = {k: None for k in PARAM_KEYS}
    race = ent.get("race") or {}
    years = sorted(ent.get("years") or [])
    p["driverId"], p["driver2Id"] = ent.get("driver"), ent.get("driver2")
    p["constructorId"], p["circuitId"] = ent.get("constructor"), ent.get("circuit")
    p["constructorIds"] = family_ids(ent.get("constructor"))
    p["raceName"] = race.get("name")
    p["raceYear"] = race.get("year") or ent.get("year")
    p["year"] = ent.get("year") or ent.get("year_to")
    if ent.get("year_from") or ent.get("year_to"):
        p["yearFrom"], p["yearTo"] = ent.get("year_from"), ent.get("year_to")
    elif ent.get("year"):
        p["yearFrom"] = p["yearTo"] = ent["year"]
    if ent.get("year_from") and ent.get("year_to"):
        p["yearA"], p["yearB"] = ent["year_from"], ent["year_to"]
    elif len(years) >= 2:
        p["yearA"], p["yearB"] = years[0], years[1]
    return p

def _has(t, pat): return re.search(pat, t) is not None

def select_template(intent, message, ent):
    """Pick the sub-template. Part 1 gives the intent; the metric comes from keywords here."""
    t = message.lower()
    has_race = bool(ent.get("race")) or (ent.get("circuit") and (ent.get("year") or ent.get("race")))
    if intent == "driver_season_stats":     return "driver_totals"
    if intent == "driver_circuit_record":   return "driver_circuit_record"
    if intent == "head_to_head":            return "head_to_head"
    if intent == "constructor_performance":
        return "constructor_reliability" if _has(t, r"reliab|finishing rate|retire|dnf") else "constructor_totals"
    if intent == "race_facts":
        if ent.get("circuit") and not has_race:
            return "circuit_location" if _has(t, r"where|locat|country|city|which country") else "circuit_races"
        return "race_podium"
    if intent == "qualifying_grid":
        if _has(t, r"gain|places|improv|made up"):  return "grid_gains"
        if _has(t, r"\bq3\b|reach"):
            return "driver_q3_count" if (ent.get("driver") and not has_race) else "q3_count"
        if ent.get("driver") and not has_race:      return "driver_poles"
        return "race_pole"
    if intent == "pit_stops":
        if _has(t, r"fastest|quickest"):            return "pit_fastest"
        if _has(t, r"slowest"):                     return "pit_slowest"
        if _has(t, r"average|per driver"):          return "pit_avg"
        return "pit_counts"
    if intent == "season_history":
        if _has(t, r"chang|switch|mov|join|remain|team"):  return "team_changes"
        if _has(t, r"most points|leader|champion"):        return "season_leader"
        if _has(t, r"\bwho\b|\bwhich\b|\blist\b|\bnames?\b|\ball drivers\b"): return "season_drivers_list"
        return "drivers_in_season"
    return None

def _missing(t, params):
    out = []
    for req in t["requires"]:
        slots = req if isinstance(req, tuple) else (req,)
        if not any(params.get(s) is not None for s in slots):
            out.append(" or ".join(slots))
    return out

def _is_empty(rows, t):
    if not rows: return True
    if all(v is None for r in rows for v in r.values()): return True
    col = t.get("empty_if_zero")
    return bool(col and rows[0].get(col) == 0)

def retrieve(intent, ent, message="", template=None):
    name = template if (template and template in TEMPLATES) else select_template(intent, message, ent)
    if name is None:
        return {"template": None, "empty": True, "rows": [], "graph": None, "missing": []}
    t, params = TEMPLATES[name], build_params(ent)
    missing = _missing(t, params)
    used = {k: v for k, v in params.items() if "$" + k in t["cypher"]}
    res = {"template": name, "cypher": t["cypher"], "params": used,
           "columns": [], "rows": [], "empty": False, "scope": SCOPE.get(name, ""), "graph": None, "missing": missing}
    if missing:                      # Member 4 turns this into a clarifying question
        return res
    rows = run_query(t["cypher"], params)
    res["rows"], res["empty"] = rows, _is_empty(rows, t)
    if not res["empty"] and name in GRAPH:
        res["graph"] = run_graph(GRAPH[name], params)
    res["columns"] = list(rows[0].keys()) if rows else []
    return res