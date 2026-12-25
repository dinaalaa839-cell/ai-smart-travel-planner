from rag.retriever import retrieve


def test_finds_museum_info():
    hits = retrieve("Cairo", "museums")
    assert "Museum" in hits[0]["text"]


def test_finds_food_info():
    hits = retrieve("Cairo", "food")
    assert "Koshary" in hits[0]["text"]


def test_unknown_city_returns_nothing():
    assert retrieve("Atlantis", "food") == []
