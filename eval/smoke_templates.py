import csv
from intent.examples import load_examples
from intent.embed import classify_hybrid
from entities.extract import extract_entities
from retrieval.retrieve import retrieve

RETRIEVAL = {"driver_season_stats", "driver_circuit_record", "constructor_performance", "head_to_head",
             "race_facts", "qualifying_grid", "pit_stops", "driver_transfers", "season_standings"}
rows = []
for expected, questions in load_examples().items():
    for q in questions:
        ent = extract_entities(q)
        got = classify_hybrid(q)["intent"]
        row = {"question": q, "expected": expected, "classified": got, "template": "", "empty": "",
               "missing": "", "ambiguous": [a["text"] for a in ent["ambiguous"]], "first_row": ""}
        if expected in RETRIEVAL:
            r = retrieve(expected, ent, q)
            row.update(template=r["template"], empty=r["empty"], missing=r["missing"],
                       first_row=str(r["rows"][:1])[:200])
        rows.append(row)
        print(("OK " if got == expected else "XX "), expected[:22].ljust(22), "|", q[:60].ljust(60), "|",
              row["template"], "empty=", row["empty"], "miss=", row["missing"], "amb=", row["ambiguous"])
with open("eval/smoke_templates.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)