import streamlit as st
from router import ask_detailed

st.set_page_config(page_title="IPL Copilot", layout="wide")
st.title("IPL Copilot")
st.caption("Natural-language analytics over structured data (DuckDB SQL) "
           "and unstructured data (Wikipedia RAG), with a router in front.")

EXAMPLES = [
    "Who scored the most runs in 2023?",
    "Who won the IPL in 2019?",
    "What is the Impact Player rule?",
    "How many wickets has Bumrah taken in death overs?",
    "Who won IPL 2023 and who scored the most runs that season?",
    "What is the capital of France?",
]

if "history" not in st.session_state:
    st.session_state.history = []

with st.sidebar:
    st.header("Try these")
    for ex in EXAMPLES:
        if st.button(ex, use_container_width=True):
            st.session_state.queued = ex
            st.rerun()
    st.divider()
    st.caption("Route meanings: SQL = numbers from the database, DOCS = text knowledge, "
               "BOTH = combined, OUT_OF_SCOPE = not about IPL.")
    if st.button("Clear chat"):
        st.session_state.history = []
        st.rerun()

def render_assistant(res):
    st.markdown(f"Route: `{res['route']}`")
    st.write(res["answer"])
    if res["sql"]:
        with st.expander("SQL used"):
            st.code(res["sql"], language="sql")
    if res["df"] is not None:
        with st.expander("Result table"):
            st.dataframe(res["df"].head(50), use_container_width=True)
    if res["sources"]:
        with st.expander("Document sources"):
            st.caption(f"Search query: {res['docs_query']}")
            for score, cid in res["sources"]:
                st.write(f"{score}  {cid}")

for item in st.session_state.history:
    with st.chat_message("user"):
        st.write(item["q"])
    with st.chat_message("assistant"):
        render_assistant(item["res"])

q = st.chat_input("Ask about IPL...")
if "queued" in st.session_state:
    q = st.session_state.pop("queued")

if q:
    with st.chat_message("user"):
        st.write(q)
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                res = ask_detailed(q)
            except Exception as e:
                res = {"route": "ERROR", "answer": f"Something failed: {e}",
                       "sql": None, "df": None, "sources": [], "docs_query": ""}
        render_assistant(res)
    st.session_state.history.append({"q": q, "res": res})