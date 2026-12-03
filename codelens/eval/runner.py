"""Automated ablation evaluation runner for CodeLens retrieval and citations."""

from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

from codelens.agent.verifier import DEFAULT_SUPPORT_THRESHOLD, TfidfSupportScorer
from codelens.config import Settings
from codelens.eval.dataset import CODELENS_EVAL_CASES, EvalCase
from codelens.eval.external_datasets import EXTERNAL_DATASETS, PINNED_REVISIONS
from codelens.workspace import CodeLensWorkspace

MODES: tuple[str, ...] = ("bm25", "vector", "hybrid", "hybrid_graph")

DATASETS: dict[str, tuple[EvalCase, ...]] = {
    "codelens": CODELENS_EVAL_CASES,
    **EXTERNAL_DATASETS,
}


def _matching_cases(
    cases: tuple[EvalCase, ...], indexed_paths: set[str]
) -> tuple[EvalCase, ...]:
    return tuple(
        c for c in cases if any(fp in indexed_paths for fp in c.expected_files)
    )


def select_dataset(
    indexed_paths: set[str],
    datasets: dict[str, tuple[EvalCase, ...]] | None = None,
) -> tuple[str, tuple[EvalCase, ...]]:
    """Pick the dataset whose expected files best match the indexed repo.

    Scoring by matching-case count lets ``codelens eval <any-repo>`` choose
    the right benchmark without configuration, and keeps external-repo
    results honest: a dataset only wins when its ground-truth files are
    actually present in the target repository.
    """
    best_name, best_cases = "", ()
    for name, cases in (datasets or DATASETS).items():
        matched = _matching_cases(cases, indexed_paths)
        if len(matched) > len(best_cases):
            best_name, best_cases = name, matched
    return best_name, best_cases


@dataclass
class ModeMetrics:
    mode: str
    top_k: int
    total_cases: int
    recall_at_k: float
    hit_rate_at_k: float
    mrr_at_k: float
    avg_latency_ms: float


@dataclass
class EvalReport:
    repo_name: str
    dataset: str
    file_count: int
    chunk_count: int
    edge_count: int
    top_k: int
    modes: list[ModeMetrics]
    agent_cases: int
    agent_citation_accuracy: float
    agent_avg_citations: float
    agent_avg_latency_ms: float
    agent_support_rate: float = 1.0
    agent_mismatch_flag_rate: float = 0.0
    support_threshold: float = DEFAULT_SUPPORT_THRESHOLD
    vector_backend: str = "hash-tfidf"

    def to_dict(self) -> dict[str, Any]:
        return {
            "repo_name": self.repo_name,
            "dataset": self.dataset,
            "pinned_revision": PINNED_REVISIONS.get(self.dataset),
            "file_count": self.file_count,
            "chunk_count": self.chunk_count,
            "edge_count": self.edge_count,
            "top_k": self.top_k,
            "modes": [asdict(m) for m in self.modes],
            "agent_cases": self.agent_cases,
            "agent_citation_accuracy": self.agent_citation_accuracy,
            "agent_avg_citations": self.agent_avg_citations,
            "agent_avg_latency_ms": self.agent_avg_latency_ms,
            "agent_support_rate": self.agent_support_rate,
            "agent_mismatch_flag_rate": self.agent_mismatch_flag_rate,
            "support_threshold": self.support_threshold,
            "vector_backend": self.vector_backend,
        }


def _evaluate_mode(
    ws: CodeLensWorkspace,
    cases: tuple[EvalCase, ...],
    mode: str,
    top_k: int,
) -> ModeMetrics:
    recall_sum = 0.0
    hit_count = 0
    mrr_sum = 0.0
    latencies: list[float] = []

    for case in cases:
        t0 = perf_counter()
        hits = ws.retriever.search(case.query, top_k=top_k, mode=mode)
        latencies.append((perf_counter() - t0) * 1000.0)

        # Preserve unique ranked file order from top_k chunk hits
        ranked_files: list[str] = []
        for hit in hits:
            fp = hit.chunk.file_path
            if fp not in ranked_files:
                ranked_files.append(fp)

        expected = set(case.expected_files)
        found = expected.intersection(ranked_files)
        recall_sum += len(found) / max(1, len(expected))
        if found:
            hit_count += 1
        rr = 0.0
        for rank, fp in enumerate(ranked_files, start=1):
            if fp in expected:
                rr = 1.0 / rank
                break
        mrr_sum += rr

    n = max(1, len(cases))
    return ModeMetrics(
        mode=mode,
        top_k=top_k,
        total_cases=len(cases),
        recall_at_k=round(recall_sum / n, 4),
        hit_rate_at_k=round(hit_count / n, 4),
        mrr_at_k=round(mrr_sum / n, 4),
        avg_latency_ms=round(sum(latencies) / n, 2),
    )


