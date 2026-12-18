"""
weather.py - live weather from Open-Meteo (free, no API key needed).

    get_forecast(lat, lon)  -> temperature now + 7-day forecast (+ yesterday)
    geocode(name)           -> city name -> latitude / longitude

If the internet is down these return None / [] and the app carries on without
weather adjustments (it never crashes).
"""
import logging
import time

import requests

log = logging.getLogger("botany.weather")

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
CACHE_SECONDS = 30 * 60
_cache = {}   # (lat, lon) -> (timestamp, data)

# WMO weather codes -> (text, Font Awesome icon)
_CODES = {
    0: ("Clear sky", "fa-sun"), 1: ("Mostly clear", "fa-sun"), 2: ("Partly cloudy", "fa-cloud-sun"),
    3: ("Overcast", "fa-cloud"), 45: ("Fog", "fa-smog"), 48: ("Fog", "fa-smog"),
    51: ("Light drizzle", "fa-cloud-rain"), 53: ("Drizzle", "fa-cloud-rain"), 55: ("Heavy drizzle", "fa-cloud-rain"),
    56: ("Freezing drizzle", "fa-cloud-rain"), 57: ("Freezing drizzle", "fa-cloud-rain"),
    61: ("Light rain", "fa-cloud-rain"), 63: ("Rain", "fa-cloud-showers-heavy"), 65: ("Heavy rain", "fa-cloud-showers-heavy"),
    66: ("Freezing rain", "fa-cloud-rain"), 67: ("Freezing rain", "fa-cloud-rain"),
    71: ("Light snow", "fa-snowflake"), 73: ("Snow", "fa-snowflake"), 75: ("Heavy snow", "fa-snowflake"),
    77: ("Snow grains", "fa-snowflake"),
    80: ("Rain showers", "fa-cloud-showers-heavy"), 81: ("Rain showers", "fa-cloud-showers-heavy"),
    82: ("Violent showers", "fa-cloud-showers-heavy"), 85: ("Snow showers", "fa-snowflake"), 86: ("Snow showers", "fa-snowflake"),
    95: ("Thunderstorm", "fa-bolt"), 96: ("Thunderstorm with hail", "fa-bolt"), 99: ("Thunderstorm with hail", "fa-bolt"),
}


def describe(code):
    return _CODES.get(code, ("Unknown", "fa-cloud"))


def parse_forecast(raw: dict) -> dict:
    """Turn Open-Meteo's JSON into the small structure the rest of the app uses."""
    daily_raw = raw.get("daily", {})
    days = []
    for i, day in enumerate(daily_raw.get("time", [])):
        text, icon = describe(daily_raw.get("weather_code", [None] * (i + 1))[i])

        def pick(key):
            arr = daily_raw.get(key) or []
            return arr[i] if i < len(arr) else None

        days.append({
            "date": day,
            "tmax": pick("temperature_2m_max"),
            "tmin": pick("temperature_2m_min"),
            "precip_mm": pick("precipitation_sum") or 0,
            "precip_prob": pick("precipitation_probability_max") or 0,
            "condition": text,
            "icon": icon,
        })
    cur = raw.get("current", {})
    text, icon = describe(cur.get("weather_code"))
    return {
        "current_temp_c": cur.get("temperature_2m"),
        "condition": text,
        "icon": icon,
        "daily": days,
    }


def get_forecast(lat, lon):
    """Forecast for a place (cached 30 minutes). Returns None if it cannot be fetched."""
    key = (round(float(lat), 2), round(float(lon), 2))
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]
    try:
        r = requests.get(FORECAST_URL, params={
            "latitude": key[0], "longitude": key[1],
            "current": "temperature_2m,weather_code",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max",
            "past_days": 1, "forecast_days": 7, "timezone": "auto",
        }, timeout=6)
        r.raise_for_status()
        data = parse_forecast(r.json())
    except Exception as e:           # no internet, API down, bad JSON ...
        log.warning("weather unavailable: %s", e)
        return hit[1] if hit else None     # stale data is better than none
    _cache[key] = (time.time(), data)
    return data


def geocode(name: str) -> list:
    """Find places by name. Returns [{name, region, country, latitude, longitude}]."""
    name = (name or "").strip()
    if len(name) < 2:
        return []
    try:
        r = requests.get(GEOCODE_URL, params={"name": name, "count": 5, "language": "en"}, timeout=6)
        r.raise_for_status()
        results = r.json().get("results") or []
    except Exception as e:
        log.warning("geocoding unavailable: %s", e)
        return []
    return [{
        "name": x.get("name"),
        "region": x.get("admin1") or "",
        "country": x.get("country") or "",
        "latitude": x.get("latitude"),
        "longitude": x.get("longitude"),
    } for x in results]


def summarize(weather, today, advice: str = "") -> dict:
    """The small piece of weather the dashboard card needs."""
    if not weather:
        return None
    from datetime import timedelta
    by_date = {d["date"]: d for d in weather["daily"]}
    t = by_date.get(today.isoformat(), {})
    upcoming = [by_date[(today + timedelta(days=i)).isoformat()]
                for i in range(1, 4) if (today + timedelta(days=i)).isoformat() in by_date]
    return {
        "temp_c": weather["current_temp_c"],
        "condition": weather["condition"],
        "icon": weather["icon"],
        "today": {"tmax": t.get("tmax"), "tmin": t.get("tmin"),
                  "rain_mm": t.get("precip_mm", 0), "rain_prob": t.get("precip_prob", 0)},
        "forecast": upcoming,
        "advice": advice,
    }
