"""عملة البلد: REST Countries، ولو فشل نرجع لجدول ثابت (عشان العملة ما تبقاش USD غلط)."""
import logging

from tools import http

log = logging.getLogger("country")

FALLBACK = {
    "FR": "EUR", "DE": "EUR", "IT": "EUR", "ES": "EUR", "PT": "EUR", "NL": "EUR", "BE": "EUR",
    "AT": "EUR", "GR": "EUR", "IE": "EUR", "FI": "EUR", "GB": "GBP", "CH": "CHF", "SE": "SEK",
    "NO": "NOK", "DK": "DKK", "CZ": "CZK", "PL": "PLN", "HU": "HUF", "TR": "TRY", "EG": "EGP",
    "AE": "AED", "SA": "SAR", "QA": "QAR", "KW": "KWD", "JO": "JOD", "MA": "MAD", "TN": "TND",
    "US": "USD", "CA": "CAD", "MX": "MXN", "BR": "BRL", "AR": "ARS", "JP": "JPY", "CN": "CNY",
    "KR": "KRW", "TH": "THB", "SG": "SGD", "MY": "MYR", "ID": "IDR", "IN": "INR", "AU": "AUD",
    "NZ": "NZD", "ZA": "ZAR", "RU": "RUB", "MV": "MVR", "VN": "VND",
}


def get_currency(country_code: str) -> str:
    code = (country_code or "").upper()
    if not code:
        return "USD"
    try:
        data = http.get_json(f"https://restcountries.com/v3.1/alpha/{code}", {"fields": "currencies"})
        if isinstance(data, list):
            data = data[0]
        currencies = data.get("currencies") or {}
        if currencies:
            return next(iter(currencies))
    except Exception as e:
        log.warning("REST Countries failed for %s: %s", code, e)
    return FALLBACK.get(code, "USD")
