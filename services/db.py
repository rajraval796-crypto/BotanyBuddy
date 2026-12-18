"""
db.py - all database access lives here.
The app uses SQLite: one file (botany.db) next to app.py. No database server needed.
Every query uses ? placeholders (prepared queries = safe against SQL injection).
"""
import os
import sqlite3
from datetime import date, datetime

DB_PATH = os.getenv("DB_PATH") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "botany.db")

# Store dates as text (YYYY-MM-DD) and give them back as date / datetime objects.
sqlite3.register_adapter(date, lambda d: d.isoformat())
sqlite3.register_adapter(datetime, lambda d: d.strftime("%Y-%m-%d %H:%M:%S"))
sqlite3.register_converter("DATE", lambda b: date.fromisoformat(b.decode()))
sqlite3.register_converter("TIMESTAMP", lambda b: datetime.fromisoformat(b.decode()))


def get_connection():
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")  # makes ON DELETE CASCADE work
    return conn


def _query(sql: str, params: tuple = ()):
    conn = get_connection()
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def _execute(sql: str, params: tuple = ()):
    conn = get_connection()
    try:
        conn.execute(sql, params)
        conn.commit()
    finally:
        conn.close()


# ---------------- plants ----------------
def get_user_plants(user_id: int) -> list:
    """Return the plants owned by this user as a list of dicts (with the catalogue picture added)."""
    rows = _query(
        "SELECT id, nickname, plant_title, water_every_days, last_watered, "
        "       location_type, smart_interval, photo, share_token "
        "FROM user_plants WHERE user_id = ? ORDER BY id",
        (user_id,),
    )
    # The catalogue picture is looked up here in Python (not with a SQL JOIN) so it works
    # whatever character set / collation the `plant` table uses.
    images = {r["title"]: r["image"] for r in _query("SELECT title, image FROM plant")}
    for r in rows:
        r["catalog_image"] = images.get(r["plant_title"])
    return rows


def get_schedules(plant_ids: list) -> dict:
    """{plant_id: [{care_type, every_days, last_done}, ...]} for fertilise/prune/repot."""
    if not plant_ids:
        return {}
    marks = ",".join(["?"] * len(plant_ids))
    rows = _query(
        f"SELECT plant_id, care_type, every_days, last_done FROM care_schedule WHERE plant_id IN ({marks})",
        tuple(plant_ids),
    )
    out = {}
    for r in rows:
        out.setdefault(r["plant_id"], []).append(r)
    return out


def get_care_log(user_id: int, since: date) -> list:
    return _query(
        "SELECT plant_id, care_type, done_on FROM care_log WHERE user_id = ? AND done_on >= ? ORDER BY done_on",
        (user_id, since),
    )


# ---------------- users ----------------
def get_user_settings(user_id: int) -> dict:
    rows = _query("SELECT * FROM user_settings WHERE user_id = ?", (user_id,))
    if not rows:
        return {}
    s = rows[0]
    for k in ("latitude", "longitude"):
        if s.get(k) is not None:
            s[k] = float(s[k])
    return s


def get_user(user_id: int) -> dict:
    rows = _query("SELECT id, first_name, email FROM users WHERE id = ?", (user_id,))
    return rows[0] if rows else {}


def get_users_with_reminders() -> list:
    return _query(
        "SELECT u.id, u.first_name, u.email, s.last_reminder_date "
        "FROM users u JOIN user_settings s ON s.user_id = u.id WHERE s.email_reminders = 1"
    )


def mark_reminded(user_id: int, day: date):
    _execute("UPDATE user_settings SET last_reminder_date = ? WHERE user_id = ?", (day, user_id))


# ---------------- catalogue ----------------
def get_catalog() -> list:
    return _query("SELECT title, scientific_name, req, image FROM plant ORDER BY title")


def find_catalog_by_scientific(name: str):
    """Match an identified species (e.g. 'Ocimum tenuiflorum') to a catalogue row, or None."""
    name = (name or "").strip()
    if not name:
        return None
    rows = _query("SELECT title, scientific_name, req, image FROM plant WHERE scientific_name LIKE ? LIMIT 1",
                  (f"%{name}%",))
    if rows:
        return rows[0]
    genus = name.split(" ")[0]
    rows = _query("SELECT title, scientific_name, req, image FROM plant WHERE scientific_name LIKE ? LIMIT 1",
                  (f"{genus} %",))
    return rows[0] if rows else None
