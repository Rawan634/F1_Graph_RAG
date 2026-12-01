# Parameterised Cypher templates. User text is NEVER concatenated: only these constants are.
YB = "($yearFrom IS NULL OR r.year >= $yearFrom) AND ($yearTo IS NULL OR r.year <= $yearTo)"
RACE = "($raceName IS NULL OR r.name = $raceName) AND ($circuitId IS NULL OR c.circuitId = $circuitId)"
NOTSTART = "['Did not qualify', 'Did not prequalify', 'Withdrew']"

def T(intent, cypher, requires, empty_if_zero=None):
    cypher = cypher.replace("@YB@", YB).replace("@RACE@", RACE).replace("@NOTSTART@", NOTSTART)
    return {"intent": intent, "cypher": cypher.strip(), "requires": requires, "empty_if_zero": empty_if_zero}

RACE_REQ = ["raceYear", ("raceName", "circuitId")]      # a tuple means "any one of these"
PIT_BASE = """
MATCH (p:PitStop)-[:FOR_RACE]->(r:Race {year: $raceYear})-[:AT_CIRCUIT]->(c:Circuit),
      (p)-[:BY_DRIVER]->(d:Driver)
WHERE @RACE@ AND p.milliseconds IS NOT NULL
OPTIONAL MATCH (res:Result)-[:FOR_RACE]->(r), (res)-[:BY_DRIVER]->(d), (res)-[:FOR_CONSTRUCTOR]->(k:Constructor)
RETURN r.name AS race, d.forename + ' ' + d.surname AS driver, k.constructor_name AS constructor,
       p.stop AS stop_number, p.lap AS lap, p.duration AS duration, p.milliseconds AS milliseconds
ORDER BY p.milliseconds __DIR__ LIMIT 3"""

