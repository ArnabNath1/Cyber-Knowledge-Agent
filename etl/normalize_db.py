import json
import sqlite3
import logging
import re
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - % (levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/normalize.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

DB_PATH = "data/cyber_ireland.db"
TEXT_JSON = "data/raw_text.json"

def create_schema():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS regional_distribution")
    cursor.execute("""
        CREATE TABLE regional_distribution (
            region TEXT,
            pure_play_percentage FLOAT,
            total_firms INTEGER,
            page_number INTEGER
        )
    """)
    conn.commit()
    conn.close()
    logger.info("SQLite schema created.")

def run_normalization():
    create_schema()
    
    with open(TEXT_JSON, 'r', encoding='utf-8') as f:
        text_data = json.load(f)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    rows_inserted = 0
    
    # Pattern: Dublin 45% 223
    pattern = re.compile(r'([A-Za-z]+)\s+(\d+(?:\.\d+)?)\%\s+(\d+)')
    
    for page in text_data:
        content = page['content']
        matches = pattern.findall(content)
        for region, percentage, total in matches:
            cursor.execute("""
                INSERT INTO regional_distribution (region, pure_play_percentage, total_firms, page_number)
                VALUES (?, ?, ?, ?)
            """, (region, float(percentage), int(total), page['page']))
            rows_inserted += 1
            logger.info(f"Inserted regional data for {region}: {percentage}%, {total} firms (Page {page['page']})")

    conn.commit()
    conn.close()
    
    logger.info(f"Normalization complete. Inserted {rows_inserted} rows.")

if __name__ == "__main__":
    run_normalization()
