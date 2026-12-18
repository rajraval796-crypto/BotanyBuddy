"""
care.py - the "brain" of Botany Buddy.

This file has NO web code and NO database code, only plain Python logic.
That makes it easy to read, easy to test, and easy to explain in your viva:
    "given the plant, the weather and the care history,
     work out what the dashboard should show".

What lives here
    * parse_water_interval  - read "Water: Every 14 days" from the catalogue
    * smart_interval        - stretch / shrink the watering interval by temperature
    * rain_expected         - should an OUTDOOR plant skip watering today?
    * plant_status          - everything the dashboard shows for ONE plant
    * schedule_status       - same, for fertilise / prune / repot
    * build_dashboard       - plants + today's to-do list
    * build_calendar        - what is due on which day of a month
    * build_stats           - streak, care score, chart data
"""
import calendar as _calendar
import re
from datetime import date, timedelta

CARE_LABELS = {"water": "Water", "fertilize": "Fertilise", "prune": "Prune", "repot": "Repot"}
DEFAULT_SCHEDULES = {"fertilize": 30, "prune": 90, "repot": 365}


# ------------------------------------------------------------------
# 1. Reading the catalogue
# ------------------------------------------------------------------
def parse_water_interval(req_text, default: int = 7) -> int:
    """
    The catalogue stores requirements as text, e.g.
        "Water: Every 14 days; Sunlight: Full sun; Soil: Sandy"
    Find the "water" part and turn it into a number of days.
    Falls back to `default` when it can't understand the text.
    """
    if not req_text:
        return default
    value = None
    for part in str(req_text).split(";"):
        if ":" not in part:
            continue
        label, _, val = part.partition(":")
        if "water" in label.lower():
            value = val.strip().lower()
            break
    if not value:
        return default

    def clamp(n):
        return max(1, min(90, int(round(n))))

    if "every other day" in value:
        return 2
    if re.search(r"bi-?weekly|fortnight", value):
        return 14
    m = re.search(r"(\d+)\s*(?:-|to|–)\s*(\d+)\s*(day|week)", value)      # "2-3 days", "1-2 weeks"
    if m:
        mid = (int(m.group(1)) + int(m.group(2))) / 2
        return clamp(mid * (7 if m.group(3) == "week" else 1))
    m = re.search(r"(\d+)\s*(?:x|times)\s*(?:a|per|/)\s*week", value)      # "3 times a week"
    if m and int(m.group(1)) > 0:
        return clamp(7 / int(m.group(1)))
    if re.search(r"twice\s*(a|per)\s*week", value):
        return 3
    m = re.search(r"(\d+)\s*(day|week|month)", value)                      # "every 14 days", "3 weeks"
    if m:
        mult = {"day": 1, "week": 7, "month": 30}[m.group(2)]
        return clamp(int(m.group(1)) * mult)
    if re.search(r"daily|every day|once a day", value):
        return 1
    if re.search(r"week", value):
        return 7
    if re.search(r"month", value):
        return 30
    return default


# ------------------------------------------------------------------
# 2. Weather-aware ("smart") watering
# ------------------------------------------------------------------
def temperature_factor(avg_max_c: float) -> float:
    """How much to multiply the interval by. < 1 = water MORE often, > 1 = less often."""
    if avg_max_c >= 38:
        return 0.55
    if avg_max_c >= 33:
        return 0.70
    if avg_max_c >= 28:
        return 0.85
    if avg_max_c >= 18:
        return 1.00
    if avg_max_c >= 10:
        return 1.25
    return 1.50


def smart_interval(base_days: int, avg_max_c, location: str = "indoor"):
    """
    Adjust the base interval for the weather. Returns (days, note).
    Indoor plants feel only ~40% of the outdoor temperature change.
    """
    if avg_max_c is None:
        return base_days, ""
    factor = temperature_factor(avg_max_c)
    if location != "outdoor":
        factor = 1 + (factor - 1) * 0.4
    days = max(1, round(base_days * factor))
    if days == base_days:
        return days, ""
    mood = "Hot weather" if days < base_days else "Cool weather"
    return days, f"{mood}: every {days} day{'s' if days != 1 else ''} instead of {base_days}"


