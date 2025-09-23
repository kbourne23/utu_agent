#!/usr/bin/env python3
"""
Initialize SQLite database for data analysis example
"""

import sqlite3
import pandas as pd
import pathlib

def init_database():
    """Initialize the SQLite database with supply chain data"""

    # Database path
    db_path = pathlib.Path(__file__).parent / "db" / "supply_chain.db"

    # CSV path
    csv_path = pathlib.Path(__file__).parent / "data" / "supply-chain.csv"

    if not csv_path.exists():
        print(f"CSV file not found: {csv_path}")
        return

    # Create database and load data
    conn = sqlite3.connect(str(db_path))

    # Read CSV and load to database
    df = pd.read_csv(csv_path)
    df.to_sql("supply_chain", conn, if_exists="replace", index=False)

    print(f"Database initialized at: {db_path}")
    print(f"Loaded {len(df)} records into 'supply_chain' table")
    print(f"Columns: {list(df.columns)}")

    # Verify data
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM supply_chain")
    count = cursor.fetchone()[0]
    print(f"Total records in database: {count}")

    conn.close()

if __name__ == "__main__":
    init_database()