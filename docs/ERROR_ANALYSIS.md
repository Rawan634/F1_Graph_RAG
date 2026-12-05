# Error analysis (Member 2)

Scope: failures of the pipeline *question -> intent -> entities -> Cypher template -> rows*, the podium predictor, and the language-model evaluation. Failures are grouped by the stage where they occurred.

## 1. How the failures were found

| Source | What it is | Size |
|---|---|---|
| `eval/eval_intent.py` (Member 1) | labelled intent test set, hybrid classifier | 73 questions |
| `eval/smoke_templates.py` | every example question from `intents.md` and `intent/examples_extra.json`, run through all templates | all examples |
| `eval/test_templates.py` | templates against the verified Milestone 2 answers and empty-result cases | 4 asserted answers + empty cases |
| `eval/qa_test_set.py` | end-to-end QA set; gold rows are produced by running the correct template at evaluation time (no hand-written numbers) | 42 items |
| `eval/prediction_cases.py` | podium predictor with SHAP/LIME and pre-race graph facts | 6 cases |

QA set composition: 21 normal, 4 ambiguous names, 6 follow-ups, 5 out-of-scope, 4 empty results, 2 prediction routings.

## 2. Summary

| Stage | Findings | Fixed | Documented limitation |
|---|---|---|---|
| 1. Intent | 5 current classifier errors | 0 in this retest | 5 (four wrong labels, one abstention) |
| 2. Entity | 6 | 4 | 2 |
| 3. Query (Cypher/templates) | 8 | 5 | 3 |
| 4. Prediction | 4 | 0 | 4 (model behaviour, not bugs) |
| 5. LLM misread / hallucination | see section 7 | scored where artifacts permit | scope omissions not measured |

QA set result: **40/42 on the first run, 42/42 after the two fixes below.** Both first-run failures were real (one entity, one interface mismatch), and both are listed.

## 3. Stage 1: intent

| # | Example | Wrong result | Likely cause | Status |
|---|---|---|---|---|
| I1 | "Number of Grands Prix Webber entered at Silverstone" | race_facts (true: driver_circuit_record) | A "Grands Prix at a circuit" reading wins over a driver-at-circuit count | Limitation |
| I2 | "Count Prost's victories at Imola" | constructor_performance (true: driver_circuit_record) | Prost is both a driver and a constructor; the extractor prefers the constructor on ties. No keyword for "victories" | Limitation (see E5) |
| I3 | "Who lined up on the front row at the 2017 Singapore Grand Prix?" | race_facts (true: qualifying_grid) | "front row" counts as grid only with a grid/qualifying/starting word | Limitation |
| I4 | "Which team collected the most podiums in 2009?" | driver_season_stats (true: constructor_performance) | No constructor is named, so nothing marks it as a team question | Limitation |
| I5 | "Who took the chequered flag at the 2010 Australian Grand Prix?" | rephrase (true: race_facts) | No keyword matches "chequered flag"; the embedding was not confident enough | Abstention counted as incorrect |
| I6 | "How many safety cars ..." and "What was the fastest qualifying lap at Suzuka?" | routed to an F1 intent instead of refused | Out-of-scope patterns did not allow the plural "safety cars" or a word between "fastest" and "lap" | **Fixed** (patterns widened) |

The former `season_history` split also resolves the prior Kvyat transfer-vs-comparison boundary case: it is now classified as `driver_transfers`.

### Classifier comparison (73 labelled questions)

All three classifiers were evaluated on the same 73 questions with the same labels. The hybrid is the deployed classifier: it uses strong keyword rules first, then the embedding classifier, and uses explicit rules as a fallback when the embedding result is not confident.

| Classifier | Accuracy | Macro F1 | Weighted F1 | Rephrase outputs | Wrong intent labels |
|---|---:|---:|---:|---:|---:|
| Rule-based | 0.890 (65/73) | 0.85 | 0.93 | 6 | 2 |
| Embedding | 0.863 (63/73) | 0.80 | 0.88 | 3 | 7 |
| Hybrid (deployed) | **0.932 (68/73)** | **0.86** | **0.94** | 1 | 4 |

The hybrid improves accuracy by 6.9 percentage points over embeddings and 4.2 points over rules, and has the highest macro and weighted F1 in this run. This supports using it for the application. Its four wrong labels are I1-I4; the additional rephrase output is I5. The confusion matrices are available for [rule-based](../eval/improved6/confusion_rule-based_improved6.png), [embedding](../eval/improved6/confusion_embedding_improved6.png), and [hybrid](../eval/improved6/confusion_hybrid_improved6.png). The test set contains 11 intents, including the split `driver_transfers` and `season_standings` classes.