def _daily_entry(weather, day: date):
    if not weather:
        return None
    iso = day.isoformat()
    for d in weather.get("daily", []):
        if d.get("date") == iso:
            return d
    return None


def forecast_avg_max(weather, today: date, days: int = 3):
    """Average of the daily maximum temperature for today and the next days."""
    temps = []
    for i in range(days):
        d = _daily_entry(weather, today + timedelta(days=i))
        if d and d.get("tmax") is not None:
            temps.append(d["tmax"])
    return sum(temps) / len(temps) if temps else None


def rain_expected(weather, today: date):
    """Reason text if rain makes watering pointless today, else None."""
    t = _daily_entry(weather, today)
    if t:
        mm = t.get("precip_mm") or 0
        prob = t.get("precip_prob") or 0
        if mm >= 2 or (prob >= 70 and mm >= 0.5):
            return f"rain expected today ({mm:g} mm)"
    y = _daily_entry(weather, today - timedelta(days=1))
    if y and (y.get("precip_mm") or 0) >= 8:
        return f"it rained yesterday ({y['precip_mm']:g} mm)"
    return None


def weather_advice(weather, today: date) -> str:
    """One friendly sentence for the weather card."""
    if not weather:
        return ""
    reason = rain_expected(weather, today)
    if reason:
        return "Rain on the way - outdoor plants can skip watering today."
    avg = forecast_avg_max(weather, today)
    if avg is not None and avg >= 33:
        return "Hot spell - plants will be watered more often."
    if avg is not None and avg <= 12:
        return "Cool weather - watering is stretched out."
    return "Good conditions for your plants."


# ------------------------------------------------------------------
# 3. Status of one plant
# ------------------------------------------------------------------
def next_watering_date(last_watered: date, water_every_days: int) -> date:
    """The day the plant should be watered next."""
    return last_watered + timedelta(days=water_every_days)


def plant_status(last_watered: date, water_every_days: int, today: date,
                 location: str = "indoor", smart: bool = False, weather=None) -> dict:
    """
    Work out everything the dashboard needs to show for ONE plant.

    days_left > 0  -> not thirsty yet
    days_left == 0 -> water today
    days_left < 0  -> overdue
    status 'rain_skip' -> due, but it is an outdoor plant and rain is coming
    """
    interval, note = water_every_days, ""
    if smart and weather:
        interval, note = smart_interval(water_every_days, forecast_avg_max(weather, today), location)

    due = next_watering_date(last_watered, interval)
    days_left = (due - today).days

    if days_left < 0:
        status = "overdue"
        late = -days_left
        label = f"Overdue by {late} day{'s' if late != 1 else ''}"
    elif days_left == 0:
        status = "due_today"
        label = "Water today"
    elif days_left == 1:
        status = "soon"
        label = "Water tomorrow"
    else:
        status = "ok"
        label = f"Water in {days_left} days"

    rain_reason = None
    if smart and weather and location == "outdoor" and -3 <= days_left <= 0:
        rain_reason = rain_expected(weather, today)
        if rain_reason:
            status = "rain_skip"
            label = "Skip today - " + rain_reason

    # Progress bar = how much "moisture" is left (100% just after watering, 0% when due)
    moisture = max(0.0, min(1.0, days_left / interval)) * 100

    return {
        "days_left": days_left,
        "next_watering": due.isoformat(),
        "status": status,
        "label": label,
        "moisture_percent": round(moisture),
        "base_interval": water_every_days,
        "interval_used": interval,
        "interval_note": note,
        "rain_skip": rain_reason is not None,
    }


