#Subgraph display for graph-shaped answers: drawing, node table,
# edge table and relationship statements."""
import pandas as pd

COLORS = {"Result": "#f8bbd0", "Race": "#b9f6ca", "Driver": "#9fa8da", "Constructor": "#80deea", "Circuit": "#ffe0b2",
          "Season": "#d7ccc8", "Status": "#b2ebf2", "Qualifying": "#ffab91", "PitStop": "#e0e0ff"}
KEY_PROPS = {"Result": ("positionOrder", "grid", "points"), "Race": ("round", "date"), "Driver": ("nationality", "dob"),
             "Constructor": ("constructor_nationality",), "Circuit": ("circuit_loc", "circuit_country"),
             "Qualifying": ("position", "q3"), "PitStop": ("stop", "lap", "duration"), "Status": ("status",), "Season": ("year",)}


def short_id(node_id):
    return str(node_id).split(":")[-1]


def node_name(n):
    p, lab = n.get("props", {}), n["label"]
    if lab == "Driver":
        return f'{p.get("forename", "")} {p.get("surname", "")}'.strip() or "Driver"
    if lab == "Constructor":
        return p.get("constructor_name", "Constructor")
    if lab == "Circuit":
        return p.get("circuit_name", "Circuit")
    if lab == "Race":
        return f'{p.get("name", "Race")} {p.get("year", "")}'.strip()
    if lab == "Result":
        return f'Result (finish P{p.get("positionOrder", "?")})'
    if lab == "Qualifying":
        return f'Qualifying (P{p.get("position", "?")})'
    if lab == "PitStop":
        return f'Pit stop {p.get("stop", "?")}'
    if lab == "Season":
        return str(p.get("year", "Season"))
    return p.get("status", lab)


def _index(graph):
    return {n["id"]: n for n in graph["nodes"]}


def nodes_df(graph):
    rows = []
    for n in graph["nodes"]:
        props = n.get("props", {})
        keys = KEY_PROPS.get(n["label"]) or tuple(list(props)[:4])
        rows.append({"node": f'{n["label"]}#{short_id(n["id"])}', "label": n["label"], "name": node_name(n),
                     "key properties": ", ".join(f"{k}={props[k]}" for k in keys if k in props)})
    return pd.DataFrame(rows)


def edges_df(graph):
    idx = _index(graph)
    rows = []
    for e in graph["edges"]:
        a, b = idx.get(e["from"]), idx.get(e["to"])
        if a and b:
            rows.append({"from": f'{a["label"]}: {node_name(a)}', "relationship": e["type"], "to": f'{b["label"]}: {node_name(b)}'})
    return pd.DataFrame(rows)


def statements(graph):
    """(pattern statements with counts, instance statements). e.g. (Result)-[:BY_DRIVER]->(Driver)"""
    idx = _index(graph)
    patterns, instances = {}, []
    for e in graph["edges"]:
        a, b = idx.get(e["from"]), idx.get(e["to"])
        if not (a and b):
            continue
        key = f'({a["label"]})-[:{e["type"]}]->({b["label"]})'
        patterns[key] = patterns.get(key, 0) + 1
        instances.append(f'({a["label"]}#{short_id(a["id"])})-[:{e["type"]}]->({b["label"]}#{short_id(b["id"])})   '
                         f'i.e. {node_name(a)} -> {node_name(b)}')
    return [f"{k}   x{v}" for k, v in sorted(patterns.items())], instances


def _q(s):
    return str(s).replace("\\", "\\\\").replace('"', "'")


def dot_source(graph):
    idx = _index(graph)
    lines = ["digraph G {", "rankdir=LR;", 'node [shape=box, style="rounded,filled", fontsize=10, fontname="Helvetica"];',
             'edge [fontsize=8, fontname="Helvetica", color="#666666"];']
    for n in graph["nodes"]:
        lines.append(f'"{_q(n["id"])}" [label="{_q(n["label"])}\\n{_q(node_name(n))}", fillcolor="{COLORS.get(n["label"], "#eeeeee")}"];')
    for e in graph["edges"]:
        if e["from"] in idx and e["to"] in idx:
            lines.append(f'"{_q(e["from"])}" -> "{_q(e["to"])}" [label="{_q(e["type"])}"];')
    lines.append("}")
    return "\n".join(lines)


def render_graph(graph):
    import streamlit as st
    st.caption(f'{len(graph["nodes"])} nodes and {len(graph["edges"])} relationships retrieved for this answer.')
    t_draw, t_nodes, t_edges, t_stmt = st.tabs(["Drawing", "Node table", "Edge table", "Relationship statements"])
    with t_draw:
        st.graphviz_chart(dot_source(graph))
    with t_nodes:
        st.dataframe(nodes_df(graph), hide_index=True)
    with t_edges:
        st.dataframe(edges_df(graph), hide_index=True)
    with t_stmt:
        patterns, instances = statements(graph)
        st.markdown("**Relationship patterns**")
        st.code("\n".join(patterns) or "none", language="text")
        st.markdown("**Relationships in this subgraph**")
        st.code("\n".join(instances[:40]) + ("\n..." if len(instances) > 40 else ""), language="text")