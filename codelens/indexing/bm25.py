"""Tokenization and lexical ranking for source code."""
import math
import re
from collections import Counter, defaultdict

from codelens.models import CodeChunk


_HAN = r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002fa1f]"
_PART = re.compile(_HAN + r"+|[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")


def tokenize_code(text: str) -> list[str]:
    tokens = []
    for part in _PART.findall(text):
        if re.match(_HAN, part):
            tokens.extend(part)
            tokens.extend(part[i:i + 2] for i in range(len(part) - 1))
        elif len(part) > 1:
            tokens.append(part.lower())
    return tokens


def chunk_text(chunk: CodeChunk) -> str:
    return "\n".join([chunk.symbol_name] * 3 + [chunk.file_path] * 2 + [
        chunk.signature, chunk.docstring, *chunk.calls, chunk.content])


class BM25Index:
    def __init__(self, chunks: list[CodeChunk], k1: float = 1.5, b: float = 0.75):
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("Expected k1 > 0 and 0 <= b <= 1")
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.postings = defaultdict(list)
        self.lengths = []
        for i, chunk in enumerate(chunks):
            counts = Counter(tokenize_code(chunk_text(chunk)))
            self.lengths.append(sum(counts.values()))
            for token, count in counts.items():
                self.postings[token].append((i, count))
        self.avg_length = sum(self.lengths) / max(1, len(chunks)) or 1

    def search(self, query: str, top_k: int = 8) -> list[tuple[CodeChunk, float]]:
        scores = defaultdict(float)
        for token in dict.fromkeys(tokenize_code(query)):
            postings = self.postings.get(token, ())
            idf = math.log1p((len(self.chunks) - len(postings) + 0.5) / (len(postings) + 0.5))
            for i, count in postings:
                norm = 1 - self.b + self.b * self.lengths[i] / self.avg_length
                scores[i] += idf * count * (self.k1 + 1) / (count + self.k1 * norm)
        order = sorted(scores, key=lambda i: (-scores[i], i))
        return [(self.chunks[i], scores[i]) for i in order[:max(0, top_k)]]
