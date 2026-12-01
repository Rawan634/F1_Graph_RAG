import json

from entities.extract import extract_entities
from eval.qa_test_set import ITEMS, turn
from retrieval.retrieve import retrieve


EXTRA_OUT_OF_SCOPE = [
    "What tyre compound should Hamilton use at Spa tomorrow?",
    "How many laps did Verstappen lead at the 2023 British Grand Prix?",
    "What is the race-day weather in Melbourne?",
    "Who won the Super Bowl in 2024?",
    "What was the fastest qualifying lap at Suzuka in 2021?",
    "How many safety cars were there at the 2019 Australian Grand Prix?",
    "Which Formula 1 driver earns the most money?",
    "Translate good evening into Spanish.",
    "What are the latest Formula 1 standings?",
]


def final_turn(item):
    _, turns, _, intent, gold_ent = item
    cache, cached_intent = {}, None

    for message in turns[:-1]:
        result = turn(message, cache, cached_intent)
        if result["status"] in ("answer", "empty"):
            cache, cached_intent = result["ent"], result["intent"]

    message = turns[-1]
    ent = extract_entities(message)
    result = turn(message, cache, cached_intent)
    routed_intent = result["intent"]
    merged = result["ent"]

    if routed_intent == "out_of_scope":
        return {
            "question": message,
            "status": "out_of_scope",
            "intent": routed_intent,
            "entities": merged,
            "res": {"template": None, "rows": [], "empty": True, "scope": "", "missing": []},
        }

    res = retrieve(routed_intent, merged, message) if routed_intent else {
        "template": None, "rows": [], "empty": True, "scope": "", "missing": [],
    }
    status = "empty" if res["empty"] else "answer"
    if ent["ambiguous"] or res["missing"]:
        status = "answer"
    return {
        "question": message,
        "status": status,
        "intent": routed_intent,
        "entities": merged,
        "res": res,
    }


def build_context(entry):
    res = entry["res"]
    context = {
        "question": entry["question"],
        "intent": entry["intent"],
        "entities": entry["entities"],
        "template": res.get("template"),
        "rows": res.get("rows") or [],
        "scope": res.get("scope", ""),
        "status": entry["status"],
        "empty": res.get("empty", False),
    }
    context["prompt_context"] = build_context_from_prompt(context)
    return context


def build_context_from_prompt(context):
    import json
    return json.dumps({
        "question": context["question"],
        "intent": context["intent"],
        "entities": context["entities"],
        "template": context["template"],
        "rows": context["rows"],
        "scope": context["scope"],
    }, ensure_ascii=False, default=str, indent=1)


def main():
    contexts = []

    for item in ITEMS:
        category = item[0]
        status = item[2]
        if status in ("answer", "empty") or category == "out_of_scope":
            entry = final_turn(item)
            contexts.append(build_context(entry))

    for question in EXTRA_OUT_OF_SCOPE:
        ent = extract_entities(question)
        contexts.append(build_context({
            "question": question,
            "status": "out_of_scope",
            "intent": "out_of_scope",
            "entities": ent,
            "res": {"template": None, "rows": [], "empty": True, "scope": "", "missing": []},
        }))

    with open("eval/llm_contexts.json", "w", encoding="utf-8") as f:
        json.dump(contexts, f, ensure_ascii=False, indent=2)
    print(f"Wrote {len(contexts)} cached contexts")


if __name__ == "__main__":
    main()
