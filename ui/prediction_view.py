#"""Prediction view: pre-filled from the chat or entered manually, validated, scored, explained.
#Colour legend of the form:  gray = default value (not supplied) · blue = from your message · green = looked up from the data.
#"""
from html import escape

import pandas as pd
import streamlit as st

from llm.log import log_turn
from llm.models import MODELS
from prediction.form_rules import RULES, validate, rules_table
from prediction.model import META, MEDIAN
from prediction.service import run_prediction
from ui import components as C

GROUP_TITLES = {"grid": "Grid", "quali": "Qualifying", "drv": "Driver form", "con": "Team form",
                "stand": "Standings before the race", "ctx": "Context"}
TAGS = {"default": "gray default", "user": "from your message", "derived": "derived from your message",
        "data": "from data", "hint": "typical-value hint"}
SOURCE_COLORS = {
    "default": ("#64748b", "rgba(100, 116, 139, 0.12)"),
    "user": ("#1d4ed8", "rgba(59, 130, 246, 0.12)"),
    "derived": ("#1d4ed8", "rgba(59, 130, 246, 0.12)"),
    "data": ("#15803d", "rgba(34, 197, 94, 0.12)"),
    "hint": ("#64748b", "rgba(100, 116, 139, 0.12)"),
}


def _explain(ctx, model):
    from llm.answer import explain_prediction
    try:
        return explain_prediction(ctx, model, prompt_version="v2")
    except TypeError:                              # explain_prediction not patched with prompt_version yet
        return explain_prediction(ctx, model)


def _feature_input(f, form_id, value, source, manual=False):
    r = RULES[f]
    mode = "manual" if manual else "prefill"
    key = f"pv{form_id}_{mode}_{f}"
    unit = f" ({r['unit']})" if r["unit"] else ""
    label = f"{r['label']}{unit}"
    badge_source = "hint" if manual and source == "default" else source
    color, background = SOURCE_COLORS[badge_source]
    source_badge = (
        f'<span style="color:{color};background:{background};padding:2px 8px;'
        f'border-radius:999px;font-size:0.78rem;font-weight:600;white-space:nowrap">'
        f'{escape(TAGS[badge_source])}</span>'
    )
    need = "Required." if r["required"] else "Optional: tick 'n/a' if you do not know it."
    help_ = f"{r['help']} Valid range: {r['min']} to {r['max']}. {need}"
    typical = ("Yes" if round(value) == 1 else "No") if r["kind"] == "bool" else (
        str(int(round(value))) if r["kind"] == "int" else f"{float(value):.2f}"
    )
    c_in, c_na = st.columns([4, 1])
    with c_in:
        st.markdown(
            f'<div style="display:flex;align-items:center;justify-content:space-between;'
            f'gap:0.75rem;margin-bottom:0.35rem"><span style="font-weight:600">'
            f'{escape(label)}</span>{source_badge}</div>',
            unsafe_allow_html=True,
        )
        if r["kind"] == "bool":
            v = st.selectbox(
                label, [0, 1], index=None if manual else (1 if round(value) == 1 else 0),
                placeholder=f"Typical: {typical}" if manual else "Select a value",
                key=key, help=help_, label_visibility="collapsed",
                format_func=lambda x: "Yes" if x else "No",
            )
        elif r["kind"] == "int":
            v = st.number_input(
                label, value=None if manual else int(round(value)), step=1,
                placeholder=f"Typical: {typical}" if manual else None,
                key=key, help=help_, label_visibility="collapsed",
            )
        else:
            v = st.number_input(
                label, value=None if manual else float(value),
                step=0.05 if r["unit"] == "0-1" else 0.1, format="%.2f",
                placeholder=f"Typical: {typical}" if manual else None,
                key=key, help=help_, label_visibility="collapsed",
            )
    with c_na:
        na = st.checkbox("n/a", key=key + "_na", help="Value not available")
    return v, na


def _show_result(last):
    if last.get("errors"):
        st.error("No prediction was made, so no probability is shown. Please fix:")
        for msg in last["errors"].values():
            st.markdown(f"- {msg}")
        return
    ctx, expl, p = last["ctx"], last["expl"], last["ctx"]["prediction"]
    st.subheader(f"Result: {last['who']}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Podium probability", f"{p['probability'] * 100:.1f}%")
    c2.metric("Predicted class", "Podium" if p["podium"] else "Not podium")
    c3.metric("Decision threshold", f"{p['threshold'] * 100:.1f}%")
    act = ctx.get("actual")
    c4.metric("Actual finish", f"P{act['finish']}" if act else "not known")
    if act:
        race_year = last.get("race_year")
        if race_year is not None and race_year <= META["val_end_year"]:
            st.warning(
                f"This {race_year} race is in the model's training/validation period "
                f"(through {META['val_end_year']}); the actual result is shown for reference, "
                "not as an out-of-sample check."
            )
        ok = (act["finish"] <= 3) == p["podium"]
        (st.success if ok else st.warning)(
            f"The race is in the data: finished P{act['finish']} (started P{act['grid']}). "
            f"The model's class was {'correct' if ok else 'wrong'} for this race.")
    for w in last.get("warnings", []):
        st.warning(w)

    left, right = st.columns(2)
    with left:
        t_shap, t_lime = st.tabs(["SHAP plot", "LIME plot"])
        import matplotlib.pyplot as plt
        with t_shap:
            fig = C.shap_figure(ctx)
            st.pyplot(fig)
            plt.close(fig)
        with t_lime:
            fig = C.lime_figure(ctx)
            st.pyplot(fig)
            plt.close(fig)
    with right:
        st.markdown(f"**Explanation** ({expl['model']})")
        if expl.get("error"):
            st.error("API connection error")
        st.write(expl["text"])
        st.caption(f"{expl.get('latency', 0):.1f}s · {expl.get('input_tokens', 0)} in / {expl.get('output_tokens', 0)} out tokens")
        st.caption("Contributions show what the model relies on, not what causes a podium.")

    with st.expander("Pre-race facts from the knowledge graph (races before the race date only)"):
        facts = ctx.get("graph_facts") or []
        if not facts:
            st.caption("No facts: the race is not linked or not in the data.")
        for f in facts:
            st.markdown(f"**{f['name']}** — {f['scope']}")
            if f["empty"]:
                st.caption("no data")
            else:
                st.dataframe(pd.DataFrame(f["rows"]), hide_index=True)
            st.code(f["cypher"], language="cypher")
            st.json(f["params"])
    with st.expander("Feature values used"):
        rows = [{"feature": RULES[k]["label"], "value": v} for k, v in ctx["features"].items()]
        st.dataframe(pd.DataFrame(rows), hide_index=True)


