def _fmt(v):
    return f"{v:g}" if isinstance(v, float) else str(v)

def fallback_from_rows(res, max_rows=5):
    rows = res.get("rows") or []
    if not rows:
        return "The knowledge graph has no data for that question."
    if res.get("template") == "season_drivers_list":
        drivers = [str(row["driver"]).strip() for row in rows if row.get("driver")]
        out = f"{len(drivers)} drivers with a Grand Prix result: " + ", ".join(drivers) + "."
        if res.get("scope"):
            out += f" Scope: {res['scope']}"
        return out
    lines = ["; ".join(f"{k.replace('_', ' ')}: {_fmt(v)}" for k, v in r.items() if v is not None) for r in rows[:max_rows]]
    out = "From the knowledge graph:\n- " + "\n- ".join(lines)
    if len(rows) > max_rows:
        out += f"\n(showing {max_rows} of {len(rows)} rows)"
    if res.get("scope"):
        out += f"\nScope: {res['scope']}"
    return out


def has_complete_season_driver_list(text, res):
    if res.get("template") != "season_drivers_list":
        return True
    rows = res.get("rows") or []
    drivers = [str(row.get("driver") or "").strip() for row in rows]
    answer = text.casefold()
    return bool(drivers) and all(driver and driver.casefold() in answer for driver in drivers)


def fallback_explanation(ctx):
    prediction = ctx["prediction"]
    probability = prediction["probability"]
    predicted_class = "podium" if prediction["podium"] else "not podium"
    lines = [f"The model predicted a {probability:.1%} podium probability, so it predicts {predicted_class}."]

    for direction, label in (("up", "pushed up"), ("down", "pushed down")):
        effects = ctx["shap_top"][direction][:3]
        if effects:
            details = []
            for effect in effects:
                points = effect["prob_effect"] * 100
                details.append(f"{effect['feature']} (roughly {points:+.1f} percentage points)")
            lines.append("The model's breakdown: " + label + " the estimate through " + ", ".join(details) + ".")

    graph_facts = [fact for fact in ctx["graph_facts"] if not fact["empty"]]
    if graph_facts:
        facts = []
        for fact in graph_facts:
            facts.append(f"{fact['name']}: {len(fact['rows'])} retrieved row(s)")
        lines.append("Supporting graph facts: " + "; ".join(facts) + ".")

    return " ".join(lines)