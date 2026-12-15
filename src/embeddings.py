"""Step 3 of the loader: text -> vector (384 numbers), with a free model that runs on your own computer.

Texts with a similar meaning get vectors that point in a similar direction. That is what makes semantic
search work: "something cold to drink" lands near "Mango Shake" without sharing a word with it.
"""


class Embedder:
    def __init__(self, model: str, cache_dir: str):
        from fastembed import TextEmbedding  # imported here: it is slow to load and the tests don't need it

        self.model = model
        self._model = TextEmbedding(model_name=model, cache_dir=cache_dir)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[float(x) for x in vector] for vector in self._model.embed(texts, batch_size=32)]

    def embed_query(self, text: str) -> list[float]:
        """BGE models expect questions to be embedded slightly differently from documents."""
        return [float(x) for x in next(iter(self._model.query_embed(text)))]
