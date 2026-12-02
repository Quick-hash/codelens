"""File-level import resolution and dependency graph traversal."""

from __future__ import annotations

import ast
import posixpath
from collections import Counter, defaultdict
from pathlib import PurePosixPath

from codelens.ingestion.python_parser import module_imports
from codelens.models import DependencyGraphData, FileRecord, GraphEdge, GraphNode


_JS_EXTS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")


class DependencyGraph:
    def __init__(self, files: list[FileRecord]):
        self._paths = {f.file_path for f in files}
        self._imports = {p: set() for p in self._paths}
        self._imported_by = {p: set() for p in self._paths}
        weights = Counter()
        for file in files:
            for target in self._targets(file):
                source = file.file_path
                if target != source:
                    weights[source, target] += 1
                    self._imports[source].add(target)
                    self._imported_by[target].add(source)
        self._data = DependencyGraphData(
            nodes=[GraphNode(id=f.file_path, label=PurePosixPath(f.file_path).name,
                             language=f.language, line_count=f.line_count,
                             complexity=f.complexity, symbols=f.symbols,
                             in_degree=len(self._imported_by[f.file_path]),
                             out_degree=len(self._imports[f.file_path])) for f in files],
            edges=[GraphEdge(source=s, target=t, weight=w) for (s, t), w in sorted(weights.items())],
        )

    def _python_file(self, base: PurePosixPath) -> str | None:
        for candidate in (str(base / "__init__.py"), f"{base}.py"):
            if candidate in self._paths:
                return candidate
        return None

    def _python_targets(self, source: str, module: str, members: tuple[str, ...]):
        if module.endswith(".py") or "/" in module:
            if module in self._paths:
                yield module
            return
        name = module.lstrip(".")
        level = len(module) - len(name)
        if level:
            parent = PurePosixPath(source).parent
            if level - 1 > len(parent.parts):
                return
            roots = [parent if level == 1 else parent.parents[level - 2]]
        else:
            roots = [PurePosixPath("."), PurePosixPath("src")]
        for root in roots:
            base = root.joinpath(*name.split("."))
            module_file = self._python_file(base)
            found = set()
            for member in members:
                child = self._python_file(base / member) if member != "*" else None
                if child or module_file:
                    found.add(child or module_file)
            if not members and module_file:
                found.add(module_file)
            if found:
                yield from sorted(found)
                return

    def _targets(self, file: FileRecord):
        if file.language == "python":
            # The module expression alone cannot distinguish 'from . import a'
            # from 'from . import b'. Recover the members from the stored source.
            statements = defaultdict(list)
            if file.imports and file.content:
                try:
                    tree = ast.parse(file.content)
                except SyntaxError:
                    pass
                else:
                    for module, members in module_imports(tree):
                        statements[module].append(members)
            for module in file.imports:
                for members in statements.get(module, [()]):
                    yield from self._python_targets(file.file_path, module, members)
        elif file.language in {"javascript", "typescript"}:
            for module in file.imports:
                if not module.startswith(("./", "../")):
                    continue
                base = posixpath.normpath(posixpath.join(posixpath.dirname(file.file_path), module))
                candidates = [base, *(base + ext for ext in _JS_EXTS),
                              *(posixpath.join(base, "index" + ext) for ext in _JS_EXTS)]
                for path in candidates:
                    if path in self._paths:
                        yield path
                        break

    def to_data(self) -> DependencyGraphData:
        return self._data.model_copy(deep=True)

    def get_neighbors(self, file_path: str, hops: int = 1) -> dict[str, list[str]]:
        def reachable(*directions: dict[str, set[str]]) -> list[str]:
            seen = {file_path}
            frontier = {file_path}
            for _ in range(hops):
                frontier = {neighbor for path in frontier for direction in directions
                            for neighbor in direction.get(path, ())} - seen
                if not frontier:
                    break
                seen.update(frontier)
            return sorted(seen - {file_path})

        return {"imports": reachable(self._imports), "imported_by": reachable(self._imported_by),
                "related": reachable(self._imports, self._imported_by)}

    def get_hub_files(self, top_k: int = 5) -> list[GraphNode]:
        nodes = sorted(self._data.nodes, key=lambda n: (-(n.in_degree + n.out_degree), n.id))
        return [n.model_copy(deep=True) for n in nodes[:max(0, top_k)]]
