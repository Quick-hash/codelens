"""Vector embeddings: hashed TF-IDF, optional local semantic (fastembed),
and optional OpenAI-compatible remote vectors."""
import hashlib
import math
from collections import Counter
from functools import lru_cache

from codelens.config import Settings
from codelens.indexing.bm25 import chunk_text, tokenize_code
from codelens.models import CodeChunk


def _features(text):
    counts = Counter()
    for token in tokenize_code(text):
        counts["w:" + token] += 1
        padded = "^" + token + "$"
        for i in range(len(padded) - 2):
            counts["g:" + padded[i:i + 3]] += 1
    return counts


@lru_cache(maxsize=32768)
def _hash(feature):
    return int.from_bytes(hashlib.blake2b(feature.encode(), digest_size=8).digest(), "big")


def _normalize(vector):
    length = math.hypot(*vector)
    return [x / length for x in vector] if length else vector


class LocalVectorEmbedder:
    def __init__(self, dim: int = 512):
        if dim < 1:
            raise ValueError("dim must be positive")
        self.dim = dim
        self.df = Counter()
        self.count = 0

    def fit(self, texts: list[str]):
        self.df.clear()
        self.count = len(texts)
        for text in texts:
            self.df.update(_features(text).keys())

    def embed_query(self, query: str) -> list[float]:
        vector = [0.0] * self.dim
        for feature, freq in _features(query).items():
            hashed = _hash(feature)
            idf = 1 + math.log((self.count + 1) / (self.df[feature] + 1))
            weight = (1 + math.log(freq)) * idf
            vector[(hashed >> 1) % self.dim] += weight if hashed & 1 else -weight
        return _normalize(vector)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]


class FastEmbedEmbedder:
    """Local semantic embeddings via fastembed (ONNX runtime).

    Optional dependency (``pip install codelens[embeddings]``). Unlike the
    hashed TF-IDF embedder, vectors encode meaning learned from large
    corpora, so paraphrased queries match code that shares no keywords.
    Queries use the model's retrieval-specific encoding (e.g. the BGE
    instruction prefix) via ``query_embed``.
    """

    def __init__(self, model_name: str):
        from fastembed import TextEmbedding

        self.model_name = model_name
        # Single-threaded inference with small batches keeps memory bounded
        # on small machines (ONNX arenas grow with batch size).
        self._model = TextEmbedding(model_name, threads=1)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [
            _normalize([float(x) for x in vector])
            for vector in self._model.embed(texts, batch_size=32)
        ]

    def embed_query(self, query: str) -> list[float]:
        vector = next(iter(self._model.query_embed([query])))
        return _normalize([float(x) for x in vector])


class VectorIndex:
    def __init__(self, chunks: list[CodeChunk], settings: Settings | None = None):
        self.chunks = chunks
        self.settings = settings or Settings()
        texts = [chunk_text(c) for c in chunks]
        self.local = LocalVectorEmbedder()
        self.local.fit(texts)
        self.local_vectors = self.local.embed(texts)
        self.semantic: FastEmbedEmbedder | None = None
        self.semantic_vectors: list[list[float]] | None = None
        if chunks and self.settings.local_embedding_model:
            try:
                self.semantic = FastEmbedEmbedder(self.settings.local_embedding_model)
                self.semantic_vectors = self.semantic.embed(texts)
            except Exception:
                # Missing optional dependency or model load failure must
                # never break indexing: fall back to hashed TF-IDF.
                self.semantic = None
                self.semantic_vectors = None
        self.remote_vectors = None
        if chunks and self.settings.remote_embedding_enabled:
            self.remote_vectors = self._remote(texts)

    @property
    def backend(self) -> str:
        if self.remote_vectors:
            return "remote"
        if self.semantic_vectors:
            return f"semantic:{self.settings.local_embedding_model}"
        return "hash-tfidf"

    def _remote(self, texts):
        import httpx

        settings = self.settings
        try:
            vectors = []
            with httpx.Client(timeout=settings.request_timeout) as client:
                for offset in range(0, len(texts), 64):
                    batch = texts[offset:offset + 64]
                    response = client.post(settings.effective_embedding_base_url + "/embeddings",
                        headers={"Authorization": "Bearer " + settings.effective_embedding_key},
                        json={"model": settings.embedding_model, "input": batch})
                    response.raise_for_status()
                    rows = sorted(response.json()["data"], key=lambda r: r["index"])
                    if [row["index"] for row in rows] != list(range(len(batch))):
                        return None
                    for row in rows:
                        vector = row["embedding"]
                        if not isinstance(vector, list) or not vector or not all(
                            type(v) in (float, int) and math.isfinite(v) for v in vector
                        ) or (vectors and len(vector) != len(vectors[0])):
                            return None
                        vectors.append(_normalize(vector))
            return vectors
        except (httpx.HTTPError, KeyError, TypeError, ValueError, OverflowError):
            return None

    def search(self, query: str, top_k: int = 8) -> list[tuple[CodeChunk, float]]:
        if not query.strip() or top_k <= 0:
            return []
        remote = self.remote_vectors
        result = self._remote([query]) if remote else None
        if remote and result and len(result[0]) == len(remote[0]):
            vectors, needle = remote, result[0]
        elif self.semantic_vectors and self.semantic is not None:
            vectors, needle = self.semantic_vectors, self.semantic.embed_query(query)
        else:
            vectors, needle = self.local_vectors, self.local.embed_query(query)
        scores = [(c, sum(a * b for a, b in zip(v, needle))) for c, v in zip(self.chunks, vectors)]
        return sorted((item for item in scores if item[1] > 0),
                      key=lambda item: -item[1])[:top_k]
