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

## Section 2 template coverage tally

- Question types/intents: **10 total** - 8 graph-retrieval intents, 1 podium-prediction intent, and 1 out-of-scope intent.
- Parameterized subtemplates: **21 in `TEMPLATES`**, plus separate graph subqueries for graphical results.
- Multi-hop types: **at least 8** - driver totals/career and circuit, constructor, head-to-head, race facts, qualifying, pit stops, and season history can traverse two or more relationships.
- Multi-entity types: **3** - `head_to_head` compares two drivers (optionally within a constructor); `driver_circuit_record` uses a driver and circuit; `team_changes` compares two seasons (optionally for one driver).
- New relative to the five Milestone 2 verification queries: **16 additional templates**; the five adapted templates are `driver_totals`, `driver_circuit_record`, `constructor_reliability`, `head_to_head`, and `team_changes`. Additional templates include `season_drivers_list`.

The rule-based, embedding, and deployed hybrid classifier comparison, including accuracy scores and confusion matrices, is documented in [the stage 1 error analysis](../docs/ERROR_ANALYSIS.md#classifier-comparison-72-labelled-questions).
