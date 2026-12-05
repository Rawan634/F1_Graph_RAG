# Final Report Sections: LLM Layer, Evaluation & Before-and-After Improvement

## 1. LLM comparison: zero-shot and few-shot (improved prompt v2)

| Model | Prompt style | Answer correctness | Faithfulness | Misattribution rate | Truncated rate | OOS refusal | Mean latency (s) | Mean input/output tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `allam-2-7b` | few-shot | 0.815 | 0.926 | 0.0 | 0.037 | 0.857 | 11.59 | 1243.7 / 34.1 |
| `allam-2-7b` | zero-shot | 0.963 | 0.963 | 0.111 | 0.037 | 1.0 | 3.22 | 515.7 / 25.8 |
| `openai/gpt-oss-120b` | few-shot | 0.815 | 1.0 | 0.0 | 0.0 | 1.0 | 4.14 | 1003.0 / 152.7 |
| `openai/gpt-oss-120b` | zero-shot | 1.0 | 1.0 | 0.111 | 0.0 | 1.0 | 1.43 | 488.0 / 155.6 |
| `qwen/qwen3.8-27b` | few-shot | 0.926 | 1.0 | 0.0 | 0.0 | 1.0 | 8.58 | 1093.9 / 33.0 |
| `qwen/qwen3.8-27b` | zero-shot | 0.815 | 1.0 | 0.0 | 0.0 | 1.0 | 1.79 | 465.9 / 26.4 |

- **Prompt-style conclusion:** zero-shot remains the default overall. Few-shot raised correctness for qwen/qwen3.8-27b (+0.111) and lowered it for allam-2-7b (-0.148), openai/gpt-oss-120b (-0.185); faithfulness improved for no models. It also took 2.9–4.8× the latency and 2.1–2.4× the input tokens.

### Prediction explanation feature-name fidelity (saved v2 prompt; six cases per model)

| Model | Recall: top 3 up | Recall: top 3 down | Named feature mentions outside top-3 contributions (sum) | Causal flags | API failures/fallbacks | Mean latency (s) |
|---|---:|---:|---:|---:|---:|---:|
| `allam-2-7b` | 0.78 | 0.28 | 7 | 2/6 | 0/6 | 0.98 |
| `openai/gpt-oss-120b` | 1.00 | 0.94 | 8 | 1/6 | 0/6 | 1.20 |
| `qwen/qwen3.8-27b` | 1.00 | 1.00 | 8 | 0/6 | 0/6 | 1.31 |

The extra-name count sums feature names mentioned in each model's six explanations that are not in that case's top three positive or negative contributions. Feature matching recognizes model feature identifiers, readable labels, curated natural-language aliases, and unknown feature-style identifiers; it remains a lexical naming diagnostic, not a check of factual accuracy.

These saved v2 explanation results predate the current placeholder-source safeguard. No new model calls were made for that prompt change, so the table must not be read as a measurement of the updated prompt.

## 2. Before-and-after: baseline v1 versus improved v2

| Model | Prompt style | Correctness (v1 → v2) | Faithfulness (v1 → v2) | Misattribution (v1 → v2) | Truncated (v1 → v2) | OOS refusal (v1 → v2) |
|---|---|---:|---:|---:|---:|---:|
| `allam-2-7b` | few-shot | 1.0 → 0.815 | 0.926 → 0.926 | 0.148 → 0.0 | 0.0 → 0.037 | 0.714 → 0.857 |
| `allam-2-7b` | zero-shot | 0.963 → 0.963 | 0.963 → 0.963 | 0.111 → 0.111 | 0.0 → 0.037 | 0.857 → 1.0 |
| `openai/gpt-oss-120b` | few-shot | 1.0 → 0.815 | 1.0 → 1.0 | 0.0 → 0.0 | 0.037 → 0.0 | 1.0 → 1.0 |
| `openai/gpt-oss-120b` | zero-shot | 1.0 → 1.0 | 1.0 → 1.0 | 0.0 → 0.111 | 0.037 → 0.0 | 1.0 → 1.0 |
| `qwen/qwen3.8-27b` | few-shot | 0.926 → 0.926 | 1.0 → 1.0 | 0.0 → 0.0 | 0.0 → 0.0 | 1.0 → 1.0 |
| `qwen/qwen3.8-27b` | zero-shot | 1.0 → 0.815 | 1.0 → 1.0 | 0.148 → 0.0 | 0.0 → 0.0 | 1.0 → 1.0 |

### Targeted change and observed results

- **Targeted change:** Prompt v2 asks for only the requested metric, uses the first row for superlatives, carries the previous question into follow-ups, requires a short scope clause, and raises the answer-token budget from 400 to 800.
- **Misattribution:** it decreased in 2 of 6 model/style pairs, was unchanged in 3, and increased in 1; the improved-run rates are shown in the table.
- **Correctness:** increased in 0 of 6 configurations, was unchanged in 3, and declined in 3.
- **Faithfulness:** increased in 0 of 6 configurations, was unchanged in 6, and declined in 0.
- The results are not uniformly better across every model/style combination; the tables preserve those trade-offs rather than claiming a universal improvement.

## 3. Error analysis and evaluator caveats

The evaluator was corrected to compare question-specific facts against retrieved rows and normalize number words; both saved baseline and improved answer runs were rescored with the corrected evaluator, without changing their generated answers. The current improved-run error counts and examples are documented in [the stage 5 error analysis](../docs/ERROR_ANALYSIS.md#stage-5-language-model-errors). Correctness and faithfulness remain automatic approximations; they can mis-score number words, aliases, and paraphrased names. The v2 explanation checker recognizes feature IDs, readable labels, curated natural-language aliases, and explicit unknown feature-style IDs, but can still miss unanticipated paraphrases or factual slips.

The completed qualitative workbook was produced before the prediction explanation evaluation was aligned to v2. Its prediction explanations therefore reflect the legacy default prompt and its causal-language flags should not be presented as a v2 explanation result. The v2 explanation evaluation is reported only after `eval/explain_scored_v2.csv` has been generated.
