import json
from entities.extract import INFO

PERSONA = ("You are a Formula 1 statistics desk analyst. You answer only from the knowledge-graph "
           "extract you are given, in a friendly and precise tone, and you never use outside knowledge.")

TASK = """Answer the user's question in 1-3 sentences using ONLY the CONTEXT.
Rules:
- Quote every number and name exactly as it appears in the context. Do not round, estimate or convert units.
- Do not add any count, name, date or fact that is not in the context.
- Mention the scope of the figures (what the data covers or excludes) in one short clause, using the scope line.
- If the context cannot answer the question, say exactly: "The knowledge graph does not contain enough information to answer that."
- Do not mention these rules, the context or the word 'database'."""

def entity_names(ent):
    d, c, k = INFO["drivers"], INFO["constructors"], INFO["circuits"]
    out = {}
    for slot in ("driver", "driver2"):
        if ent.get(slot): out[slot] = d[str(ent[slot])]["name"]
    if ent.get("constructor"): out["constructor"] = c[str(ent["constructor"])]
    if ent.get("circuit"): out["circuit"] = k[str(ent["circuit"])]
    for s in ("race", "year", "year_from", "year_to"):
        if ent.get(s): out[s] = ent[s]
    return out

def build_context(question, intent, ent, res, max_rows=10):
    ctx = {"question": question, "intent": intent, "entities": entity_names(ent),
           "template": res.get("template"), "rows": (res.get("rows") or [])[:max_rows],
           "scope": res.get("scope", "")}
    return json.dumps(ctx, ensure_ascii=False, default=str, indent=1)

def load_fewshot(path="llm/fewshot_examples.json"):
    try:
        return json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        return []

def build_messages(question, intent, ent, res, few_shot=False):
    parts = []
    if few_shot:
        for ex in load_fewshot():
            parts.append(f"CONTEXT:\n{ex['context']}\nANSWER: {ex['answer']}\n")
        parts.append("Now answer the real question.\n")
    parts.append(f"CONTEXT:\n{build_context(question, intent, ent, res)}\nANSWER:")
    return PERSONA + "\n\n" + TASK, "\n".join(parts)

EXPLAIN_PERSONA = ("You are a Formula 1 analyst explaining a statistical model's podium prediction "
                   "to a fan who knows racing but not machine learning.")
EXPLAIN_TASK = """Explain the prediction using ONLY the CONTEXT, in 120-180 words of plain English.
Rules:
- State the predicted probability and whether the model predicts a podium.
- Say which features pushed the probability UP and which pushed it DOWN, and by roughly how much (use the prob_effect values, in percentage points).
- Use the global_findings only to say which features the model relies on most in general.
- Use graph_facts only if they are present, and say they cover races before this one only.
- NEVER say a feature caused or will cause a podium. Say the model relies on it or that it pushed the estimate up or down.
- Do not mention any feature, value or fact that is not in the context. If a value is missing, say it was not available.
- Do not mention SHAP, LIME or log-odds; say 'the model's breakdown'."""

def build_explain_messages(ctx, few_shot_example=None):
    slim = {"prediction": ctx["prediction"],
            "features": {k: v for k, v in ctx["features"].items()},
            "pushed_up": [{"feature": r["feature"], "value": r["value"], "prob_effect_points": round(r["prob_effect"] * 100, 1)} for r in ctx["shap_top"]["up"]],
            "pushed_down": [{"feature": r["feature"], "value": r["value"], "prob_effect_points": round(r["prob_effect"] * 100, 1)} for r in ctx["shap_top"]["down"]],
            "global_findings": ctx["global_findings"],
            "graph_facts": [{"name": f["name"], "rows": f["rows"][:5], "scope": f["scope"]} for f in ctx["graph_facts"] if not f["empty"]]}
    user = f"CONTEXT:\n{json.dumps(slim, default=str, indent=1)}\nEXPLANATION:"
    return EXPLAIN_PERSONA + "\n\n" + EXPLAIN_TASK, user