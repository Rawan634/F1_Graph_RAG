# F1 Graph-RAG Assistant — Final Evaluation Report

- **Evaluation snapshot:** 5 December 2026
- **Project:** Milestone 3 F1 Graph-RAG Assistant
- **Evidence:** saved intent, QA, LLM, qualitative and prediction evaluation artifacts in `eval/`

## 1. System architecture

![Question-answering and podium-prediction paths sharing one Neo4j knowledge graph](architecture.svg)

The question-answering path extracts entities and an intent, selects a parameterized Cypher template, retrieves rows from the Milestone 2 graph, and asks the selected LLM to phrase an answer grounded in those rows. The separate podium-prediction path builds a pre-race feature row, runs the saved XGBoost model, computes SHAP/LIME explanations, and may retrieve pre-race graph facts for the explanation. Both paths use the **same single Neo4j knowledge graph**; prediction features themselves are read from the Milestone 1 feature export, not added to Neo4j.

Pre-race features not stored in Neo4j are computed by the Milestone 1 pipeline from its CSVs under the same leakage rules: rolling form uses earlier races only, standings are measured before the target race, and no result or other post-race information from the target event is used. Graph context for prediction explanations is likewise restricted to races before the target event.

## 2. Supported question types and exact outputs

The table gives one representative question per intent and the raw row(s) returned by its template. These outputs were retrieved from the configured graph during this report check; LLM wording may vary. Prediction and out-of-scope requests do not use Cypher.

| Intent | Required entities | Example question | Exact template output / path result |
|---|---|---|---|
| `driver_season_stats` | Driver; optional season or range | How many podiums did Leclerc get in 2022? | `driver_totals`: `{driver: Charles Leclerc, races: 22, points: 291.0, wins: 3, podiums: 11, points_finishes: 19}` |
| `driver_circuit_record` *(custom intent)* | Driver and circuit; optional year limit | How many wins did Lewis Hamilton have at Silverstone before 2020? | `driver_circuit_record`: `{driver: Lewis Hamilton, circuit: Silverstone Circuit, starts: 13, wins: 6, podiums: 9, avg_finish: 3.461538461538462}` |
| `constructor_performance` | Constructor; season or range as required by the selected metric | How many points did Ferrari score in 2018? | `constructor_totals`: `{constructor: Ferrari, races: 21, entries: 42, points: 571.0, wins: 6, podiums: 24}` |
| `head_to_head` | Two drivers; optional constructor | Who finished ahead more often, Norris or Ricciardo at McLaren? | `head_to_head`: `{driver_a: Lando Norris, driver_b: Daniel Ricciardo, constructor: McLaren, shared_races: 44, driver_a_ahead: 32, driver_b_ahead: 12}` |
| `race_facts` | Grand Prix name and year, or circuit | Who won the 2019 German Grand Prix? | `race_podium`: `[{race: German Grand Prix, year: 2019, date: 2019-07-28, position: 1, driver: Max Verstappen, constructor: Red Bull}, {race: German Grand Prix, year: 2019, date: 2019-07-28, position: 2, driver: Sebastian Vettel, constructor: Ferrari}, {race: German Grand Prix, year: 2019, date: 2019-07-28, position: 3, driver: Daniil Kvyat, constructor: Toro Rosso}]` |
| `qualifying_grid` | Race and year, circuit and year, or driver and season, depending on template | How many pole positions did Lewis Hamilton have in 2018? | `driver_poles`: `{driver: Lewis Hamilton, poles: 11}` |
| `pit_stops` | Grand Prix or circuit and year; optional driver | What was the fastest pit stop at the 2023 Qatar Grand Prix? | `pit_fastest` (top three): `[{race: Qatar Grand Prix, driver: Oscar Piastri, constructor: McLaren, stop_number: 3, lap: 43, duration: 27.489, milliseconds: 27489}, {race: Qatar Grand Prix, driver: Charles Leclerc, constructor: Ferrari, stop_number: 3, lap: 43, duration: 27.513, milliseconds: 27513}, {race: Qatar Grand Prix, driver: Yuki Tsunoda, constructor: AlphaTauri, stop_number: 2, lap: 22, duration: 27.596, milliseconds: 27596}]` |
| `driver_transfers` | Two seasons; optional driver | Which drivers changed teams between 2020 and 2021? | `team_changes`: `{drivers_changed: 6, changes: [Carlos Sainz: McLaren to Ferrari; Daniel Ricciardo: Renault to McLaren; Esteban Ocon: Renault to Alpine F1 Team; Lance Stroll: Racing Point to Aston Martin; Sebastian Vettel: Ferrari to Aston Martin; Sergio Pérez: Racing Point to Red Bull]}` |
| `season_standings` | One season | Who scored the most points in the 2017 season? | `season_leader` (top three): `[{driver: Lewis Hamilton, points: 363.0, wins: 9}, {driver: Sebastian Vettel, points: 317.0, wins: 5}, {driver: Valtteri Bottas, points: 305.0, wins: 3}]` |
| `podium_prediction` | Driver and race; optional explicit pre-race features | Predict Max Verstappen at the 2023 Spanish Grand Prix. | Prediction path: `{probability: 0.7866, threshold: 0.476, predicted_podium: true, actual_finish: 1}` |
| `out_of_scope` | None | What is the weather in Cairo today? | No graph query. Refusal: “I don't have the knowledge to answer that. I can answer questions about Formula 1 drivers, teams, races, circuits, qualifying, pit stops and seasons from my knowledge graph (1950-2024), and I can predict whether a driver finishes on the podium.” |

