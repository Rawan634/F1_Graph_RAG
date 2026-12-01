import csv
from entities.extract import extract_entities
from prediction.lookup import find_race, build_prefill
from prediction.service import run_prediction

CASES = [
 "Predict Max Verstappen at the 2023 Spanish Grand Prix",
 "Predict Max Verstappen at the 2023 Miami Grand Prix",        # won from a lower grid slot
 "Predict Charles Leclerc at the 2022 Spanish Grand Prix",     # pole, did not finish
 "Predict Lando Norris at the 2024 Miami Grand Prix",
 "Predict Yuki Tsunoda at the 2023 Monaco Grand Prix",
 "Predict Lance Stroll at the 2023 Hungarian Grand Prix",
]
rows = []
for msg in CASES:
    ent = extract_entities(msg)
    race = find_race(ent["race"]["name"], ent["race"]["year"]) if ent["race"] else None
    if not race or not ent["driver"]:
        print("SKIP (entity problem):", msg, ent["ambiguous"]); continue
    vals, src = build_prefill(ent["driver"], race["raceId"], msg)
    ctx = run_prediction(vals, race["raceId"], ent["driver"])
    p, act = ctx["prediction"], ctx["actual"]
    up = [r["feature"] for r in ctx["shap_top"]["up"]]; down = [r["feature"] for r in ctx["shap_top"]["down"]]
    print(f"{msg}\n   p={p['probability']:.3f} predicted={'PODIUM' if p['podium'] else 'no podium'} "
          f"actual finish={act['finish'] if act else 'n/a'} | up={up} down={down} | defaults={list(src.values()).count('default')}")
    rows.append({"case": msg, "probability": round(p["probability"], 4), "predicted_podium": p["podium"],
                 "actual_finish": act["finish"] if act else "", "shap_up": "|".join(up), "shap_down": "|".join(down),
                 "graph_facts_found": sum(not f["empty"] for f in ctx["graph_facts"])})
with open("eval/prediction_cases.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
n_pod = sum(r["predicted_podium"] for r in rows)
print(f"\n{len(rows)} cases | predicted podium: {n_pod} | predicted no podium: {len(rows)-n_pod}")