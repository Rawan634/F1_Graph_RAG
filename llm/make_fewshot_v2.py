# Put in llm/make_fewshot_v2.py and run:  python -m llm.make_fewshot_v2
# Builds the new few-shot examples from REAL retrievals (questions that are not in the evaluation set).
import json
from entities.extract import extract_entities
from retrieval.retrieve import retrieve
from llm.prompts_v2 import build_context_v2

REFUSE = "The knowledge graph does not contain enough information to answer that."
SCOPE_TXT = "(Grand Prix race results, 1950-2024; sprint races are not included)"
# (retrieval question, shown question, previous question, intent, answer, numbers that must appear in the answer)
EXAMPLES = [
    ("How many podiums did Fernando Alonso get in 2005?", None, None, "driver_season_stats",
     f"Fernando Alonso got 15 podiums in 2005 {SCOPE_TXT}.", [15]),
    ("How many wins did Ferrari have in 2008?", "And in 2008?", "How many wins did Ferrari have in 2007?",
     "constructor_performance", f"Ferrari had 8 wins in 2008 {SCOPE_TXT}.", [8]),
    (None, "What is the weather in Madrid tomorrow?", None, "out_of_scope", REFUSE, []),
    ("Which tyre did Fernando Alonso use at the 2005 Hungarian Grand Prix?", None, None, "out_of_scope", REFUSE, []),
]
out = []
for rq, shown, prev, intent, answer, must in EXAMPLES:
    if intent == "out_of_scope":
        ent = extract_entities(rq) if rq else {}
        res = {"template": None, "rows": [], "scope": ""}
        q = shown or rq
    else:
        ent = extract_entities(rq)
        res = retrieve(intent, ent, rq)
        q = shown or rq
        print(q, "->", res["template"], res["rows"])
        text = answer
        for n in must:
            assert str(n) in text, f"answer must contain {n}"
        assert not res["empty"], "example retrieval returned no rows"
    out.append({"context": build_context_v2(q, intent, ent, res, prev), "answer": answer})
json.dump(out, open("llm/fewshot_examples_v2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote", len(out), "examples. CHECK every number in the answers against the printed rows.")