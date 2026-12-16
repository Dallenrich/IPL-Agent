# IPL-Agent

Ask questions about the IPL in plain English. A router decides whether to answer from
a SQL database (stats), from documents (rules, history), or both. IPL is the demo
domain; the architecture is domain-agnostic.

![Demo](docs/demo_sql.png)

## How it works

question -> router -> SQL agent (text-to-SQL, retries on error) -> DuckDB
                   -> RAG (Wikipedia chunks, Gemini embeddings, cosine search)
                   -> combined answer (SQL and sources shown in the UI)

- Structured data: Cricsheet ball-by-ball data, 1,243 matches, 295,732 deliveries, in DuckDB
- Unstructured data: Wikipedia pages on IPL seasons, rules and franchises
- LLM: Gemini (free tier). Vector search: numpy cosine similarity, no vector DB
- UI: Streamlit, shows the route, the SQL used and the document sources

## Results

| Component | Eval set | Result |
|---|---|---|
| SQL agent | <N> questions, 3 runs | <xx>% execution accuracy |
| SQL agent, held-out | 5 questions, 5 runs | 88% |
| RAG retrieval | 12 questions | hit@1 92%, hit@4 100% |
| Router | 16 questions | 94% |

The eval sets are small, so treat these as indicative. The held-out score is the
honest one, because the domain rules were tuned against the main set.

## What I learned

- Several early failures were bugs in my evaluator (rounding, gold SQL design), not in the agent.
- LLM output varies between runs, so I report several runs instead of one score.
- A rules prompt for domain facts the LLM does not know (run-outs are not bowler wickets,
  what counts as a century) helped more than anything else.
- Router design matters. Season champions come from SQL (winner of the season's last
  match), which works for every season, unlike Wikipedia pages indexed for only a few.

## Limitations

- The same question phrased differently can produce different SQL.
- List-type answers are not covered by the execution-accuracy check.
- No end-to-end evaluation of final answers yet.
- By design it answers only from the provided data and refuses unrelated questions.

## Run it

    pip install -r requirements.txt
    set GEMINI_API_KEY=your_key
    py src/db.py            # build DuckDB (download Cricsheet IPL YAML files first, set SRC in db.py)
    py src/rag.py build     # fetch Wikipedia pages, chunk, embed
    py -m streamlit run src/app.py

## Data credits

Cricsheet (cricsheet.org) for ball-by-ball data, Wikipedia (CC BY-SA) for text.