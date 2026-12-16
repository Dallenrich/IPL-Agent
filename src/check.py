import duckdb
con = duckdb.connect("data/ipl.duckdb")

print("Matches per season:")
print(con.execute("""
    SELECT season, COUNT(*) AS matches
    FROM matches GROUP BY season ORDER BY season
""").df())

print("\nTop 5 run scorers (all time):")
print(con.execute("""
    SELECT batsman, SUM(batsman_runs) AS runs
    FROM deliveries
    WHERE NOT is_super_over
    GROUP BY batsman ORDER BY runs DESC LIMIT 5
""").df())

print("\nSchema:")
print(con.execute("DESCRIBE deliveries").df())