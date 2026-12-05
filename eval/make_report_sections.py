# Usage: python -m eval.make_report_sections
# Reads saved answer metrics and, when available, v2 explanation evaluation results.
# Writes eval/Final_report_metrics.md. This script does not call any language-model API.

import csv
from pathlib import Path

BASE_PATH = Path("eval/llm_metrics_baseline.csv")
IMP_PATH = Path("eval/llm_metrics_improved.csv")
EXP_PATH = Path("eval/explain_scored_v2.csv")
OUT_PATH = Path("eval/Final_report_metrics.md")


def load_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def as_float(row, key):
    return float(row[key])


def comparison_counts(base, improved, field, lower_is_better=False):
    better = worse = unchanged = 0
    for key in base:
        before, after = as_float(base[key], field), as_float(improved[key], field)
        if abs(before - after) < 1e-12:
            unchanged += 1
        elif (after < before) == lower_is_better:
            better += 1
        else:
            worse += 1
    return better, unchanged, worse


def explanation_section():
    if not EXP_PATH.exists():
        return [
            "### Prediction explanation fidelity (v2 prompt)\n",
            "Not yet measured for the current UI prompt. The existing `eval/explain_scored.csv` was produced with the legacy v1 prompt and is intentionally not used here. Run `python -m eval.explain_eval` to score six cases per model and write `eval/explain_scored_v2.csv` (18 model calls).\n",
        ]

    rows = load_csv(EXP_PATH)
    if not rows:
        raise ValueError(f"{EXP_PATH} exists but contains no scored rows")
    required = {"model", "prompt_version", "top3_up_recall", "top3_down_recall",
                "named_not_top_count", "causal_language", "latency", "fallback", "error"}
    missing = required - set(rows[0])
    if missing:
        raise ValueError(f"{EXP_PATH} is missing required columns: {', '.join(sorted(missing))}")
    if any(row["prompt_version"] != "v2" for row in rows):
        raise ValueError(f"{EXP_PATH} contains results that are not from prompt v2")

    lines = [
        "### Prediction explanation feature-name fidelity (saved v2 prompt; six cases per model)\n",
        "| Model | Recall: top 3 up | Recall: top 3 down | Named feature mentions outside top-3 contributions (sum) | Causal flags | API failures/fallbacks | Mean latency (s) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for model in sorted({row["model"] for row in rows}):
        model_rows = [row for row in rows if row["model"] == model]
        successful = [row for row in model_rows if not row["error"] and row["fallback"] != "True"]
        failures = len(model_rows) - len(successful)
        if successful:
            up = [as_float(row, "top3_up_recall") for row in successful if row["top3_up_recall"]]
            down = [as_float(row, "top3_down_recall") for row in successful if row["top3_down_recall"]]
            up_mean = f"{sum(up) / len(up):.2f}" if up else "n/a"
            down_mean = f"{sum(down) / len(down):.2f}" if down else "n/a"
            extras = sum(int(row["named_not_top_count"]) for row in successful if row["named_not_top_count"])
            causal = sum(row["causal_language"] == "True" for row in successful)
            latency = sum(as_float(row, "latency") for row in successful) / len(successful)
            causal_text = f"{causal}/{len(successful)}"
            latency_text = f"{latency:.2f}"
        else:
            up_mean = down_mean = "n/a"
            extras = "n/a"
            causal_text = "n/a"
            latency_text = "n/a"
        lines.append(
            f"| `{model}` | {up_mean} | {down_mean} | {extras} | {causal_text} | "
            f"{failures}/{len(model_rows)} | {latency_text} |"
        )
    lines.extend([
        "",
        "The extra-name count sums feature names mentioned in each model's six explanations that are not in that case's top three positive or negative contributions. Feature matching recognizes model feature identifiers, readable labels, curated natural-language aliases, and unknown feature-style identifiers; it remains a lexical naming diagnostic, not a check of factual accuracy.",
        "",
        "These saved v2 explanation results predate the current placeholder-source safeguard. No new model calls were made for that prompt change, so the table must not be read as a measurement of the updated prompt.",
        "",
    ])
    return lines


def main():
    baseline_rows = load_csv(BASE_PATH)
    improved_rows = load_csv(IMP_PATH)
    baseline = {(row["model"], row["prompt_style"]): row for row in baseline_rows}
    improved = {(row["model"], row["prompt_style"]): row for row in improved_rows}
    if set(baseline) != set(improved):
        raise ValueError("Baseline and improved metrics must contain the same model/style pairs")

    lines = [
        "# Final Report Sections: LLM Layer, Evaluation & Before-and-After Improvement\n",
        "## 1. LLM comparison: zero-shot and few-shot (improved prompt v2)\n",
        "| Model | Prompt style | Answer correctness | Faithfulness | Misattribution rate | Truncated rate | OOS refusal | Mean latency (s) | Mean input/output tokens |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key in sorted(improved):
        row = improved[key]
        lines.append(
            f"| `{row['model']}` | {row['prompt_style']} | {row['answer_correctness']} | "
            f"{row['faithfulness']} | {row['misattribution_rate']} | {row['truncated_rate']} | "
            f"{row['oos_refusal']} | {row['mean_latency_s']} | "
            f"{row['mean_input_tokens']} / {row['mean_output_tokens']} |"
        )

    few_shot_tradeoffs = []
    correctness_improved = []
    correctness_declined = []
    faithfulness_improved = []
    for model in sorted({key[0] for key in improved}):
        few = improved.get((model, "few-shot"))
        zero = improved.get((model, "zero-shot"))
        if few and zero:
            few_shot_tradeoffs.append((
                as_float(few, "mean_latency_s") / as_float(zero, "mean_latency_s"),
                as_float(few, "mean_input_tokens") / as_float(zero, "mean_input_tokens"),
            ))
            correctness_delta = (
                as_float(few, "answer_correctness") - as_float(zero, "answer_correctness")
            )
            if correctness_delta > 0:
                correctness_improved.append(f"{model} (+{correctness_delta:.3f})")
            elif correctness_delta < 0:
                correctness_declined.append(f"{model} ({correctness_delta:.3f})")
            if as_float(few, "faithfulness") > as_float(zero, "faithfulness"):
                faithfulness_improved.append(model)
    if few_shot_tradeoffs:
        latency_ratios = [row[0] for row in few_shot_tradeoffs]
        token_ratios = [row[1] for row in few_shot_tradeoffs]
        lines.extend([
            "",
            "- **Prompt-style conclusion:** zero-shot remains the default overall. Few-shot raised correctness for "
            + (", ".join(correctness_improved) or "no models")
            + " and lowered it for "
            + (", ".join(correctness_declined) or "no models")
            + "; faithfulness improved for "
            + (", ".join(faithfulness_improved) or "no models")
            + ". It also took "
            f"{min(latency_ratios):.1f}–{max(latency_ratios):.1f}× the latency and "
            f"{min(token_ratios):.1f}–{max(token_ratios):.1f}× the input tokens.",
        ])

    lines.extend(["", *explanation_section()])
    lines.extend([
        "## 2. Before-and-after: baseline v1 versus improved v2\n",
        "| Model | Prompt style | Correctness (v1 → v2) | Faithfulness (v1 → v2) | Misattribution (v1 → v2) | Truncated (v1 → v2) | OOS refusal (v1 → v2) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for key in sorted(baseline):
        before, after = baseline[key], improved[key]
        fields = ("answer_correctness", "faithfulness", "misattribution_rate", "truncated_rate", "oos_refusal")
        values = [f"{before[field]} → {after[field]}" for field in fields]
        lines.append(f"| `{before['model']}` | {before['prompt_style']} | " + " | ".join(values) + " |")

    misattrib = comparison_counts(baseline, improved, "misattribution_rate", lower_is_better=True)
    correctness = comparison_counts(baseline, improved, "answer_correctness")
    faithfulness = comparison_counts(baseline, improved, "faithfulness")
    misattrib_zero = all(as_float(row, "misattribution_rate") == 0 for row in improved.values())
    lines.extend([
        "",
        "### Targeted change and observed results\n",
        "- **Targeted change:** Prompt v2 asks for only the requested metric, uses the first row for superlatives, carries the previous question into follow-ups, requires a short scope clause, and raises the answer-token budget from 400 to 800.",
        f"- **Misattribution:** it decreased in {misattrib[0]} of {len(baseline)} model/style pairs, was unchanged in {misattrib[1]}, and increased in {misattrib[2]}; "
        + ("all improved-run rates are zero." if misattrib_zero else "the improved-run rates are shown in the table."),
        f"- **Correctness:** increased in {correctness[0]} of {len(baseline)} configurations, was unchanged in {correctness[1]}, and declined in {correctness[2]}.",
        f"- **Faithfulness:** increased in {faithfulness[0]} of {len(baseline)} configurations, was unchanged in {faithfulness[1]}, and declined in {faithfulness[2]}.",
        "- The results are not uniformly better across every model/style combination; the tables preserve those trade-offs rather than claiming a universal improvement.",
        "",
        "## 3. Error analysis and evaluator caveats\n",
        "The evaluator was corrected to compare question-specific facts against retrieved rows and normalize number words; both saved baseline and improved answer runs were rescored with the corrected evaluator, without changing their generated answers. The current improved-run error counts and examples are documented in [the stage 5 error analysis](../docs/ERROR_ANALYSIS.md#stage-5-language-model-errors). Correctness and faithfulness remain automatic approximations; they can mis-score number words, aliases, and paraphrased names. The v2 explanation checker recognizes feature IDs, readable labels, curated natural-language aliases, and explicit unknown feature-style IDs, but can still miss unanticipated paraphrases or factual slips.",
        "",
        "The completed qualitative workbook was produced before the prediction explanation evaluation was aligned to v2. Its prediction explanations therefore reflect the legacy default prompt and its causal-language flags should not be presented as a v2 explanation result. The v2 explanation evaluation is reported only after `eval/explain_scored_v2.csv` has been generated.",
        "",
    ])

    OUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote report sections to {OUT_PATH}")


if __name__ == "__main__":
    main()
