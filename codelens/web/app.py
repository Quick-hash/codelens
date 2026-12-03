"""FastAPI application serving REST, SSE streaming, and the embedded Web UI."""

from __future__ import annotations

import asyncio
import json
from collections import OrderedDict
from dataclasses import replace
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from codelens import __version__
from codelens.agent.llm_client import LLMClient
from codelens.analysis.learning import build_learning_guide, render_study_notes_markdown
from codelens.config import Settings, load_settings
from codelens.ingestion.repo_loader import is_github_url
from codelens.workspace import CodeLensWorkspace

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_SNAPSHOTS = 5
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

RetrievalMode = Literal["bm25", "vector", "hybrid", "hybrid_graph"]


class LoadRepoRequest(BaseModel):
    source: str = Field(..., min_length=1, description="Local directory path or HTTPS GitHub URL")


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=6, ge=1, le=20)
    mode: RetrievalMode = "hybrid_graph"
    repo_id: str | None = None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    top_k: int = Field(default=6, ge=1, le=15)
    mode: RetrievalMode = "hybrid_graph"
    repo_id: str | None = None


class ConfigUpdateRequest(BaseModel):
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"


class _AppState:
    def __init__(
        self,
        settings: Settings,
        allowed_root: Path | None,
        workspace: CodeLensWorkspace | None = None,
        demo_source: str | None = None,
    ):
        self.settings = settings
        self.allowed_root = allowed_root
        self.workspace = workspace
        # In demo mode only the preloaded sample repository may be (re)loaded
        # and LLM settings are frozen, so a public deployment cannot be
        # turned into an arbitrary clone/index service.
        self.demo_source = demo_source if settings.demo_mode else None
        self.snapshots: OrderedDict[str, CodeLensWorkspace] = OrderedDict()
        if workspace is not None:
            self.register_workspace(workspace)
        self.lock = asyncio.Lock()

    def register_workspace(self, ws: CodeLensWorkspace) -> None:
        base_id = ws.summary.repo_id.split("-")[0]
        snapshot_id = f"{base_id}-{uuid4().hex}"
        while snapshot_id in self.snapshots:
            snapshot_id = f"{base_id}-{uuid4().hex}"
        ws.summary = ws.summary.model_copy(update={"repo_id": snapshot_id})
        self.snapshots[snapshot_id] = ws
        self.snapshots.move_to_end(snapshot_id)
        while len(self.snapshots) > MAX_SNAPSHOTS:
            self.snapshots.popitem(last=False)
        self.workspace = ws

    def update_llm_settings(self, api_key: str, base_url: str, model: str) -> None:
        clean_base = (base_url.strip() or "https://api.openai.com/v1").rstrip("/")
        clean_model = model.strip() or "gpt-4o-mini"
        self.settings = replace(
            self.settings,
            api_key=api_key.strip(),
            base_url=clean_base,
            model=clean_model,
        )
        new_llm = LLMClient(self.settings)
        for ws in self.snapshots.values():
            ws.agent.settings = self.settings
            ws.agent.llm = new_llm


def _serialize_workspace(ws: CodeLensWorkspace) -> dict[str, Any]:
    learning = getattr(ws, "_learning_cache", None)
    if learning is None:
        learning = build_learning_guide(ws.summary, ws.files, ws.chunks, ws.graph)
        setattr(ws, "_learning_cache", learning)
    return {
        "summary": ws.summary.model_dump(),
        "graph": ws.graph.to_data().model_dump(),
        "files": ws.list_files(),
        "hubs": [node.model_dump() for node in ws.graph.get_hub_files(top_k=6)],
        "learning": learning,
    }


def _require_workspace(state: _AppState, repo_id: str | None = None) -> CodeLensWorkspace:
    if repo_id is not None:
        ws = state.snapshots.get(repo_id)
        if ws is None:
            raise HTTPException(
                status_code=404,
                detail=f"Repository snapshot '{repo_id}' is not loaded or has expired.",
            )
        return ws
    if state.workspace is None:
        raise HTTPException(status_code=400, detail="No repository loaded yet. Load a repository first.")
    return state.workspace