def schedule_status(care_type: str, last_done: date, every_days: int, today: date) -> dict:
    """Same idea as plant_status, for fertilise / prune / repot."""
    due = last_done + timedelta(days=every_days)
    days_left = (due - today).days
    verb = CARE_LABELS.get(care_type, care_type.title())
    if days_left < 0:
        label = f"{verb} - overdue by {-days_left} day{'s' if days_left != -1 else ''}"
    elif days_left == 0:
        label = f"{verb} today"
    elif days_left == 1:
        label = f"{verb} tomorrow"
    else:
        label = f"{verb} in {days_left} days"
    return {
        "type": care_type,
        "every_days": every_days,
        "last_done": last_done.isoformat(),
        "next": due.isoformat(),
        "days_left": days_left,
        "due": days_left <= 0,
        "label": label,
    }


# ------------------------------------------------------------------
# 4. The dashboard
# ------------------------------------------------------------------
def build_dashboard(rows: list, today: date, weather=None, schedules=None) -> dict:
    """
    rows      = list of dicts straight from the database (id, nickname, ...).
    schedules = {plant_id: [{"care_type", "every_days", "last_done"}, ...]}
    Returns the plants (with status) and the to-do list for today.
    """
    schedules = schedules or {}
    plants = []
    for r in rows:
        location = r.get("location_type") or "indoor"
        smart = bool(r.get("smart_interval", 1))
        info = plant_status(r["last_watered"], r["water_every_days"], today,
                            location=location, smart=smart, weather=weather)
        care = [
            schedule_status(s["care_type"], s["last_done"], s["every_days"], today)
            for s in sorted(schedules.get(r["id"], []), key=lambda s: s["care_type"])
        ]
        plants.append({
            "id": r["id"],
            "nickname": r["nickname"],
            "plant_title": r["plant_title"],
            "water_every_days": r["water_every_days"],
            "last_watered": r["last_watered"].isoformat(),
            "location_type": location,
            "smart_interval": smart,
            "photo": r.get("photo"),
            "catalog_image": r.get("catalog_image"),
            "share_token": r.get("share_token"),
            "care": care,
            **info,
        })

    # Most urgent first (overdue, then today, then soon ...)
    plants.sort(key=lambda p: p["days_left"])

    # Tasks = every plant that needs water today or is overdue (rain-skipped ones are NOT tasks)
    tasks = [
        {"plant_id": p["id"], "care_type": "water", "text": f"Water {p['nickname']}",
         "overdue": p["status"] == "overdue"}
        for p in plants
        if p["status"] in ("overdue", "due_today")
    ]
    # ... plus fertilise / prune / repot jobs that have come due
    for p in plants:
        for c in p["care"]:
            if c["due"]:
                tasks.append({
                    "plant_id": p["id"], "care_type": c["type"],
                    "text": f"{CARE_LABELS.get(c['type'], c['type'].title())} {p['nickname']}",
                    "overdue": c["days_left"] < 0,
                })

    skipped = [
        {"plant_id": p["id"], "text": f"{p['nickname']}: {p['label']}"}
        for p in plants if p["status"] == "rain_skip"
    ]
    return {"today": today.isoformat(), "plants": plants, "tasks": tasks, "skipped": skipped}


# ------------------------------------------------------------------
# 5. Calendar
# ------------------------------------------------------------------
def _project(first: date, step: int, start: date, end: date):
    """Dates first, first+step, ... that fall inside [start, end]."""
    out = []
    d = first
    while d <= end:
        if d >= start:
            out.append(d)
        d += timedelta(days=max(1, step))
    return out


