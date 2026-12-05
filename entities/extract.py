import json, re
from pathlib import Path
from entities.utils import norm
from entities.aliases import COMMON_WORDS

LOOKUP = json.loads((Path(__file__).resolve().parent.parent / "data" / "lookup.json")
                    .read_text(encoding="utf-8"))
INFO = LOOKUP["info"]
DOMINANCE = 5      # auto-pick a driver only if they have >= 5x the entries of the next one
PRIORITY = {"races": 0, "constructors": 1, "circuits": 2, "drivers": 3}  # tie-break
Y = r"(?:19|20)\d{2}"

# ---------- years ----------
def extract_years(message):
    t = message.lower()
    out = {"year": None, "years": [], "year_from": None, "year_to": None}
    for pat in (rf"\b(?:between|from)\s+({Y})\s*(?:and|to|-|–|until)\s*({Y})\b",
                rf"\b({Y})\s*(?:-|–|to|until)\s*({Y})\b"):
        m = re.search(pat, t)
        if m:
            out["year_from"], out["year_to"] = sorted((int(m.group(1)), int(m.group(2))))
            t = t[:m.start()] + " " + t[m.end():]
            break
    if out["year_from"] is None:
        for kw, key, delta in (("before", "year_to", -1), ("until", "year_to", 0),
                               ("up to", "year_to", 0), ("after", "year_from", 1),
                               ("since", "year_from", 0)):
            m = re.search(rf"\b{kw}\s+({Y})\b", t)
            if m:
                out[key] = int(m.group(1)) + delta
                t = t[:m.start()] + " " + t[m.end():]
                break
    singles = [int(y) for y in re.findall(r"\b(19[5-9]\d|20[0-3]\d)\b", t)]
    out["years"] = singles
    out["year"] = singles[0] if singles else None
    return out

# ---------- names ----------
def _capitalised(key, original):
    w = key.capitalize()
    return bool(re.search(rf"\b({w}|{key.upper()})\b", original))

def _candidates(text, original):
    cands = []
    for kind in ("drivers", "constructors", "circuits"):
        for key in LOOKUP[kind]:
            if len(key) < 3 or key not in text:
                continue
            if " " not in key and key in COMMON_WORDS and not _capitalised(key, original):
                continue
            if key == "march" and re.search(
                    r"\b(in|during|last|next|this|every|since|until|of|early|late|mid)\s+march\b", text):
                continue
            for m in re.finditer(rf"\b{re.escape(key)}\b", text):
                cands.append((kind, key, m.start(), m.end()))
    for key in LOOKUP["races"]:
        for m in re.finditer(rf"\b{re.escape(key)}\b", text):
            cands.append(("races", key, m.start(), m.end()))
    return cands

def _longest_non_overlapping(cands):
    cands.sort(key=lambda c: (-(c[3] - c[2]), PRIORITY[c[0]], c[2]))
    taken = []
    for c in cands:
        if not any(c[2] < t[3] and t[2] < c[3] for t in taken):
            taken.append(c)
    return sorted(taken, key=lambda c: c[2])

def _resolve_driver(key, ids):
    if len(ids) == 1:
        return ids[0], None
    ranked = sorted(ids, key=lambda i: INFO["drivers"][str(i)]["n"], reverse=True)
    top, second = (INFO["drivers"][str(i)]["n"] for i in ranked[:2])
    if top >= DOMINANCE * max(second, 1):
        return ranked[0], None
    return None, {"type": "driver", "text": key,
                  "candidates": [{"id": i, "name": INFO["drivers"][str(i)]["name"],
                                  "entries": INFO["drivers"][str(i)]["n"]} for i in ranked]}

# ---------- main ----------
def extract_entities(message):
    text = re.sub(r"\bgps?\b", "grand prix", norm(message))
    years = extract_years(message)
    matches = _longest_non_overlapping(_candidates(text, message))

    drivers, constructors, circuits, ambiguous, race_name = [], [], [], [], None
    for kind, key, _, _ in matches:
        if kind == "drivers":
            _id, amb = _resolve_driver(key, LOOKUP["drivers"][key])
            if amb:
                ambiguous.append(amb)
            elif _id not in drivers:
                drivers.append(_id)
        elif kind == "constructors":
            for i in LOOKUP["constructors"][key]:
                if i not in constructors:
                    constructors.append(i)
        elif kind == "circuits":
            for i in LOOKUP["circuits"][key]:
                if i not in circuits:
                    circuits.append(i)
        elif kind == "races" and race_name is None:
            race_name = LOOKUP["races"][key]

    return {
        "driver": drivers[0] if drivers else None,
        "driver2": drivers[1] if len(drivers) > 1 else None,
        "constructor": constructors[0] if constructors else None,
        "circuit": circuits[0] if circuits else None,
        "race": {"name": race_name, "year": years["year"]} if race_name else None,
        "year": years["year"], "years": years["years"],
        "year_from": years["year_from"], "year_to": years["year_to"],
        "ambiguous": ambiguous,
    }

# ---------- missing required slots (call this AFTER merging with the cache) ----------
REQUIRED = {  # a tuple means "any one of these"
    "driver_season_stats": ["driver"],
    "driver_circuit_record": ["driver", "circuit"],
    "constructor_performance": ["constructor"],
    "head_to_head": ["driver", "driver2"],
    "race_facts": [("race", "circuit")],
    "qualifying_grid": [("race", "circuit", "driver")],
    "pit_stops": ["race"],
    "driver_transfers": ["year_from", "year_to"],
    "season_standings": ["year"],
    "podium_prediction": ["driver", "race"],
    "out_of_scope": [],
}

def missing_slots(intent, ent):
    missing = []
    for req in REQUIRED.get(intent, []):
        slots = req if isinstance(req, tuple) else (req,)
        if not any(ent.get(s) for s in slots):
            missing.append(" or ".join(slots))
    return missing