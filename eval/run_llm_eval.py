# Replace eval/run_llm_eval.py.   python -m eval.run_llm_eval            -> baseline prompt (v1) -> eval/llm_runs.csv
#                                  python -m eval.run_llm_eval improved   -> prompt v2         -> eval/llm_runs_improved.csv
import csv, json, sys, time
from llm.answer import answer_question
from llm.models import MODELS

TAG = sys.argv[1] if len(sys.argv) > 1 else "baseline"
IMPROVED = TAG != "baseline"
CONTEXT_PATH = "eval/llm_contexts.json"
OUTPUT_PATH = "eval/llm_runs.csv" if not IMPROVED else f"eval/llm_runs_{TAG}.csv"

def main():
    contexts = json.load(open(CONTEXT_PATH, encoding="utf-8"))
    rows = []
    for model_name in MODELS.values():
        for few_shot in (False, True):
            for c in contexts:
                extra = {"prompt_version": "v2", "previous_question": c.get("previous_question"), "max_tokens": 800} if IMPROVED else {}
                res = {"template": c["template"], "rows": c["rows"], "empty": c["empty"], "scope": c["scope"]}
                r = answer_question(c["question"], c["intent"], c["entities"], res, model_name, few_shot=few_shot, **extra)
                rows.append({"model": model_name, "prompt_style": "few-shot" if few_shot else "zero-shot",
                             "question": c["question"], "status": c["status"], "intent": c["intent"],
                             "template": c["template"] or "", "answer": r["text"], "fallback": r["fallback"],
                             "error": r["error"] or "", "latency": r["latency"], "input_tokens": r["input_tokens"],
                             "output_tokens": r["output_tokens"], "prompt": r["prompt"] or ""})
                time.sleep(0.5)
    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    print(f"Wrote {len(rows)} model runs to {OUTPUT_PATH}")

if __name__ == "__main__":
    main()