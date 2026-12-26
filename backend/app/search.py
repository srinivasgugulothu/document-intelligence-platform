"""TF-IDF index over all passages, ranked by cosine similarity."""
import threading

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class SearchIndex:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._ids: list[int] = []
        self._vectorizer = None
        self._matrix = None

    def build(self, passages: list[tuple[int, str]]) -> None:
        """Refit on every passage: IDF depends on the whole collection."""
        vectorizer = TfidfVectorizer(
            stop_words="english", ngram_range=(1, 2), sublinear_tf=True
        )
        ids, matrix = [], None
        if passages:
            try:
                matrix = vectorizer.fit_transform([text for _, text in passages])
                ids = [pid for pid, _ in passages]
            except ValueError:  # only stop words, so there is no vocabulary
                matrix = None
        with self._lock:
            self._ids, self._vectorizer, self._matrix = ids, vectorizer, matrix

    def search(self, query: str, limit: int = 10) -> list[tuple[int, float]]:
        """Return (passage_id, score) pairs, best first, dropping zero scores."""
        with self._lock:
            ids, vectorizer, matrix = self._ids, self._vectorizer, self._matrix
        if matrix is None:
            return []
        scores = cosine_similarity(vectorizer.transform([query]), matrix)[0]
        order = scores.argsort()[::-1][:limit]
        return [(ids[i], float(scores[i])) for i in order if scores[i] > 0]
