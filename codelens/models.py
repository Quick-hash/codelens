"""Shared Pydantic data models for CodeLens."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class CodeChunk(BaseModel):
    """A semantic unit of source code (function, class, method, module, or document)."""

    chunk_id: str
    file_path: str
    language: str
    symbol_name: str
    symbol_type: str
    start_line: int
    end_line: int
    content: str
    docstring: str = ""
    signature: str = ""
    decorators: list[str] = Field(default_factory=list)
    imports: list[str] = Field(default_factory=list)
    calls: list[str] = Field(default_factory=list)
    complexity: int = 1


class FileRecord(BaseModel):
    """Parsed metadata and full source text for a single repository file."""

    file_path: str
    language: str
    line_count: int
    size_bytes: int
    imports: list[str] = Field(default_factory=list)
    symbols: list[str] = Field(default_factory=list)
    complexity: int = 1
    content: str


class GraphNode(BaseModel):
    """A file/module node in the repository dependency graph."""

    id: str
    label: str
    language: str
    line_count: int
    complexity: int = 1
    symbols: list[str] = Field(default_factory=list)
    in_degree: int = 0
    out_degree: int = 0


class GraphEdge(BaseModel):
    """A directed dependency edge between two repository files."""

    source: str
    target: str
    kind: str = "import"
    weight: int = 1


class DependencyGraphData(BaseModel):
    """Serializable dependency graph payload."""

    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)


class RetrievalHit(BaseModel):
    """A ranked retrieval result returned by a search engine."""

    chunk: CodeChunk
    score: float
    sources: list[str] = Field(default_factory=list)
    bm25_score: float = 0.0
    vector_score: float = 0.0
    graph_boost: float = 0.0


class CitationCheck(BaseModel):
    """Verification status for an inline [path:start-end] citation."""

    raw: str
    file_path: str
    start_line: int
    end_line: int
    valid: bool
    reason: str = ""
    claim: str = ""
    support_score: float | None = None
    supported: bool | None = None


class AgentStep(BaseModel):
    """A single reasoning/tool step taken by the CodeLens agent."""

    step: int
    thought: str = ""
    tool_name: str = ""
    tool_args: dict[str, Any] = Field(default_factory=dict)
    observation_summary: str = ""


class AgentAnswer(BaseModel):
    """Final verified answer from the CodeLens agent."""

    question: str
    answer: str
    mode: str
    model: str
    steps: list[AgentStep] = Field(default_factory=list)
    citations: list[CitationCheck] = Field(default_factory=list)
    citation_accuracy: float = 1.0
    citation_support_rate: float = 1.0
    retrieved_chunks: list[RetrievalHit] = Field(default_factory=list)
    latency_ms: float = 0.0


class RepoSummary(BaseModel):
    """High-level statistics for an indexed repository."""

    repo_id: str
    name: str
    source: str
    root_path: str
    file_count: int
    chunk_count: int
    edge_count: int
    languages: dict[str, int] = Field(default_factory=dict)
    total_lines: int = 0
