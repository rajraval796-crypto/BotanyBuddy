"""
service.py - glues db.py + weather.py + care.py together.
Both the web routes (app.py) and the reminder emails (reminders.py) use it,
so the numbers in an email always match the dashboard.
"""
from datetime import date, timedelta

import care
import db
import weather as weather_api


def get_weather_for(settings: dict):
    if settings and settings.get("latitude") is not None and settings.get("longitude") is not None:
        return weather_api.get_forecast(settings["latitude"], settings["longitude"])
    return None


def load_state(user_id: int, today: date = None) -> dict:
    """The full dashboard answer for one user."""
    today = today or date.today()
    rows = db.get_user_plants(user_id)
    schedules = db.get_schedules([r["id"] for r in rows])
    settings = db.get_user_settings(user_id)
    weather = get_weather_for(settings)

    data = care.build_dashboard(rows, today, weather=weather, schedules=schedules)
    data["weather"] = weather_api.summarize(weather, today, care.weather_advice(weather, today))
    data["city"] = settings.get("city") if settings else None
    data["has_location"] = bool(settings and settings.get("latitude") is not None)
    return data


def load_calendar(user_id: int, year: int, month: int, today: date = None) -> dict:
    today = today or date.today()
    state = load_state(user_id, today)
    first = date(year, month, 1)
    log = db.get_care_log(user_id, first)
    return care.build_calendar(state["plants"], log, year, month, today)


def load_stats(user_id: int, today: date = None) -> dict:
    today = today or date.today()
    state = load_state(user_id, today)
    # 400 days of history so the streak can be long
    log = db.get_care_log(user_id, today - timedelta(days=400))
    return care.build_stats(state["plants"], log, today)


def catalog_intervals() -> dict:
    """{plant title: suggested watering interval in days} read from the catalogue text."""
    return {c["title"]: care.parse_water_interval(c.get("req")) for c in db.get_catalog()}
