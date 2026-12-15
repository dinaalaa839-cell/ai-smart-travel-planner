"""نفس الـ tools لكن متغلفة كـ LangChain Tools (عشان Person 4 يستخدمها في LangGraph)."""
from langchain_core.tools import tool

from tools import weather as w, places as p, country as c


@tool
def get_weather(city: str) -> dict:
    """Get the 7-day average weather summary for a city."""
    g = w.geocode(city)
    return w.get_weather(g["lat"], g["lon"]).model_dump()


@tool
def get_attractions(city: str) -> list:
    """Get top nearby tourist attractions for a city."""
    g = w.geocode(city)
    return p.get_attractions(g["lat"], g["lon"])


@tool
def get_destination_overview(city: str) -> dict:
    """Get country and local currency for a city."""
    g = w.geocode(city)
    return {"city": g["name"], "country": g["country"], "currency": c.get_currency(g["country_code"])}


ALL_TOOLS = [get_weather, get_attractions, get_destination_overview]