The 11 intents cover all seven required Formula 1 categories, the custom `driver_circuit_record` intent, out-of-scope refusal, and podium prediction. Five question families were adapted from the five Milestone 2 verification queries: `driver_season_stats`, `driver_circuit_record`, `constructor_performance`, `head_to_head`, and `driver_transfers`. The six new intent classes are `race_facts`, `qualifying_grid`, `pit_stops`, `season_standings`, `podium_prediction`, and `out_of_scope`. `driver_circuit_record` is counted as a distinct custom intent because it aggregates one driver's results at one circuit. `driver_transfers` and `season_standings` are counted separately because they require different temporal inputs and return different results: team affiliation changes across two seasons versus a ranking within one season. Confirm with the instructor whether custom and split intents count separately toward the required-intent total. At least three graph intents traverse two or more relationship hops; examples include `driver_circuit_record`, `head_to_head`, and `pit_stops`. Multiple entities are required by `driver_circuit_record` (driver + circuit) and `head_to_head` (two drivers); `driver_transfers` also compares two seasons.

Category mapping: driver performance—`driver_season_stats`; constructor performance—`constructor_performance`; head-to-head—`head_to_head`; race and circuit facts—`race_facts`; qualifying and grid—`qualifying_grid`; pit stops and strategy—`pit_stops`; season and history—`driver_transfers` and `season_standings`.

The nine graph-retrieval intents use parameterized templates; user text is never used to generate Cypher. Questions outside Formula 1 or about facts absent from the graph (such as weather, tyres, lap-by-lap data, fastest laps, safety cars, and current standings tables) are refused. Missing or ambiguous required entities prompt clarification rather than an underspecified query. The schema remains the Milestone 2 schema: **no node labels, relationship types/directions or properties were renamed, removed or added**.

## 3. Intent-classification comparison

The labelled set contains **73 questions** in `eval/intent_test.csv`, covering 11 intents with at least four questions per intent (seven for most in-scope classes, four for each split season class, and nine out-of-scope examples). The set was written with varied wording rather than exact copies of the classifier examples. It is still a small, project-authored test set; rules and thresholds were adjusted after inspecting test errors, so the scores may be optimistic.

| Classifier | Accuracy | Correct / 73 | Macro F1 | Weighted F1 | Rephrase outputs | Wrong intent labels |
|---|---:|---:|---:|---:|---:|---:|
| Rule-based | 0.890 | 65 | 0.85 | 0.93 | 6 | 2 |
| Neural embedding similarity | 0.863 | 63 | 0.80 | 0.88 | 3 | 7 |
| Hybrid (deployed) | **0.932** | **68** | **0.86** | **0.94** | 1 | 4 |

Confusion matrices use the saved 73-question predictions; `rephrase` is included as a predicted class, although it has no gold examples. Rephrase/abstention outputs count as errors in accuracy; “wrong intent labels” excludes those abstentions.

<div style="break-before: page; page-break-before: always;"></div>

**Rule-based**

![Rule-based intent confusion matrix](improved6/confusion_rule-based_improved6.png)

<div style="break-before: page; page-break-before: always;"></div>

**Neural embedding similarity**

![Neural embedding intent confusion matrix](improved6/confusion_embedding_improved6.png)

<div style="break-before: page; page-break-before: always;"></div>

**Deployed hybrid**

![Hybrid intent confusion matrix](improved6/confusion_hybrid_improved6.png)

The hybrid is deployed because it had the highest accuracy and F1 scores. It applies strong keyword rules first, then embedding classification, with explicit rules as a low-confidence fallback. Predictions and confusion matrices are saved under `eval/improved6/`. Remaining errors and the test-informed-tuning caveat are described in [the error analysis](../docs/ERROR_ANALYSIS.md).

