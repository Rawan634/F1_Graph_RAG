#Streamlit entry point.  Run from the project root:   streamlit run app.py
import streamlit as st

st.set_page_config(page_title="F1 Graph-RAG assistant", page_icon="🏎️", layout="wide")

from llm.models import MODELS            # noqa: E402
from session.state import SessionState, get_state   # noqa: E402


@st.cache_resource(show_spinner="Loading the intent model and the podium model (first start takes a minute)…")
def warm_up():
    from pipeline import turn
    turn.real_deps()                      # imports every stage once (embedding model, Neo4j driver, podium model)
    return True


S = get_state()
if S.next_view:                           # set by the chat when a prediction is requested; must happen before the radio exists
    st.session_state["view"] = S.next_view
    S.next_view = None
warm_up()
from pipeline import turn as pipeline   # not cached on purpose: edits to pipeline/turn.py are picked up on the next rerun

from ui import chat_view, components, prediction_view   # noqa: E402

with st.sidebar:
    st.header("🏎️ F1 Graph-RAG")
    st.radio("View", ["Chat", "Prediction"], key="view")
    st.divider()
    names = list(MODELS.values())
    model_a = st.selectbox("Model A", names, index=0, key="model_a")
    model_b = st.selectbox("Model B", names, index=min(2, len(names) - 1), key="model_b")
    few_shot = st.toggle("Few-shot prompt", value=False, help="Adds worked example answers to the prompt.")
    models = [model_a] if model_a == model_b else [model_a, model_b]
    if model_a == model_b:
        st.caption("Same model selected twice: showing one column.")
    st.divider()
    components.entity_cache_panel(S)
    st.divider()
    if st.button("Clear conversation"):
        st.session_state["S"] = SessionState()
        st.rerun()
    st.caption("Every turn is logged to logs/turns.jsonl.")

if st.session_state.get("view", "Chat") == "Chat":
    chat_view.render(S, pipeline, models, few_shot)
else:
    prediction_view.render(S, models)