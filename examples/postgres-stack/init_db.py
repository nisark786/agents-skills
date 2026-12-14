"""Initialize isolated local fixture; never run against production."""
import os
from pathlib import Path
import psycopg
from psycopg.conninfo import conninfo_to_dict

def initialize():
    dsn = os.environ["DATABASE_URL"]
    if conninfo_to_dict(dsn).get("dbname") != "skills_demo":
        raise RuntimeError("Refusing to initialize a database not named skills_demo")
    with psycopg.connect(dsn) as db:
        db.execute(Path(__file__).with_name("schema.sql").read_text())
        db.execute("INSERT INTO memberships(subject, tenant) VALUES (%s,%s),(%s,%s) ON CONFLICT DO NOTHING",
                   ("alice","00000000-0000-4000-8000-000000000001","bob","00000000-0000-4000-8000-000000000002"))

if __name__ == "__main__":
    initialize()
