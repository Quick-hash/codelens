"""Tests for the AST learning roadmap, knowledge extractor, study-note export, and explain intent."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from codelens.analysis.learning import build_learning_guide, render_study_notes_markdown
from codelens.config import Settings
from codelens.web.app import create_app
from codelens.workspace import CodeLensWorkspace

REPO_ROOT = str(Path(__file__).resolve().parents[1])


def _offline_settings() -> Settings:
    return Settings(api_key="", embedding_api_key="", embedding_model="")


def test_learning_guide_and_study_notes_markdown():
    ws = CodeLensWorkspace.from_source(REPO_ROOT, settings=_offline_settings())
    guide = build_learning_guide(ws.summary, ws.files, ws.chunks, ws.graph)

    tech_names = {item["name"] for item in guide["tech_stack"]}
    assert "FastAPI" in tech_names
    assert "Pydantic" in tech_names
    assert "Python AST" in tech_names

    assert len(guide["roadmap"]) >= 3
    assert len(guide["knowledge_points"]) >= 6
    assert len(guide["layers"]) >= 4

    md_zh = render_study_notes_markdown(ws.summary, guide, lang="zh")
    assert "推荐阅读路线" in md_zh
    assert "核心知识点清单" in md_zh

    md_en = render_study_notes_markdown(ws.summary, guide, lang="en")
    assert "Recommended Reading Roadmap" in md_en
    assert "Key Engineering Knowledge Points" in md_en


def test_learning_symbol_export_and_file_explain_apis():
    app = create_app(default_repo=REPO_ROOT, settings=_offline_settings())
    client = TestClient(app)

    r_repo = client.get("/api/repo")
    assert r_repo.status_code == 200
    data = r_repo.json()
    repo_id = data["summary"]["repo_id"]
    assert "learning" in data
    assert data["learning"]["roadmap"]
    assert data["learning"]["knowledge_points"]
    assert data["learning"]["layers"]

    # Symbol outline API
    r_sym = client.get(
        "/api/files/symbols",
        params={"file_path": "codelens/indexing/hybrid.py", "repo_id": repo_id},
    )
    assert r_sym.status_code == 200
    sym_names = [s["symbol_name"] for s in r_sym.json()["symbols"]]
    assert "HybridRetriever" in sym_names
    assert "HybridRetriever.search" in sym_names

    # Export Markdown notes API
    r_exp = client.get("/api/export/notes", params={"lang": "zh", "repo_id": repo_id})
    assert r_exp.status_code == 200
    assert "text/markdown" in r_exp.headers["content-type"]
    assert "attachment;" in r_exp.headers["content-disposition"]
    assert "推荐阅读路线" in r_exp.text

    # Direct file & symbol walkthrough via Agent
    r_explain = client.post(
        "/api/ask",
        json={
            "question": "讲解 codelens/indexing/hybrid.py 中的 HybridRetriever.search 函数是如何实现的？",
            "top_k": 5,
            "repo_id": repo_id,
        },
    )
    assert r_explain.status_code == 200
    ans = r_explain.json()
    assert "HybridRetriever.search" in ans["answer"]
    assert ans["citation_accuracy"] == 1.0
    assert any(c["file_path"] == "codelens/indexing/hybrid.py" for c in ans["citations"])
