"""Verify inline repository references against indexed file metadata.

Two layers of checking:

1. **Resolution** — every ``[path:start-end]`` citation must resolve to a
   real indexed file with an in-bounds line range.
2. **Support** — for resolvable citations, the sentence carrying the
   citation (the claim) is scored against the cited lines with an
   IDF-weighted code-token coverage measure. Citations whose claim shares
   little vocabulary with the cited code are flagged as unsupported.

Layer 2 is a lexical-semantic proxy, not an entailment proof: it catches
citations that point at unrelated code, but a claim can still be wrong
while sharing vocabulary with its citation. The threshold is calibrated
on the benchmark (genuine vs. cross-case mismatched citations) in the
eval runner.
"""
import math
import re

from codelens.indexing.bm25 import tokenize_code
from codelens.models import CitationCheck, FileRecord

# Calibrated on the benchmark (623 genuine vs. 623 cross-case mismatched
# citations across the codelens/requests/flask datasets): at 0.35, ~93% of
# genuine citations pass and ~43% of mismatched citations are flagged.
DEFAULT_SUPPORT_THRESHOLD = 0.35

_CITATION_RE = re.compile(r"\[([^\[\]\r\n]+?):(-?[0-9]+)(?:-(-?[0-9]+))?\]")


def normalize_path(path: str) -> str:
    path = path.replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path


def extract_claim(prose: str, start: int, end: int) -> str:
    """Return the claim carrying the citation at ``prose[start:end]``.

    Citations are line-anchored (bullets, headings), so extraction works
    within the citation's line and then narrows to the sentence segment
    around it. A period only ends a sentence when followed by a space or
    end-of-line, so file names like ``tools.py`` do not truncate claims.
    Heading lines carry structural citations (e.g. an excerpt heading),
    not claims, and yield an empty claim (left unassessed).
    """
    line_start = prose.rfind("\n", 0, start) + 1
    line_end = prose.find("\n", end)
    if line_end == -1:
        line_end = len(prose)
    line = prose[line_start:line_end]
    if line.lstrip().startswith("#"):
        return ""
    rel_start, rel_end = start - line_start, end - line_start

    def is_boundary(i: int) -> bool:
        if line[i] in "。！？；":
            return True
        return line[i] in ".!?;" and (i + 1 >= len(line) or line[i + 1] == " ")

    left = 0
    for i in range(rel_start - 1, -1, -1):
        if is_boundary(i):
            left = i + 1
            break
    right = len(line)
    for i in range(rel_end, len(line)):
        if is_boundary(i):
            right = i
            break
    claim = _CITATION_RE.sub("", line[left:right])
    return claim.strip(" -*#>`\t")


class TfidfSupportScorer:
    """IDF-weighted coverage of claim code-tokens by the cited lines.

    Rare identifier tokens (function/class names) dominate the score, so a
    claim about ``verify_citations`` scores high only when the cited lines
    actually contain that vocabulary. Tokens absent from the indexed
    corpus vocabulary are ignored (they carry no evidence either way), as
    are ultra-common tokens appearing in more than ``max_df_fraction`` of
    chunks (``def``/``return``-style vocabulary inflates mismatched
    citations without discriminating support).
    """

    def __init__(self, embedder, max_df_fraction: float = 0.25) -> None:
        # embedder: LocalVectorEmbedder already fit on the chunk corpus.
        # Its df table is keyed by feature strings ("w:<token>", "g:<gram>");
        # support scoring uses the word features only.
        self._df = embedder.df
        self._count = embedder.count
        self._max_df = max(2, int(embedder.count * max_df_fraction))

    def _idf(self, token: str) -> float:
        return 1 + math.log((self._count + 1) / (self._df["w:" + token] + 1))

    def score(self, claim: str, cited_text: str) -> float | None:
        claim_tokens = {
            t for t in tokenize_code(claim)
            if 0 < self._df.get("w:" + t, 0) <= self._max_df
        }
        if not claim_tokens:
            return None
        cited_tokens = set(tokenize_code(cited_text))
        total = sum(self._idf(t) for t in claim_tokens)
        hit = sum(self._idf(t) for t in claim_tokens & cited_tokens)
        return hit / total if total else None


def verify_citations(
    text: str,
    files_by_path: dict[str, FileRecord],
    support_scorer: TfidfSupportScorer | None = None,
    support_threshold: float = DEFAULT_SUPPORT_THRESHOLD,
) -> tuple[list[CitationCheck], float]:
    # Strip fenced code blocks so code excerpts (e.g. Python slices or example strings)
    # are not mistaken for inline answer citations.
    prose = re.sub(r"```[\s\S]*?```", "", text)
    checks = []
    seen = set()
    for match in _CITATION_RE.finditer(prose):
        path = normalize_path(match[1])
        first, last = int(match[2]), int(match[3] or match[2])
        key = path, first, last
        if key in seen:
            continue
        seen.add(key)
        file = files_by_path.get(path)
        valid = file is not None and 1 <= first <= last <= file.line_count
        reason = "" if valid else ("File not indexed" if file is None else "Invalid line range")
        claim = extract_claim(prose, match.start(), match.end())
        support_score: float | None = None
        supported: bool | None = None
        if valid and support_scorer is not None and claim:
            cited_text = "\n".join(file.content.splitlines()[first - 1:last])
            support_score = support_scorer.score(claim, cited_text)
            if support_score is not None:
                supported = support_score >= support_threshold
        checks.append(CitationCheck(raw=match[0], file_path=path, start_line=first,
                                    end_line=last, valid=valid, reason=reason,
                                    claim=claim, support_score=support_score,
                                    supported=supported))
    return checks, sum(c.valid for c in checks) / len(checks) if checks else 1.0


def support_rate(checks: list[CitationCheck]) -> float:
    """Fraction of assessed citations judged supported (1.0 if none assessed)."""
    assessed = [c for c in checks if c.supported is not None]
    if not assessed:
        return 1.0
    return sum(1 for c in assessed if c.supported) / len(assessed)
