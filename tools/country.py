"""عملة البلد عن طريق REST Countries."""
from tools import http


def get_currency(country_code: str) -> str:
    if not country_code:
        return "USD"
    data = http.get_json(f"https://restcountries.com/v3.1/alpha/{country_code}", {"fields": "currencies"})
    if isinstance(data, list):
        data = data[0]
    currencies = data.get("currencies") or {}
    return next(iter(currencies), "USD")