## 4. LLM-layer comparison

Three different model families were evaluated on the same saved question/context set: **45 contexts** (`eval/llm_contexts.json`: 27 answer cases, 14 out-of-scope cases and 4 empty-result cases), run zero-shot and few-shot. Each model receives the same retrieved rows for each test question; for each prompt style, the evidence context is held constant across models. The evaluator was corrected to compare question-specific facts against retrieved rows and normalize number words; both saved baseline and improved answer runs were rescored without changing their generated answers. Correctness and faithfulness remain automatic approximations, not human verification. Explanation feature-name recall is from a separate six-case-per-model v2 run and is not a factuality score.

These aggregate LLM metrics are the saved pre-split v2 benchmark. The four season contexts in that artifact retain the former `season_history` label and were not rerun under the split taxonomy; their underlying retrieved rows and templates are unchanged. The new-intent qualitative additions are evaluated separately in Section 5.

| Model | Style | Answer correctness | Faithfulness | OOS refusal | Explanation fidelity (up/down) | Mean latency (s) | Mean input tokens | Mean output tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `allam-2-7b` | Zero-shot | 0.963 | 0.963 | 0.857 | 0.78 / 0.28 | 3.22 | 515.7 | 25.8 |
| `allam-2-7b` | Few-shot | 0.815 | 0.926 | 0.857 | 0.78 / 0.28 | 11.59 | 1243.7 | 34.1 |
| `openai/gpt-oss-120b` | Zero-shot | 1.000 | 1.000 | 1.000 | 1.00 / 0.94 | 1.43 | 488.0 | 155.6 |
| `openai/gpt-oss-120b` | Few-shot | 0.815 | 1.000 | 1.000 | 1.00 / 0.94 | 4.14 | 1003.0 | 152.7 |
| `qwen/qwen3.8-27b` | Zero-shot | 0.815 | 1.000 | 1.000 | 1.00 / 1.00 | 1.79 | 465.9 | 26.4 |
| `qwen/qwen3.8-27b` | Few-shot | 0.926 | 1.000 | 1.000 | 1.00 / 1.00 | 8.58 | 1093.9 | 33.0 |

Few-shot improved correctness only for Qwen (+0.111), while it lowered correctness for Allam (-0.148) and GPT-OSS (-0.185); faithfulness improved for no model. Few-shot also took 2.9–4.8 times the latency and 2.1–2.4 times the input tokens, so zero-shot remains the default overall.

Prediction-explanation feature-name results from the saved six-case v2 run:

| Model | Top-3 positive recall | Top-3 negative recall | Named feature mentions outside top-3 contributions (sum) | Causal wording flags | API failures/fallbacks | Mean explanation latency (s) |
|---|---:|---:|---:|---:|---:|---:|
| `allam-2-7b` | 0.78 | 0.28 | 7 | 2 / 6 | 0 / 6 | 0.98 |
| `openai/gpt-oss-120b` | 1.00 | 0.94 | 8 | 1 / 6 | 0 / 6 | 1.20 |
| `qwen/qwen3.8-27b` | 1.00 | 1.00 | 8 | 0 / 6 | 0 / 6 | 1.31 |

The extra-name count sums feature names mentioned in each model's six explanations that are not in that case's top three positive or negative contributions. It is a lexical naming diagnostic, not a check of factual accuracy. For example, GPT-OSS's Spanish-GP explanation says Verstappen had a second place in Australia 2023; the graph records him as the winner. The saved v2 explanation outputs predate the current placeholder-source prompt safeguard; no new model calls were made for that change, so these metrics do not measure the updated prompt.

Artifacts: `eval/llm_runs_improved.csv`, `eval/llm_scored_improved.csv`, `eval/llm_metrics_improved.csv` and `eval/explain_scored_v2.csv`. The explanation feature matcher can miss unanticipated paraphrases and factual slips.

## 5. Qualitative evaluation sheet

The sheet contains **44 questions** (four per each of the 11 intents) and three model answers per question (**132 answer rows**). Each answer has two human fluency ratings on a 1–5 scale and a binary causal-language flag. The averages and counts below use all 132 rated answer rows in `eval/qualitative_sheet.csv`.

| Model | Answers rated | Mean fluency — rater 1 | Mean fluency — rater 2 | Causal-language flags |
|---|---:|---:|---:|---:|
| `allam-2-7b` | 44 | 4.50 | 4.57 | 3 / 44 |
| `openai/gpt-oss-120b` | 44 | 4.55 | 4.70 | 0 / 44 |
| `qwen/qwen3.8-27b` | 44 | 4.95 | 4.95 | 0 / 44 |

