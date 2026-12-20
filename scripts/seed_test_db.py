"""Initialize a fresh local/CI PostgreSQL database. Use only on disposable test DBs."""
import os
from pathlib import Path
import psycopg
with psycopg.connect(os.environ["TEST_ADMIN_DATABASE_URL"]) as conn:
    conn.execute((Path(__file__).resolve().parent.parent/"db"/"01_init.sql").read_text())
print("Synthetic database seeded")
