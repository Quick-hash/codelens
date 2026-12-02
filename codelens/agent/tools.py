"""Repository tools backed exclusively by the in-memory index."""
import json
from pathlib import PureWindowsPath
from typing import Any

from codelens.agent.verifier import normalize_path
from codelens.indexing.graph import DependencyGraph
from codelens.indexing.hybrid import HybridRetriever
from codelens.models import CodeChunk, FileRecord, RepoSummary, RetrievalHit


def _tool(name, description, properties, required):
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required,
                           "additionalProperties": False}}}


_STRING = {"type": "string", "minLength": 1}
_POSITIVE = {"type": "integer", "minimum": 1}
TOOL_SCHEMAS = [
    _tool("search_code", "Rank indexed code chunks for a query.",
          {"query": _STRING, "top_k": _POSITIVE}, ["query"]),
    _tool("get_symbol", "Find declarations by symbol name.",
          {"name": _STRING, "limit": _POSITIVE}, ["name"]),
    _tool("get_neighbors", "List imports, importers and related files.",
          {"file_path": _STRING, "hops": _POSITIVE}, ["file_path"]),
    _tool("read_file_lines", "Read up to 120 numbered lines, inclusive.",
          {"file_path": _STRING, "start_line": _POSITIVE, "end_line": _POSITIVE},
          ["file_path", "start_line", "end_line"]),
    _tool("get_repo_overview", "Get indexed repository statistics.", {}, []),
]
_PARAMETERS = {s["function"]["name"]: s["function"]["parameters"] for s in TOOL_SCHEMAS}


class RepoToolbox:
    TOOL_SCHEMAS = TOOL_SCHEMAS

    def __init__(self, summary: RepoSummary, files: list[FileRecord], chunks: list[CodeChunk],
                 graph: DependencyGraph, retriever: HybridRetriever):
        self.summary = summary
        self.files_by_path = {f.file_path: f for f in files}
        self.graph = graph
        self.retriever = retriever

    def get_file(self, file_path: str) -> FileRecord | None:
        if not isinstance(file_path, str):
            return None
        path = normalize_path(file_path)
        if PureWindowsPath(path).anchor or ".." in path.split("/") or "\0" in path:
            return None
        return self.files_by_path.get(path)

    def read_lines(self, file_path: str, start_line: int, end_line: int) -> dict[str, Any]:
        file = self.get_file(file_path)
        if file is None:
            raise ValueError("File not indexed")
        if type(start_line) != int or type(end_line) != int or not (
                1 <= start_line <= end_line <= file.line_count):
            raise ValueError("Invalid line range")
        end_line = min(end_line, start_line + 119)
        lines = file.content.splitlines()[start_line - 1:end_line]
        content = "\n".join(f"{i}: {line}" for i, line in enumerate(lines, start_line))
        return dict(file_path=file.file_path, start_line=start_line, end_line=end_line, content=content)

    def execute(self, tool_name: str, args: dict[str, Any],
                retrieval_mode: str = "hybrid_graph") -> tuple[str, list[RetrievalHit]]:
        schema = _PARAMETERS.get(tool_name)
        if schema is None or not isinstance(args, dict):
            raise ValueError("Unknown tool or invalid arguments")
        fields = schema["properties"]
        if args.keys() - fields.keys() or set(schema["required"]) - args.keys():
            raise ValueError("Unexpected or missing tool argument")
        for key, value in args.items():
            if fields[key]["type"] == "string":
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"Expected a nonempty string for {key}")
            elif type(value) != int or value < 1:
                raise ValueError(f"Expected a positive integer for {key}")

        hits = []
        if tool_name == "search_code":
            hits = self.retriever.search(args["query"], args.get("top_k", 6), retrieval_mode)
            result = [h.chunk.model_dump() for h in hits]
        elif tool_name == "get_symbol":
            result = [c.model_dump() for c in self.retriever.get_symbol(**args)]
        elif tool_name == "get_neighbors":
            file = self.get_file(args["file_path"])
            if file is None:
                raise ValueError("File not indexed")
            result = self.graph.get_neighbors(file.file_path, args.get("hops", 1))
        elif tool_name == "read_file_lines":
            result = self.read_lines(**args)
        else:
            result = self.summary.model_dump()
        return json.dumps(result, ensure_ascii=False), hits
