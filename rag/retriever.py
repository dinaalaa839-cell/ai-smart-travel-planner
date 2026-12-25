from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

DOCS = Path(__file__).resolve().parent.parent / "data" / "docs"


def retrieve(city: str, query: str, k: int = 3) -> list[dict]:
    path = DOCS / f"{city.strip().lower().replace(' ', '_')}.md"
    if not path.is_file():
        return []
    chunks = [c.strip() for c in path.read_text(encoding="utf-8").split("\n\n") if c.strip()]
    if not chunks:
        return []
    matrix = TfidfVectorizer(stop_words="english").fit_transform(chunks + [query])
    scores = cosine_similarity(matrix[-1], matrix[:-1])[0]
    best = sorted(range(len(chunks)), key=lambda i: -scores[i])[:k]
    return [{"text": chunks[i], "source": path.name} for i in best if scores[i] > 0]
