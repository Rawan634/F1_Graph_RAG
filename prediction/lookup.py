import re, numpy as np, pandas as pd
from common.db import run_query
from prediction.model import FEATURES, MEDIAN, EXPORT

ALL = pd.read_csv(EXPORT / "features_all.csv")

def find_race(name, year):
    r = run_query("MATCH (r:Race {name: $n, year: $y}) RETURN r.raceId AS raceId, toString(r.date) AS date LIMIT 1",
                  {"n": name, "y": year})
    return r[0] if r else None

def actual_finish(race_id, driver_id):
    r = run_query("""MATCH (res:Result)-[:FOR_RACE]->(r:Race {raceId: $r}), (res)-[:BY_DRIVER]->(d:Driver {driverId: $d})
                     RETURN res.positionOrder AS finish, res.grid AS grid LIMIT 1""", {"r": race_id, "d": driver_id})
    return r[0] if r else None            # None = the race is not in the data

def table_row(race_id, driver_id):
    m = ALL[(ALL["raceId"] == race_id) & (ALL["driverId"] == driver_id)]
    if m.empty:
        return None
    row = m.iloc[0]
    return {f: (None if pd.isna(row[f]) else float(row[f])) for f in FEATURES}

def parse_overrides(message):
    """Pre-race details the user typed: 'starts 5th', 'from P4', 'qualified P3', 'on pole'."""
    t, o = message.lower(), {}
    m = re.search(r"\b(starts?|starting|started|from|qualif\w*|grid)\s+(?:in\s+|on\s+|at\s+)?"
                  r"(?:p|position\s*)?(\d{1,2})(?:st|nd|rd|th)?\b", t)
    grid = int(m.group(2)) if m else (1 if re.search(r"\bpole\b", t) else None)
    if grid:
        o["grid_position"] = float(grid)
        if (m and m.group(1).startswith("qualif")) or re.search(r"\bqualif\w*.*\bpole\b|\bpole\b.*\bqualif", t):
            o["quali_position"] = float(grid)
    return o

def build_prefill(driver_id, race_id, message=""):
    """Returns (values, source). source[f] is 'data', 'user', 'derived' or 'default' (shown in gray)."""
    base = table_row(race_id, driver_id) if race_id else None
    over = parse_overrides(message)
    values, source = {}, {}
    for f in FEATURES:
        if f in over:
            values[f], source[f] = over[f], "user"
        elif base is not None and base[f] is not None:
            values[f], source[f] = base[f], "data"
        else:
            values[f], source[f] = MEDIAN[f], "default"
    if "grid_position" in over:           # keep dependent fields consistent with the user's grid slot
        g = values["grid_position"]
        values["grid_front_row"], source["grid_front_row"] = float(g <= 2), "derived"
        values["grid_pitlane_start"], source["grid_pitlane_start"] = 0.0, "derived"
        if source["quali_position"] != "default":
            values["quali_grid_penalty"] = g - values["quali_position"]
            source["quali_grid_penalty"] = "derived"
        else:
            values["quali_position"], source["quali_position"] = g, "derived"
            values["quali_grid_penalty"], source["quali_grid_penalty"] = 0.0, "derived"
    return values, source