TEMPLATES = {
 # ---------- driver performance ----------
 "driver_totals": T("driver_season_stats", """
MATCH (d:Driver {driverId: $driverId})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)
WHERE @YB@
RETURN d.forename + ' ' + d.surname AS driver,
       count(DISTINCT r) AS races,
       sum(res.points) AS points,
       sum(CASE WHEN res.positionOrder = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN res.positionOrder <= 3 THEN 1 ELSE 0 END) AS podiums,
       sum(CASE WHEN res.points > 0 THEN 1 ELSE 0 END) AS points_finishes""", ["driverId"], empty_if_zero="races"),

 "driver_circuit_record": T("driver_circuit_record", """
MATCH (d:Driver {driverId: $driverId})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)
      -[:AT_CIRCUIT]->(c:Circuit {circuitId: $circuitId}),
      (res)-[:HAS_STATUS]->(s:Status)
WHERE @YB@ AND NOT s.status IN @NOTSTART@
RETURN d.forename + ' ' + d.surname AS driver, c.circuit_name AS circuit,
       count(DISTINCT r) AS starts,
       sum(CASE WHEN res.positionOrder = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN res.positionOrder <= 3 THEN 1 ELSE 0 END) AS podiums,
       avg(res.positionOrder) AS avg_finish""", ["driverId", "circuitId"], empty_if_zero="starts"),

 # ---------- constructor performance ----------
 "constructor_totals": T("constructor_performance", """
MATCH (k:Constructor)<-[:FOR_CONSTRUCTOR]-(res:Result)-[:FOR_RACE]->(r:Race)
WHERE k.constructorId IN $constructorIds AND @YB@
RETURN k.constructor_name AS constructor, count(DISTINCT r) AS races, count(res) AS entries,
       sum(res.points) AS points,
       sum(CASE WHEN res.positionOrder = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN res.positionOrder <= 3 THEN 1 ELSE 0 END) AS podiums
ORDER BY entries DESC LIMIT 5""", ["constructorIds"], empty_if_zero="races"),

 "constructor_reliability": T("constructor_performance", """
MATCH (k:Constructor)<-[:FOR_CONSTRUCTOR]-(res:Result)-[:FOR_RACE]->(r:Race),
      (res)-[:HAS_STATUS]->(s:Status)
WHERE k.constructorId IN $constructorIds AND @YB@
WITH k, count(res) AS entries,
     sum(CASE WHEN s.status = 'Finished' OR s.status STARTS WITH '+' THEN 1 ELSE 0 END) AS classified
RETURN k.constructor_name AS constructor, entries, classified,
       toFloat(classified) / entries AS reliability
ORDER BY entries DESC LIMIT 5""", ["constructorIds"]),

 # ---------- head to head (teammates in shared races) ----------
 "head_to_head": T("head_to_head", """
MATCH (a:Driver {driverId: $driverId})<-[:BY_DRIVER]-(ra:Result)-[:FOR_RACE]->(r:Race),
      (b:Driver {driverId: $driver2Id})<-[:BY_DRIVER]-(rb:Result)-[:FOR_RACE]->(r),
      (ra)-[:FOR_CONSTRUCTOR]->(c:Constructor)<-[:FOR_CONSTRUCTOR]-(rb)
WHERE @YB@ AND ($constructorId IS NULL OR c.constructorId = $constructorId)
RETURN a.forename + ' ' + a.surname AS driver_a, b.forename + ' ' + b.surname AS driver_b,
       c.constructor_name AS constructor, count(DISTINCT r) AS shared_races,
       sum(CASE WHEN ra.positionOrder < rb.positionOrder THEN 1 ELSE 0 END) AS driver_a_ahead,
       sum(CASE WHEN rb.positionOrder < ra.positionOrder THEN 1 ELSE 0 END) AS driver_b_ahead
ORDER BY shared_races DESC LIMIT 10""", ["driverId", "driver2Id"]),

 # ---------- race and circuit facts ----------
 "race_podium": T("race_facts", """
MATCH (res:Result)-[:FOR_RACE]->(r:Race {year: $raceYear})-[:AT_CIRCUIT]->(c:Circuit),
      (res)-[:BY_DRIVER]->(d:Driver), (res)-[:FOR_CONSTRUCTOR]->(k:Constructor)
WHERE @RACE@ AND res.positionOrder <= 3
RETURN r.name AS race, r.year AS year, toString(r.date) AS date, res.positionOrder AS position,
       d.forename + ' ' + d.surname AS driver, k.constructor_name AS constructor
ORDER BY r.date, position LIMIT 6""", RACE_REQ),

 "circuit_races": T("race_facts", """
MATCH (c:Circuit {circuitId: $circuitId})<-[:AT_CIRCUIT]-(r:Race)
WHERE @YB@
RETURN c.circuit_name AS circuit, r.name AS race_name, count(r) AS times_held,
       min(r.year) AS first_year, max(r.year) AS last_year
ORDER BY first_year LIMIT 20""", ["circuitId"]),

 "circuit_location": T("race_facts", """
MATCH (c:Circuit {circuitId: $circuitId})
RETURN c.circuit_name AS circuit, c.circuit_loc AS city, c.circuit_country AS country,
       c.lat AS lat, c.lng AS lng
LIMIT 1""", ["circuitId"]),

 # ---------- qualifying and grid ----------
 "race_pole": T("qualifying_grid", """
MATCH (q:Qualifying {position: 1})-[:FOR_RACE]->(r:Race {year: $raceYear})-[:AT_CIRCUIT]->(c:Circuit),
      (q)-[:BY_DRIVER]->(d:Driver), (q)-[:FOR_CONSTRUCTOR]->(k:Constructor)
WHERE @RACE@
RETURN r.name AS race, r.year AS year, d.forename + ' ' + d.surname AS driver,
       k.constructor_name AS constructor, q.q3 AS q3_time
ORDER BY r.date LIMIT 5""", RACE_REQ),

 "driver_poles": T("qualifying_grid", """
MATCH (d:Driver {driverId: $driverId})
OPTIONAL MATCH (d)<-[:BY_DRIVER]-(q:Qualifying {position: 1})-[:FOR_RACE]->(r:Race)
WHERE @YB@
RETURN d.forename + ' ' + d.surname AS driver, count(q) AS poles""", ["driverId"]),

 "grid_gains": T("qualifying_grid", """
MATCH (res:Result)-[:FOR_RACE]->(r:Race {year: $raceYear})-[:AT_CIRCUIT]->(c:Circuit),
      (res)-[:BY_DRIVER]->(d:Driver)
WHERE @RACE@ AND res.grid > 0
RETURN r.name AS race, d.forename + ' ' + d.surname AS driver, res.grid AS grid,
       res.positionOrder AS finish, res.grid - res.positionOrder AS places_gained
ORDER BY places_gained DESC LIMIT 3""", RACE_REQ),

 "q3_count": T("qualifying_grid", """
MATCH (q:Qualifying)-[:FOR_RACE]->(r:Race {year: $raceYear})-[:AT_CIRCUIT]->(c:Circuit)
WHERE @RACE@ AND q.q3 IS NOT NULL
RETURN r.name AS race, r.year AS year, count(q) AS q3_drivers
LIMIT 5""", RACE_REQ),
 "driver_q3_count": T("qualifying_grid", """
MATCH (d:Driver {driverId: $driverId})
OPTIONAL MATCH (d)<-[:BY_DRIVER]-(q:Qualifying)-[:FOR_RACE]->(r:Race)
WHERE @YB@ AND q.q3 IS NOT NULL
RETURN d.forename + ' ' + d.surname AS driver, count(q) AS q3_appearances""", ["driverId"]),

 # ---------- pit stops ----------
 "pit_fastest": T("pit_stops", PIT_BASE.replace("__DIR__", "ASC"), RACE_REQ),
 "pit_slowest": T("pit_stops", PIT_BASE.replace("__DIR__", "DESC"), RACE_REQ),
 "pit_counts": T("pit_stops", """
MATCH (p:PitStop)-[:FOR_RACE]->(r:Race {year: $raceYear})-[:AT_CIRCUIT]->(c:Circuit),
      (p)-[:BY_DRIVER]->(d:Driver)
WHERE @RACE@ AND ($driverId IS NULL OR d.driverId = $driverId)
RETURN r.name AS race, d.forename + ' ' + d.surname AS driver, count(p) AS stops
ORDER BY stops DESC, driver LIMIT 10""", RACE_REQ),
 "pit_avg": T("pit_stops", """
MATCH (p:PitStop)-[:FOR_RACE]->(r:Race {year: $raceYear})-[:AT_CIRCUIT]->(c:Circuit),
      (p)-[:BY_DRIVER]->(d:Driver)
WHERE @RACE@
WITH r, d, count(p) AS stops
RETURN r.name AS race, count(d) AS drivers_with_stops, avg(stops) AS avg_stops_per_driver,
       max(stops) AS max_stops
LIMIT 5""", RACE_REQ),

 # ---------- season and history ----------
 "season_leader": T("season_history", """
MATCH (r:Race {year: $year})<-[:FOR_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver)
WITH d, sum(res.points) AS points, sum(CASE WHEN res.positionOrder = 1 THEN 1 ELSE 0 END) AS wins
RETURN d.forename + ' ' + d.surname AS driver, points, wins
ORDER BY points DESC, wins DESC, driver LIMIT 3""", ["year"]),

 "drivers_in_season": T("season_history", """
MATCH (r:Race {year: $year})<-[:FOR_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver)
RETURN $year AS year, count(DISTINCT d) AS drivers""", ["year"], empty_if_zero="drivers"),

 "season_drivers_list": T("season_history", """
MATCH (r:Race {year: $year})<-[:FOR_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver)
WITH d, count(DISTINCT r) AS races
RETURN d.forename + ' ' + d.surname AS driver, races
ORDER BY races DESC, driver LIMIT 40""", ["year"]),

 "team_changes": T("season_history", """
MATCH (r:Race)<-[:FOR_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver),
      (res)-[:FOR_CONSTRUCTOR]->(c:Constructor)
WHERE r.year IN [$yearA, $yearB] AND ($driverId IS NULL OR d.driverId = $driverId)
WITH d, r.year AS year, c, count(res) AS entries
ORDER BY entries DESC, c.constructorId ASC
WITH d, year, collect(c)[0] AS primary
WITH d, [x IN collect({year: year, c: primary}) WHERE x.year = $yearA | x.c][0] AS ca,
        [x IN collect({year: year, c: primary}) WHERE x.year = $yearB | x.c][0] AS cb
WHERE ca IS NOT NULL AND cb IS NOT NULL AND ca.constructorId <> cb.constructorId
WITH d.forename + ' ' + d.surname + ': ' + ca.constructor_name + ' to ' + cb.constructor_name AS change
ORDER BY change
RETURN count(change) AS drivers_changed, collect(change) AS changes""", ["yearA", "yearB"]),
}

