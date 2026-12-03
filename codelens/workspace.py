"""A loaded repository and its search, graph and agent interfaces."""
from dataclasses import dataclass
from typing import Any

from codelens.agent.engine import CodeLensAgent
from codelens.agent.tools import RepoToolbox
from codelens.config import Settings, load_settings
from codelens.indexing.graph import DependencyGraph
from codelens.indexing.hybrid import HybridRetriever
from codelens.ingestion.repo_loader import load_repository
from codelens.models import CodeChunk, FileRecord, RepoSummary


@dataclass
class CodeLensWorkspace:
    summary: RepoSummary
    files: list[FileRecord]
    chunks: list[CodeChunk]
    graph: DependencyGraph
    retriever: HybridRetriever
    toolbox: RepoToolbox
    agent: CodeLensAgent

    @classmethod
    def from_records(cls, summary: RepoSummary, files: list[FileRecord],
                     chunks: list[CodeChunk],
                     settings: Settings | None = None) -> "CodeLensWorkspace":
        settings = settings or load_settings()
        graph = DependencyGraph(files)
        summary.edge_count = len(graph.to_data().edges)
        retriever = HybridRetriever(chunks, graph, settings)
        toolbox = RepoToolbox(summary, files, chunks, graph, retriever)
        return cls(summary, files, chunks, graph, retriever, toolbox, CodeLensAgent(toolbox, settings))

    @classmethod
    def from_source(cls, source: str, settings: Settings | None = None) -> "CodeLensWorkspace":
        settings = settings or load_settings()
        summary, files, chunks = load_repository(source, settings.cache_dir)
        return cls.from_records(summary, files, chunks, settings)

    def get_file(self, file_path: str) -> FileRecord | None:
        return self.toolbox.get_file(file_path)

    def read_lines(self, file_path: str, start_line: int, end_line: int) -> dict[str, Any]:
        return self.toolbox.read_lines(file_path, start_line, end_line)

    def list_files(self) -> list[dict[str, Any]]:
        return [file.model_dump(exclude={"content"}) for file in self.files]
