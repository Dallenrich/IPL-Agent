import json, re
from sql_agent import ask_llm, answer as sql_answer
from rag import answer_rag

ROUTER_PROMPT = """You are a router for an IPL cricket assistant with two tools.

SQL: a database of ball-by-ball and match data (2008-2026). Use for numbers: runs, wickets,
  strike rates, counts, rankings, win/loss counts, per-season or per-player statistics.
DOCS: Wikipedia text about the IPL: rules (Impact Player, super over, DLS), season summaries,
  who won a season/final (champions), franchise history, owners, general descriptions.
   NOTE: season champions ("who won the IPL in <year>") are answered from SQL (winner of the season's last match). Use DOCS only for narrative details about a final or season.
BOTH: the question needs a statistic AND text knowledge.
OUT_OF_SCOPE: anything not about the IPL / cricket.

Return ONLY JSON: {{"route": "SQL|DOCS|BOTH|OUT_OF_SCOPE", "docs_query": "<standalone version of the question mentioning IPL and the year/team, for searching documents>"}}

Question: {question}"""

ROUTES = {"SQL", "DOCS", "BOTH", "OUT_OF_SCOPE"}

def route(question):
    raw = ask_llm(ROUTER_PROMPT.format(question=question))
    raw = re.sub(r"```(?:json)?", "", raw).strip("` \n")
    try:
        d = json.loads(raw)
        r = str(d.get("route", "")).upper()
        if r not in ROUTES:
            raise ValueError(r)
        return r, d.get("docs_query") or question
    except Exception:
        return "BOTH", question          # parse fail na safe fallback

def ask_detailed(question):
    r, docs_q = route(question)
    out = {"route": r, "docs_query": docs_q, "sql": None, "df": None,
           "sources": [], "answer": None}

    if r == "OUT_OF_SCOPE":
        out["answer"] = "Naan IPL / cricket pathi mattum thaan answer panna mudiyum."
        return out

    sql_ans = docs_ans = None
    if r in ("SQL", "BOTH"):
        sql_ans, out["sql"], out["df"] = sql_answer(question)
    if r in ("DOCS", "BOTH"):
        docs_ans, hits = answer_rag(docs_q)
        out["sources"] = [(round(s, 3), h["id"]) for s, h in hits]

    if r == "SQL":
        out["answer"] = sql_ans
    elif r == "DOCS":
        out["answer"] = docs_ans
    else:
        out["answer"] = ask_llm(
            f"Question: {question}\n\n"
            f"Statistics answer (from database): {sql_ans}\n\n"
            f"Text answer (from documents): {docs_ans}\n\n"
            "Combine these into one short answer. Use only the information above. "
            "If one part says it could not find the answer, say so for that part."
        )
    return out

def ask(question):
    return ask_detailed(question)["answer"]

if __name__ == "__main__":
    while True:
        q = input("\nAsk (or 'exit'): ").strip()
        if q.lower() == "exit":
            break
        print("ANSWER:", ask(q))