async def _evaluate_agent_citations(
    ws: CodeLensWorkspace,
    cases: tuple[EvalCase, ...],
    top_k: int,
) -> tuple[float, float, float, float, float]:
    """Measure citation resolution, support, and mismatch detection.

    Support rate is the fraction of assessed genuine citations whose claim
    is judged supported by the cited lines. The mismatch probe re-scores
    each claim against a different file's cited lines (cross-case rotation)
    and reports how often the checker flags the wrong citation — a
    synthetic stand-in for hallucinated citation targets.
    """
    total_citations = 0
    valid_citations = 0
    latencies: list[float] = []
    assessed: list[tuple[str, str, str]] = []  # (claim, file_path, cited_text)
    supported = 0

    for case in cases:
        ans = await ws.agent.ask(case.query, top_k=top_k, mode="hybrid_graph")
        latencies.append(ans.latency_ms)
        total_citations += len(ans.citations)
        valid_citations += sum(1 for c in ans.citations if c.valid)
        for check in ans.citations:
            if check.valid and check.supported is not None:
                supported += 1 if check.supported else 0
                file = ws.toolbox.files_by_path[check.file_path]
                cited = "\n".join(
                    file.content.splitlines()[check.start_line - 1:check.end_line]
                )
                assessed.append((check.claim, check.file_path, cited))

    accuracy = (valid_citations / total_citations) if total_citations else 0.0
    avg_cites = total_citations / max(1, len(cases))
    avg_ms = sum(latencies) / max(1, len(cases))
    support = (supported / len(assessed)) if assessed else 1.0

    scorer = TfidfSupportScorer(ws.retriever.vector.local)
    flagged = 0
    probed = 0
    n = len(assessed)
    for i, (claim, file_path, _cited) in enumerate(assessed):
        for step in range(1, n):
            _claim2, file_path2, cited2 = assessed[(i + step) % n]
            if file_path2 != file_path:
                score = scorer.score(claim, cited2)
                if score is not None:
                    probed += 1
                    flagged += 1 if score < DEFAULT_SUPPORT_THRESHOLD else 0
                break
    flag_rate = (flagged / probed) if probed else 0.0
    return (
        round(accuracy, 4),
        round(avg_cites, 2),
        round(avg_ms, 2),
        round(support, 4),
        round(flag_rate, 4),
    )