def render(S, models):
    st.title("🔮 Podium prediction")
    pf = S.prefill
    if pf:
        race = f"the {pf['race_year']} {pf['race_name']}" if pf.get("race_name") and pf.get("race_year") else "no specific race"
        st.info(f"Pre-filled from the chat: **{pf['driver_name']}** at {race}. "
                "🟢 looked up from the data · 🔵 from your message · gray = typical default you can edit.")
        values, source = pf["values"], pf["source"]
    else:
        st.info("Manual entry. Fields start blank; the gray typical value is only a hint, not an input. "
                "Required fields must be filled; optional ones may be marked n/a.")
        values, source = MEDIAN, {f: "default" for f in MEDIAN}

    c_a, c_b = st.columns([3, 1])
    with c_a:
        names = list(MODELS.values())
        model = st.selectbox("Explanation model", names, index=names.index(models[0]) if models and models[0] in names else 0)
    with c_b:
        st.write("")
        if st.button("Start a new manual entry"):
            S.prefill, S.last_prediction = None, None
            S.prefill_id += 1
            st.rerun()

    inputs, na = {}, set()
    with st.form("pred_form"):
        tabs = st.tabs([GROUP_TITLES[g] for g in META["feature_groups"]])
        for tab, (g, feats) in zip(tabs, META["feature_groups"].items()):
            with tab:
                for f in feats:
                    v, is_na = _feature_input(
                        f, S.prefill_id, values[f], source.get(f, "default"), manual=not bool(pf)
                    )
                    inputs[f] = v
                    if is_na:
                        na.add(f)
        link = ""
        if not pf:
            link = st.text_input("Optional: link to a driver and race for graph facts and the actual result",
                                 placeholder="e.g. Lando Norris 2024 Miami Grand Prix")
        submitted = st.form_submit_button("Predict", type="primary")

    if submitted:
        input_values = {f: (None if f in na else inputs[f]) for f in inputs}
        feature_sources = source if pf else {
            f: "not_available" if f in na else "user" for f in inputs
        }
        check = validate(input_values, not_available=na, feature_sources=feature_sources)
        if not check["ok"]:
            S.last_prediction = {"errors": check["errors"], "warnings": check["warnings"]}
        else:
            driver_id = race_id = None
            race_year = None
            who = "manual features"
            if pf:
                driver_id, race_id = pf["driver_id"], pf["race_id"]
                race_year = int(pf["race_year"]) if pf.get("race_year") is not None else None
                who = f"{pf['driver_name']} ({pf['race_year']} {pf['race_name']})" if pf.get("race_name") else pf["driver_name"]
            elif link.strip():
                from entities.extract import extract_entities
                from prediction.lookup import find_race
                ent = extract_entities(link)
                r = ent.get("race") or {}
                found = find_race(r["name"], r.get("year") or ent.get("year")) if r.get("name") else None
                if ent.get("driver") and found:
                    driver_id, race_id, who = ent["driver"], found["raceId"], f"{link.strip()}"
                    race_year = int(found["date"][:4]) if found.get("date") else r.get("year")
            with st.spinner("Scoring the row, computing SHAP and LIME, asking the language model…"):
                ctx = run_prediction(
                    check["clean"], race_id, driver_id, feature_sources=feature_sources
                )
                expl = _explain(ctx, model)
            log_turn(f"Predict {who}", "podium_prediction", {"features": check["clean"], "driver": driver_id, "race_id": race_id},
                     {"template": "podium_model", "cypher": None, "params": None,
                      "rows": [{**ctx["prediction"]}] + [{"fact": f["name"], "rows": f["rows"]} for f in ctx["graph_facts"]]}, expl)
            S.last_prediction = {
                "ctx": ctx, "expl": expl, "warnings": check["warnings"], "who": who,
                "race_year": race_year,
            }

    if S.last_prediction:
        _show_result(S.last_prediction)
    with st.expander("Valid ranges and how they were chosen"):
        st.dataframe(rules_table()[["feature", "label", "kind", "unit", "min", "max", "required", "justification"]],
                     hide_index=True)