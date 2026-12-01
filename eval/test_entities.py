from entities.extract import extract_entities, missing_slots, INFO

def describe(e):
    return {
        "driver": INFO["drivers"][str(e["driver"])]["name"] if e["driver"] else None,
        "driver2": INFO["drivers"][str(e["driver2"])]["name"] if e["driver2"] else None,
        "constructor": INFO["constructors"].get(str(e["constructor"])),
        "circuit": INFO["circuits"].get(str(e["circuit"])),
        "race": e["race"],
        "year": e["year"], "year_from": e["year_from"], "year_to": e["year_to"],
        "ambiguous": [a["text"] for a in e["ambiguous"]],
    }

# message -> only the fields we assert (everything else is ignored)
CASES = [
    ("How many wins did Hamilton have at Silverstone before 2020?",
     {"driver": "Lewis Hamilton", "year_to": 2019}),
    ("Who won the 2019 German Grand Prix?",
     {"race": {"name": "German Grand Prix", "year": 2019}, "circuit": None, "driver": None}),
    ("How reliable was redbull between 2014 and 2021?",
     {"constructor": "Red Bull", "year_from": 2014, "year_to": 2021}),
    ("How reliable was Williams between 2014-2021?",
     {"constructor": "Williams", "driver": None, "year_from": 2014, "year_to": 2021}),
    ("What about Schumacher?", {"driver": None, "ambiguous": ["schumacher"]}),
    ("And in 2020?", {"year": 2020, "driver": None, "constructor": None}),
    ("2021?", {"year": 2021}),
    ("What's the weather in Cairo?",
     {"driver": None, "constructor": None, "circuit": None, "race": None, "year": None}),
    ("Predict Norris at the 2024 Miami Grand Prix",
     {"driver": "Lando Norris", "race": {"name": "Miami Grand Prix", "year": 2024}}),
    ("Who won the 2021 Monaco GP?",
     {"race": {"name": "Monaco Grand Prix", "year": 2021}, "circuit": None}),
    ("Who finished ahead more often, Norris or Ricciardo at McLaren?",
     {"driver": "Lando Norris", "driver2": "Daniel Ricciardo", "constructor": "McLaren"}),
    ("Who took pole at Monza in 2021?", {"year": 2021, "driver": None}),
    ("Which drivers changed teams between 2020 and 2021?",
     {"year_from": 2020, "year_to": 2021}),
    ("We raced in March and it was my life", {"constructor": None}),  # common words stay ignored
    ("What was Ferrari's record with Lewis Hamilton in 2018?",
     {"constructor": "Ferrari", "driver": "Lewis Hamilton", "year": 2018}),
]

if __name__ == "__main__":
    failed = 0
    for msg, expected in CASES:
        got = describe(extract_entities(msg))
        bad = {k: (got[k], v) for k, v in expected.items() if got[k] != v}
        print(("PASS " if not bad else "FAIL ") + msg)
        if bad:
            failed += 1
            print("     (got, expected):", bad)
    print(f"\n{len(CASES) - failed}/{len(CASES)} passed")
    # things to eyeball, not assert
    for msg in ["How many points did Verstappen score in 2021?",
                "How many wins did Hill have?",
                "Compare Michael Schumacher and Hamilton",
                "Who won at Silverstone in 2008?"]:
        print("\n", msg, "\n  ", describe(extract_entities(msg)))