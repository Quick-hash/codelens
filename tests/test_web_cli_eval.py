"""Integration tests for FastAPI routes, security boundaries, SSE, concurrency, CLI, and eval."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from codelens.cli import main as cli_main
from codelens.config import Settings
from codelens.eval.dataset import EvalCase
from codelens.eval.external_datasets import EXTERNAL_DATASETS, PINNED_REVISIONS
from codelens.eval.runner import format_markdown_report, run_evaluation, select_dataset
from codelens.web.app import create_app
from codelens.workspace import CodeLensWorkspace

REPO_ROOT = str(Path(__file__).resolve().parents[1])


def _offline_settings(**overrides) -> Settings:
    return Settings(api_key="", embedding_api_key="", embedding_model="", **overrides)


def test_api_health_load_search_lines_and_ask():
    app = create_app(default_repo=None, settings=_offline_settings(), allowed_root=REPO_ROOT)
    client = TestClient(app)

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"
    assert r_health.json()["repo_loaded"] is False

    assert client.get("/api/repo").status_code == 400

    r_load = client.post("/api/repos/load", json={"source": REPO_ROOT})
    assert r_load.status_code == 200
    body = r_load.json()
    repo_id = body["summary"]["repo_id"]
    assert body["summary"]["file_count"] >= 10
    assert body["summary"]["edge_count"] >= 5
    assert len(body["graph"]["nodes"]) >= 10

    r_search = client.post(
        "/api/search",
        json={"query": "verify_citations line bounds", "top_k": 5, "mode": "hybrid_graph"},
    )
    assert r_search.status_code == 200
    hits = r_search.json()["hits"]
    assert hits and any(h["chunk"]["file_path"] == "codelens/agent/verifier.py" for h in hits)

    r_lines = client.get(
        "/api/files/lines",
        params={"file_path": "codelens/models.py", "start_line": 1, "end_line": 20, "repo_id": repo_id},
    )
    assert r_lines.status_code == 200
    assert r_lines.json()["repo_id"] == repo_id
    assert len(r_lines.json()["lines"]) == 20

    assert client.get("/api/files/lines", params={"file_path": "does/not/exist.py"}).status_code == 404

    r_ask = client.post(
        "/api/ask",
        json={"question": "How does HybridRetriever combine BM25 and vector scores?", "top_k": 5},
    )
    assert r_ask.status_code == 200
    ans = r_ask.json()
    assert ans["mode"] == "offline"
    assert ans["repo_id"] == repo_id
    assert ans["citation_accuracy"] == 1.0
    assert len(ans["citations"]) >= 1
    assert len(ans["steps"]) >= 1


def test_web_allowed_root_blocks_external_paths(tmp_path):
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    (allowed / "ok.py").write_text("def ok():\n    return 1\n", encoding="utf-8")
    (outside / "secret.py").write_text("SECRET = 'nope'\n", encoding="utf-8")

    app = create_app(default_repo=str(allowed), settings=_offline_settings(), allowed_root=allowed)
    client = TestClient(app)

    r_denied = client.post("/api/repos/load", json={"source": str(outside)})
    assert r_denied.status_code == 403
    r_traversal = client.post("/api/repos/load", json={"source": "../outside"})
    assert r_traversal.status_code == 403
    r_ok = client.post("/api/repos/load", json={"source": "."})
    assert r_ok.status_code == 200

    # Preloading default_repo outside explicit allowed_root is rejected at startup
    import pytest as _pytest

    with _pytest.raises(ValueError, match="Access denied"):
        create_app(default_repo=str(outside), settings=_offline_settings(), allowed_root=allowed)

    # Preloading a relative subdirectory without explicit allowed_root resolves cleanly
    rel_app = create_app(default_repo="codelens", settings=_offline_settings())
    assert rel_app.state.codelens.workspace.summary.name == "codelens"

    # Local loopback without allowed_root allows loading any local directory
    local_app = create_app(default_repo=str(allowed), settings=_offline_settings(host="127.0.0.1"))
    local_client = TestClient(local_app)
    assert local_client.post("/api/repos/load", json={"source": str(outside)}).status_code == 200

    # Non-loopback host (e.g. 0.0.0.0) without explicit allowed_root confines loads to default_repo
    net_app = create_app(default_repo=str(allowed), settings=_offline_settings(host="0.0.0.0"))
    net_client = TestClient(net_app)
    assert net_client.post("/api/repos/load", json={"source": str(outside)}).status_code == 403


def test_demo_mode_locks_loading_and_config(tmp_path):
    sample = tmp_path / "sample"
    other = tmp_path / "other"
    sample.mkdir()
    other.mkdir()
    (sample / "demo.py").write_text("def demo():\n    return 1\n", encoding="utf-8")
    (other / "x.py").write_text("def x():\n    return 2\n", encoding="utf-8")

    settings = _offline_settings(demo_mode=True)
    app = create_app(default_repo=str(sample), settings=settings, allowed_root=tmp_path)
    client = TestClient(app)

    assert client.get("/api/health").json()["demo_mode"] is True
    # The bundled sample may be reloaded; anything else is rejected,
    # including other local paths and GitHub URLs.
    assert client.post("/api/repos/load", json={"source": str(sample)}).status_code == 200
    assert client.post("/api/repos/load", json={"source": str(other)}).status_code == 403
    gh = client.post("/api/repos/load", json={"source": "https://github.com/Quick-hash/codelens"})
    assert gh.status_code == 403
    # LLM settings are frozen in demo mode.
    cfg = client.post("/api/config", json={"api_key": "k", "base_url": "https://x", "model": "m"})
    assert cfg.status_code == 403

    # Demo mode without a preloaded sample repository is a startup error.
    import pytest as _pytest

    with _pytest.raises(ValueError, match="Demo mode requires"):
        create_app(default_repo=None, settings=settings, allowed_root=tmp_path)


def test_offline_overview_question_and_runtime_config():
    app = create_app(default_repo=REPO_ROOT, settings=_offline_settings())
    client = TestClient(app)

    r_overview = client.post("/api/ask", json={"question": "这个项目是干什么的？", "top_k": 5})
    assert r_overview.status_code == 200
    ans = r_overview.json()
    assert "项目简介" in ans["answer"]
    assert "CodeLens" in ans["answer"]
    assert ans["citation_accuracy"] == 1.0
    assert any(c["file_path"] == "README_CN.md" for c in ans["citations"])
    assert ans["steps"][0]["tool_name"] == "get_repo_overview"

    # Runtime API config update
    r_cfg = client.post(
        "/api/config",
        json={"api_key": "sk-demo", "base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat"},
    )
    assert r_cfg.status_code == 200
    assert r_cfg.json()["llm_enabled"] is True
    assert r_cfg.json()["model"] == "deepseek-chat"

    # Clearing api_key switches cleanly back to offline mode
    r_off = client.post(
        "/api/config",
        json={"api_key": "", "base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    )
    assert r_off.status_code == 200
    assert r_off.json()["llm_enabled"] is False


def test_snapshot_bound_citations_across_repo_switch(tmp_path):
    repo_a = tmp_path / "repo_a"
    repo_b = tmp_path / "repo_b"
    repo_a.mkdir()
    repo_b.mkdir()
    (repo_a / "shared.py").write_text("def marker():\n    return 'FROM_REPO_A'\n", encoding="utf-8")
    (repo_b / "shared.py").write_text("def marker():\n    return 'FROM_REPO_B'\n", encoding="utf-8")

    app = create_app(default_repo=str(repo_a), settings=_offline_settings(), allowed_root=tmp_path)
    client = TestClient(app)

    id_a = client.get("/api/repo").json()["summary"]["repo_id"]
    id_b = client.post("/api/repos/load", json={"source": str(repo_b)}).json()["summary"]["repo_id"]
    assert id_a != id_b

    # Reloading repo_a after modifying shared.py mints a NEW immutable snapshot ID
    (repo_a / "shared.py").write_text("def marker():\n    return 'FROM_REPO_A_V2'\n", encoding="utf-8")
    id_a_v2 = client.post("/api/repos/load", json={"source": str(repo_a)}).json()["summary"]["repo_id"]
    assert id_a_v2 != id_a

    # Reading old snapshot id_a still returns original v1 content
    res_a = client.get(
        "/api/files/lines",
        params={"file_path": "shared.py", "start_line": 1, "end_line": 5, "repo_id": id_a},
    )
    assert res_a.status_code == 200
    assert "FROM_REPO_A'" in "\n".join(line["text"] for line in res_a.json()["lines"])

    # Asking with explicit repo_id=id_b answers from Repo B even while Repo A v2 is active
    ans_b = client.post(
        "/api/ask",
        json={"question": "What does marker return?", "top_k": 3, "repo_id": id_b},
    )
    assert ans_b.status_code == 200
    assert ans_b.json()["repo_id"] == id_b
    assert "FROM_REPO_B" in ans_b.json()["answer"]

    # Unknown snapshot id returns 404
    res_unknown = client.get(
        "/api/files/lines",
        params={"file_path": "shared.py", "repo_id": "nonexistent00"},
    )
    assert res_unknown.status_code == 404


def test_slow_search_does_not_block_event_loop(tmp_path):
    repo = tmp_path / "slow_repo"
    repo.mkdir()
    (repo / "app.py").write_text("def compute():\n    return 42\n", encoding="utf-8")

    app = create_app(default_repo=str(repo), settings=_offline_settings(), allowed_root=tmp_path)
    ws = app.state.codelens.workspace
    original_search = ws.retriever.search

    def slow_search(*args, **kwargs):
        time.sleep(0.35)
        return original_search(*args, **kwargs)

    ws.retriever.search = slow_search

    async def run_concurrent():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            search_task = asyncio.create_task(
                client.post("/api/search", json={"query": "compute", "top_k": 3, "mode": "bm25"})
            )
            await asyncio.sleep(0.05)
            t0 = time.perf_counter()
            health_resp = await client.get("/api/health")
            health_elapsed = time.perf_counter() - t0
            search_resp = await search_task
            return health_resp.status_code, health_elapsed, search_resp.status_code

    health_status, health_elapsed, search_status = asyncio.run(run_concurrent())
    assert health_status == 200
    assert search_status == 200
    assert health_elapsed < 0.20


def test_offline_agent_respects_max_agent_steps(tmp_path):
    repo = tmp_path / "budget_repo"
    repo.mkdir()
    (repo / "a.py").write_text("import b\ndef alpha():\n    return b.beta()\n", encoding="utf-8")
    (repo / "b.py").write_text("def beta():\n    return 1\n", encoding="utf-8")

    ws = CodeLensWorkspace.from_source(str(repo), settings=_offline_settings(max_agent_steps=1))
    ans = asyncio.run(ws.agent.ask("How does alpha call beta?", top_k=3))
    assert len(ans.steps) == 1
    assert ans.citation_accuracy == 1.0


def test_api_ask_stream_sse_and_html_index():
    app = create_app(default_repo=REPO_ROOT, settings=_offline_settings(), allowed_root=REPO_ROOT)
    client = TestClient(app)

    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "CodeLens" in r_home.text

    with client.stream(
        "POST",
        "/api/ask/stream",
        json={"question": "verify_citations 是如何校验行号的？", "top_k": 5, "mode": "hybrid_graph"},
    ) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        raw = "".join(resp.iter_text())

    events = []
    for block in raw.strip().split("\n\n"):
        data_line = next((line for line in block.splitlines() if line.startswith("data:")), None)
        if data_line:
            events.append(json.loads(data_line[5:].strip()))

    event_types = [e["type"] for e in events]
    assert "step" in event_types
    assert "token" in event_types
    assert event_types[-1] == "done"
    done_payload = events[-1]["data"]
    assert done_payload["citation_accuracy"] == 1.0
    assert done_payload["citations"]
    assert done_payload["repo_id"]


def test_eval_runner_and_cli(capsys):
    report = run_evaluation(source=REPO_ROOT, top_k=5)
    assert report.agent_cases >= 30
    assert len(report.modes) == 4
    assert report.agent_citation_accuracy == 1.0
    assert report.agent_support_rate >= 0.85
    assert 0.0 <= report.agent_mismatch_flag_rate <= 1.0
    md = format_markdown_report(report)
    assert "Hybrid + Graph" in md
    assert "Citation Support Check" in md

    assert cli_main(["index", REPO_ROOT, "--json"]) == 0
    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert parsed["summary"]["file_count"] >= 10

    assert (
        cli_main(
            ["eval", REPO_ROOT, "--quiet", "--min-recall", "0.70", "--min-citation-accuracy", "0.95"]
        )
        == 0
    )
    eval_out = capsys.readouterr().out
    assert "eval ok:" in eval_out

    assert cli_main(["eval", REPO_ROOT, "--quiet", "--min-recall", "0.999"]) == 2


def test_eval_corpus_excludes_readme_and_is_stable_under_readme_edits(tmp_path):
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "core.py").write_text(
        '"""Core helpers."""\n\n\ndef compute_widget_score(values):\n'
        '    """Compute the widget score for a list of values."""\n'
        "    return sum(values) / max(1, len(values))\n",
        encoding="utf-8",
    )
    readme = tmp_path / "README.md"
    readme.write_text("# Demo\n\nBenchmark table placeholder.\n", encoding="utf-8")

    cases = (
        EvalCase(
            "t1",
            "How does compute_widget_score calculate the widget score?",
            ("pkg/core.py",),
            "test",
        ),
    )
    first = run_evaluation(source=tmp_path, top_k=5, cases=cases)
    # README.md is published benchmark output, not benchmark corpus.
    assert first.file_count == 2

    readme.write_text(
        "# Demo\n\nCompletely rewritten benchmark narrative with new numbers 0.123 0.456.\n",
        encoding="utf-8",
    )
    second = run_evaluation(source=tmp_path, top_k=5, cases=cases)
    assert [m.recall_at_k for m in second.modes] == [m.recall_at_k for m in first.modes]
    assert [m.mrr_at_k for m in second.modes] == [m.mrr_at_k for m in first.modes]
    assert second.agent_citation_accuracy == first.agent_citation_accuracy


def test_select_dataset_picks_best_matching_external_set():
    flask_paths = {fp for c in EXTERNAL_DATASETS["flask"] for fp in c.expected_files}
    name, cases = select_dataset(flask_paths)
    assert name == "flask"
    assert len(cases) == len(EXTERNAL_DATASETS["flask"])

    requests_paths = {fp for c in EXTERNAL_DATASETS["requests"] for fp in c.expected_files}
    name, cases = select_dataset(requests_paths)
    assert name == "requests"
    assert len(cases) == len(EXTERNAL_DATASETS["requests"])

    name, cases = select_dataset({"unrelated/module.py"})
    assert cases == ()


def test_external_datasets_are_well_formed_and_pinned():
    for name, cases in EXTERNAL_DATASETS.items():
        assert name in PINNED_REVISIONS
        assert len(PINNED_REVISIONS[name]["sha"]) == 40
        ids = [c.case_id for c in cases]
        assert len(ids) == len(set(ids)), f"duplicate case ids in {name}"
        assert len(cases) >= 15
        for case in cases:
            assert case.expected_files
            assert all(fp.endswith(".py") for fp in case.expected_files)