def run_evaluation(
    source: str | Path = ".",
    top_k: int = 5,
    cases: tuple[EvalCase, ...] | None = None,
    dataset: str | None = None,
    local_embedding_model: str | None = None,
) -> EvalReport:
    """Run all 4 retrieval ablations and offline agent citation verification.

    Dataset resolution: explicit ``cases`` win (reported as ``custom``);
    otherwise ``dataset`` names a registered set; otherwise the set whose
    expected files best match the indexed repository is auto-selected
    (CodeLens self-benchmark or an external-repo set such as requests).

    ``local_embedding_model`` selects a local semantic embedding backend
    (fastembed) for the vector route; when omitted, the zero-dependency
    hashed TF-IDF backend is used.
    """
    # Force deterministic offline settings so CI and local runs are 100% reproducible.
    offline_settings = Settings(
        api_key="",
        embedding_api_key="",
        embedding_model="",
        local_embedding_model=local_embedding_model or "",
    )
    ws = CodeLensWorkspace.from_source(str(source), settings=offline_settings)

    # Exclude README files from the benchmark corpus: the README publishes
    # these benchmark numbers, so indexing it would make the results
    # self-referential — every README edit would shift the measured rankings
    # and the published table would stop reproducing.
    bench_files = [
        f for f in ws.files
        if not Path(f.file_path).name.lower().startswith("readme")
    ]
    if len(bench_files) != len(ws.files):
        kept = {f.file_path for f in bench_files}
        bench_chunks = [c for c in ws.chunks if c.file_path in kept]
        summary = ws.summary.model_copy(update={
            "file_count": len(bench_files),
            "chunk_count": len(bench_chunks),
        })
        ws = CodeLensWorkspace.from_records(
            summary, bench_files, bench_chunks, offline_settings
        )

    # Filter cases whose expected files exist in target repo (supports custom repos cleanly)
    indexed_paths = {f.file_path for f in ws.files}
    if cases is not None:
        dataset_name, active_cases = "custom", _matching_cases(cases, indexed_paths)
    elif dataset is not None:
        if dataset not in DATASETS:
            raise ValueError(f"Unknown eval dataset: {dataset}")
        dataset_name = dataset
        active_cases = _matching_cases(DATASETS[dataset], indexed_paths)
    else:
        dataset_name, active_cases = select_dataset(indexed_paths)
    if not active_cases:
        raise ValueError("No evaluation cases match the indexed repository files.")

    mode_results = [_evaluate_mode(ws, active_cases, mode, top_k=top_k) for mode in MODES]
    cite_acc, avg_cites, agent_ms, support_rate, flag_rate = asyncio.run(
        _evaluate_agent_citations(ws, active_cases, top_k=top_k)
    )

    return EvalReport(
        repo_name=ws.summary.name,
        dataset=dataset_name,
        file_count=ws.summary.file_count,
        chunk_count=ws.summary.chunk_count,
        edge_count=ws.summary.edge_count,
        top_k=top_k,
        modes=mode_results,
        agent_cases=len(active_cases),
        agent_citation_accuracy=cite_acc,
        agent_avg_citations=avg_cites,
        agent_avg_latency_ms=agent_ms,
        agent_support_rate=support_rate,
        agent_mismatch_flag_rate=flag_rate,
        vector_backend=ws.retriever.vector.backend,
    )


def format_markdown_report(report: EvalReport) -> str:
    """Format an EvalReport as a clean GitHub-flavored Markdown table."""
    pinned = PINNED_REVISIONS.get(report.dataset)
    dataset_line = f"- **Dataset**: `{report.dataset}`"
    if pinned:
        dataset_line += (
            f" (pinned upstream revision `{pinned['sha'][:12]}`"
            f" of {pinned['url']}, {pinned['date']})"
        )
    lines = [
        f"### CodeLens Evaluation Benchmark (`{report.repo_name}`)",
        "",
        dataset_line,
        (
            f"- **Indexed Corpus**: {report.file_count} files, "
            f"{report.chunk_count} AST/doc chunks, {report.edge_count} dependency edges"
        ),
        f"- **Benchmark Queries**: {report.agent_cases} cross-file & symbol queries (`top_k={report.top_k}`)",
        f"- **Vector Backend**: `{report.vector_backend}`",
        (
            f"- **End-to-End Agent Citation Verification**: "
            f"**{report.agent_citation_accuracy * 100:.1f}%** verified "
            f"(avg {report.agent_avg_citations} citations/answer, "
            f"avg latency {report.agent_avg_latency_ms:.2f} ms in offline grounded mode)"
        ),
        (
            f"- **Citation Support Check** (threshold {report.support_threshold}): "
            f"**{report.agent_support_rate * 100:.1f}%** of assessed genuine citations "
            f"judged supported by their cited lines; "
            f"**{report.agent_mismatch_flag_rate * 100:.1f}%** of cross-case mismatched "
            f"citations flagged as unsupported"
        ),
        "",
        f"| Retrieval Strategy | Recall@{report.top_k} | HitRate@{report.top_k} | MRR@{report.top_k} | Avg Latency (ms) |",
        "|---|---:|---:|---:|---:|",
    ]
    vector_label = (
        "Vector Only (Local Hash TF-IDF)"
        if report.vector_backend == "hash-tfidf"
        else f"Vector Only ({report.vector_backend})"
    )
    labels = {
        "bm25": "BM25 Only (Code Tokenizer)",
        "vector": vector_label,
        "hybrid": "Hybrid (BM25 + Vector RRF)",
        "hybrid_graph": "**Hybrid + Graph (RRF + 1-hop Boost)**",
    }
    for m in report.modes:
        lines.append(
            f"| {labels.get(m.mode, m.mode)} | {m.recall_at_k * 100:.1f}% | "
            f"{m.hit_rate_at_k * 100:.1f}% | {m.mrr_at_k:.3f} | {m.avg_latency_ms:.2f} |"
        )
    return "\n".join(lines)
