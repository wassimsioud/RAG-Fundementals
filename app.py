import streamlit as st
from answer import ask, NOT_ENOUGH

st.set_page_config(page_title="Delivery Assistant", page_icon="📦")
st.title("📦 Delivery Assistant")
st.caption("Answers come only from the documents. Each question is independent.")

# The history lasts as long as the page stays open
if "history" not in st.session_state:
    st.session_state.history = []

with st.sidebar:
    k = st.slider("Passages to retrieve (Top-k)", 1, 10, 5)
    diagnostic = st.toggle("Show retrieved passages")
    if st.button("Clear history"):
        st.session_state.history = []


def show(item):
    st.chat_message("user").write(item["question"])
    with st.chat_message("assistant"):
        if item["answer"] == NOT_ENOUGH:
            st.warning(item["answer"])
        else:
            st.write(item["answer"])
            for source in item["sources"]:
                st.caption("📄 " + source)
        if diagnostic:
            with st.expander("Retrieved passages"):
                for i, p in enumerate(item["passages"], start=1):
                    st.markdown(f"**[{i}] {p['source']}, page {p['page']}** "
                                f"(score {p['score']:.3f})")
                    st.text(p["text"])


for item in st.session_state.history:
    show(item)

question = st.chat_input("Ask a question about deliveries")
if question:
    try:
        with st.spinner("Searching the documents..."):
            answer, sources, passages = ask(question, k)
    except Exception as error:
        st.error(f"Something went wrong: {error}")
    else:
        item = {"question": question, "answer": answer,
                "sources": sources, "passages": passages}
        st.session_state.history.append(item)
        show(item)