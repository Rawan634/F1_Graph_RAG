import json
from pathlib import Path

from entities.extract import extract_entities
from llm.prompts import build_context
from retrieval.retrieve import retrieve


QUESTIONS = [
    ("How many wins did Fernando Alonso have in 2005?", "driver_season_stats"),
    ("How many points did Ferrari score in 2008?", "constructor_performance"),
    ("What was the fastest pit stop at the 2005 Monaco Grand Prix?", "pit_stops"),
]


def main():
    examples = []
    for question, intent in QUESTIONS:
        ent = extract_entities(question)
        result = retrieve(intent, ent, question)
        examples.append({
            "context": build_context(question, intent, ent, result),
            "answer": "",
        })

    output = Path("llm/fewshot_examples.json")
    output.write_text(json.dumps(examples, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(examples)} contexts to {output}")
    for example in examples:
        print(example["context"])


if __name__ == "__main__":
    main()
