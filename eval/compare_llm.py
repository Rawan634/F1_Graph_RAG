# Put in eval/compare_llm.py.   python -m eval.compare_llm   (after both metric files exist)
import csv
KEYS = ["answer_correctness", "faithfulness", "misattribution_rate", "truncated_rate", "oos_refusal", "oos_exact_format",
        "mean_latency_s", "mean_input_tokens", "mean_output_tokens"]
def load(p): return {(r["model"], r["prompt_style"]): r for r in csv.DictReader(open(p, encoding="utf-8"))}
b, i = load("eval/llm_metrics_baseline.csv"), load("eval/llm_metrics_improved.csv")
rows = []
for key in sorted(b):
    if key not in i: continue
    row = {"model": key[0], "prompt_style": key[1]}
    for k in KEYS:
        x, y = b[key][k], i[key][k]
        row[f"{k}_before"], row[f"{k}_after"] = x, y
        row[f"{k}_delta"] = round(float(y) - float(x), 3) if x != "" and y != "" else ""
    rows.append(row)
with open("eval/llm_before_after.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
for r in rows:
    print(f'{r["model"]:22} {r["prompt_style"]:10} ' + "  ".join(f'{k[:12]}={r[k+"_before"]}->{r[k+"_after"]}' for k in KEYS[:6]))