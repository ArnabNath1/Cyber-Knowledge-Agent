import sqlite3
c = sqlite3.connect("data/cyber_ireland.db")
c.row_factory = sqlite3.Row

# Test the exact queries the LLM is likely generating
queries = [
    "SELECT total_offices FROM office_locations WHERE region='Dublin'",
    "SELECT * FROM office_locations WHERE region='Dublin'",
    "SELECT region, total_offices FROM office_locations",
    "SELECT name FROM sqlite_master WHERE type='table'",
]
for q in queries:
    rows = [dict(r) for r in c.execute(q).fetchall()]
    print(f"SQL: {q}")
    print(f"Result: {rows}\n")
