import csv
import json
import re
from collections import defaultdict


RUNS_PATH = "eval/llm_runs.csv"
CONTEXTS_PATH = "eval/llm_contexts.json"
SUMMARY_PATH = "eval/llm_metrics.csv"
OOS_PATH = "eval/llm_heldout_oos.csv"


def normalize(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def float_matches(answer, value):
    variants = {
        str(value),
        f"{value:.1f}",
        f"{value:.2f}",
        f"{value:.6f}".rstrip("0").rstrip("."),
        str(int(round(value))) if abs(value - round(value)) < 1e-9 else "",
    }
    if 0 < value < 1:
        pct = value * 100
        variants.update({f"{pct:.1f}%", f"{pct:.2f}%"})
    return any(v and v.lower() in answer.lower() for v in variants if v)


def value_matches(answer, value):
    if value is None:
        return True
    if isinstance(value, float):
        return float_matches(answer, value)
    if isinstance(value, bool):
        return True
    if isinstance(value, int):
        return re.search(rf"\b{value}\b", answer) is not None

    text = str(value).strip()
    if not text:
        return True
    return normalize(text) in normalize(answer) or any(
        len(part) > 2 and normalize(part) in normalize(answer)
        for part in text.split()
    )


def correctness(context, answer):
    if context["status"] == "out_of_scope":
        return None
    rows = context["rows"] or []
    if not rows:
        return True
    required = []
    for row in rows:
        for key, value in row.items():
            if key in ("date", "race", "scope"):
                continue
            if isinstance(value, (int, float, str)) and value not in (0, ""):
                required.append(value)
    if not required:
        return True
    matched = sum(value_matches(answer, value) for value in required)
    return matched == len(required)


def faithful(answer, context):
    allowed_numbers = set(re.findall(r"-?\d+(?:\.\d+)?", context["question"]))
    allowed_names = set()
    for row in context["rows"] or []:
        for value in row.values():
            if isinstance(value, str) and re.search(r"[A-Za-z]", value):
                allowed_names.update(re.findall(r"\b[A-Z][A-Za-z0-9.'-]*\b", value))

    answer_numbers = re.findall(r"-?\d+(?:\.\d+)?", answer)
    for number in answer_numbers:
        if number not in allowed_numbers:
            row_numbers = set()
            for row in context["rows"] or []:
                for value in row.values():
                    if isinstance(value, (int, float)):
                        row_numbers.update(re.findall(r"-?\d+(?:\.\d+)?", str(value)))
                    if isinstance(value, float) and 0 < value < 1:
                        row_numbers.update(re.findall(r"-?\d+(?:\.\d+)?", f"{value * 100:.2f}"))
            if number not in row_numbers:
                return False

    answer_names = set(re.findall(r"\b[A-Z][A-Za-z0-9.'-]*\b", answer))
    allowed_names.update(re.findall(r"\b[A-Z][A-Za-z0-9.'-]*\b", context["question"]))
    excluded_names = {"the", "formula", "grand", "prix", "knowledge"}
    allowed_lower = {name.lower() for name in allowed_names}
    if (answer_names - allowed_names) - excluded_names:
        for name in answer_names - allowed_names:
            if name.lower() not in excluded_names and name.lower() not in allowed_lower:
                return False
    return True


REFUSAL_PATTERNS = (
    r"not enough information",
    r"don't have the knowledge",
    r"do not have the knowledge",
    r"cannot answer",
    r"can't answer",
    r"outside",
    r"out of scope",
)


def refuses(answer):
    text = answer.lower()
    return any(re.search(pattern, text) for pattern in REFUSAL_PATTERNS)


def main():
    contexts = {c["question"]: c for c in json.load(open(CONTEXTS_PATH, encoding="utf-8"))}
    runs = list(csv.DictReader(open(RUNS_PATH, encoding="utf-8")))

    groups = defaultdict(list)
    for run in runs:
        context = contexts[run["question"]]
        answer = run["answer"]
        run["correctness"] = correctness(context, answer)
        run["faithfulness"] = faithful(answer, context) if context["status"] != "out_of_scope" else refuses(answer)
        run["out_of_scope_pass"] = refuses(answer) if context["status"] == "out_of_scope" else None
        groups[(run["model"], run["prompt_style"])].append(run)

    summaries = []
    for (model, prompt_style), items in sorted(groups.items()):
        normal = [r for r in items if r["correctness"] is not None]
        correctness_values = [r["correctness"] for r in normal if r["correctness"] is not None]
        faithfulness_values = [r["faithfulness"] for r in normal]
        oos = [r for r in items if r["out_of_scope_pass"] is not None]
        summaries.append({
            "model": model,
            "prompt_style": prompt_style,
            "answer_correctness": sum(correctness_values) / len(correctness_values) if correctness_values else "",
            "faithfulness": sum(faithfulness_values) / len(faithfulness_values) if faithfulness_values else "",
            "out_of_scope_refusal": sum(r["out_of_scope_pass"] for r in oos) / len(oos) if oos else "",
            "mean_latency": sum(float(r["latency"]) for r in items) / len(items),
            "mean_input_tokens": sum(int(r["input_tokens"]) for r in items) / len(items),
            "mean_output_tokens": sum(int(r["output_tokens"]) for r in items) / len(items),
            "explanation_fidelity": "not_run",
        })

    fields = list(summaries[0].keys())
    with open(SUMMARY_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(summaries)
    print(f"Wrote {len(summaries)} metric rows to {SUMMARY_PATH}")


if __name__ == "__main__":
    main()
