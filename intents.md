# Intents

The assistant supports 11 intents. 9 are answered by parameterised Cypher templates on the unchanged Milestone 2 graph. 1 routes to the podium-prediction path, and 1 is the out-of-scope refusal.

## Intent table

1. **`driver_season_stats`**
   - Milestone row: Driver performance
   - Entities needed: driver (required), season (optional)
   - Hops: 2
   - Multi-entity: no
   - M2 reuse: partly (Q1)

2. **`driver_circuit_record`**
   - Milestone row: Extra intent (our choice)
   - Entities needed: driver, circuit, optional year limit
   - Hops: 3
   - Multi-entity: yes
   - M2 reuse: partly (Q4)

3. **`constructor_performance`**
   - Milestone row: Constructor performance
   - Entities needed: constructor, season or year range
   - Hops: 2
   - Multi-entity: no
   - M2 reuse: partly (Q2)

4. **`head_to_head`**
   - Milestone row: Head-to-head
   - Entities needed: two drivers, optional constructor
   - Hops: 2
   - Multi-entity: yes
   - M2 reuse: partly (Q3)

5. **`race_facts`**
   - Milestone row: Race and circuit facts
   - Entities needed: race (GP name + year) or circuit
   - Hops: 2
   - Multi-entity: no
   - M2 reuse: new

6. **`qualifying_grid`**
   - Milestone row: Qualifying and grid
   - Entities needed: race or circuit + year, optional driver
   - Hops: 2
   - Multi-entity: no
   - M2 reuse: new

7. **`pit_stops`**
   - Milestone row: Pit stops and strategy
   - Entities needed: race (GP name + year), optional driver
   - Hops: 2
   - Multi-entity: no
   - M2 reuse: new

8. **`driver_transfers`**
   - Milestone row: Season and history
    - Entities needed: two seasons, optional driver
   - Hops: 2
   - Multi-entity: yes
   - M2 reuse: partly (Q5)

9. **`season_standings`**
    - Milestone row: Season and history
    - Entities needed: one season
    - Hops: 2
    - Multi-entity: no
    - M2 reuse: new

10. **`podium_prediction`**
   - Milestone row: Podium prediction
   - Entities needed: driver, race, optional pre-race features
   - Hops: n/a
   - Multi-entity: yes
   - M2 reuse: new

11. **`out_of_scope`**
    - Milestone row: Out of scope
    - Entities needed: none
    - Hops: n/a
    - Multi-entity: n/a
    - M2 reuse: new

## Example questions (4 different questions per intent)

### 1. driver_season_stats
1. How many podiums did Leclerc get in 2022?
2. How many points and wins did Verstappen have in 2021?
3. How many career podiums does Lewis Hamilton have?
4. In how many races did Sainz finish in the points in 2023?

### 2. driver_circuit_record
1. How many wins did Lewis Hamilton have at Silverstone before 2020?
2. What is Alonso's average finishing position at Monza?
3. How many podiums has Vettel scored at Singapore?
4. How many races has Sainz started at Suzuka?

### 3. constructor_performance
1. How reliable was Williams between 2014 and 2021?
2. How many points did Ferrari score in 2018?
3. How many wins did Red Bull have between 2010 and 2013?
4. How many podiums did McLaren get in 2012?

### 4. head_to_head
1. Who finished ahead more often, Norris or Ricciardo at McLaren?
2. Between Lewis Hamilton and Valtteri Bottas at Mercedes, who finished ahead more often?
3. Did Vettel or Webber finish ahead more often as Red Bull teammates?
4. Who beat the other more often in 2021, Leclerc or Sainz?

### 5. race_facts
1. Who won the 2019 German Grand Prix?
2. Who was on the podium at the 2021 Monaco Grand Prix?
3. Which Grands Prix were held at Suzuka?
4. In which country is the Circuit de Monaco located?

### 6. qualifying_grid
1. Which driver gained the most places from the grid at Monza in 2021?
2. Who took pole position at the 2022 Japanese Grand Prix?
3. How many pole positions did Lewis Hamilton have in 2018?
4. How many drivers reached Q3 at the 2023 Spanish Grand Prix?

### 7. pit_stops
1. What was the fastest pit stop at the 2023 Qatar Grand Prix?
2. How many pit stops did Lewis Hamilton make at the 2021 British Grand Prix?
3. What was the average number of stops per driver at the 2019 Italian Grand Prix?
4. Who made the most pit stops at the 2018 Spanish Grand Prix?

### 8. driver_transfers
1. Which drivers changed teams between 2020 and 2021?
2. Did Ricciardo change teams between 2018 and 2019?
3. Which drivers switched teams from 2017 to 2018?
4. Was Kvyat still at Red Bull or did he join another team between 2015 and 2016?

### 9. season_standings
1. Who scored the most points in the 2017 season?
2. How many different drivers raced in the 2015 season?
3. Who led the 2012 championship on points?
4. How many drivers took part in the 2020 season?

### 10. podium_prediction
1. Predict Norris at the 2024 Miami Grand Prix.
2. Will Verstappen finish on the podium if he starts 5th at Spa?
3. What are Leclerc's podium chances at Monza if he qualifies on pole?
4. Predict Lewis Hamilton at Silverstone, qualified P3 for Mercedes.

### 11. out_of_scope
1. What is the weather in Cairo today? (not Formula 1)
2. Who won the 2022 FIFA World Cup? (not Formula 1)
3. Which tyre compound did Norris use at Monaco in 2022? (F1, but not in the graph)
4. Which driver has led the most laps in history? (F1, but lap data is not in the graph)

## Template coverage

- **At least 3 intents cross 2+ hops:** `driver_season_stats`, `driver_circuit_record`, `constructor_performance`, `head_to_head`, `qualifying_grid`, `pit_stops`, `driver_transfers` and `season_standings` each have templates that traverse at least two relationships. Some subtemplates, such as circuit location, use shorter paths.
- **At least 2 intents require multiple entities:** `driver_circuit_record` (driver + circuit), `head_to_head` (two drivers, optionally constructor), `driver_transfers` (two seasons, optionally driver), and `podium_prediction` (driver + race).
- **Six intents are new relative to the five Milestone 2 verification queries:** `race_facts`, `qualifying_grid`, `pit_stops`, `season_standings`, `podium_prediction`, and `out_of_scope`. The five adapted question families are `driver_season_stats`, `driver_circuit_record`, `constructor_performance`, `head_to_head`, and `driver_transfers`.

## Session cache slots

`driver`, `driver2`, `constructor`, `circuit`, `race` (GP name + year), `year`, `year_from`, `year_to`.
A follow-up keeps the cached intent and replaces only the slot it names. An out-of-scope message never clears the cache.

## Scope notes (what answers are limited by)

- Points cover Grand Prix results only. Sprints are excluded (not in the graph).
- Pit stop data and Q1/Q2/Q3 data are patchy for older seasons, so those answers may be empty.
- Lap-by-lap data, standings tables, tyres and weather are not in the graph, so those questions are refused.
- Predictions use only races strictly before the scored race date.
