from common.db import run_query

FACTS = {
 "driver_circuit_before": ("""
MATCH (d:Driver {driverId: $driverId})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(c:Circuit {circuitId: $circuitId})
WHERE r.date < date($raceDate)
RETURN c.circuit_name AS circuit, count(DISTINCT r) AS starts,
       sum(CASE WHEN res.positionOrder = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN res.positionOrder <= 3 THEN 1 ELSE 0 END) AS podiums,
       avg(res.positionOrder) AS avg_finish""",
   "Driver's record at this circuit in earlier races only."),
 "driver_recent_form": ("""
MATCH (d:Driver {driverId: $driverId})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)
WHERE r.date < date($raceDate)
RETURN r.year AS year, r.name AS race, res.grid AS grid, res.positionOrder AS finish
ORDER BY r.date DESC LIMIT 5""",
   "The driver's last five races before this one."),
 "driver_season_before": ("""
MATCH (d:Driver {driverId: $driverId})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race {year: $raceYear})
WHERE r.date < date($raceDate)
RETURN count(DISTINCT r) AS races, sum(res.points) AS points,
       sum(CASE WHEN res.positionOrder = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN res.positionOrder <= 3 THEN 1 ELSE 0 END) AS podiums""",
   "The driver's season so far, before this race (Grand Prix results only, no sprints)."),
 "constructor_reliability_before": ("""
MATCH (k:Constructor {constructorId: $constructorId})<-[:FOR_CONSTRUCTOR]-(res:Result)-[:FOR_RACE]->(r:Race),
      (res)-[:HAS_STATUS]->(s:Status)
WHERE r.date < date($raceDate) AND r.year >= $raceYear - 1
WITH k, count(res) AS entries,
     sum(CASE WHEN s.status = 'Finished' OR s.status STARTS WITH '+' THEN 1 ELSE 0 END) AS classified,
     sum(CASE WHEN res.positionOrder <= 3 THEN 1 ELSE 0 END) AS podiums
RETURN k.constructor_name AS constructor, entries, classified, podiums,
       CASE WHEN entries = 0 THEN null ELSE toFloat(classified) / entries END AS reliability""",
   "The team's entries over this season and the previous one, earlier races only. Reliability = share with status Finished or '+N Laps'."),
}

def race_context(race_id, driver_id):
    r = run_query("""MATCH (r:Race {raceId: $r})-[:AT_CIRCUIT]->(c:Circuit)
                     RETURN c.circuitId AS circuitId, r.year AS raceYear, toString(r.date) AS raceDate, r.name AS raceName""",
                  {"r": race_id})
    if not r: return None
    ctx = r[0]
    k = run_query("""MATCH (res:Result)-[:FOR_RACE]->(r:Race {raceId: $r}), (res)-[:BY_DRIVER]->(d:Driver {driverId: $d}),
                           (res)-[:FOR_CONSTRUCTOR]->(k:Constructor)
                     RETURN k.constructorId AS constructorId LIMIT 1""", {"r": race_id, "d": driver_id})
    if not k:      # driver has no result in this race: use their latest team before the date
        k = run_query("""MATCH (d:Driver {driverId: $d})<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race),
                               (res)-[:FOR_CONSTRUCTOR]->(k:Constructor)
                         WHERE r.date < date($date) RETURN k.constructorId AS constructorId ORDER BY r.date DESC LIMIT 1""",
                      {"d": driver_id, "date": ctx["raceDate"]})
    ctx["constructorId"] = k[0]["constructorId"] if k else None
    ctx["driverId"] = driver_id
    return ctx

def pre_race_facts(race_id, driver_id):
    ctx = race_context(race_id, driver_id)
    if ctx is None: return []
    out = []
    for name, (cypher, scope) in FACTS.items():
        if name.startswith("constructor") and ctx["constructorId"] is None:
            continue
        params = {k: ctx[k] for k in ("driverId", "circuitId", "raceDate", "raceYear", "constructorId") if f"${k}" in cypher}
        rows = run_query(cypher, params)
        empty = (not rows) or all(v in (None, 0) for v in rows[0].values()) and len(rows) == 1
        out.append({"name": name, "cypher": cypher.strip(), "params": params, "rows": rows,
                    "empty": empty, "scope": scope + f" Only races before {ctx['raceDate']}."})
    return out