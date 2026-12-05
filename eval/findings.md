# Retrieval findings

| Stage | Example | Status |
|---|---|---|
| intent | "safety cars" and "fastest qualifying lap" missed by out-of-scope rules | fixed |
| entity | Verstappen and Rosberg ask for clarification (by design) | kept |
| entity | "Lotus" resolves to one constructor id, omitting Team Lotus and Lotus F1 | fixed with the Lotus constructor family: Team Lotus, Lotus, and Lotus F1 are grouped for constructor totals and reliability |
| query | "How many wins did Lotus have in 1978?" previously resolved to the wrong Lotus id | fixed: 1978 returns Team Lotus results through `constructorIds`; 16 races, 48 entries, 8 wins and 14 podiums |
| query | Q3 appearances is a per-driver question, not a per-race count | fixed with `driver_q3_count`; for example, Norris had 16 Q3 appearances in 2022 |
| query | Pit-stop answers lacked the constructor | fixed with a Result-based constructor match |
| empty result | Gasly/Albon 2019: they were not teammates in a shared race | correct empty result |

## Section 2 intent and template coverage

- Question types/intents: **11 total** - 9 graph-retrieval intents, 1 podium-prediction intent, and 1 out-of-scope intent. The former `season_history` intent is split into `driver_transfers` and `season_standings`.
- Parameterized subtemplates: **21 in `TEMPLATES`**, plus separate graph subqueries for graphical results.
- Multi-hop types: **at least 8** - driver totals/career and circuit, constructor, head-to-head, race facts, qualifying, pit stops, transfers, and season-result templates can traverse two or more relationships.
- Multi-entity types: **4** - `head_to_head` compares two drivers; `driver_circuit_record` uses a driver and circuit; `driver_transfers` compares two seasons; and `podium_prediction` uses a driver and race.
- Six new intent classes relative to the five Milestone 2 verification queries: `race_facts`, `qualifying_grid`, `pit_stops`, `season_standings`, `podium_prediction`, and `out_of_scope`. The five adapted families are `driver_season_stats`, `driver_circuit_record`, `constructor_performance`, `head_to_head`, and `driver_transfers`.
- `driver_circuit_record` is treated as a distinct custom intent because it aggregates one driver's results at a circuit. `driver_transfers` and `season_standings` remain separate because one compares teams across two seasons and the other ranks drivers within one season; confirm with the instructor whether custom and split intents count separately toward the minimum.

The 73-question rule-based, embedding, and deployed hybrid classifier comparison, including accuracy scores and confusion matrices, is documented in [the stage 1 error analysis](../docs/ERROR_ANALYSIS.md#classifier-comparison-73-labelled-questions).