The row-level CSV is `eval/qualitative_sheet.csv`; the matching scored workbook is `eval/qualitative_sheet_Excel_2(updated).xlsx`. All 132 question/model rows and their scores were checked against one another. The qualitative causal counts are not interchangeable with the separate six-case v2 explanation-evaluation counts in Section 4.

## 6. Error analysis by pipeline stage

| Stage | Concrete example | Finding and disposition |
|---|---|---|
| Intent classification | “Who lined up on the front row at the 2017 Singapore Grand Prix?” was classified as `race_facts` instead of `qualifying_grid`. | Remaining boundary-case error; improve “front row” intent rules and validate on a fresh set. |
| Entity extraction | “How many wins did Lotus have in 1978?” initially resolved to the modern Lotus constructor. | Fixed by grouping Team Lotus, Lotus and Lotus F1 constructor IDs for the relevant query family. |
| Cypher query | A pit-stop answer lacked its constructor because `PitStop` has no constructor relationship. | Fixed by matching the driver's `Result` in the same race to its constructor; the 2024 British GP raw rows now include Esteban Ocon / Alpine F1 Team / 28.276 seconds. |
| Model misreading retrieved rows | For “Who won the 2019 German Grand Prix?”, the retrieved podium rows begin Max Verstappen (P1), Sebastian Vettel (P2), Daniil Kvyat (P3); Allam few-shot named Vettel as the winner. | The first retrieved row was correct; the LLM misread the ranking. |
| Hallucination | For “What is Fernando Alonso's average finishing position at Monza?”, the retrieved row was `{starts: 21, wins: 2, podiums: 6, avg_finish: 10.095238095238095}`; Allam few-shot added “in 2005,” which was absent from both question and row. | Prompt v2 requires answering only from context; automated faithfulness checks remain approximate. |

The QA pipeline set (`eval/qa_test_set.py` → `eval/qa_results.csv`) has **42/42 passing cases after the documented fixes**. It covers normal questions, ambiguity, follow-ups, refusals, empty results and prediction routing. The current backend retest of the pit-stop clarification sequence also retained `pit_stops` / `pit_fastest` and returned Ocon at 28.276 seconds.

## 7. Before-and-after: prompting and optimization

The baseline v1 and improved v2 runs use the same question contexts, three models and zero-/few-shot styles. The selected initial weakness was the **0.714 out-of-scope refusal rate for Allam few-shot**. Prompt v2 tightened the evidence-only and refusal instructions; the rerun raised that rate to 0.857. Allam zero-shot rose from 0.857 to 1.000. The full before → after results are:

| Model | Style | Correctness | Faithfulness | Misattribution | Truncated | OOS refusal |
|---|---|---:|---:|---:|---:|---:|
| `allam-2-7b` | Few-shot | 1.0 → 0.815 | 0.926 → 0.926 | 0.148 → 0.0 | 0.0 → 0.037 | 0.714 → 0.857 |
| `allam-2-7b` | Zero-shot | 0.963 → 0.963 | 0.963 → 0.963 | 0.111 → 0.111 | 0.0 → 0.037 | 0.857 → 1.0 |
| `openai/gpt-oss-120b` | Few-shot | 1.0 → 0.815 | 1.0 → 1.0 | 0.0 → 0.0 | 0.037 → 0.0 | 1.0 → 1.0 |
| `openai/gpt-oss-120b` | Zero-shot | 1.0 → 1.0 | 1.0 → 1.0 | 0.0 → 0.111 | 0.037 → 0.0 | 1.0 → 1.0 |
| `qwen/qwen3.8-27b` | Few-shot | 0.926 → 0.926 | 1.0 → 1.0 | 0.0 → 0.0 | 0.0 → 0.0 | 1.0 → 1.0 |
| `qwen/qwen3.8-27b` | Zero-shot | 1.0 → 0.815 | 1.0 → 1.0 | 0.148 → 0.0 | 0.0 → 0.0 | 1.0 → 1.0 |

Misattribution decreased in two of six model/style pairs, was unchanged in three and increased in one. Correctness was unchanged in three and declined in three; faithfulness was unchanged in all six. Results are not uniformly better, so the report preserves the measured trade-offs rather than claiming a universal improvement.

## 8. Improvements made

