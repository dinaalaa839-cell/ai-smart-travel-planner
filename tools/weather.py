"""الطقس والـ Geocoding عن طريق Open-Meteo (مجاني وبدون API key)."""
from collections import Counter

from schemas import WeatherInfo
from tools import http

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

WMO = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Fog", 51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain", 71: "Light snow", 73: "Snow",
    75: "Heavy snow", 80: "Rain showers", 81: "Rain showers", 82: "Violent rain showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with hail",
}


class CityNotFoundError(Exception):
    pass


def geocode(city: str) -> dict:
    data = http.get_json(GEO_URL, {"name": city, "count": 1, "language": "en"})
    results = data.get("results")
    if not results:
        raise CityNotFoundError(f"City not found: {city}")
    r = results[0]
    return {
        "name": r["name"],
        "country": r.get("country", ""),
        "country_code": r.get("country_code", ""),
        "lat": r["latitude"],
        "lon": r["longitude"],
    }


def clothes_for(temp_c: float, condition: str = "") -> str:
    if temp_c < 5:
        advice = "Heavy coat, scarf and gloves"
    elif temp_c < 15:
        advice = "Warm jacket and layers"
    elif temp_c < 25:
        advice = "Light jacket and comfortable clothes"
    else:
        advice = "Light breathable clothes, sunscreen and sunglasses"
    if "rain" in condition.lower() or "drizzle" in condition.lower():
        advice += ", plus an umbrella"
    return advice


def get_weather(lat: float, lon: float) -> WeatherInfo:
    data = http.get_json(FORECAST_URL, {
        "latitude": lat, "longitude": lon,
        "daily": "temperature_2m_max,temperature_2m_min,weathercode",
        "forecast_days": 7, "timezone": "auto",
    })
    daily = data["daily"]
    temps = [(hi + lo) / 2 for hi, lo in zip(daily["temperature_2m_max"], daily["temperature_2m_min"])]
    avg = round(sum(temps) / len(temps), 1)
    code = Counter(daily["weathercode"]).most_common(1)[0][0]
    condition = WMO.get(code, "Variable")
    return WeatherInfo(avg_temp_c=avg, condition=condition, best_clothes=clothes_for(avg, condition))
