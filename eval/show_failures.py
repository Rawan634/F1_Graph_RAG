# Put in eval/show_failures.py.   python -m eval.show_failures improved     (or: baseline)
# Lists which questions fail which metric, and for how many of the 6 model/prompt combinations.
import csv, sys
from collections import defaultdict
tag = sys.argv[1] if len(sys.argv) > 1 else "improved"
rows = list(csv.DictReader(open(f"eval/llm_scored_{tag}.csv", encoding="utf-8")))
for metric in ("correct", "faithful", "misattributed"):
    bad_value = "True" if metric == "misattributed" else "False"
    by = defaultdict(list)
    for r in rows:
        if r[metric] == bad_value: by[r["question"]].append(f'{r["model"].split("/")[-1]}/{r["prompt_style"][:4]}')
    print(f"\n== {metric}: {len(by)} questions flagged ==")
    for q, who in sorted(by.items(), key=lambda kv: -len(kv[1])):
        print(f"  {len(who)}/6  {q[:70]}")