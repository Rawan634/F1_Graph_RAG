# Put in llm/explain_prompts_v2.py
try:
    from prediction.form_rules import RULES
except Exception:
    RULES = {}

EXPLAIN_PERSONA_V2 = ("You are a Formula 1 analyst explaining a statistical model's podium prediction to a fan "
                      "who knows racing but not machine learning.")

EXPLAIN_TASK_V2 = """Write a plain-English explanation of 110-170 words.
Rules:
1. Start with the predicted probability and whether the model predicts a podium.
2. Name EVERY feature listed under "PUSHED THE ESTIMATE UP" and "PUSHED THE ESTIMATE DOWN", using the exact wording given (for example "Grid position"), and say roughly how many percentage points each moved the estimate.
3. Say which features the model relies on most in general, using the global list.
4. If "FACTS FROM EARLIER RACES" are listed, mention the most relevant ones and say they come from races before this one. If none are listed, do not mention any facts.
5. The model is a statistical predictor: say a feature "pushed the estimate up/down" or that the model "relies on" it. Never say a feature causes, guarantees or leads to a podium.
6. Do not invent any feature, number, driver fact or race fact. If a value is "not available", say so.
7. Values marked as typical placeholders are not observed facts about the driver, team, or race. If you mention one, explicitly say the model used a typical training-median value because the actual value was unavailable or not supplied.
8. No underscores, no technical terms (no SHAP, LIME, log-odds). Write complete sentences and finish your last sentence."""

def _label(f): return RULES.get(f, {}).get("label", f.replace("_", " "))

def _fmt(f, v):
    if v is None: return "not available"
    r = RULES.get(f, {}); kind, unit = r.get("kind"), r.get("unit", "")
    if kind == "bool": return "yes" if v >= 0.5 else "no"
    if unit == "0-1": return f"{v * 100:.0f}%"
    if unit == "%": return f"{v:.1f}%"
    return str(int(round(v))) if (kind == "int" or float(v).is_integer()) else f"{v:.1f}"

def _effects(rows, feature_sources):
    lines = []
    for row in rows:
        feature = row["feature"]
        placeholder = (
            " [typical placeholder; not an observed driver or race fact]"
            if feature_sources.get(feature) == "default" else ""
        )
        lines.append(
            f"- {_label(feature)} = {_fmt(feature, row['value'])}{placeholder} "
            f"(about {row['prob_effect'] * 100:+.1f} percentage points)"
        )
    return "\n".join(lines) or "- none"

def fact_sentence(f):
    if f.get("empty") or not f.get("rows"): return None
    rows, r, n = f["rows"], f["rows"][0], f["name"]
    g = lambda k: r.get(k)
    if n == "driver_circuit_before" and g("starts"):
        avg = f", average finish {g('avg_finish'):.1f}" if g("avg_finish") is not None else ""
        return f"At this circuit in earlier races: {g('starts')} starts, {g('wins')} wins, {g('podiums')} podiums{avg}."
    if n == "driver_season_before" and g("races"):
        return f"Earlier this season: {g('races')} races, {g('points'):g} points, {g('wins')} wins, {g('podiums')} podiums."
    if n == "driver_recent_form":
        return "Latest earlier races (most recent first): " + "; ".join(f"{x['race']} {x['year']}: started {x['grid']}, finished {x['finish']}" for x in rows) + "."
    if n == "constructor_reliability_before" and g("entries"):
        return (f"The team over this and the previous season (earlier races only): {g('entries')} entries, "
                f"{g('classified')} classified finishes ({g('reliability') * 100:.0f}%), {g('podiums')} podiums.")
    return None

def build_explain_context(ctx):
    p = ctx["prediction"]
    verdict = "predicts a podium" if p["podium"] else "does not predict a podium"
    facts = [s for s in (fact_sentence(f) for f in ctx.get("graph_facts", [])) if s]
    glob = ", ".join(_label(g["feature"]) for g in ctx.get("global_findings", [])[:5])
    scope = next((f["scope"] for f in ctx.get("graph_facts", []) if f.get("scope")), "")
    feature_sources = ctx.get("feature_sources", {})
    defaulted = [
        f"- {_label(f)} = {_fmt(f, ctx.get('features', {}).get(f))}"
        for f, source in feature_sources.items() if source == "default"
    ]
    return (f"PREDICTION: probability of a podium {p['probability'] * 100:.1f}%; decision threshold {p['threshold'] * 100:.1f}%; "
            f"the model {verdict}.\n"
            f"PUSHED THE ESTIMATE UP (largest first):\n{_effects(ctx['shap_top']['up'], feature_sources)}\n"
            f"PUSHED THE ESTIMATE DOWN (largest first):\n{_effects(ctx['shap_top']['down'], feature_sources)}\n"
            f"FEATURES THE MODEL RELIES ON MOST IN GENERAL: {glob}\n"
            "TYPICAL PLACEHOLDERS (training medians; not observed driver or race facts):\n"
            + ("\n".join(defaulted) if defaulted else "- none") + "\n"
            f"FACTS FROM EARLIER RACES (before this race only):\n" + ("\n".join(f"- {s}" for s in facts) if facts else "- none available") +
            (f"\nSCOPE: {scope}" if scope else ""))

def build_explain_messages_v2(ctx):
    return EXPLAIN_PERSONA_V2 + "\n\n" + EXPLAIN_TASK_V2, f"CONTEXT:\n{build_explain_context(ctx)}\nEXPLANATION:"