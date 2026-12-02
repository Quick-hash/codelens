"""Extract Python symbols and module-level dependencies with the AST."""

from __future__ import annotations

import ast
from collections.abc import Iterator
from copy import copy

from codelens.models import CodeChunk, FileRecord


_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
_DEFINITIONS = (*_FUNCTIONS, ast.ClassDef)
_BRANCHES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith,
             ast.Try, ast.TryStar, ast.ExceptHandler, ast.IfExp, ast.match_case)


def _scope_nodes(node: ast.AST) -> Iterator[ast.AST]:
    """Visit a scope in source order, excluding nested definitions."""
    yield node
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, (*_DEFINITIONS, ast.Lambda)):
            yield from _scope_nodes(child)


def module_imports(tree: ast.Module) -> Iterator[tuple[str, tuple[str, ...]]]:
    """Yield original module expressions and members named in from-imports."""
    nodes = (n for n in _scope_nodes(tree) if isinstance(n, (ast.Import, ast.ImportFrom)))
    for node in sorted(nodes, key=lambda n: (n.lineno, n.col_offset)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, ()
        else:
            yield "." * node.level + (node.module or ""), tuple(a.name for a in node.names)


def _metrics(nodes: Iterator[ast.AST]) -> tuple[int, list[str]]:
    complexity = 1
    calls = []
    for node in nodes:
        if isinstance(node, _BRANCHES):
            complexity += 1
        elif isinstance(node, ast.BoolOp):
            complexity += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            complexity += len(node.ifs)
        elif isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)):
            calls.append((node.lineno, node.col_offset, ast.unparse(node.func)))
    return complexity, list(dict.fromkeys(name for _, _, name in sorted(calls)))[:30]


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) -> str:
    header = copy(node)
    header.body = [ast.Pass()]
    header.decorator_list = []
    return ast.unparse(header).rsplit("\n", 1)[0]


def parse_python_file(file_path: str, content: str) -> tuple[FileRecord, list[CodeChunk]]:
    lines = content.splitlines()
    record = FileRecord(file_path=file_path, language="python", content=content,
                        line_count=len(lines), size_bytes=len(content.encode("utf-8")))
    chunks = []
    overview = content
    docstring = ""
    try:
        tree = ast.parse(content, filename=file_path)
    except SyntaxError:
        tree = None

    if tree is not None:
        record.imports = list(dict.fromkeys(module for module, _ in module_imports(tree)))
        docstring = ast.get_docstring(tree) or ""
        headers = []
        for node in tree.body:
            if not isinstance(node, _DEFINITIONS):
                continue
            symbols = [(node, node.name, "class" if isinstance(node, ast.ClassDef) else "function")]
            if isinstance(node, ast.ClassDef):
                symbols.extend((method, f"{node.name}.{method.name}", "method")
                               for method in node.body if isinstance(method, _FUNCTIONS))
            for symbol, name, kind in symbols:
                first = min([symbol.lineno, *(d.lineno for d in symbol.decorator_list)])
                last = symbol.end_lineno
                signature = _signature(symbol)
                if symbol is node:
                    headers.append(signature)
                if kind == "class":
                    nodes = ast.walk(symbol)
                else:
                    nodes = (n for stmt in symbol.body if not isinstance(stmt, _DEFINITIONS)
                             for n in _scope_nodes(stmt))
                complexity, calls = _metrics(nodes)
                record.symbols.append(name)
                chunks.append(CodeChunk(
                    chunk_id=f"{file_path}::{name}::{first}-{last}", file_path=file_path,
                    language="python", symbol_name=name, symbol_type=kind, start_line=first,
                    end_line=last, content="\n".join(lines[first - 1:last]),
                    signature=signature, docstring=ast.get_docstring(symbol) or "",
                    decorators=[ast.unparse(d) for d in symbol.decorator_list],
                    calls=calls, complexity=complexity, imports=record.imports,
                ))
        record.complexity, _ = _metrics(ast.walk(tree))
        if headers:
            import_lines = [ast.unparse(n) for n in sorted(
                (n for n in _scope_nodes(tree) if isinstance(n, (ast.Import, ast.ImportFrom))),
                key=lambda n: (n.lineno, n.col_offset))]
            overview = "\n".join(filter(None, [docstring, *import_lines, *headers]))

    end = max(1, len(lines))
    module = CodeChunk(chunk_id=f"{file_path}::<module>::1-{end}", file_path=file_path,
                       language="python", symbol_name="<module>", symbol_type="module",
                       start_line=1, end_line=end, content=overview, docstring=docstring,
                       imports=record.imports, complexity=record.complexity)
    return record, [module, *chunks]
