import pytest

from rag.retriever import retrieve

CITIES = ["Paris", "Istanbul", "Dubai", "Cairo", "Rome", "Tokyo", "London", "Barcelona", "New York"]


def test_finds_museum_info():
    hits = retrieve("Cairo", "museums")
    assert "Museum" in hits[0]["text"]


def test_finds_food_info():
    hits = retrieve("Cairo", "food")
    assert "Koshary" in hits[0]["text"] or "koshary" in hits[0]["text"]


def test_unknown_city_returns_nothing():
    assert retrieve("Atlantis", "food") == []


@pytest.mark.parametrize("city", CITIES)
def test_every_city_has_documents(city):
    hits = retrieve(city, "food")
    assert hits and hits[0]["source"].endswith(".md")


@pytest.mark.parametrize("pref,word", [("museums", "museum"), ("history", "history"), ("food", "food")])
def test_preference_matches_topic(pref, word):
    hits = retrieve("Rome", pref)
    assert word in hits[0]["text"].lower()
