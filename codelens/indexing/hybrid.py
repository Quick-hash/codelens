"""Reciprocal-rank fusion and file dependency expansion."""
from collections import defaultdict

from codelens.config import Settings
from codelens.indexing.bm25 import BM25Index
from codelens.indexing.embeddings import VectorIndex
from codelens.indexing.graph import DependencyGraph
from codelens.models import CodeChunk, RetrievalHit


class HybridRetriever:
    def __init__(self, chunks: list[CodeChunk], graph: DependencyGraph,
                 settings: Settings | None = None, rrf_k: int = 60):
        if rrf_k < 0:
            raise ValueError("rrf_k must be nonnegative")
        self.chunks = chunks
        self.graph = graph
        self.rrf_k = rrf_k
        self.bm25 = BM25Index(chunks)
        self.vector = VectorIndex(chunks, settings)
        self.by_file = defaultdict(list)
        for chunk in chunks:
            self.by_file[chunk.file_path].append(chunk)

    def search(self, query: str, top_k: int = 6, mode: str = "hybrid_graph") -> list[RetrievalHit]:
        if mode not in ("bm25", "vector", "hybrid", "hybrid_graph"):
            raise ValueError("Unknown retrieval mode")
        if top_k <= 0:
            return []
        hits = {}
        for name, index in (("bm25", self.bm25), ("vector", self.vector)):
            if mode in ("bm25", "vector") and name != mode:
                continue
            for rank, (chunk, score) in enumerate(index.search(query, len(self.chunks)), 1):
                if chunk.chunk_id not in hits:
                    hits[chunk.chunk_id] = RetrievalHit(chunk=chunk, score=0)
                hit = hits[chunk.chunk_id]
                hit.sources.append(name)
                setattr(hit, name + "_score", score)
                hit.score += score if name == mode else 1 / (self.rrf_k + rank)
        if mode == "hybrid_graph":
            ranked = sorted(hits.values(), key=lambda h: -h.score)
            best = {}
            for hit in ranked:
                best.setdefault(hit.chunk.file_path, hit.chunk)
            seeds = list(dict.fromkeys(h.chunk.file_path for h in ranked[:top_k]))
            boosted = set()
            for rank, path in enumerate(seeds, 1):
                for neighbor in self.graph.get_neighbors(path, hops=1)["related"]:
                    if neighbor in boosted or neighbor not in self.by_file:
                        continue
                    boosted.add(neighbor)
                    chunk = best.get(neighbor, self.by_file[neighbor][0])
                    hit = hits.setdefault(chunk.chunk_id, RetrievalHit(chunk=chunk, score=0))
                    hit.sources.append("graph")
                    hit.graph_boost = 0.5 / (self.rrf_k + rank)
                    hit.score += hit.graph_boost
        return sorted(hits.values(), key=lambda h: -h.score)[:top_k]

    def get_symbol(self, name: str, limit: int = 10) -> list[CodeChunk]:
        needle = name.strip().casefold()
        matches = []
        if needle:
            for chunk in self.chunks:
                symbol = chunk.symbol_name.casefold()
                if needle in symbol:
                    matches.append(((symbol != needle, not symbol.startswith(needle)), chunk))
        return [c for _, c in sorted(matches, key=lambda item: item[0])[:max(0, limit)]]