SCOPE = {name: "Grand Prix race results, 1950-2024. Sprint races are not included." for name in TEMPLATES}
SCOPE.update({
    "driver_circuit_record": "Race starts only (did not qualify, did not prequalify and withdrawn entries are excluded). Grand Prix results 1950-2024.",
    "constructor_reliability": "Reliability = share of race entries with status Finished or '+N Laps'. Grand Prix results only.",
    "head_to_head": "Only races in which both drivers drove for the same constructor. 'Ahead' means a better final classified position.",
    "race_pole": "Qualifying data exists only from 1994 onwards; earlier races have no pole data. Q3 times exist from 2006.",
    "driver_poles": "Qualifying data exists only from 1994 onwards, so pole counts before 1994 are not available and may be undercounted.",
    "q3_count": "Q3 times are recorded from 2006 onwards; earlier races return no data.",
    "driver_q3_count": "Q3 times are recorded from 2006 onwards; earlier seasons show zero.",
    "grid_gains": "Uses the starting grid from the race results; pit-lane starts (grid 0) are excluded.",
    "pit_fastest": "Pit-stop data exists only for 2011-2024. Only recorded stops are included.",
    "pit_slowest": "Pit-stop data exists only for 2011-2024. Only recorded stops are included.",
    "pit_counts": "Pit-stop data exists only for 2011-2024. Only recorded stops are included.",
    "pit_avg": "Pit-stop data exists only for 2011-2024. Only drivers with at least one recorded stop are counted.",
    "season_drivers_list": "Drivers with at least one Grand Prix result in that season (Grand Prix results only), most races first; at most 40 are listed.",
    "team_changes": "A driver's team in a season is the constructor with most race entries; teams are compared by id, so a renamed team counts as a change.",
})

