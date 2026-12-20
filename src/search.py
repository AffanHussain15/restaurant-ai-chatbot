"""Semantic search: find the stored texts whose meaning is closest to the question.

The vectors are loaded into memory and compared with numpy. For a menu this is fast, easy to follow and needs
no extra service. (With many thousands of documents you would use MongoDB Atlas Vector Search instead.)
"""

import time

import numpy as np

CACHE_SECONDS = 60  # after the loader ran, a running API sees the new data within a minute
SOLD_OUT = "SOLD OUT today"


def _content(doc: dict) -> str:
    return doc["content"] + (f"\nAvailability: {SOLD_OUT}" if doc.get("sold_out") else "")


class SemanticSearch:
    def __init__(self, store, embedder):
        self._store = store
        self._embedder = embedder
        self._cache = None  # (time loaded, documents, matrix with one normalised vector per row)

    def _load(self) -> tuple[list[dict], np.ndarray]:
        if self._cache is None or time.monotonic() - self._cache[0] > CACHE_SECONDS:
            docs = self._store.load_active(self._embedder.model)
            matrix = np.array([doc["embedding"] for doc in docs], dtype=np.float32)
            if docs:
                matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
            self._cache = (time.monotonic(), docs, matrix)
        return self._cache[1], self._cache[2]

    def refresh(self) -> None:
        """Forget the cached documents: an admin change is seen by the very next question."""
        self._cache = None

    @property
    def model(self) -> str:
        return self._embedder.model

    def embed_document(self, text: str) -> list[float]:
        return self._embedder.embed([text])[0]

    def search(self, question: str, top_k: int, min_score: float = 0.0) -> list[dict]:
        """The best matches, best first: [{title, kind, content, score}]."""
        docs, matrix = self._load()
        if not docs:
            return []
        query = np.array(self._embedder.embed_query(question), dtype=np.float32)
        query /= np.linalg.norm(query)
        scores = matrix @ query  # for normalised vectors the dot product is the cosine similarity
        best = np.argsort(-scores)[:top_k]
        return [{"title": docs[i]["title"], "kind": docs[i]["kind"], "content": _content(docs[i]),
                 "score": round(float(scores[i]), 3)} for i in best if scores[i] >= min_score]

    def menu_overview(self) -> str:
        """The whole menu in short form, one line per category. The chatbot always gets it: "menu dikhao" or
        "what is the cheapest dish?" can't be answered from the few closest matches of a search."""
        categories: dict[str, list[str]] = {}
        for doc in self._load()[0]:
            if doc["kind"] == "menu_item":
                item = doc["data"]
                start = "from " if item.get("sizes") else ""  # the price is the smallest size's
                price = f" ({start}Rs {item['price']:,})" if item.get("price") is not None else ""
                sold_out = f" [{SOLD_OUT}]" if doc.get("sold_out") else ""
                categories.setdefault(item.get("category") or "Other", []).append(item["name"] + price + sold_out)
        return "\n".join(f"{name}: {', '.join(items)}" for name, items in categories.items())
