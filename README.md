# F1 Graph-RAG Assistant

A Formula 1 question-answering and podium-prediction application. Graph questions are answered from parameterized Cypher queries against the existing Milestone 2 Neo4j graph. A separate saved XGBoost model predicts podium probability from pre-race features. Language models phrase answers from retrieved or computed evidence; they do not generate Cypher.

**Quick links:** [Final report (PDF)](docs/Final_report.pdf) · [Architecture figure](docs/architecture.png) · [Intents and example questions](intents.md) · [Error analysis](docs/ERROR_ANALYSIS.md) · [Tests and evaluation](#tests-and-evaluation-scripts) · [Repository layout](#repository-layout)

## Run locally

### Prerequisites

- Python 3.13 and the packages in `requirements.txt`.
- A running Neo4j instance already populated with the Milestone 2 graph and data. This project does not create or migrate the graph.
- A Groq API key for language-model answers and prediction explanations. Retrieval and model scoring are separate from the API.

### Install and configure (Windows PowerShell)

From the project root:

```powershell
py -3.13 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create a `.env` file in the project root with the connection details for your own services:

```dotenv
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=replace-with-your-local-password
NEO4J_DATABASE=neo4j
GROQ_API_KEY=replace-with-your-groq-api-key
```

Keep real credentials in `.env`; it is excluded by `.gitignore`. Start Neo4j, then run the app from the project root:

```powershell
.\venv\Scripts\python.exe -m streamlit run app.py
```

The application loads the intent model, Neo4j driver, and podium model at startup. Its prediction artifacts are under `data/m3_export/`; the primary model file is `podium_model.json`. If the Groq key is missing or the API is unavailable, the UI reports an API connection error and uses its retrieval-based fallback wording.

## Using the app

Start the app (see above). The sidebar has the view switch (**Chat** and **Prediction**), two model selectors (Model A and Model B, chosen from the three configured Groq models), a few-shot toggle (off by default), the **entity cache** and a **Clear conversation** button.

**Chat view.** Type a question; both selected models answer from the *same* retrieved rows, side by side with their model ids. Open *Retrieval trace* under an answer to see the detected intent, the extracted entities, the template, the subgraph drawing with node and edge tables and relationship statements (when the answer is graph-shaped), the Cypher query with its parameters, and the raw rows. Things to try:

| Try | What it shows |
|---|---|
| `How many podiums did Leclerc get in 2022?` then `And in 2020?` | follow-up: the cache keeps the driver and replaces only the season |
| `Who won the 2019 German Grand Prix?` | graph drawing, node table and edge table in the trace |
| `How many wins did Hamilton have at Silverstone before 2020?` | ambiguous surname: the assistant asks which Hamilton |
| `What was the fastest pit stop?` then `The 2024 British Grand Prix` | missing detail: the assistant asks, the reply completes the question |
| `Which drivers changed teams between 2020 and 2021?` | multi-entity answer built from one template |
| `What is the weather in Cairo today?` | out-of-scope refusal: no retrieval and no trace |
| `Predict Max Verstappen at the 2023 Spanish Grand Prix` | switches to the prediction view with the values pre-filled |

**Prediction view.** Pre-filled from the chat (green = looked up from the data, blue = taken from your message, grey = typical default) or entered manually (all fields start blank; blank, out-of-range or required-not-available values are refused and no probability is shown). The result shows the probability, class, threshold, the actual finish when the race is in the data, a SHAP or LIME plot beside the language-model explanation, the pre-race graph facts and the valid-range table. A warning appears for races in the model's training or validation period.

## System architecture

```mermaid
flowchart TD
    U([User]) --> UI[Streamlit UI<br/>Chat and Prediction views]
    UI --> TURN[Turn orchestrator<br/>session and follow-up cache]
    TURN --> ENT[Entity extraction<br/>aliases and ambiguity handling]
    ENT --> ROUTE[Intent and follow-up router<br/>rules plus embeddings]
    ROUTE --> OUTCOME{Turn outcome}

    OUTCOME -->|Graph question| SELECT[Select parameterized template]
    SELECT --> NEO[(Existing Neo4j<br/>Milestone 2 graph)]
    NEO --> ROWS[Retrieved rows and scope<br/>optional graph trace]
    ROWS --> PROMPT[Answer prompt v2<br/>fixed evidence context]
    PROMPT --> CHATLLM[Selected Groq model or models]
    CHATLLM --> UI

    OUTCOME -->|Podium prediction| PREFILL[Look up pre-race features<br/>or accept manual input]
    PREFILL --> MODEL[Saved XGBoost booster<br/>20 features and threshold]
    MODEL --> LOCAL[Probability, class,<br/>TreeSHAP and LIME]
    NEO --> FACTS[Pre-race graph facts]
    LOCAL --> EXPLAIN[Explanation context]
    FACTS --> EXPLAIN
    EXPLAIN --> EXPLLM[Selected Groq explanation model]
    EXPLLM --> UI

    OUTCOME -->|Clarify, refuse, or empty| UI
    TURN --> LOG[Turn log<br/>logs/turns.jsonl]
```

Detailed figure (every stage, the refusal, clarification and no-data outcomes, validation, fallback, logging and evaluation):

![Architecture of the F1 Graph-RAG assistant](docs/architecture.png)

## Intent classification and entity extraction

There are 11 intents (listed in the table below and in `intents.md`). Three classifiers are implemented in `intent/` and compared on a labelled set of 73 questions (`eval/intent_test.csv`, written with varied wording, not copies of the classifier examples):

| Classifier | How it works | Accuracy |
|---|---|---|
| Rule-based (`intent/rules.py`) | explicit out-of-scope triggers, prediction cues, keyword lists by priority, then entity-based fallbacks | 0.890 |
| Embedding similarity (`intent/embed.py`) | sentence embeddings of example phrasings with entities masked; a minimum score and a margin between the top two intents, otherwise the user is asked to rephrase | 0.863 |
| **Hybrid (deployed)** | keyword rules first, then the embedding, then the rule fallback | **0.932** |

Out-of-scope is decided by explicit rules and its own example phrasings, never by low similarity alone. The rules and thresholds were adjusted after inspecting test errors, so the accuracy may be optimistic (see the report and `docs/ERROR_ANALYSIS.md`). Predictions and confusion matrices for every round are saved under `eval/baseline/` and `eval/improved/` to `eval/improved6/`.

Entities (`entities/`) are matched against the names in the graph (`data/lookup.json`, built by `entities/build_lookup.py`) with aliases for team and circuit names, longest-match-wins, and seasons and year ranges parsed from the text.

## Session cache, follow-ups and clarification

`session/state.py` and `pipeline/turn.py` run one conversational turn:

1. A reply to an open "which driver?" question resolves it (by number, full name or first name).
2. Otherwise entities are extracted, the intent is classified, and the follow-up router keeps the cached intent for messages such as `And in 2020?`.
3. A follow-up keeps the **entity cache** and replaces only the slot it names; a new question replaces the cache. The sidebar shows the cache and marks what the last message replaced.
4. Out-of-scope messages get a fixed refusal with no retrieval, no trace, and leave the cache untouched.
5. Ambiguous names and missing required details produce a clarifying question; the reply completes the original question.
6. A podium request pre-fills the prediction view; anything else is retrieved with a template and answered by the selected models.

## Language-model layer

Three models are compared (`llm/models.py`, all through Groq): `openai/gpt-oss-120b`, `allam-2-7b` and `qwen/qwen3.8-27b`. The prompt (`llm/prompts_v2.py`) has a persona, the context (question, intent, entities, retrieved rows, scope) and a task that restricts the model to the context. Zero-shot is the default; few-shot adds worked examples from `llm/fewshot_examples_v2.json`. An empty result never reaches a model. If a call fails or the key is missing, the UI shows only `API connection error` followed by a plain reading of the retrieved rows (`llm/fallback.py`). The prediction explanation uses `llm/explain_prompts_v2.py`: readable feature names, typical defaults called placeholders, no causal wording.

## Logging

Every turn, including refusals, clarifications and predictions, is appended to `logs/turns.jsonl` by `llm/log.py`: timestamp, message, intent, entities, template, Cypher, parameters, rows, prompt, answer, model, few-shot flag, latency, input and output tokens, and error. Turns that use no model are logged with the model recorded as `none`.

## Graph schema is unchanged

The application only reads the Milestone 2 knowledge graph. No label, relationship type or property was renamed, removed or added. Data that is not in the graph (standings and other pre-race features) is computed from the Milestone 1 CSVs, never by extending the graph.

Graph labels used: `Driver`, `Constructor`, `Circuit`, `Season`, `Status`, `Race`, `Result`, `Qualifying`, `PitStop`. Relationships used (directions as in Milestone 2): `(Race)-[:AT_CIRCUIT]->(Circuit)`, `(Race)-[:IN_SEASON]->(Season)`, `(Result|Qualifying|PitStop)-[:FOR_RACE]->(Race)`, `(Result|Qualifying|PitStop)-[:BY_DRIVER]->(Driver)`, `(Result|Qualifying)-[:FOR_CONSTRUCTOR]->(Constructor)`, `(Result)-[:HAS_STATUS]->(Status)`.

When a surname matches multiple driver IDs (for example Hamilton, Hill or Schumacher), the entity extractor lists the candidates and asks the user to clarify; it never chooses a driver based on entry counts. A full name such as "Lewis Hamilton" resolves directly.

## Question types and Cypher templates

The language model never writes Cypher. Every question is routed to a parameterised template in `retrieval/templates.py`; user text is only ever passed as a query parameter. Every template returns named columns and ends with an aggregation or `LIMIT`.

| Intent | Templates | Entities |
|---|---|---|
| driver_season_stats | `driver_totals` | driver; optional season or range |
| driver_circuit_record | `driver_circuit_record` | driver, circuit; optional year limit |
| constructor_performance | `constructor_totals`, `constructor_reliability` | constructor; season or range |
| head_to_head | `head_to_head` | two drivers; optional constructor |
| race_facts | `race_podium`, `circuit_races`, `circuit_location` | race (GP + year) or circuit |
| qualifying_grid | `race_pole`, `driver_poles`, `grid_gains`, `q3_count`, `driver_q3_count` | race, or driver + season |
| pit_stops | `pit_fastest`, `pit_slowest`, `pit_counts`, `pit_avg` | race; optional driver |
| driver_transfers | `team_changes` | two seasons; optional driver |
| season_standings | `season_leader`, `drivers_in_season`, `season_drivers_list` | one season |
| podium_prediction | prediction path (below) | driver, race |
| out_of_scope | none (refusal) | none |

Totals: 11 intents, 9 graph-retrieval intents and 21 Cypher templates. The five question families adapted from the Milestone 2 verification queries are `driver_season_stats`, `driver_circuit_record`, `constructor_performance`, `head_to_head`, and `driver_transfers` (`team_changes`). Six intents are new relative to those queries: `race_facts`, `qualifying_grid`, `pit_stops`, `season_standings`, `podium_prediction`, and `out_of_scope`. `driver_circuit_record` is counted separately because it aggregates one driver's results at one circuit; `driver_transfers` compares constructor affiliation across two seasons, while `season_standings` ranks drivers within one season. They have different required entities, templates, and output semantics. Multi-hop templates include `driver_circuit_record`, `race_podium`, `grid_gains`, all `pit_*`, `team_changes`, and the season-result templates. More-than-one-entity intents include `driver_circuit_record` (driver + circuit), `head_to_head` (two drivers), `driver_transfers` (two seasons) and `podium_prediction` (driver + race). Counting the seven required categories, out-of-scope and podium prediction gives nine intents; the tenth and eleventh are `driver_circuit_record` and the second half of the split season-and-history category.

### Representative questions and retrieved results

The examples below pair a question with the selected template and a value from the saved retrieval smoke-test output or prediction cases. They illustrate the current dataset and are not a guarantee of results if the underlying graph or feature export changes.

| Intent | Example question | Template or path | Example result |
|---|---|---|---|
| `driver_season_stats` | How many podiums did Leclerc get in 2022? | `driver_totals` | Charles Leclerc — 11 podiums |
| `driver_circuit_record` | How many wins did Lewis Hamilton have at Silverstone before 2020? | `driver_circuit_record` | 6 wins in 13 starts |
| `constructor_performance` | How many points did Ferrari score in 2018? | `constructor_totals` | Ferrari — 571 points |
| `head_to_head` | Who finished ahead more often, Norris or Ricciardo at McLaren? | `head_to_head` | 44 shared races: Norris ahead 32 times, Ricciardo 12 |
| `race_facts` | Who won the 2019 German Grand Prix? | `race_podium` | Max Verstappen |
| `qualifying_grid` | How many pole positions did Lewis Hamilton have in 2018? | `driver_poles` | Lewis Hamilton — 11 poles |
| `pit_stops` | What was the fastest pit stop at the 2023 Qatar Grand Prix? | `pit_fastest` | Oscar Piastri — 27.489 seconds |
| `driver_transfers` | Which drivers changed teams between 2020 and 2021? | `team_changes` | Six changes, including Carlos Sainz (McLaren to Ferrari) and Daniel Ricciardo (Renault to McLaren) |
| `season_standings` | Who scored the most points in the 2017 season? | `season_leader` | Lewis Hamilton — 363 points |
| `podium_prediction` | Predict Max Verstappen at the 2023 Spanish Grand Prix. | Prediction path | 78.66% podium probability; predicted podium; actual finish P1 |
| `out_of_scope` | What is the weather in Cairo today? | No retrieval | Refused as out of scope |

If a query returns no rows (or only zeros from an aggregation), the assistant says that the knowledge graph has no data for that question; the language model is not asked to fill the gap.

Conventions: a win is `positionOrder = 1`, a podium is `positionOrder <= 3`, a start excludes the statuses "Did not qualify", "Did not prequalify" and "Withdrew", and reliability is the share of entries with status "Finished" or "+N Laps". Points cover Grand Prix results only.

## Data coverage (why some answers are empty)

| Data | Available |
|---|---|
| Races and results | 1950-2024 (1,125 races) |
| Qualifying | 1994-2024; Q3 times from 2006 |
| Pit stops | 2011-2024 |
| Sprint races | not in the graph |

## How the pre-race features are computed

The podium model (Milestone 1, `XGB_v2_tuned`, decision threshold 0.476) uses 20 features in six groups: **grid** (grid position, front row, pit-lane start), **qualifying** (qualifying position, Q1 gap, grid penalty), **driver form** (podium rate, average finish and DNF rate over the last 10 races), **constructor form** (the same three over the team's last 10 race entries), **standings** (driver and constructor points and rank *before* the race) and **context** (home race, field size, driver age, driver's earlier races).

- All features are computed from the Milestone 1 CSVs by the Milestone 1 pipeline, using the same leakage rules: only information known after qualifying and before the race starts. Form windows use only earlier races, and standings are the standings *before* the scored race. Current-race results, status, points, laps and pit stops are never used.
- Nothing is computed inside the graph and the graph was not extended.
- The notebook exports a table of these values for every driver-race (`data/m3_export/features_all.csv`). The application looks the row up by race and driver; it does not recompute or retrain anything. `prediction/model.py` loads the primary XGBoost booster from `data/m3_export/podium_model.json` and reads its feature order and threshold from `meta.json`; `podium_pipeline.joblib` is retained as a fallback for older exports.
- Split used in Milestone 1: train through 2018, validation 2019-2021, test 2022 onward.
- If an actual result is shown for a race through 2021, the prediction view warns that it belongs to the training/validation period and is not an out-of-sample check.

| Group | Feature | Description and timing |
|---|---|---|
| Grid | `grid_position` | Starting slot (a pit-lane start is represented by the last slot plus one); known before the race. |
| Grid | `grid_front_row` | 1 if the grid slot is 1 or 2; known before the race. |
| Grid | `grid_pitlane_start` | 1 if starting from the pit lane (grid value 0); known before the race. |
| Qualifying | `quali_position` | Qualifying position; qualifying ends before the race. |
| Qualifying | `quali_q1_gap_pct` | Percentage slower than the fastest Q1 time; qualifying ends before the race. |
| Qualifying | `quali_grid_penalty` | Grid slot minus qualifying position; a positive value means moved back. |
| Driver form | `drv_podium_rate_last10` | Driver podium share across the previous 10 races; earlier races only. |
| Driver form | `drv_avg_finish_last10` | Driver average finishing place across the previous 10 races; earlier races only. |
| Driver form | `drv_dnf_rate_last10` | Driver share of races not classified across the previous 10 races; earlier races only. |
| Team form | `con_podium_rate_last10` | Constructor podium share per car across its previous 10 race entries; earlier entries only. |
| Team form | `con_avg_finish_last10` | Constructor average finishing place per car across its previous 10 race entries; earlier entries only. |
| Team form | `con_dnf_rate_last10` | Constructor share of cars not classified across its previous 10 race entries; earlier entries only. |
| Standings | `stand_driver_points_before` | Driver championship points before the scored race. |
| Standings | `stand_driver_rank_before` | Driver championship rank before the scored race. |
| Standings | `stand_con_points_before` | Constructor championship points before the scored race. |
| Standings | `stand_con_rank_before` | Constructor championship rank before the scored race. |
| Context | `ctx_home_race` | 1 if the circuit is in the driver's home country. |
| Context | `ctx_field_size` | Number of starters in the race; known when the grid forms. |
| Context | `ctx_driver_age` | Driver age on race day. |
| Context | `ctx_driver_races_before` | Driver's number of earlier starts; earlier races only. |

## Podium prediction module

- **Chat mode:** a message such as "Predict Norris at the 2024 Miami Grand Prix" is routed to the prediction intent. The driver and race are extracted, the 20 values are looked up, and details the user typed ("starts 5th", "qualified P3", "on pole") override the matching fields. If the user supplies a grid slot but no qualifying information, the form assumes qualifying position equals the grid slot and sets the grid penalty to zero; this is only an assumption for that input case. Other values the user did not supply and that are not in the data are filled with training medians and shown in gray.
- **Manual mode:** all 20 fields start blank. A gray typical-value hint is shown for reference only; it is not submitted as the feature value. `prediction/form_rules.py` defines each feature's input type, valid range (minimum and maximum observed over all seasons in the modelling table), units and help text. Missing or out-of-range values are refused with a clear message and **no probability is returned**. Fields whose training data itself has gaps (qualifying features, standings ranks, form features) may be marked "not available"; all other fields are required. The front-row flag must agree with the grid position.
- **Explanation:** the probability and class use the Milestone 1 threshold. The local explanation is computed live for the scored row: exact TreeSHAP from the XGBoost booster (primary) and LIME with the saved background data (cross-check), with the same setup as Milestone 1 (seed 42). The language model receives feature values and their sources, the strongest positive and negative contributions, the global SHAP findings from Milestone 1 and pre-race graph facts restricted to races strictly before the scored race date. Median defaults are explicitly marked as placeholders, not facts about the driver or race. Contributions are described as what the model relies on, never as causes.
- **Pre-race graph facts** (`prediction/graph_facts.py`): the driver's record at the circuit, the driver's last five races, the driver's season so far, and the constructor's recent reliability, all with `r.date < date($raceDate)`.
- If a race is already in the data, the actual finish is shown next to the prediction.
- Some historical Grand Prix results represent multiple drivers sharing one car; driver-level totals sum each driver's result row and may therefore credit the same car finish to more than one driver.
- The explanation evaluator checks feature-name overlap, not whether every historical fact in the generated prose is correct. For example, GPT-OSS described Verstappen as second in Australia 2023 in one Spanish-GP explanation, although the graph records him as the winner.
- Dependencies are pinned to the Milestone 1 versions (`xgboost==3.4.1`, `scikit-learn==1.6.1`, `shap==0.54.1`, `pandas==2.3.3`); a different `xgboost` can fail to load the saved model.

## Questions the assistant refuses or cannot answer

- **Not about Formula 1** (weather, other sports, food, translation, money, etc.): refused as out of scope, with no retrieval.
- **About Formula 1 but not in the graph:** tyres and compounds, lap times and laps led, fastest laps, championship standings tables, sprint races, safety cars, weather, salaries: refused as out of scope.
- **Ambiguous names** (for example Schumacher, Hill, Verstappen, Rosberg): the assistant asks which driver is meant instead of guessing.
- **A required detail is missing** (for example a driver without a circuit for a circuit record): the assistant asks for it.
- **No data in the graph:** the assistant says so (for example pit stops before 2011, or two drivers who were never teammates). Pole positions before 1994 are not recorded and may be undercounted.
- **Predictions:** only races present in the data (up to 2024) can be pre-filled from chat. Anything else needs the manual form, and invalid or missing manual values are refused with no probability.

## Tests and evaluation scripts

Activate the virtual environment before using the `python` commands below:
`.\venv\Scripts\Activate.ps1`. Alternatively, run each module with
`.\venv\Scripts\python.exe -m <module>`.

| Command | What it checks |
|---|---|
| `python -m eval.test_entities` | entity extraction (aliases, ranges, ambiguity, common words) |
| `python -m eval.test_templates` | templates reproduce the verified Milestone 2 answers; empty-result cases |
| `python -m eval.smoke_templates` | every example question through the templates (writes `eval/smoke_templates.csv`) |
| `python -m eval.test_season_intents` | the split `driver_transfers` and `season_standings` intents |
| `python -m eval.qa_test_set` | 42-item end-to-end QA set with gold rows generated by the correct template (writes `eval/qa_results.csv`) |
| `python -m eval.test_reported_failures` | regression tests for failures found during testing |
| `python -m eval.eval_intent improved6` | rule-based, embedding and hybrid classification on the 73 labelled questions (writes predictions and confusion matrices under `eval/improved6/`) |
| `python -m eval.test_model_load` | the exported model reproduces the notebook probabilities |
| `python -m eval.test_explain` | SHAP contributions add up to the model output; LIME runs |
| `python -m eval.test_lookup` | chat-mode pre-fill for a driver and race |
| `python -m eval.test_form_rules` | manual-form validation |
| `python -m eval.test_explain_eval` | the explanation evaluator |
| `python -m eval.prediction_cases` | the 6 prediction cases (writes `eval/prediction_cases.csv`) |

## Evaluation report and reproducibility

The final report is `docs/Final_report.pdf`. It contains the architecture figure, one example and the exact template output per intent, the intent-classifier comparison with confusion matrices, the language-model comparison (zero-shot against few-shot), the qualitative evaluation, an error analysis by pipeline stage, the before-and-after prompt improvement, and the remaining limitations. Supporting files:

- `docs/architecture.png`: the architecture figure used in the report and above.
- `docs/ERROR_ANALYSIS.md` and `eval/findings.md`: detailed pipeline error analysis and retrieval findings.
- `eval/baseline/` to `eval/improved6/`: saved intent-classification rounds (predictions and confusion matrices).
- `eval/llm_runs.csv`, `eval/llm_scored_baseline.csv` and `eval/llm_metrics_baseline.csv` (baseline) against the `*_improved.csv` files (improved), and `eval/llm_before_after.csv`. `eval/llm_eval_v2.py` is the corrected automatic checker; `eval/llm_eval.py` is the superseded first version, kept only as a record.

From the project root, refresh the saved LLM answer runs, score them, evaluate prediction explanations, and generate a metric summary:

```powershell
.\venv\Scripts\python.exe -m eval.run_llm_eval improved
.\venv\Scripts\python.exe -m eval.llm_eval_v2 improved
.\venv\Scripts\python.exe -m eval.explain_eval
.\venv\Scripts\python.exe -m eval.make_report_sections
```

The first two commands make live LLM calls and update `eval/llm_runs_improved.csv`, `eval/llm_scored_improved.csv`, and `eval/llm_metrics_improved.csv`. `eval.explain_eval` evaluates six cases with each of the three configured models (18 calls) and updates `eval/explain_scored_v2.csv`; Neo4j and the Groq API key in `.env` must be available. The final command creates `eval/Final_report_metrics.md` from the saved metric CSVs without calling Neo4j or an LLM API. Review the refreshed values before changing the final report snapshot.

The saved test artifacts include the 73-item intent set (`eval/intent_test.csv`), the 42-case QA run (`eval/qa_results.csv`), 45 LLM contexts with template-generated rows where applicable (`eval/llm_contexts.json`), six prediction cases (`eval/prediction_cases.csv`), and the fully scored 44-question qualitative sheet in `eval/qualitative_sheet.csv` and `eval/qualitative_sheet_Excel_2(updated).xlsx`.

## Repository layout

```text
app.py              Streamlit entry point
intents.md          the 11 intents, example questions and entity slots
common/db.py        Neo4j helpers (run_query, run_graph)
entities/           name-to-id lookup, aliases and entity extraction
intent/             rule-based, embedding and hybrid classifiers; follow-up router
session/state.py    entity cache and session state
pipeline/turn.py    one conversational turn (clarify, refuse, predict, retrieve, answer, log)
retrieval/          parameterised Cypher templates and retrieval
llm/                models, client, prompts, answer and explanation functions, fallback, turn log
prediction/         saved model, feature lookup, validation, SHAP and LIME, pre-race graph facts
ui/                 chat view, prediction view, subgraph view, shared components
data/               Milestone 1 and 2 CSVs, lookup.json, data/m3_export/ (model and feature export)
docs/               final report, architecture figure, error analysis
eval/               test sets, evaluation scripts and saved results
logs/               turns.jsonl (turn log, created while the app runs)
```
