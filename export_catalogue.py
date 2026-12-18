"""Run once on YOUR computer: copies the plant catalogue from botany.db into catalogue.csv.
Commit catalogue.csv to GitHub so friends get the same plants (it holds no user data)."""
import csv, os, sqlite3
here = os.path.dirname(os.path.abspath(__file__))
conn = sqlite3.connect(os.getenv("DB_PATH") or os.path.join(here, "botany.db"))
cur = conn.execute("SELECT * FROM plant")
with open(os.path.join(here, "catalogue.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow([d[0] for d in cur.description])
    w.writerows(cur.fetchall())
print("Wrote catalogue.csv")
