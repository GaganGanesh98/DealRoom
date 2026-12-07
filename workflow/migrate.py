"""Create the workflow tables. Usage: python -m workflow.migrate"""

import os
from pathlib import Path

import psycopg

SCHEMA = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")


def migrate(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA)
    conn.commit()


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        migrate(connection)
    print("Workflow tables ready")
