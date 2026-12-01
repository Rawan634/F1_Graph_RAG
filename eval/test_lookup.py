from entities.extract import extract_entities
from prediction.lookup import find_race, build_prefill, actual_finish
from prediction.model import predict_row

msg = "Predict Norris at the 2024 Miami Grand Prix"
ent = extract_entities(msg)
race = find_race(ent["race"]["name"], ent["race"]["year"])
vals, src = build_prefill(ent["driver"], race["raceId"], msg)
print("race:", race, "| sources:", {s: list(src.values()).count(s) for s in set(src.values())})
print("prediction:", predict_row(vals), "| actual:", actual_finish(race["raceId"], ent["driver"]))

msg2 = "Will Piastri finish on the podium if he starts 5th at Monza?"
print("overrides:", __import__("prediction.lookup", fromlist=["x"]).parse_overrides(msg2))