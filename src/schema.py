import duckdb

def get_schema_text(db_path="data/ipl.duckdb", sample_rows=3):
    con = duckdb.connect(db_path, read_only=True)
    tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
    parts = []
    for t in tables:
        cols = con.execute(f"DESCRIBE {t}").fetchall()
        col_text = ", ".join(f"{c[0]} ({c[1]})" for c in cols)
        sample = con.execute(f"SELECT * FROM {t} LIMIT {sample_rows}").df().to_string(index=False)
        parts.append(f"TABLE {t}\nColumns: {col_text}\nSample rows:\n{sample}")
    return "\n\n".join(parts)

if __name__ == "__main__":
    print(get_schema_text())