"""
The weather flow.

The model only picked the place. The numbers come from a real weather
service, so they can never be made up.
"""

from backend.agent.common import answer, done, thought, tool_call, tool_result
from backend.web.weather import fetch_weather, format_weather


def run_weather(turn, place):
    """Yields events. Returns False when no weather was found,
    so the caller can fall back to a web search."""
    yield thought(f"Checking the weather for {place}.")
    yield tool_call("weather", {"place": place})
    data = fetch_weather(place)
    if not data:
        yield tool_result("weather", "No weather data for that place.")
        return False
    yield tool_result("weather", f"Got forecast for {data['where']}")
    yield answer(format_weather(data))
    yield done()
    return True
