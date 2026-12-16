import os, re
import duckdb
from google import genai
from schema import get_schema_text
from google.genai import types
import time

MODEL = "gemini-3.5-flash-lite"   
DB = "data/ipl.duckdb"
MAX_RETRIES = 3

DOMAIN_NOTES = """
- Player names are in initials format: "V Kohli", "MS Dhoni", "DA Warner". If user gives a full name, convert it to this format; if unsure, use ILIKE '%Kohli%'.
- over is 0-indexed (0-19). Powerplay = over 0-5, death overs = over 15-19.
- For normal stats, always filter is_super_over = false.
- Balls faced by a batsman exclude wides: (extra_type IS NULL OR extra_type NOT LIKE '%wides%').
- season is a year string like '2023'.
- Team names changed over time (Delhi Daredevils -> Delhi Capitals, Royal Challengers Bangalore -> Royal Challengers Bengaluru). Use ILIKE for team names.
- Join deliveries to matches on match_id.
- For ranking questions (most/top/highest), always include the metric (runs, wickets, count) as a column next to the name.
- Bowler wickets: count only rows where is_wicket = true AND dismissal_kind NOT IN ('run out','retired hurt','retired out','obstructing the field'). Bowlers do not get credit for these.
- Batsman dismissals: use player_out (not batsman) to count how many times a batsman got out.
- For win/loss counts and percentages, use only matches with a result: winner IS NOT NULL (ties and no-result matches have winner NULL). Use that same filter in the denominator.
- Season champion (who won the IPL in a given year): the winner of the last match of that season, e.g. SELECT winner FROM matches WHERE season='2022' ORDER BY date DESC LIMIT 1.
- Century = one innings where a batsman's SUM(batsman_runs) in a single match_id and innings is >= 100. Group by match_id, innings, batsman first, then count those rows per batsman. Never count individual deliveries.
- Batting average = total runs / number of dismissals (rows where player_out = batsman). If dismissals are 0, return NULL and say the batsman was never dismissed in that filter instead of returning NaN.
"""

client = genai.Client()   # GEMINI_API_KEY env variable automatic ah edukkum
SCHEMA = get_schema_text(DB)

import time

import time

def ask_llm(prompt: str, retries: int = 4) -> str:
    for i in range(retries):
        try:
            resp = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0),
            )
            return resp.text.strip()
        except Exception as e:
            msg = str(e)
            transient = any(c in msg for c in ("503", "429", "500", "UNAVAILABLE"))
            if transient and i < retries - 1:
                wait = 2 ** (i + 1)
                print(f"  (API busy, retrying in {wait}s...)")
                time.sleep(wait)
            else:
                raise

def clean_sql(text: str) -> str:
    text = re.sub(r"```(?:sql)?", "", text).replace("```", "").strip()
    return text.rstrip(";")

def is_safe(sql: str) -> bool:
    s = sql.strip().lower()
    banned = ["insert", "update", "delete", "drop", "alter", "create", "attach", "copy"]
    return s.startswith(("select", "with")) and not any(re.search(rf"\b{w}\b", s) for w in banned)

def generate_sql(question, prev_sql=None, error=None):
    prompt = f"""You are an expert DuckDB SQL writer for an IPL cricket database.

{SCHEMA}

Domain notes:
{DOMAIN_NOTES}

Return ONLY one DuckDB SELECT query. No explanation, no markdown.
Question: {question}"""
    if error:
        prompt += f"\n\nYour previous SQL failed.\nSQL: {prev_sql}\nError: {error}\nFix it."
    return clean_sql(ask_llm(prompt))

def run_sql(sql):
    con = duckdb.connect(DB, read_only=True)
    return con.execute(sql).df()

def answer(question):
    sql, error = None, None
    for attempt in range(1, MAX_RETRIES + 1):
        sql = generate_sql(question, sql, error)
        print(f"[attempt {attempt}] SQL:\n{sql}\n")
        if not is_safe(sql):
            error = "Only SELECT queries are allowed."
            continue
        try:
            df = run_sql(sql)
            break
        except Exception as e:
            error = str(e)
            print(f"  -> error: {error}\n")
    else:
        return "Sorry, sariya SQL generate panna mudiyala.", sql, None

    preview = df.head(20).to_string(index=False)
    final = ask_llm(
        f"Question: {question}\nSQL result:\n{preview}\n\n"
        "Answer the question briefly using only this result."
        "If the question is subjective (who is better/best), compare only using the statistics shown,"
        "say it is based on IPL batting numbers only, and do not declare an overall winner."
    )
    return final, sql, df

if __name__ == "__main__":
    while True:
        q = input("\nAsk (or 'exit'): ").strip()
        if q.lower() == "exit":
            break
        ans, sql, df = answer(q)
        print("ANSWER:", ans)