def G(cypher):
    return cypher.replace("@YB@", YB).replace("@RACE@", RACE).strip()

GRAPH = {
 "race_podium": G("""
MATCH (res:Result)-[f:FOR_RACE]->(r:Race {year: $raceYear})-[ac:AT_CIRCUIT]->(c:Circuit),
      (res)-[b:BY_DRIVER]->(d:Driver)
WHERE @RACE@ AND res.positionOrder <= 3
RETURN res, f, r, ac, c, b, d LIMIT 12"""),
 "head_to_head": G("""
MATCH (a:Driver {driverId: $driverId})<-[ba:BY_DRIVER]-(ra:Result)-[fa:FOR_RACE]->(r:Race),
      (b:Driver {driverId: $driver2Id})<-[bb:BY_DRIVER]-(rb:Result)-[fb:FOR_RACE]->(r),
      (ra)-[ca:FOR_CONSTRUCTOR]->(k:Constructor)<-[cb:FOR_CONSTRUCTOR]-(rb)
WHERE @YB@ AND ($constructorId IS NULL OR k.constructorId = $constructorId)
RETURN a, ba, ra, fa, r, fb, rb, bb, b LIMIT 8"""),
 "driver_circuit_record": G("""
MATCH (d:Driver {driverId: $driverId})<-[b:BY_DRIVER]-(res:Result)-[f:FOR_RACE]->(r:Race)
      -[ac:AT_CIRCUIT]->(c:Circuit {circuitId: $circuitId})
WHERE @YB@
RETURN d, b, res, f, r, ac, c LIMIT 12"""),
 "circuit_races": G("""
MATCH (c:Circuit {circuitId: $circuitId})<-[ac:AT_CIRCUIT]-(r:Race)
WHERE @YB@
RETURN c, ac, r LIMIT 15"""),
}