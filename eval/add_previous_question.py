# Adds the earlier question to follow-up items in eval/llm_contexts.json (needed so the model knows WHICH figure "And in 2021?" asks for).
import json
PREVIOUS = {   # from eval/qa_test_set.py
    "And in 2021?": "How many podiums did Charles Leclerc get in 2022?",
    "What about McLaren?": "How many points did Ferrari score in 2018?",
    "What about Lando Norris?": "How many podiums did Charles Leclerc get in 2022?",
    "2021?": "How many points did Charles Leclerc score in 2022?",
    "And in 2020?": "How many podiums did Charles Leclerc get in 2022?",
}
path = "eval/llm_contexts.json"
ctx = json.load(open(path, encoding="utf-8"))
n = 0
for c in ctx:
    if c["question"] in PREVIOUS:
        c["previous_question"] = PREVIOUS[c["question"]]; n += 1
json.dump(ctx, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("added previous_question to", n, "items")