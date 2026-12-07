"""Create the data room tables. Usage: python -m data_room.migrate

Locally, Docker runs schema.sql on first start. Hosted databases (Railway) have no
init hook, so the deploy runs this instead. The SQL is idempotent.
"""

import os
from pathlib import Path

import psycopg

SCHEMA = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")

if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        connection.execute(SCHEMA)
    print("Data room tables ready")
