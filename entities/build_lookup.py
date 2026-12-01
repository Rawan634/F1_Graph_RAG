import json
from common.db import run_query
from entities.utils import norm
from entities.aliases import CONSTRUCTOR_ALIASES, CIRCUIT_ALIASES

drivers = run_query("""
    MATCH (d:Driver)
    OPTIONAL MATCH (d)<-[:BY_DRIVER]-(r:Result)
    RETURN d.driverId AS id, d.forename AS forename, d.surname AS surname,
           count(r) AS n""")
constructors = run_query("""MATCH (c:Constructor)
    RETURN c.constructorId AS id, c.constructor_name AS name""")
circuits = run_query("""MATCH (c:Circuit)
    RETURN c.circuitId AS id, c.circuit_name AS name, c.circuit_loc AS city""")
races = run_query("MATCH (r:Race) RETURN DISTINCT r.name AS name")

lookup = {"drivers": {}, "constructors": {}, "circuits": {}, "races": {},
          "info": {"drivers": {}, "constructors": {}, "circuits": {}}}

def add(kind, key, _id):
    if key:
        lookup[kind].setdefault(key, []).append(_id)

for d in drivers:
    full = f"{d['forename']} {d['surname']}"
    add("drivers", norm(full), d["id"])
    add("drivers", norm(d["surname"]), d["id"])
    lookup["info"]["drivers"][str(d["id"])] = {"name": full, "n": d["n"]}
for c in constructors:
    add("constructors", norm(c["name"]), c["id"])
    lookup["info"]["constructors"][str(c["id"])] = c["name"]
for c in circuits:
    add("circuits", norm(c["name"]), c["id"])
    add("circuits", norm(c["city"] or ""), c["id"])
    lookup["info"]["circuits"][str(c["id"])] = c["name"]
for r in races:
    lookup["races"][norm(r["name"])] = r["name"]

for kind in ("drivers", "constructors", "circuits"):
    lookup[kind] = {k: sorted(set(v)) for k, v in lookup[kind].items()}

def merge_aliases(kind, aliases):
    for alias, target in aliases.items():
        ids = lookup[kind].get(norm(target))
        if ids:
            lookup[kind][norm(alias)] = ids
        else:
            print(f"WARNING [{kind}] alias '{alias}' -> '{target}' not found in graph")

merge_aliases("constructors", CONSTRUCTOR_ALIASES)
merge_aliases("circuits", CIRCUIT_ALIASES)

with open("data/lookup.json", "w", encoding="utf-8") as f:
    json.dump(lookup, f, ensure_ascii=False, indent=1)
print({k: len(v) for k, v in lookup.items() if k != "info"})