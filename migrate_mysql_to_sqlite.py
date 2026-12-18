"""
One-time copy of your data from the old MySQL database into botany.db (SQLite).

1. Start MySQL (XAMPP) one last time.
2. pip install mysql-connector-python     (only needed for this script)
3. python migrate_mysql_to_sqlite.py --host localhost --user root --password "" --database YOUR_DB_NAME
4. After it finishes you can stop MySQL / uninstall XAMPP.

Safe to re-run: it empties the SQLite tables first and copies everything again.
"""
import argparse, os, sqlite3, sys
from datetime import date, datetime
from decimal import Decimal

try:
    import mysql.connector
except ImportError:
    sys.exit("Run first:  pip install mysql-connector-python")

HERE = os.path.dirname(os.path.abspath(__file__))
SQLITE_PATH = os.getenv("DB_PATH") or os.path.join(HERE, "botany.db")
TABLES = ["users", "plant", "user_plants", "user_settings", "care_log",
          "care_schedule", "plant_journal", "contact_messages",
          "garden_likes", "garden_comments"]

ap = argparse.ArgumentParser()
ap.add_argument("--host", default="localhost")
ap.add_argument("--port", type=int, default=3306)
ap.add_argument("--user", default="root")
ap.add_argument("--password", default="")
ap.add_argument("--database", required=True)
args = ap.parse_args()


def clean(v):
    if isinstance(v, (bytes, bytearray)):
        return v.decode("utf-8", "replace")
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, date):
        return v.isoformat()
    return v


# Build the empty SQLite tables from schema.sql
lite = sqlite3.connect(SQLITE_PATH)
with open(os.path.join(HERE, "schema.sql"), encoding="utf-8") as f:
    lite.executescript(f.read())
lite.execute("PRAGMA foreign_keys = OFF")

my = mysql.connector.connect(host=args.host, port=args.port, user=args.user,
                             password=args.password, database=args.database)
cur = my.cursor()
cur.execute("SHOW TABLES")
mysql_tables = {r[0] for r in cur.fetchall()}

for t in reversed(TABLES):
    lite.execute(f'DELETE FROM "{t}"')

for t in TABLES:
    if t not in mysql_tables:
        print(f"{t:18} not in MySQL - skipped")
        continue
    cur.execute(f"SELECT * FROM `{t}`")
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    have = {r[1] for r in lite.execute(f'PRAGMA table_info("{t}")')}
    for c in cols:                      # keep extra columns your MySQL tables had
        if c not in have:
            lite.execute(f'ALTER TABLE "{t}" ADD COLUMN "{c}" TEXT')
    marks = ",".join("?" * len(cols))
    names = ",".join(f'"{c}"' for c in cols)
    lite.executemany(f'INSERT INTO "{t}" ({names}) VALUES ({marks})',
                     [tuple(clean(v) for v in r) for r in rows])
    print(f"{t:18} {len(rows)} rows copied")

lite.commit()
lite.close()
my.close()
print("Done ->", SQLITE_PATH)