- **Clarification continuity:** a missing-race pit-stop question now keeps its open intent while the next user message supplies the race. Tested: “Who made the fastest pit stop, and how long did it take?” → “The 2024 British Grand Prix.” Both models returned **Esteban Ocon, 28.276 seconds**.
- **Intent separation:** `season_history` mixed team transfers with championship leaders and driver counts. It was split into `driver_transfers` and `season_standings`, with separate classification rules, required year slots, and routing to the existing `team_changes` and season-result templates. For example, “Was Kvyat still at Red Bull or did he join another team between 2015 and 2016?” now routes to `driver_transfers` and retrieves Daniil Kvyat's Red Bull-to-Toro Rosso change. The 73-question labelled evaluation and 42-case QA suite pass with the new labels.
- **Complete season lists:** the 2023 query retrieves 22 drivers. If an LLM omits any retrieved name, the answer is replaced by a complete list composed from graph rows.
- **GPT-OSS completion:** GPT-OSS requests now use Groq's `max_completion_tokens` parameter for explanation generation. A backend prediction-explanation test completed a full answer at 274 output tokens.
- **Grid-only prediction input:** if a user gives a grid position but no qualifying information, the prefill derives qualifying position equal to grid and sets penalty to zero. This assumption is stated in the README and verified in a regression test.
- **Namesake clarification:** multiple matching driver IDs now always produce a candidate list and request clarification, regardless of entry-count dominance. The surname examples are explicit in user-facing documentation; the entity test prints common surname candidates and checks they are distinct people.
- **Manual prediction validation:** manual fields now begin blank with a gray typical-value hint; leaving a required field blank is rejected. Grid-penalty warnings are suppressed when any dependent input is only a placeholder.
- **Prediction explanation grounding:** feature-source metadata is passed to the explanation prompt, which labels training-median defaults as placeholders rather than driver or race facts.
- **Historical prediction warning:** when an actual result is shown for a race through 2021, the UI warns that it belongs to the training/validation period and is not an out-of-sample check.
- **Leakage control and graph safety:** the graph schema is unchanged; pre-race features and graph facts are restricted to information available before the race.

The targeted driver-list fallback is covered by a regression test and the live 22-row backend response, but the saved LLM benchmark contexts do not yet include a `season_drivers_list` case. Its effect is therefore not represented in the aggregate LLM metrics above.

## 9. Remaining limitations and test artifacts

- The graph covers Grand Prix data through 2024; it does not contain sprint results, tyres, lap times/laps led, standings tables, safety cars or weather. The system refuses unsupported categories. Qualifying begins in 1994, Q3 times in 2006 and pit-stop data in 2011; older questions may be empty or undercounted.
- Multiple driver IDs for a surname now trigger clarification instead of an entry-count guess. Names that overlap driver and constructor names (for example Prost, Williams and McLaren) can still create entity/intent boundary errors; the 73-question intent test set is small and was inspected during tuning.
- Historical shared-car results can be credited on multiple driver result rows; driver-level totals therefore reflect the data's per-driver rows rather than unique car finishes.
- The six prediction examples are a demonstration, not a performance estimate: **3/6 predictions matched the actual podium/non-podium outcome**. Surprise wins and retirements are not reliably inferable from pre-race features.
- For races through 2021, the model has seen training data (through 2018) or validation/tuning data (2019–2021); actual-result comparisons for those races are not held-out evaluation.
- Automatic LLM correctness and faithfulness scores are lexical approximations. The LLMs can still omit requested context, misread rows or use causal wording; qualitative ratings are subjective and based on two raters.
- The explanation feature-name score does not verify the truth of historical claims; the GPT-OSS Australia 2023 second-place claim above is one observed factual slip despite strong feature-name recall.
- Qualitative fluency and causal-language ratings are manual and subjective; the scored sheet uses two raters.
- The aggregate LLM benchmark remains pre-split, as described in Section 4; no fresh 45-context zero-/few-shot run was made for the taxonomy change.
- The saved QA and intent test sets were authored by the project team, not independently collected production questions. More unseen paraphrases and a season-driver-list benchmark case are needed for stronger generalization claims.

Saved evaluation artifacts:

- **Intent test set (73 labelled items across 11 intents):** `eval/intent_test.csv`; predictions and confusion-matrix figures: `eval/improved6/`.
- **Q&A evaluation (42 cases):** `eval/qa_test_set.py` and `eval/qa_results.csv`. Gold facts are generated by running the matching templates; the latest run passed 42/42. The LLM context file contains 45 saved cases, including 31 graph answer/empty cases with template-generated rows: `eval/llm_contexts.json`.
- **Prediction cases (6 driver/race rows, including podium and non-podium outcomes):** `eval/prediction_cases.py` and `eval/prediction_cases.csv`.
- **Qualitative evaluation (44 questions × 3 models):** `eval/qualitative_sheet.csv` and the scored workbook `eval/qualitative_sheet_Excel_2(updated).xlsx`.