def _validate_web_source(source: str, allowed_root: Path | None) -> str:
    """Validate Web API repository sources and enforce allowed_root when configured."""
    cleaned = source.strip()
    if is_github_url(cleaned):
        return cleaned
    if "://" in cleaned or not cleaned:
        raise HTTPException(
            status_code=400,
            detail="Expected a local directory path or an HTTPS GitHub URL.",
        )
    candidate = Path(cleaned).expanduser()
    if allowed_root is not None:
        resolved = (allowed_root / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()
        if not resolved.is_relative_to(allowed_root):
            raise HTTPException(
                status_code=403,
                detail=f"Access denied: local path must be within allowed root '{allowed_root}'.",
            )
        return str(resolved)
    resolved = candidate.resolve() if candidate.is_absolute() else (Path.cwd() / candidate).resolve()
    return str(resolved)


def create_app(
    default_repo: str | None = None,
    settings: Settings | None = None,
    allowed_root: str | Path | None = None,
) -> FastAPI:
    """Create and configure the CodeLens FastAPI application."""
    cfg = settings or load_settings()
    effective_root: Path | None
    if allowed_root is not None:
        effective_root = Path(allowed_root).expanduser().resolve()
    elif cfg.allowed_root is not None:
        effective_root = cfg.allowed_root.expanduser().resolve()
    elif cfg.host.strip().lower() not in LOOPBACK_HOSTS:
        # When exposed on non-loopback interfaces (e.g. 0.0.0.0), confine local reads by default.
        if default_repo and not is_github_url(default_repo.strip()):
            effective_root = Path(default_repo).expanduser().resolve()
        else:
            effective_root = Path.cwd().resolve()
    else:
        # Local personal use on 127.0.0.1/localhost: allow indexing any local directory.
        effective_root = None

    initial_ws = None
    validated_default: str | None = None
    if default_repo:
        default_source = default_repo.strip()
        if default_source and not is_github_url(default_source) and "://" not in default_source:
            default_source = str(Path(default_source).expanduser().resolve())
        try:
            validated_default = _validate_web_source(default_source, effective_root)
        except HTTPException as exc:
            raise ValueError(exc.detail) from exc
        initial_ws = CodeLensWorkspace.from_source(validated_default, cfg)
    if cfg.demo_mode and initial_ws is None:
        raise ValueError("Demo mode requires a preloaded sample repository (default_repo).")
    state = _AppState(
        settings=cfg, allowed_root=effective_root, workspace=initial_ws,
        demo_source=validated_default,
    )

    app = FastAPI(
        title="CodeLens",
        version=__version__,
        description="AST-powered Hybrid RAG & Citation-Verified Codebase Analysis Agent",
    )
    app.state.codelens = state

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "llm_enabled": state.settings.llm_enabled,
            "model": state.settings.model if state.settings.llm_enabled else "offline-grounded",
            "base_url": state.settings.base_url,
            "repo_loaded": state.workspace is not None,
            "repo_name": state.workspace.summary.name if state.workspace else None,
            "repo_id": state.workspace.summary.repo_id if state.workspace else None,
            "allowed_root": str(state.allowed_root) if state.allowed_root else None,
            "demo_mode": state.settings.demo_mode,
        }

    @app.post("/api/config")
    async def update_config(payload: ConfigUpdateRequest) -> dict[str, Any]:
        if state.settings.demo_mode:
            raise HTTPException(
                status_code=403,
                detail="LLM settings are frozen in demo mode.",
            )
        async with state.lock:
            state.update_llm_settings(payload.api_key, payload.base_url, payload.model)
        return {
            "status": "ok",
            "llm_enabled": state.settings.llm_enabled,
            "model": state.settings.model if state.settings.llm_enabled else "offline-grounded",
            "base_url": state.settings.base_url,
        }

    @app.get("/api/repo")
    async def get_repo() -> dict[str, Any]:
        ws = _require_workspace(state)
        return _serialize_workspace(ws)

    @app.post("/api/repos/load")
    async def load_repo(payload: LoadRepoRequest) -> dict[str, Any]:
        validated_source = _validate_web_source(payload.source, state.allowed_root)
        if state.settings.demo_mode and validated_source != state.demo_source:
            raise HTTPException(
                status_code=403,
                detail="Demo mode: only the bundled sample repository can be loaded.",
            )
        async with state.lock:
            try:
                ws = await asyncio.to_thread(
                    CodeLensWorkspace.from_source, validated_source, state.settings
                )
            except (FileNotFoundError, NotADirectoryError) as exc:
                raise HTTPException(status_code=404, detail=f"Repository path not found: {exc}") from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"Failed to load repository: {exc}") from exc
            state.register_workspace(ws)
            return _serialize_workspace(ws)

    @app.get("/api/files/lines")
    async def get_file_lines(
        file_path: str = Query(..., min_length=1),
        start_line: int = Query(1, ge=1),
        end_line: int = Query(120, ge=1),
        repo_id: str | None = Query(None, min_length=1),
    ) -> dict[str, Any]:
        ws = _require_workspace(state, repo_id=repo_id)
        file_record = ws.get_file(file_path)
        if file_record is None:
            raise HTTPException(status_code=404, detail=f"File not found in index: {file_path}")
        if file_record.line_count == 0:
            return {
                "repo_id": ws.summary.repo_id,
                "file_path": file_record.file_path,
                "language": file_record.language,
                "start_line": 1,
                "end_line": 0,
                "total_lines": 0,
                "lines": [],
            }
        clamped_start = min(start_line, file_record.line_count)
        clamped_end = min(max(clamped_start, end_line), file_record.line_count, clamped_start + 399)
        raw_lines = file_record.content.splitlines()
        selected = [
            {"line": idx, "text": raw_lines[idx - 1]}
            for idx in range(clamped_start, clamped_end + 1)
        ]
        return {
            "repo_id": ws.summary.repo_id,
            "file_path": file_record.file_path,
            "language": file_record.language,
            "start_line": clamped_start,
            "end_line": clamped_end,
            "total_lines": file_record.line_count,
            "lines": selected,
        }

    @app.get("/api/files/symbols")
    async def get_file_symbols(
        file_path: str = Query(..., min_length=1),
        repo_id: str | None = Query(None, min_length=1),
    ) -> dict[str, Any]:
        ws = _require_workspace(state, repo_id=repo_id)
        file_record = ws.get_file(file_path)
        if file_record is None:
            raise HTTPException(status_code=404, detail=f"File not found in index: {file_path}")
        symbols = [
            {
                "symbol_name": ch.symbol_name,
                "symbol_type": ch.symbol_type,
                "start_line": ch.start_line,
                "end_line": ch.end_line,
                "signature": ch.signature,
                "docstring": ch.docstring.strip().splitlines()[0] if ch.docstring.strip() else "",
                "complexity": ch.complexity,
                "calls": ch.calls[:12],
                "decorators": ch.decorators,
            }
            for ch in ws.chunks
            if ch.file_path == file_record.file_path and ch.symbol_type != "module"
        ]
        neighbors = ws.graph.get_neighbors(file_record.file_path, hops=1)
        return {
            "repo_id": ws.summary.repo_id,
            "file_path": file_record.file_path,
            "language": file_record.language,
            "line_count": file_record.line_count,
            "complexity": file_record.complexity,
            "symbols": symbols,
            "neighbors": neighbors,
        }

    @app.get("/api/export/notes")
    async def export_study_notes(
        lang: str = Query("zh"),
        repo_id: str | None = Query(None, min_length=1),
    ) -> PlainTextResponse:
        ws = _require_workspace(state, repo_id=repo_id)
        guide = getattr(ws, "_learning_cache", None)
        if guide is None:
            guide = build_learning_guide(ws.summary, ws.files, ws.chunks, ws.graph)
            setattr(ws, "_learning_cache", guide)
        markdown = render_study_notes_markdown(ws.summary, guide, lang=lang)
        safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in ws.summary.name) or "codelens"
        return PlainTextResponse(
            content=markdown,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}-study-notes.md"'},
        )

    @app.post("/api/search")
    async def search_code(payload: SearchRequest) -> dict[str, Any]:
        ws = _require_workspace(state, repo_id=payload.repo_id)
        hits = await asyncio.to_thread(
            ws.retriever.search, payload.query, payload.top_k, payload.mode
        )
        return {
            "repo_id": ws.summary.repo_id,
            "query": payload.query,
            "mode": payload.mode,
            "hits": [hit.model_dump() for hit in hits],
        }

    @app.post("/api/ask")
    async def ask(payload: AskRequest) -> dict[str, Any]:
        ws = _require_workspace(state, repo_id=payload.repo_id)
        try:
            answer = await ws.agent.ask(payload.question, top_k=payload.top_k, mode=payload.mode)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Agent execution failed: {exc}") from exc
        result = answer.model_dump()
        result["repo_id"] = ws.summary.repo_id
        return result

    @app.post("/api/ask/stream")
    async def ask_stream(payload: AskRequest) -> StreamingResponse:
        ws = _require_workspace(state, repo_id=payload.repo_id)
        bound_repo_id = ws.summary.repo_id

        async def event_generator():
            try:
                async for event in ws.agent.ask_stream(
                    payload.question, top_k=payload.top_k, mode=payload.mode
                ):
                    if event["type"] == "done" and isinstance(event.get("data"), dict):
                        event = {
                            "type": "done",
                            "data": {**event["data"], "repo_id": bound_repo_id},
                        }
                    encoded = json.dumps(event, ensure_ascii=False)
                    yield f"event: {event['type']}\ndata: {encoded}\n\n"
            except Exception as exc:
                err = json.dumps({"type": "error", "data": {"detail": str(exc)}}, ensure_ascii=False)
                yield f"event: error\ndata: {err}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app