This is not an independent estimate of generalization: the test set was authored by the project team, and some rule and threshold changes followed inspection of test errors. There is no exact question-text overlap with the classifier examples, but paraphrase and test-informed tuning can still make these scores optimistic.
The test set has no gold `rephrase` examples, so abstentions are counted as errors; the script's macro-F1 report also includes `rephrase` as a zero-support label.

## 4. Stage 2: entity

| # | Example | Problem | Status |
|---|---|---|---|
| E1 | "How many wins did Schumacher have in 2002?" | Several drivers match the surname | By design: the assistant asks which one (also Hill, Verstappen, Rosberg) |
| E2 | "How many wins did Lotus have in 1978?" | "Lotus" resolved to the modern Lotus constructor, which did not race in 1978, so the result was empty although Team Lotus has data | **Fixed** with constructor families (Team Lotus, Lotus, Lotus F1 are queried together). Result: Team Lotus, 16 races, 48 entries, 116 points, 8 wins, 14 podiums |
| E3 | "Which driver gained the most places from the grid at Monza in 2021?" | The ordinary word `driver` matched Paddy Driver (id 310), despite no driver being named; it could then leak into a follow-up such as "And in 2020?" | **Fixed**: `driver` was added to `COMMON_WORDS` in `entities/aliases.py`, so it is only treated as a driver name when capitalized. |
| E4 | "How many pole positions did Lewis Hamilton have in 2018?" | Refused as incomplete: the `REQUIRED` table in `entities/extract.py` said qualifying questions need a race or circuit, but the `driver_poles` template only needs a driver | **Fixed**: the templates are the single source of truth. `retrieve()["missing"]` decides when to ask the user; `missing_slots()` is kept in sync but not used for the decision |
| E5 | "Count Prost's victories at Imola" | Names that are both a driver and a constructor (Williams, McLaren, Brabham, Prost, Surtees) default to the constructor | Limitation |
| E6 | Names typed with accents | Lookup keys are accent-stripped; a small gap remains | Limitation |

Verified correct behaviour: ambiguous or missing slots produce a clarifying question and no query; "Hamilton" resolves to Lewis automatically because he has far more race entries than Duncan Hamilton.

## 5. Stage 3: query (Cypher and templates)

| # | Example | Problem | Status |
|---|---|---|---|
| Q1 | "How many Q3 appearances did Norris have in 2022?" | `q3_count` was per race; a per-driver question asked for a race | **Fixed**: new template `driver_q3_count` |
| Q2 | "Which team had the quickest pit stop ...?" | `PitStop` has no link to `Constructor`, so only the driver was returned | **Fixed**: the team is taken from the driver's `Result` in the same race |
| Q3 | "How many podiums did Lewis Hamilton get in 1960?" | A `sum`/`count` over no rows returns a row of zeros, which looks like a real answer | **Fixed**: `empty_if_zero` makes it an empty result; verified (empty = True, no zero-only row) |
| Q4 | "Which teammate beat the other more in 2019, Gasly or Albon?" | Empty result | **Correct**: they were never teammates in the same race (they swapped seats mid-season). Kept as an empty-result test |
| Q5 | Pit-stop questions before 2011 | No data (pit stops are stored for 2011-2024 only) | Correct empty result; scope text states it |
| Q6 | Career pole counts before 1994 | Qualifying data exists only from 1994 (Q3 from 2006), so `driver_poles` silently **undercounts** older drivers | Limitation, mitigated: every template carries a scope text that the LLM must repeat |
| Q7 | Sprint races | Not in the graph; points are Grand Prix only | Limitation, stated in scope text |
| Q8 | Shared drives in the 1950s | One driver can have two results in a race | Handled with `count(DISTINCT race)` where counts matter |

Verified against the Milestone 2 answers: Verstappen 2021 = 388.5 points and 10 wins; Mercedes 2014-2021 reliability = 0.93125 (298 of 320); Hamilton vs Bottas at Mercedes = 100 shared races, 75-25; 6 drivers changed teams between 2020 and 2021.

## 6. Stage 4: podium prediction

Six explanation cases (saved in `eval/prediction_cases.csv`), threshold 0.476:

| Case | Probability | Predicted | Actual finish | Correct |
|---|---|---|---|---|
| Verstappen, 2023 Spanish GP | 0.787 | podium | 1 | yes |
| Verstappen, 2023 Miami GP | 0.275 | no podium | 1 | no |
| Leclerc, 2022 Spanish GP | 0.798 | podium | 20 | no |
| Norris, 2024 Miami GP | 0.394 | no podium | 1 (started 5th) | no |
| Tsunoda, 2023 Monaco GP | 0.028 | no podium | 15 | yes |
| Stroll, 2023 Hungarian GP | 0.047 | no podium | 10 | yes |

