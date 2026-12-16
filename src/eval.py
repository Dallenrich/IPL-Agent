import time, duckdb
from sql_agent import answer

DB = "data/ipl.duckdb"

EVAL = [
    # ---------- EASY ----------
    {"q": "Who scored the most runs in 2023?",
     "gold": """SELECT d.batsman FROM deliveries d
                JOIN matches m USING(match_id)
                WHERE m.season='2023' AND NOT d.is_super_over
                GROUP BY 1 ORDER BY SUM(d.batsman_runs) DESC LIMIT 1"""},
    {"q": "Virat Kohli total runs in IPL?",
     "gold": "SELECT SUM(batsman_runs) FROM deliveries WHERE batsman='V Kohli' AND NOT is_super_over"},
    {"q": "Which team won the most matches in 2020?",
     "gold": """SELECT winner FROM matches
                WHERE season='2020' AND winner IS NOT NULL
                GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1"""},
    {"q": "Highest team total in a single innings?",
     "gold": """SELECT SUM(total_runs) FROM deliveries WHERE NOT is_super_over
                GROUP BY match_id, innings ORDER BY 1 DESC LIMIT 1"""},
    {"q": "Who has hit the most sixes in IPL history?",
     "gold": """SELECT batsman FROM deliveries
                WHERE batsman_runs=6 AND NOT is_super_over
                GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1"""},
    {"q": "What is Virat Kohli's strike rate in the powerplay?",
     "gold": """SELECT 100.0*SUM(batsman_runs)/COUNT(*) FROM deliveries
                WHERE batsman='V Kohli' AND over<=5 AND NOT is_super_over
                AND (extra_type IS NULL OR extra_type NOT LIKE '%wides%')"""},
    {"q": "What percentage of matches were won by the toss winner?",
     "gold": """SELECT 100.0*SUM(CASE WHEN toss_winner=winner THEN 1 ELSE 0 END)/COUNT(*)
                FROM matches WHERE winner IS NOT NULL"""},

    # ---------- HARD ----------
    {"q": "How many wickets has Bumrah taken in death overs (15-19)?",
     "gold": """SELECT COUNT(*) FROM deliveries
                WHERE bowler='JJ Bumrah' AND over>=15 AND NOT is_super_over
                AND is_wicket
                AND dismissal_kind NOT IN ('run out','retired hurt','retired out','obstructing the field')"""},
    {"q": "Total matches won by Delhi Capitals including when they were Delhi Daredevils?",
     "gold": """SELECT COUNT(*) FROM matches
                WHERE winner IN ('Delhi Capitals','Delhi Daredevils')"""},
    {"q": "How many matches did Mumbai Indians win while chasing in 2019?",
     "gold": """SELECT COUNT(*) FROM matches
                WHERE season='2019' AND winner='Mumbai Indians'
                AND win_by_wickets IS NOT NULL"""},
    {"q": "Who has hit the most fours in powerplay overs?",
     "gold": """SELECT batsman FROM deliveries
                WHERE batsman_runs=4 AND over<=5 AND NOT is_super_over
                GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1"""},
    {"q": "How many matches ended in a tie or no result?",
     "gold": "SELECT COUNT(*) FROM matches WHERE result IS NOT NULL"},
    {"q": "Which venue has hosted the most IPL matches?",
     "gold": "SELECT venue FROM matches GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1"},
    {"q": "Who took the most wickets in 2022?",
     "gold": """SELECT d.bowler FROM deliveries d JOIN matches m USING(match_id)
                WHERE m.season='2022' AND d.is_wicket AND NOT d.is_super_over
                AND d.dismissal_kind NOT IN ('run out','retired hurt','retired out','obstructing the field')
                GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1"""},
    {"q": "Who has won the most player of the match awards?",
     "gold": """SELECT player_of_match FROM matches
                WHERE player_of_match IS NOT NULL
                GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1"""},            
]

HELDOUT = [
    {"q": "Who took the most wickets in the powerplay in 2021?",
     "gold": """SELECT d.bowler FROM deliveries d JOIN matches m USING(match_id)
                WHERE m.season='2021' AND d.over<=5 AND d.is_wicket AND NOT d.is_super_over
                AND d.dismissal_kind NOT IN ('run out','retired hurt','retired out','obstructing the field')
                GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1"""},
    {"q": "How many times has MS Dhoni been dismissed in IPL?",
     "gold": "SELECT COUNT(*) FROM deliveries WHERE player_out='MS Dhoni' AND NOT is_super_over"},
    {"q": "What percentage of matches did Chennai Super Kings win?",
     "gold": """SELECT 100.0*SUM(CASE WHEN winner='Chennai Super Kings' THEN 1 ELSE 0 END)/COUNT(*)
                FROM matches
                WHERE (team1='Chennai Super Kings' OR team2='Chennai Super Kings') AND winner IS NOT NULL"""},
    {"q": "Which batsman has the most runs in death overs?",
     "gold": """SELECT batsman FROM deliveries
                WHERE over>=15 AND NOT is_super_over
                GROUP BY 1 ORDER BY SUM(batsman_runs) DESC LIMIT 1"""},
    {"q": "How many matches were played in 2024?",
     "gold": "SELECT COUNT(*) FROM matches WHERE season='2024'"},
]

def is_close(a, b):
    try:
        a, b = float(a), float(b)
        return abs(a - b) <= max(0.1, 0.001 * abs(b))
    except (TypeError, ValueError):
        return str(a).strip().lower() == str(b).strip().lower()

def matches_gold(gold_df, agent_df):
    if agent_df is None or agent_df.empty:
        return False
    gold_vals = gold_df.iloc[0].tolist()
    agent_vals = agent_df.iloc[0].tolist()
    # gold values ellam agent row la irukkanum; extra columns ok
    return all(any(is_close(a, g) for a in agent_vals) for g in gold_vals)

def main():
    con = duckdb.connect(DB, read_only=True)
    passed, errors = 0, 0

    for i, item in enumerate(HELDOUT, 1):
        gold_df = con.execute(item["gold"]).df()
        try:
            _, sql, agent_df = answer(item["q"])
            ok = matches_gold(gold_df, agent_df)
        except Exception as e:
            print(f"\n#{i} ERROR (not counted): {item['q']}\n  {e}")
            errors += 1
            time.sleep(5)
            continue

        passed += ok
        print(f"\n#{i} {'PASS' if ok else 'FAIL'}: {item['q']}")
        if not ok:
            print("  gold :", gold_df.iloc[0].tolist())
            print("  agent SQL:", sql)
            with open("eval_failures.log", "a", encoding="utf-8") as f:
                f.write(f"Q: {item['q']}\nGOLD: {gold_df.iloc[0].tolist()}\nSQL: {sql}\n---\n")
        time.sleep(5)   # free tier rate limit ku

    # for loop mudinja apram (indent paarunga: 'for' oda same level)
    total = len(HELDOUT) - errors
    print(f"\nExecution accuracy: {passed}/{total} = {100*passed/total:.0f}%  ({errors} API errors)")

if __name__ == "__main__":
    main()