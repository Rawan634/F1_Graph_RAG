import math
import pandas as pd
from prediction.model import FEATURES, EXPORT

_ALL = pd.read_csv(EXPORT / "features_all.csv", usecols=FEATURES)

# feature: (label, kind, unit, help text, required)
SPEC = {
 "grid_position": ("Grid position", "int", "place", "Where the car starts, after penalties (1 = pole).", True),
 "grid_front_row": ("Front-row start", "bool", "", "1 if starting 1st or 2nd, else 0.", True),
 "grid_pitlane_start": ("Pit-lane start", "bool", "", "1 if the driver starts from the pit lane.", True),
 "quali_position": ("Qualifying position", "int", "place", "Position in qualifying (can differ from the grid after penalties).", False),
 "quali_q1_gap_pct": ("Q1 gap to fastest", "float", "%", "How far the driver's best Q1 lap was behind the fastest, in percent.", False),
 "quali_grid_penalty": ("Grid penalty places", "int", "places", "Grid position minus qualifying position (positive = dropped places).", False),
 "drv_podium_rate_last10": ("Driver podium rate, last 10", "float", "0-1", "Share of the driver's last 10 races that ended on the podium.", False),
 "drv_avg_finish_last10": ("Driver average finish, last 10", "float", "place", "Average finishing place over the last 10 races.", False),
 "drv_dnf_rate_last10": ("Driver DNF rate, last 10", "float", "0-1", "Share of the last 10 races the driver did not finish.", False),
 "con_podium_rate_last10": ("Team podium rate, last 10", "float", "0-1", "Share of the team's last 10 race entries that finished on the podium.", False),
 "con_avg_finish_last10": ("Team average finish, last 10", "float", "place", "Average finishing place of the team's cars, last 10 races.", False),
 "con_dnf_rate_last10": ("Team DNF rate, last 10", "float", "0-1", "Share of the team's last 10 race entries that did not finish.", False),
 "stand_driver_points_before": ("Driver points before race", "float", "points", "Championship points the driver has before this race.", True),
 "stand_driver_rank_before": ("Driver rank before race", "int", "rank", "Driver's championship rank before this race.", False),
 "stand_con_points_before": ("Team points before race", "float", "points", "Constructors' championship points before this race.", True),
 "stand_con_rank_before": ("Team rank before race", "int", "rank", "Team's constructors' rank before this race.", False),
 "ctx_home_race": ("Home race", "bool", "", "1 if the race is in the driver's home country.", True),
 "ctx_field_size": ("Field size", "int", "cars", "Number of cars in the race.", True),
 "ctx_driver_age": ("Driver age", "float", "years", "Age on race day.", True),
 "ctx_driver_races_before": ("Career races before", "int", "races", "Grands Prix the driver has started before this one.", True),
}
assert set(SPEC) == set(FEATURES)

RULES = {}
for f, (label, kind, unit, help_, required) in SPEC.items():
    s = _ALL[f].dropna()
    lo, hi = (0, 1) if kind == "bool" else (math.floor(s.min()), math.ceil(s.max()))
    RULES[f] = {"label": label, "kind": kind, "unit": unit, "help": help_, "required": required,
                "min": lo, "max": hi, "missing_rate_all": float(_ALL[f].isna().mean())}

def rules_table():
    """One row per feature: for the report (input type, valid range, justification) and the form."""
    return pd.DataFrame([{"feature": f, **r, "justification": f"observed {r['min']}..{r['max']} over all seasons in the modelling table"}
                         for f, r in RULES.items()])

def _num(v):
    if v is None or (isinstance(v, str) and not v.strip()): return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return "bad"
    return None if math.isnan(x) else x

def validate(values, not_available=(), feature_sources=None):
    """Returns {'ok', 'errors': {feature: message}, 'warnings': [...], 'clean': {feature: float|None}}.
    If ok is False the caller must NOT compute a probability."""
    errors, warnings, clean = {}, [], {}
    for f, r in RULES.items():
        x = _num(values.get(f))
        if x == "bad":
            errors[f] = f"{r['label']}: '{values.get(f)}' is not a number."; continue
        if x is None:
            if f in not_available and not r["required"]:
                clean[f] = None; continue
            errors[f] = (f"{r['label']}: a value is required." if r["required"] else
                         f"{r['label']}: enter a value or tick 'not available'.")
            continue
        if r["kind"] in ("int", "bool") and x != int(x):
            errors[f] = f"{r['label']}: must be a whole number."; continue
        if r["kind"] == "bool" and x not in (0, 1):
            errors[f] = f"{r['label']}: must be 0 or 1."; continue
        if not (r["min"] <= x <= r["max"]):
            unit = f" ({r['unit']})" if r["unit"] else ""
            errors[f] = f"{r['label']}: {x:g} is outside the valid range {r['min']} to {r['max']}{unit}."; continue
        clean[f] = x
    g, fr, pit = clean.get("grid_position"), clean.get("grid_front_row"), clean.get("grid_pitlane_start")
    if g is not None and fr is not None and "grid_front_row" not in errors and (fr == 1) != (g <= 2):
        errors["grid_front_row"] = (
            "Front-row start: choose Yes for grid positions 1 or 2, and No for positions 3 or higher."
        )
    q = clean.get("quali_position")
    pen = clean.get("quali_grid_penalty")
    sources = feature_sources or {}
    penalty_inputs_are_known = all(
        sources.get(f) != "default"
        for f in ("grid_position", "quali_position", "quali_grid_penalty")
    )
    if (g is not None and q is not None and pen is not None and penalty_inputs_are_known
            and abs((g - q) - pen) > 0.5):
        warnings.append("Grid penalty usually equals grid position minus qualifying position.")
    if pit == 1 and g is not None and g <= 2:
        warnings.append("A pit-lane start is normally not combined with a front-row grid slot.")
    return {"ok": not errors, "errors": errors, "warnings": warnings, "clean": clean}