2 predicted podium, 4 predicted no podium; 3 of 6 correct. Observations:

- **P1: surprise wins are missed.** Verstappen (Miami 2023) and Norris (Miami 2024) won from a mid-grid start, but the model relies heavily on grid position (global SHAP: `grid_position` mean |SHAP| 1.22, far above the next features), so it gave low probabilities.
- **P2: a retirement cannot be foreseen.** Leclerc started well and was predicted a podium with p = 0.80, but was classified 20th. Pre-race features cannot know about a mechanical failure.
- **P3: SHAP and LIME do not always agree on the top feature.** On the checked row SHAP ranks `quali_position` first (-0.31) while LIME ranks `grid_front_row`. They measure different things (exact TreeSHAP in log-odds vs a local linear model in probability units), and `grid_position` and `quali_position` are correlated and partly offset each other (+0.19 vs -0.31). Decision: SHAP is the primary explanation (exact, sums to the model output); LIME is shown as a cross-check.
- **P4: explanations are not causes.** Every explanation states that a contribution shows what the model relies on, not what causes a podium.

Graph facts: all four pre-race facts (driver at circuit, recent form, season so far, constructor reliability) returned data for all six cases, restricted to races strictly before the scored race date.

## 7. Stage 5: language-model errors

The answer and refusal counts below are from `eval/llm_scored_improved.csv`: each model/style has 27 in-scope answer cases and 14 out-of-scope cases. “Incorrect” and “unfaithful” use the approximate automatic checks described by `eval/llm_eval_v2.py`; they are not mutually exclusive. Causal-language counts are from the completed `eval/qualitative_sheet_Excel.xlsx` (40 answers per model).

| Model | Incorrect answers, zero/few-shot (/27 each) | Unfaithful answers, zero/few-shot (/27 each) | Out-of-scope answered, zero/few-shot (/14 each) | Truncated answers, zero/few-shot (/27 each) | Causal flags (/40 qualitative answers) |
|---|---:|---:|---:|---:|---:|
| `allam-2-7b` | 1 / 3 | 0 / 1 | 0 / 2 | 1 / 0 | 2 |
| `openai/gpt-oss-120b` | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 |
| `qwen/qwen3.8-27b` | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 2 |

Examples from the improved run:

- **Rows misread:** In few-shot mode, Allam answered that Sebastian Vettel finished second in the 2019 German Grand Prix, rather than identifying the winner, Max Verstappen. For the 2021 Monza grid-gains question, it named George Russell with 5 places gained instead of Valtteri Bottas with 16.
- **Unsupported detail:** Allam's few-shot answer about Alonso's average finish at Monza added “in 2005,” a year not supported by the question or retrieved context.
- **Out-of-scope answers:** Allam few-shot answered a safety-car question and a Spanish translation request instead of refusing. It also incorrectly said the fastest Qatar pit-stop result was unavailable despite retrieved data; its German GP answer named the wrong winner, as noted above.
- **Truncation:** Allam's zero-shot list of drivers who changed teams between 2020 and 2021 was cut off before completion.
- **Causal wording:** The completed 44-question sheet flags three Allam answers and none for GPT-OSS or Qwen. The prediction explanations in that qualitative sheet use the default prompt version, whereas the live prediction view requests v2; these flags are separate from the six-case v2 explanation evaluation.

Scope omission was not scored by the saved automatic evaluator or the qualitative-sheet rubric, so a comparable per-model count is not available. This is a measurement limitation, not a zero-error result. Faithfulness and correctness are also approximations: number words, aliases, and paraphrased names can produce false positives or negatives.

## 8. Caveats about the test sets

- Most of the 21 "normal" QA items use wordings taken from `intents.md`, which the classifier was built on. QA accuracy is therefore **optimistic**; it measures the pipeline as built by the team, not unseen use.
- The intent test set (73 questions) is the harder one. Its five hybrid errors (four wrong labels and one abstention) do not appear in the QA set, so a QA result of 42/42 should not be read as 100% end-to-end accuracy.
- The saved aggregate LLM benchmark uses the earlier `season_history` label for its season contexts and was not rerun under the split taxonomy.
- Only 6 prediction cases were run; they are illustrations, not a performance estimate (M1 reports the model's real metrics).

## 9. Remaining limitations

- Driver/constructor name clashes (Prost, Williams, McLaren, Brabham, Surtees) default to the constructor.
- Qualifying data starts in 1994, Q3 in 2006, pit stops in 2011; earlier questions return no data or undercount.
- No sprint results, lap times, tyres, standings tables, safety cars or weather in the graph (refused).
- Chat-mode prediction works for races in the data (up to 2024); other cases need the manual form.
- Some questions sit between intents (front-row, grid-to-flag improvement, team-count questions).
