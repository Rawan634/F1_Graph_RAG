import pandas as pd
from prediction.model import predict_row, EXPORT, THRESHOLD
from prediction.explain import shap_local, top_effects, lime_local
from prediction.lookup import actual_finish
from prediction.graph_facts import pre_race_facts

def _global_findings(n=5):
    g = pd.read_csv(EXPORT / "shap_global.csv").head(n)
    return [{"feature": r.feature, "mean_abs_shap": round(float(r.mean_abs_shap), 3)} for r in g.itertuples()]

def _descriptions():
    try:
        d = pd.read_csv(EXPORT / "feature_descriptions.csv", index_col=0)
        return d.iloc[:, 0].to_dict()
    except Exception:
        return {}

def run_prediction(values, race_id=None, driver_id=None, feature_sources=None):
    """Score validated features and preserve their sources for explanation grounding."""
    pred = predict_row(values)
    shap = shap_local(values)
    ctx = {"prediction": pred,
           "features": values,
           "feature_sources": feature_sources or {},
           "shap_top": top_effects(shap, 3),
           "shap_all": shap["rows"],
           "lime": lime_local(values),
           "global_findings": _global_findings(),
           "feature_descriptions": _descriptions(),
           "graph_facts": [],
           "actual": None,
           "notes": ["Contributions show what the model relies on, not what causes a podium.",
                     "SHAP values are in log-odds; 'prob_effect' is a rough probability-point equivalent."]}
    if race_id and driver_id:
        ctx["graph_facts"] = pre_race_facts(race_id, driver_id)
        ctx["actual"] = actual_finish(race_id, driver_id)      # None when the race is not in the data
    return ctx

def fallback_explanation(ctx):
    """Plain reading of the numbers, used when the LLM call fails. No invented facts."""
    p = ctx["prediction"]
    verdict = "a podium" if p["podium"] else "no podium"
    txt = [f"The model gives a {p['probability']*100:.0f}% chance of a podium, so it predicts {verdict} "
           f"(decision threshold {p['threshold']*100:.0f}%)."]
    up, down = ctx["shap_top"]["up"], ctx["shap_top"]["down"]
    if up:   txt.append("Pushing the probability up: " + "; ".join(f"{r['feature']} = {r['value']:g} (about {r['prob_effect']*100:+.0f} points)" for r in up) + ".")
    if down: txt.append("Pushing it down: " + "; ".join(f"{r['feature']} = {r['value']:g} (about {r['prob_effect']*100:+.0f} points)" for r in down if r["value"] is not None) + ".")
    txt.append("These show what the model relies on, not what causes a podium.")
    return " ".join(txt)