"""
Real weather from Open-Meteo (free, no key needed).

The model never writes weather numbers: we ask the service, then format
what it says.
"""

from datetime import datetime

import requests

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
HEADERS = {"User-Agent": "KeshavDesktopAgent/2.0 (local assistant)"}

WEATHER_CODES = {
    0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "freezing fog", 51: "light drizzle", 53: "drizzle",
    55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain",
    67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow",
    77: "snow grains", 80: "rain showers", 81: "rain showers",
    82: "violent rain showers", 85: "snow showers", 86: "heavy snow showers",
    95: "thunderstorm", 96: "thunderstorm with hail", 99: "thunderstorm with heavy hail",
}


def find_place(name):
    """The first place with this name, or None."""
    params = {"name": name, "count": 1, "language": "en", "format": "json"}
    reply = requests.get(GEOCODE_URL, params=params, headers=HEADERS, timeout=15)
    results = reply.json().get("results") or []
    return results[0] if results else None


def fetch_weather(place):
    """Current weather plus 3 days ahead, or None if anything goes wrong."""
    try:
        found = find_place((place or "").strip())
        if not found:
            return None
        params = {
            "latitude": found["latitude"],
            "longitude": found["longitude"],
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
            "timezone": "auto",
            "forecast_days": 3,
        }
        data = requests.get(FORECAST_URL, params=params, headers=HEADERS, timeout=15).json()
    except (requests.RequestException, ValueError, KeyError):
        return None
    if "current" not in data:
        return None
    parts = (found.get("name"), found.get("admin1"), found.get("country"))
    return {"where": ", ".join(p for p in parts if p), "now": data["current"], "days": data.get("daily") or {}}


def day_name(iso_day):
    try:
        return datetime.strptime(iso_day, "%Y-%m-%d").strftime("%a %d %b")
    except ValueError:
        return iso_day


def format_weather(data):
    now = data["now"]
    sky = WEATHER_CODES.get(int(now.get("weather_code", 0)), "unknown")
    lines = [
        f"**{data['where']}** right now: **{now['temperature_2m']:.0f}°C**, {sky}",
        f"Feels like {now['apparent_temperature']:.0f}°C · humidity {now['relative_humidity_2m']}% · wind {now['wind_speed_10m']} km/h",
    ]
    days = data["days"]
    if days.get("time"):
        lines += ["", "**Next days**"]
    for i, day in enumerate(days.get("time", [])):
        label = "Today" if i == 0 else day_name(day)
        sky = WEATHER_CODES.get(int(days["weather_code"][i]), "")
        low, high = days["temperature_2m_min"][i], days["temperature_2m_max"][i]
        rain = days["precipitation_probability_max"][i]
        lines.append(f"- {label}: {low:.0f}°C to {high:.0f}°C, {sky}, rain chance {rain}%")
    return "\n".join(lines + ["", "Source: [Open-Meteo](https://open-meteo.com)"])
