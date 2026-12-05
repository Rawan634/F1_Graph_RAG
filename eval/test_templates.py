from entities.extract import extract_entities
from intent.embed import classify_hybrid
from retrieval.retrieve import retrieve

def run(msg, intent):
    r = retrieve(intent, extract_entities(msg), msg)
    print(f"{r['template']:24} empty={r['empty']} missing={r['missing']}\n   {r['rows'][:3]}")
    return r

r = run("How many points and wins did Max Verstappen have in 2021?", "driver_season_stats")
assert r["rows"][0]["points"] == 388.5 and r["rows"][0]["wins"] == 10

r = run("How reliable was Mercedes between 2014 and 2021?", "constructor_performance")
assert r["rows"][0]["entries"] == 320 and abs(r["rows"][0]["reliability"] - 0.93125) < 1e-9

r = run("Who finished ahead more often, Lewis Hamilton or Valtteri Bottas at Mercedes?", "head_to_head")
assert (r["rows"][0]["shared_races"], r["rows"][0]["driver_a_ahead"], r["rows"][0]["driver_b_ahead"]) == (100, 75, 25)

r = run("Which drivers changed teams between 2020 and 2021?", "driver_transfers")
assert r["rows"][0]["drivers_changed"] == 6

run("Who won the 2019 German Grand Prix?", "race_facts")
run("Which driver gained the most places from the grid at Monza in 2021?", "qualifying_grid")
run("What was the fastest pit stop at the 2023 Qatar Grand Prix?", "pit_stops")
run("How many wins did Hamilton have at Silverstone before 2020?", "driver_circuit_record")
run("Who scored the most points in the 2017 season?", "season_standings")
run("How many drivers raced in 1850?", "season_standings")      # should be empty=True
r = run("What was the fastest pit stop at the 2005 Monaco Grand Prix?", "pit_stops")
assert r["empty"] is True                      # pit stops only exist from 2011
r = run("Which teammate beat the other more in 2019, Gasly or Albon?", "head_to_head")
assert r["empty"] is True                      # never teammates in the same race
r = run("How many podiums did Lewis Hamilton get in 1960?", "driver_season_stats")
print("    ^ aggregation with no rows: should be empty=True, not a row of zeros")
print("all asserts passed")