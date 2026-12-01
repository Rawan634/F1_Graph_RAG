#"""Chat view: conversation thread, two model answers side by side, 
# retrieval trace, clarifications, refusals."""
import streamlit as st

from ui import components as C

EXAMPLES = ["How many podiums did Leclerc get in 2022?", "Who won the 2019 German Grand Prix?",
            "Which drivers changed teams between 2020 and 2021?", "Predict Norris at the 2024 Miami Grand Prix"]


def _render_assistant(S, result, i, is_last):
    with st.chat_message("assistant"):
        kind = result["kind"]
        if kind == "answer":
            st.caption(f"Intent: `{result['intent']}` · {'follow-up' if result.get('how') == 'followup' else 'new question'}"
                       + (f" · resolved your choice: {result['resolved_from']}" if result.get("resolved_from") else ""))
            cols = st.columns(len(result["answers"]))
            for col, a in zip(cols, result["answers"]):
                with col:
                    C.answer_column(a)
            with st.expander("Retrieval trace (intent, entities, graph, Cypher, raw results)"):
                C.trace_view(result)
        elif kind == "empty":
            st.write(result["text"])
            if result["retrieval"] and result["retrieval"].get("scope"):
                st.caption(f"Scope: {result['retrieval']['scope']}")
            with st.expander("Retrieval trace"):
                C.trace_view(result)
        elif kind == "clarify":
            st.write(result["text"])
            if is_last and S.pending:
                names = [c["name"] for c in S.pending["candidates"]]
                for j, c in enumerate(S.pending["candidates"]):
                    label = f'{c["name"]} ({c["entries"]} race entries)'
                    if st.button(label, key=f"cand_{i}_{j}"):
                        st.session_state["queued_message"] = c["name"] if names.count(c["name"]) == 1 else str(j + 1)
                        st.rerun()
        elif kind == "prediction":
            st.write(result["text"])
            if st.button("Open the prediction view", key=f"openpred_{i}"):
                S.next_view = "Prediction"
                st.rerun()
        else:                                    # refuse / rephrase: no retrieval trace
            st.write(result["text"])


def render(S, pipeline, models, few_shot):
    st.title("🏎️ Formula 1 Graph-RAG assistant")
    st.caption("Facts come from the Neo4j knowledge graph and the saved podium model; the language models only phrase them.")
    if not S.history:
        st.markdown("**Try one of these:**")
        cols = st.columns(len(EXAMPLES))
        for k, (col, q) in enumerate(zip(cols, EXAMPLES)):
            if col.button(q, key=f"ex_{k}"):
                st.session_state["queued_message"] = q
                st.rerun()
    last = len(S.history) - 1
    for i, m in enumerate(S.history):
        if m["role"] == "user":
            with st.chat_message("user"):
                st.write(m["content"])
        else:
            _render_assistant(S, m["result"], i, i == last)

    msg = st.chat_input("Ask about F1 drivers, teams, races, qualifying, pit stops… or 'Predict Norris at the 2024 Miami Grand Prix'")
    msg = msg or st.session_state.pop("queued_message", None)
    if msg:
        S.history.append({"role": "user", "content": msg})
        with st.spinner("Classifying, querying the graph and asking the models…"):
            result = pipeline.process_turn(msg, S, models, few_shot)
        S.history.append({"role": "assistant", "result": result})
        if result["kind"] == "prediction":
            S.next_view = "Prediction"
        st.rerun()