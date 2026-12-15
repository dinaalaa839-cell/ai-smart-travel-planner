import requests

HEADERS = {"User-Agent": "AISmartTravelPlanner/0.1 (student project)"}


def get_json(url: str, params: dict | None = None, timeout: int = 10) -> dict:
    r = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.json()
