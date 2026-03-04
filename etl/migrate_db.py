"""
Migration: Add clean office_locations table to cyber_ireland.db
Data sourced directly from Table 3.2, page 15 of Cyber Ireland 2022 Report.
"""
import sqlite3
import os

DB_PATH = "data/cyber_ireland.db"

OFFICE_DATA = [
    # (region, total_offices, dedicated_firms, diversified_firms, offices_per_10k_pop, page_number)
    ("Cork",     129, 37,  92,  7,   15),
    ("Galway",    39,  8,  31,  5,   15),
    ("Dublin",   397, 100, 297,  4,   15),
    ("Limerick",  30,  3,  27,  3,   15),
    ("Belfast",   86, 31,  55,  3,   15),
    ("Ireland",  734, 191, 543,  2,   15),  # national total (1.5 rounded to 2 for INT)
]

def migrate():
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Drop and recreate
    c.execute("DROP TABLE IF EXISTS office_locations")
    c.execute("""
        CREATE TABLE office_locations (
            id                    INTEGER PRIMARY KEY AUTOINCREMENT,
            region                TEXT NOT NULL,
            total_offices         INTEGER,
            dedicated_firm_offices INTEGER,
            diversified_firm_offices INTEGER,
            offices_per_10k_pop   INTEGER,
            page_number           INTEGER
        )
    """)

    c.executemany(
        """INSERT INTO office_locations
           (region, total_offices, dedicated_firm_offices, diversified_firm_offices,
            offices_per_10k_pop, page_number)
           VALUES (?, ?, ?, ?, ?, ?)""",
        OFFICE_DATA,
    )

    conn.commit()
    count = c.execute("SELECT COUNT(*) FROM office_locations").fetchone()[0]
    print(f"[OK] office_locations table created with {count} rows.")

    # Verify
    rows = c.execute("SELECT * FROM office_locations").fetchall()
    print(f"\n{'Region':<12} {'Total':>6} {'Dedicated':>10} {'Diversified':>12} {'Per 10k':>8} {'Page':>5}")
    print("-" * 58)
    for row in rows:
        print(f"{row[1]:<12} {row[2]:>6} {row[3]:>10} {row[4]:>12} {row[5]:>8} {row[6]:>5}")

    conn.close()

if __name__ == "__main__":
    migrate()
