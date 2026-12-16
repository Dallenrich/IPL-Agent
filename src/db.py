import yaml, glob, os
import pandas as pd
import duckdb
from tqdm import tqdm

SRC = r"C:\Users\DELL\Downloads\ipl_male"   # unga path
OUT = "data/ipl.duckdb"

def parse_file(path):
    match_id = int(os.path.splitext(os.path.basename(path))[0])
    with open(path, "r", encoding="utf-8") as f:
        d = yaml.load(f, Loader=yaml.CSafeLoader)  # CSafeLoader = fast

    info = d["info"]
    match = {
        "match_id": match_id,
        "date": str(info["dates"][0]),
        "season": str(info["dates"][0])[:4],
        "city": info.get("city"),
        "venue": info.get("venue"),
        "team1": info["teams"][0],
        "team2": info["teams"][1],
        "toss_winner": info.get("toss", {}).get("winner"),
        "toss_decision": info.get("toss", {}).get("decision"),
        "winner": info.get("outcome", {}).get("winner"),
        "result": info.get("outcome", {}).get("result"),   # tie / no result
        "win_by_runs": info.get("outcome", {}).get("by", {}).get("runs"),
        "win_by_wickets": info.get("outcome", {}).get("by", {}).get("wickets"),
        "player_of_match": (info.get("player_of_match") or [None])[0],
    }

    balls = []
    for inn_no, inn in enumerate(d["innings"], start=1):
        inn_name, inn_data = next(iter(inn.items()))
        is_super = "super" in inn_name.lower()
        for delivery in inn_data["deliveries"]:
            key, b = next(iter(delivery.items()))
            over, ball = str(key).split(".")
            runs = b["runs"]
            extras = b.get("extras", {})
            w = b.get("wicket") or b.get("wickets", [{}])
            if isinstance(w, list):
                w = w[0] if w else {}
            balls.append({
                "match_id": match_id,
                "innings": inn_no,
                "is_super_over": is_super,
                "batting_team": inn_data["team"],
                "over": int(over),
                "ball": int(ball),
                "batsman": b["batsman"],
                "bowler": b["bowler"],
                "non_striker": b["non_striker"],
                "batsman_runs": runs["batsman"],
                "extra_runs": runs["extras"],
                "total_runs": runs["total"],
                "extra_type": ",".join(extras.keys()) if extras else None,
                "is_wicket": bool(w),
                "player_out": w.get("player_out"),
                "dismissal_kind": w.get("kind"),
            })
    return match, balls

def main():
    files = glob.glob(os.path.join(SRC, "*.yaml"))
    matches, deliveries = [], []
    for p in tqdm(files):
        m, b = parse_file(p)
        matches.append(m)
        deliveries.extend(b)

    os.makedirs("data", exist_ok=True)
    mdf, ddf = pd.DataFrame(matches), pd.DataFrame(deliveries)
    con = duckdb.connect(OUT)
    con.execute("CREATE OR REPLACE TABLE matches AS SELECT * FROM mdf")
    con.execute("CREATE OR REPLACE TABLE deliveries AS SELECT * FROM ddf")
    print(con.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM matches").fetchall())
    print(con.execute("SELECT COUNT(*) FROM deliveries").fetchall())

if __name__ == "__main__":
    main()