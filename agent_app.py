"""Web interface of the Agentic RAG. Run with: streamlit run agent_app.py"""
import uuid

import streamlit as st

from agentic.graph import stream

ICONS = {"guard": "🛡️", "orchestrator": "🧭", "documents": "📄", "sql": "🗄️", "web": "🌐", "reflection": "🔍"}
EXAMPLES = [
    "How long do I have to make a claim with DHL?",
    "Which customer filed the most claims?",
    "TRK-1002 arrived damaged. What is the maximum compensation under DHL's terms, in euros at today's SDR rate?",
]

st.set_page_config(page_title="Agentic Delivery Assistant", page_icon="📦")
st.title("📦 Agentic Delivery Assistant")
st.caption("An orchestrator and three agents: documents, SQL database and web.")

if "turns" not in st.session_state:
    st.session_state.turns = []
    st.session_state.thread = uuid.uuid4().hex

with st.sidebar:
    show_trace = st.toggle("Show the trace", value=True)
    if st.button("New conversation"):
        st.session_state.turns = []
        st.session_state.thread = uuid.uuid4().hex
    st.subheader("Examples")
    example = next((e for e in EXAMPLES if st.button(e)), None)


def safe(text):
    return text.replace("$", "\\$")  # otherwise Streamlit reads $...$ as a formula


def show(result):
    if result["status"] == "answered":
        st.markdown(safe(result["answer"]))
    elif result["status"] == "error":
        st.error(result["answer"])
    else:
        st.warning(result["answer"])
    if result["warning"]:
        st.warning("⚠️ " + result["warning"])
    for s in result["sources"]:
        icon = ICONS[{"D": "documents", "S": "sql", "W": "web"}[s["id"][0]]]
        with st.expander(f"{icon} [{s['id']}] {s['label']}"):
            st.text(s["text"])
    if show_trace:
        with st.expander("🧾 Trace of the agents"):
            for t in result["trace"]:
                tokens = t.get("tokens_in", 0) + t.get("tokens_out", 0)
                st.markdown(f"{ICONS[t['agent']]} **{t['agent']}**: {t['action']}"
                            + (f" ({t['model']}, {tokens} tokens)" if tokens else ""))
                st.text(t["detail"][:1500])
        st.caption(f"{result['seconds']} s (+ {result['waited']} s waiting for Groq limits), "
                   f"{result['llm_calls']} LLM calls, {result['tokens_in']} + {result['tokens_out']} tokens")


for turn in st.session_state.turns:
    st.chat_message("user").write(turn["question"])
    with st.chat_message("assistant"):
        show(turn)

question = st.chat_input("Ask a question about deliveries") or example
if question:
    st.chat_message("user").write(question)
    with st.chat_message("assistant"):
        try:
            with st.status("Working...") as status:
                for item in stream(question, st.session_state.thread):
                    if "result" in item:
                        result = item["result"]
                    else:
                        st.write(f"{ICONS[item['agent']]} {item['agent']}: {item['action']}")
                status.update(label="Done", state="complete")
        except Exception as error:
            st.error(f"Something went wrong: {error}")
        else:
            show(result)
            st.session_state.turns.append(result)
