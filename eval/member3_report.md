# Member 3 Report Sections: LLM Layer, Evaluation & Before-and-After Improvement

## 1. LLM comparison: zero-shot and few-shot (improved prompt v2)

| Model | Prompt style | Answer correctness | Faithfulness | Misattribution rate | Truncated rate | OOS refusal | Mean latency (s) | Mean input/output tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `allam-2-7b` | few-shot | 0.889 | 0.963 | 0.0 | 0.0 | 0.857 | 12.13 | 1246.9 / 33.5 |
| `allam-2-7b` | zero-shot | 0.963 | 1.0 | 0.0 | 0.037 | 1.0 | 3.36 | 518.9 / 22.8 |
| `openai/gpt-oss-120b` | few-shot | 1.0 | 1.0 | 0.0 | 0.0 | 1.0 | 2.93 | 1030.1 / 136.4 |
| `openai/gpt-oss-120b` | zero-shot | 1.0 | 1.0 | 0.0 | 0.0 | 1.0 | 1.11 | 490.1 / 138.4 |
| `qwen/qwen3.8-27b` | few-shot | 1.0 | 1.0 | 0.0 | 0.0 | 1.0 | 8.68 | 1096.5 / 33.5 |
| `qwen/qwen3.8-27b` | zero-shot | 1.0 | 1.0 | 0.0 | 0.0 | 1.0 | 1.93 | 468.5 / 29.1 |

### Prediction explanation fidelity (v2 prompt; six cases per model)

| Model | Recall: top 3 up | Recall: top 3 down | Named features outside top contributions (total) | Causal flags | API failures/fallbacks | Mean latency (s) |
|---|---:|---:|---:|---:|---:|---:|
| `allam-2-7b` | 0.78 | 0.39 | 7 | 2/6 | 0/6 | 1.23 |
| `openai/gpt-oss-120b` | 1.00 | 1.00 | 2 | 0/3 | 3/6 | 2.14 |
| `qwen/qwen3.8-27b` | 1.00 | 1.00 | 8 | 0/6 | 0/6 | 1.76 |

Feature matching recognizes model feature identifiers, readable labels, curated natural-language aliases, and unknown feature-style identifiers. It remains a lexical approximation and can miss unanticipated paraphrases.

## 2. Before-and-after: baseline v1 versus improved v2

| Model | Prompt style | Correctness (v1 → v2) | Faithfulness (v1 → v2) | Misattribution (v1 → v2) | Truncated (v1 → v2) | OOS refusal (v1 → v2) |
|---|---|---:|---:|---:|---:|---:|
| `allam-2-7b` | few-shot | 1.0 → 0.889 | 0.926 → 0.963 | 0.148 → 0.0 | 0.0 → 0.0 | 0.714 → 0.857 |
| `allam-2-7b` | zero-shot | 0.963 → 0.963 | 0.963 → 1.0 | 0.111 → 0.0 | 0.0 → 0.037 | 0.857 → 1.0 |
| `openai/gpt-oss-120b` | few-shot | 1.0 → 1.0 | 1.0 → 1.0 | 0.0 → 0.0 | 0.037 → 0.0 | 1.0 → 1.0 |
| `openai/gpt-oss-120b` | zero-shot | 1.0 → 1.0 | 1.0 → 1.0 | 0.0 → 0.0 | 0.037 → 0.0 | 1.0 → 1.0 |
| `qwen/qwen3.8-27b` | few-shot | 0.926 → 1.0 | 1.0 → 1.0 | 0.0 → 0.0 | 0.0 → 0.0 | 1.0 → 1.0 |
| `qwen/qwen3.8-27b` | zero-shot | 1.0 → 1.0 | 1.0 → 1.0 | 0.148 → 0.0 | 0.0 → 0.0 | 1.0 → 1.0 |

### Targeted change and observed results

- **Targeted change:** Prompt v2 asks for only the requested metric, uses the first row for superlatives, carries the previous question into follow-ups, requires a short scope clause, and raises the answer-token budget from 400 to 800.
- **Misattribution:** it decreased in 3 of 6 model/style pairs, was unchanged in 3, and increased in 0; all improved-run rates are zero.
- **Correctness:** increased in 1 of 6 configurations, was unchanged in 4, and declined in 1.
- **Faithfulness:** increased in 2 of 6 configurations, was unchanged in 4, and declined in 0.
- The results are not uniformly better across every model/style combination; the tables preserve those trade-offs rather than claiming a universal improvement.

## 3. Error analysis and evaluator caveats

The current improved-run error counts and examples are documented in [the stage 5 error analysis](../docs/ERROR_ANALYSIS.md#stage-5-language-model-errors). Correctness and faithfulness are automatic approximations; they can mis-score number words, aliases, and paraphrased names. The v2 explanation checker recognizes feature IDs, readable labels, curated natural-language aliases, and explicit unknown feature-style IDs, but can still miss unanticipated paraphrases.

The completed qualitative workbook was produced before the prediction explanation evaluation was aligned to v2. Its prediction explanations therefore reflect the legacy default prompt and its causal-language flags should not be presented as a v2 explanation result. The v2 explanation evaluation is reported only after `eval/explain_scored_v2.csv` has been generated.
