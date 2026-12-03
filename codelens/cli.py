"""Command-line interface for CodeLens."""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import replace
import json
import sys
from pathlib import Path

import uvicorn

from codelens import __version__
from codelens.config import load_settings
from codelens.eval.runner import format_markdown_report, run_evaluation
from codelens.web.app import create_app
from codelens.workspace import CodeLensWorkspace


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codelens",
        description="CodeLens — AST-powered Hybrid RAG & Citation-Verified Codebase Analysis Agent",
    )
    parser.add_argument("--version", action="version", version=f"codelens {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="Launch the FastAPI server and interactive Web Console")
    p_serve.add_argument("source", nargs="?", default=".", help="Repository path or GitHub URL to preload")
    p_serve.add_argument("--host", default=None, help="Bind host (default from env or 127.0.0.1)")
    p_serve.add_argument("--port", type=int, default=None, help="Bind port (default from env or 8000)")
    p_serve.add_argument(
        "--allowed-root",
        default=None,
        help="Optional directory boundary restricting local repo loads via Web UI",
    )

    p_index = sub.add_parser("index", help="Index a repository and print architecture stats")
    p_index.add_argument("source", nargs="?", default=".", help="Local directory or GitHub URL")
    p_index.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_ask = sub.add_parser("ask", help="Ask the citation-verified agent a question about a repository")
    p_ask.add_argument("source", help="Local directory or GitHub URL")
    p_ask.add_argument("question", help="Question to ask about the codebase")
    p_ask.add_argument(
        "--mode",
        choices=("bm25", "vector", "hybrid", "hybrid_graph"),
        default="hybrid_graph",
        help="Retrieval strategy",
    )
    p_ask.add_argument("--top-k", type=int, default=6, help="Number of chunks to retrieve")

    p_eval = sub.add_parser("eval", help="Run 4-way retrieval ablation and citation benchmark")
    p_eval.add_argument("source", nargs="?", default=".", help="Repository path to evaluate")
    p_eval.add_argument("--top-k", type=int, default=5, help="Top-K cutoff for Recall/MRR")
    p_eval.add_argument(
        "--dataset",
        choices=["auto", "codelens", "requests", "flask"],
        default="auto",
        help="Eval dataset (auto selects by matching expected files)",
    )
    p_eval.add_argument("--json-out", type=Path, default=None, help="Optional path to save JSON report")
    p_eval.add_argument("--min-recall", type=float, default=None, help="Fail if hybrid_graph Recall@K is below threshold")
    p_eval.add_argument(
        "--min-citation-accuracy",
        type=float,
        default=None,
        help="Fail if verified citation accuracy is below threshold",
    )
    p_eval.add_argument(
        "--min-support-rate",
        type=float,
        default=None,
        help="Fail if genuine citation support rate is below threshold",
    )
    p_eval.add_argument(
        "--local-embedding-model",
        default=None,
        help="Local semantic embedding model for the vector route (fastembed), e.g. BAAI/bge-small-en-v1.5",
    )
    p_eval.add_argument("--quiet", action="store_true", help="Print compact summary only")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = load_settings()

    if args.command == "serve":
        host = args.host or settings.host
        port = args.port or settings.port
        allowed_root = Path(args.allowed_root).expanduser().resolve() if args.allowed_root else settings.allowed_root
        runtime_settings = replace(settings, host=host, port=port, allowed_root=allowed_root)
        app = create_app(default_repo=args.source, settings=runtime_settings, allowed_root=allowed_root)
        uvicorn.run(app, host=host, port=port, log_level="info")
        return 0

    if args.command == "index":
        ws = CodeLensWorkspace.from_source(args.source, settings)
        hubs = ws.graph.get_hub_files(top_k=5)
        if args.as_json:
            payload = {
                "summary": ws.summary.model_dump(),
                "hubs": [h.model_dump() for h in hubs],
            }
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            s = ws.summary
            print(f"Repository : {s.name} ({s.source})")
            print(f"Files      : {s.file_count}  |  Lines: {s.total_lines}")
            print(f"AST Chunks : {s.chunk_count}  |  Graph Edges: {s.edge_count}")
            print(f"Languages  : {s.languages}")
            if hubs:
                print("Top Hubs   :")
                for h in hubs:
                    print(f"  - {h.id} (in={h.in_degree}, out={h.out_degree}, complexity={h.complexity})")
        return 0

    if args.command == "ask":
        ws = CodeLensWorkspace.from_source(args.source, settings)
        ans = asyncio.run(ws.agent.ask(args.question, top_k=args.top_k, mode=args.mode))
        print(ans.answer)
        print(
            f"\n[mode={ans.mode} | model={ans.model} | "
            f"citations={len(ans.citations)} ({ans.citation_accuracy * 100:.0f}% valid) | "
            f"latency={ans.latency_ms:.1f}ms]"
        )
        return 0

    if args.command == "eval":
        report = run_evaluation(
            source=args.source,
            top_k=args.top_k,
            dataset=None if args.dataset == "auto" else args.dataset,
            local_embedding_model=args.local_embedding_model,
        )
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(
                json.dumps(report.to_dict(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        best = report.modes[-1]
        if args.quiet:
            print(
                f"eval ok: {report.agent_cases} cases | "
                f"hybrid_graph Recall@{report.top_k}={best.recall_at_k * 100:.1f}% "
                f"MRR={best.mrr_at_k:.3f} | citations={report.agent_citation_accuracy * 100:.1f}% "
                f"| support={report.agent_support_rate * 100:.1f}% "
                f"mismatch-flag={report.agent_mismatch_flag_rate * 100:.1f}%"
            )
        else:
            print(format_markdown_report(report))
        if args.min_recall is not None and best.recall_at_k < args.min_recall:
            print(
                f"Eval gate failed: hybrid_graph Recall@{report.top_k}={best.recall_at_k:.4f} < {args.min_recall:.4f}",
                file=sys.stderr,
            )
            return 2
        if (
            args.min_citation_accuracy is not None
            and report.agent_citation_accuracy < args.min_citation_accuracy
        ):
            print(
                f"Eval gate failed: citation_accuracy={report.agent_citation_accuracy:.4f} < {args.min_citation_accuracy:.4f}",
                file=sys.stderr,
            )
            return 2
        if (
            args.min_support_rate is not None
            and report.agent_support_rate < args.min_support_rate
        ):
            print(
                f"Eval gate failed: support_rate={report.agent_support_rate:.4f} < {args.min_support_rate:.4f}",
                file=sys.stderr,
            )
            return 2
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
