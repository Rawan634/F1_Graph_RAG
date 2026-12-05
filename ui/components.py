#Shared UI pieces: entity-cache panel, answer column, 
# retrieval trace, SHAP/LIME figures."""
import pandas as pd
import streamlit as st

from session.state import describe_entities
from ui import graph_view


def _info():
    from entities.extract import INFO
    return INFO


def readable(ent):
    return describe_entities(ent or {}, _info())


def entity_cache_panel(S):
    """The cache is shown so that a follow-up such as 'And in 2020?' is visibly using the previous driver or team."""
    st.subheader("Entity cache")
    items = readable(S.cache)
    slot_for = {"Driver": "driver", "Driver 2": "driver2", "Team": "constructor", "Circuit": "circuit",
                "Race": "race", "Season": "year", "Seasons": "years"}
    if not items:
        st.caption("Empty. Ask a question and the identified driver, team, circuit, race and season appear here.")
    for label, text in items.items():
        changed = slot_for.get(label) in (S.last_changed or [])
        st.markdown(f"{'🔄 ' if changed else ''}**{label}:** {text}")
    st.caption(f"Cached intent: `{S.intent or 'none'}`")
    if S.last_changed:
        st.caption("🔄 = replaced by your last message; everything else was reused from the cache.")
    if S.pending:
        st.warning("Waiting for you to pick a driver (see the chat).")


def answer_column(a):
    st.markdown(f"**{a['model']}**")
    if a.get("error"):
        st.error("API connection error")            # the only error text shown; the facts follow below
    st.write(a["text"])
    if a.get("answer_source") == "knowledge_graph":
        st.caption("Complete list composed from the retrieved knowledge-graph rows.")
    st.caption(f"{a.get('latency', 0):.1f}s · {a.get('input_tokens', 0)} in / {a.get('output_tokens', 0)} out tokens")


def trace_view(result):
    """Retrieval trace for an in-domain answer: intent, entities, graph or value, Cypher + parameters, raw results."""
    r = result["retrieval"]
    how = {"classified": "classified from the message", "followup": "kept from the previous question (follow-up)"}.get(result.get("how"), result.get("how"))
    st.markdown(f"**Detected intent:** `{result['intent']}` ({how})")
    st.markdown(f"**Template:** `{r.get('template')}`")
    ents = readable(result.get("entities"))
    st.markdown("**Extracted entities:** " + (", ".join(f"{k}: {v}" for k, v in ents.items()) or "none"))
    if r.get("scope"):
        st.caption(f"Scope of the figures: {r['scope']}")
    graph = r.get("graph")
    if graph and graph.get("nodes"):
        st.markdown("**Retrieved subgraph**")
        graph_view.render_graph(graph)
    elif r.get("rows"):
        st.markdown("**Result** (a value, not a graph)")
    st.markdown("**Cypher query**")
    st.code(r.get("cypher", ""), language="cypher")
    st.markdown("**Parameters**")
    st.json(r.get("params", {}))
    st.markdown("**Raw results**")
    if r.get("rows"):
        st.dataframe(pd.DataFrame(r["rows"]), hide_index=True)
    else:
        st.caption("No rows returned.")


def _fmt(v):
    return "n/a" if v is None else (f"{v:g}" if isinstance(v, (int, float)) else str(v))


def shap_figure(ctx, top=10):
    import matplotlib.pyplot as plt
    from prediction.form_rules import RULES
    rows = ctx["shap_all"][:top][::-1]
    labels = [f"{RULES[r['feature']]['label']} = {_fmt(r['value'])}" for r in rows]
    vals = [r["shap"] for r in rows]
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    ax.barh(labels, vals, color=["#2e7d32" if v > 0 else "#c62828" for v in vals])
    ax.axvline(0, color="#555555", lw=0.8)
    ax.set_xlabel("Contribution to the podium estimate (log-odds). Green = up, red = down")
    ax.set_title("SHAP: what the model's estimate relies on for this row", fontsize=10)
    fig.tight_layout()
    return fig


def lime_figure(ctx):
    import matplotlib.pyplot as plt
    from prediction.form_rules import RULES
    items = ctx["lime"][::-1]
    names = sorted(RULES, key=len, reverse=True)

    def pretty(cond):
        for f in names:
            cond = cond.replace(f, RULES[f]["label"])
        return cond
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    ax.barh([pretty(i["condition"]) for i in items], [i["effect"] for i in items],
            color=["#2e7d32" if i["effect"] > 0 else "#c62828" for i in items])
    ax.axvline(0, color="#555555", lw=0.8)
    ax.set_xlabel("Local effect on the podium probability. Green = up, red = down")
    ax.set_title("LIME: local explanation for this row", fontsize=10)
    fig.tight_layout()
    return fig