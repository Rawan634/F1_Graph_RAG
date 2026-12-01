# Intents

The assistant supports 10 intents. 8 are answered by parameterised Cypher templates on the unchanged Milestone 2 graph. 1 routes to the podium-prediction path, and 1 is the out-of-scope refusal.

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

8. **`season_history`**
   - Milestone row: Season and history
   - Entities needed: season or two seasons, optional driver
   - Hops: 2
   - Multi-entity: yes
   - M2 reuse: partly (Q5)

9. **`podium_prediction`**
   - Milestone row: Podium prediction
   - Entities needed: driver, race, optional pre-race features
   - Hops: n/a
   - Multi-entity: yes
   - M2 reuse: new

10. **`out_of_scope`**
    - Milestone row: Out of scope
    - Entities needed: none
    - Hops: n/a
    - Multi-entity: n/a
    - M2 reuse: n/a

## Example questions (4 different questions per intent)

### 1. driver_season_stats
1. How many podiums did Leclerc get in 2022?
2. How many points and wins did Verstappen have in 2021?
3. How many career podiums does Hamilton have?
4. In how many races did Sainz finish in the points in 2023?

### 2. driver_circuit_record
1. How many wins did Hamilton have at Silverstone before 2020?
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
2. Between Hamilton and Bottas at Mercedes, who finished ahead more often?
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
3. How many pole positions did Hamilton have in 2018?
4. How many drivers reached Q3 at the 2023 Spanish Grand Prix?

### 7. pit_stops
1. What was the fastest pit stop at the 2023 Qatar Grand Prix?
2. How many pit stops did Hamilton make at the 2021 British Grand Prix?
3. What was the average number of stops per driver at the 2019 Italian Grand Prix?
4. Who made the most pit stops at the 2018 Spanish Grand Prix?

### 8. season_history
1. Which drivers changed teams between 2020 and 2021?
2. Who scored the most points in the 2017 season?
3. How many different drivers raced in the 2015 season?
4. Did Ricciardo change teams between 2018 and 2019?

### 9. podium_prediction
1. Predict Norris at the 2024 Miami Grand Prix.
2. Will Verstappen finish on the podium if he starts 5th at Spa?
3. What are Leclerc's podium chances at Monza if he qualifies on pole?
4. Predict Hamilton at Silverstone, qualified P3 for Mercedes.

### 10. out_of_scope
1. What is the weather in Cairo today? (not Formula 1)
2. Who won the 2022 FIFA World Cup? (not Formula 1)
3. Which tyre compound did Norris use at Monaco in 2022? (F1, but not in the graph)
4. Which driver has led the most laps in history? (F1, but lap data is not in the graph)

## Template coverage

- **At least 3 types cross 2+ hops:** 1, 2, 3, 4, 5, 6, 7 and 8 all traverse Result to Race, and 2 and 5 also reach Circuit.
- **At least 2 types take more than one entity:** `driver_circuit_record` (driver + circuit), `head_to_head` (two drivers + constructor), `season_history` (two seasons).
- **At least 6 new templates relative to the 5 M2 queries:** career podiums, average finish at a circuit per driver, races held at a circuit, circuit location, race winner and podium, pole positions, grid gains, Q3 appearances, fastest pit stop, average and most stops, drivers per season, championship points leader.

## Session cache slots

`driver`, `driver2`, `constructor`, `circuit`, `race` (GP name + year), `year`, `year_from`, `year_to`.
A follow-up keeps the cached intent and replaces only the slot it names. An out-of-scope message never clears the cache.

## Scope notes (what answers are limited by)

- Points cover Grand Prix results only. Sprints are excluded (not in the graph).
- Pit stop data and Q1/Q2/Q3 data are patchy for older seasons, so those answers may be empty.
- Lap-by-lap data, standings tables, tyres and weather are not in the graph, so those questions are refused.
- Predictions use only races strictly before the scored race date.