def build_calendar(plants: list, log_rows: list, year: int, month: int, today: date) -> dict:
    """
    plants   = the 'plants' list from build_dashboard
    log_rows = care actions already done  [{"plant_id", "care_type", "done_on": date}]
    Past days show what WAS done; today and later show what is DUE
    (assuming each job is done on its due date and then repeats).
    """
    first_day = date(year, month, 1)
    last_day = date(year, month, _calendar.monthrange(year, month)[1])
    days = {}

    def slot(d):
        return days.setdefault(d.isoformat(), {"done": [], "due": []})

    names = {p["id"]: p["nickname"] for p in plants}

    for row in log_rows:
        d = row["done_on"]
        if first_day <= d <= last_day and row["plant_id"] in names:
            slot(d)["done"].append({
                "plant_id": row["plant_id"], "care_type": row["care_type"],
                "text": f"{CARE_LABELS.get(row['care_type'], row['care_type'].title())} {names[row['plant_id']]}",
            })

    for p in plants:
        jobs = [("water", date.fromisoformat(p["next_watering"]), p["interval_used"])]
        for c in p["care"]:
            jobs.append((c["type"], date.fromisoformat(c["next"]), c["every_days"]))
        for care_type, due, step in jobs:
            first = max(due, today)               # overdue jobs are shown today
            for d in _project(first, step, max(first_day, today), last_day):
                slot(d)["due"].append({
                    "plant_id": p["id"], "care_type": care_type,
                    "text": f"{CARE_LABELS.get(care_type, care_type.title())} {p['nickname']}",
                })

    return {"year": year, "month": month, "today": today.isoformat(), "days": days}


# ------------------------------------------------------------------
# 6. Statistics
# ------------------------------------------------------------------
def compute_streak(done_days: set, today: date) -> int:
    """Consecutive days (ending today, or yesterday if nothing yet today) with at least one care action."""
    d = today if today in done_days else today - timedelta(days=1)
    n = 0
    while d in done_days:
        n += 1
        d -= timedelta(days=1)
    return n


def plant_score(p: dict) -> int:
    """100 when the plant is on time; loses 20 points per day overdue."""
    if p["status"] == "overdue":
        return max(0, 100 + 20 * p["days_left"])     # days_left is negative here
    return 100


def build_stats(plants: list, log_rows: list, today: date, days: int = 30) -> dict:
    start = today - timedelta(days=days - 1)
    water = {}
    other = {}
    done_days = set()
    per_plant = {}
    for row in log_rows:
        d = row["done_on"]
        done_days.add(d)
        if start <= d <= today:
            bucket = water if row["care_type"] == "water" else other
            bucket[d] = bucket.get(d, 0) + 1
            if row["care_type"] == "water":
                per_plant[row["plant_id"]] = per_plant.get(row["plant_id"], 0) + 1

    daily = []
    for i in range(days):
        d = start + timedelta(days=i)
        daily.append({"date": d.isoformat(), "water": water.get(d, 0), "other": other.get(d, 0)})

    scores = [plant_score(p) for p in plants]
    care_score = round(sum(scores) / len(scores)) if scores else None

    overdue = [p for p in plants if p["status"] == "overdue"]
    neglected = None
    if overdue:
        worst = min(overdue, key=lambda p: p["days_left"])
        neglected = {"plant_id": worst["id"], "nickname": worst["nickname"], "days_overdue": -worst["days_left"]}

    grade = None
    if care_score is not None:
        grade = "Green thumb" if care_score >= 90 else "Doing well" if care_score >= 70 \
            else "Needs attention" if care_score >= 40 else "Plants are thirsty!"

    return {
        "daily": daily,
        "streak": compute_streak(done_days, today),
        "waterings_30d": sum(water.values()),
        "care_actions_30d": sum(water.values()) + sum(other.values()),
        "care_score": care_score,
        "grade": grade,
        "plant_count": len(plants),
        "overdue_count": len(overdue),
        "most_neglected": neglected,
        "per_plant": [
            {"plant_id": p["id"], "nickname": p["nickname"],
             "waterings_30d": per_plant.get(p["id"], 0), "score": plant_score(p)}
            for p in plants
        ],
    }
