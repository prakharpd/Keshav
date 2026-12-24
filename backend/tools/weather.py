"""The weather tool. The numbers come from Open-Meteo, never from the model."""

from backend.tools.base import Result
from backend.tools.words import words
from backend.web.weather import fetch_weather, format_weather

NOT_A_PLACE = words("weather|forecast|temperature|climate|today|tonight|tomorrow|now|right now|current|in|at|for|of|the|like")


def weather(args, turn):
    place = " ".join(NOT_A_PLACE.sub(" ", args["input"] or "").split()).strip(" ,.?")
    data = fetch_weather(place) if place else None
    if not data:
        return Result(f"No weather for '{place}'", ok=False,
                      reply="I could not get the weather. Tell me the city name.")
    report = format_weather(data)
    return Result(report, reply=report)
