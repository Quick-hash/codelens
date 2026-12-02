import hashlib
import subprocess
from pathlib import Path
from textwrap import dedent

import pytest

from codelens.indexing.graph import DependencyGraph
from codelens.ingestion.js_parser import parse_js_file
from codelens.ingestion.python_parser import parse_python_file
from codelens.ingestion.repo_loader import is_github_url, load_repository, resolve_repo_source


def test_python_symbols_metadata_and_overview():
    source = dedent('''\
        """Module overview."""
        import a.b as alias
        from .x import y
        class Worker:
            """A worker."""
            @staticmethod
            async def run(items: list) -> int:
                """Run work."""
                import private
                if items and ready(items):
                    log.info(items)
                    log.info(items)
                return len(items)
        @decorate("x")
        async def other(): pass
    ''')
    record, chunks = parse_python_file("pkg/work.py", source)
    module, worker, run, other = chunks
    assert record.symbols == ["Worker", "Worker.run", "other"]
    assert record.imports == ["a.b", ".x"]
    assert module.symbol_type == "module" and module.docstring == "Module overview."
    assert "from .x import y" in module.content and other.signature in module.content
    assert "log.info" not in module.content
    assert (worker.symbol_type, worker.docstring, worker.complexity) == ("class", "A worker.", 3)
    assert (run.symbol_type, run.complexity, run.docstring) == ("method", 3, "Run work.")
    assert run.signature == "async def run(items: list) -> int:"
    assert run.calls == ["ready", "log.info", "len"]
    assert run.decorators == ["staticmethod"]
    assert run.chunk_id == "pkg/work.py::Worker.run::6-13"
    assert run.content.splitlines() == source.splitlines()[5:13]
    assert other.symbol_type == "function" and other.signature == "async def other():"
    assert len(other.decorators) == 1 and other.decorators[0].startswith("decorate(")


def test_python_complexity_all_branch_types_and_call_limit():
    source = dedent("""\
        async def work(xs):
            async with context():
                async for x in xs:
                    if x and x.a or x.b:
                        with lock():
                            while x:
                                for item in x:
                                    try:
                                        return [v if v else 0 for v in item if v if x]
                                    except ValueError:
                                        pass
            match xs:
                case []: pass
                case _: pass
    """)
    source += "".join(f"    call{i}()\n" for i in range(40))
    _, (_, work) = parse_python_file("work.py", source)
    assert work.complexity == 16
    assert work.calls == ["context", "lock", *(f"call{i}" for i in range(28))]


@pytest.mark.parametrize("source", ["def broken(:\n", "import os\nvalue = 3\n", ""])
def test_python_module_fallback(source):
    record, chunks = parse_python_file("example.py", source)
    assert record.content == source and record.symbols == []
    assert len(chunks) == 1 and chunks[0].symbol_type == "module"
    assert chunks[0].content == source


def test_typescript_declarations_imports_and_lines():
    source = dedent('''\
        import { value } from "./values";
        export { item } from '../items';
        const tools = require("tools");
        // function fake() { require("fake"); }
        const text = "class Fake { if && }";
        export class Box {
          read() { return "}"; }
        }
        export async function fetchIt(
          x: number
        ) {
          if (x && value) { return tools(x); }
        }
        export const choose = (x: boolean) =>
          x ? {value: 1} : {value: 0};
        export let loop = (xs: number[]) => {
          for (const x of xs) { if (x || value) break; }
        };
        function done() {}
    ''')
    record, (module, box, fetch, choose, loop, done) = parse_js_file("src/main.ts", source, "typescript")
    assert record.imports == ["./values", "../items", "tools"]
    assert record.symbols == ["Box", "fetchIt", "choose", "loop", "done"]
    assert box.symbol_type == "class" and box.signature == "export class Box"
    assert [(c.start_line, c.end_line) for c in (box, fetch, choose, loop, done)] == [
        (6, 8), (9, 13), (14, 15), (16, 18), (19, 19)]
    assert [c.complexity for c in (box, fetch, choose, loop, done)] == [1, 3, 2, 4, 1]
    assert choose.signature == "export const choose = (x: boolean) =>"
    assert choose.chunk_id == "src/main.ts::choose::14-15"
    assert module.language == "typescript" and module.symbol_type == "module"
    assert box.signature in module.content and "return tools(x)" not in module.content


def test_js_module_fallback_and_side_effect_import():
    source = "import './init';\nconsole.log('hello');\n"
    record, chunks = parse_js_file("main.js", source)
    assert record.imports == ["./init"]
    assert len(chunks) == 1 and chunks[0].content == source
    assert chunks[0].language == "javascript"


def test_js_braces_in_literals_and_compact_imports():
    source = dedent('''\
        import{run}from"./tools";
        export*from"./more";
        function valid(value) {
          const re = /[}]/;
          return re.test(value);
        }
        export const check = async (x: string): Promise<boolean> => valid(x);
    ''')
    record, (_, valid, check) = parse_js_file("index.ts", source, "typescript")
    assert record.imports == ["./tools", "./more"]
    assert (valid.start_line, valid.end_line) == (3, 6)
    assert check.signature.endswith("Promise<boolean> =>")


def test_local_repository(tmp_path):
    for directory in (".git", ".venv", "pkg/node_modules"):
        folder = tmp_path / directory
        folder.mkdir(parents=True)
        (folder / "skip.py").write_text("pass")
    (tmp_path / "pkg/module.py").write_bytes(b"import os\n")
    (tmp_path / "binary.ts").write_bytes(b"a\x00b")
    (tmp_path / "large.js").write_bytes(b"x" * 101)
    (tmp_path / "other.txt").write_bytes(b"ignored")
    (tmp_path / "README.md").write_bytes(b"# Title\n## First\n\xff\n## Second\ntext\n")
    for ext in (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"):
        (tmp_path / ("entry" + ext)).write_bytes(b"x" * 100)
    summary, files, chunks = load_repository(str(tmp_path), max_file_bytes=100)
    assert {f.file_path for f in files} == {
        "pkg/module.py", "README.md", "entry.js", "entry.jsx", "entry.mjs", "entry.cjs",
        "entry.ts", "entry.tsx"}
    assert summary.repo_id == hashlib.sha1(str(tmp_path).encode()).hexdigest()[:12]
    assert summary.file_count == len(files) == 8 and summary.chunk_count == len(chunks) == 10
    assert summary.edge_count == 0 and summary.total_lines == 12
    assert summary.languages == {"markdown": 1, "python": 1, "javascript": 4, "typescript": 2}
    docs = [c for c in chunks if c.symbol_type == "document"]
    assert [(c.start_line, c.end_line) for c in docs] == [(1, 1), (2, 3), (4, 5)]
    assert docs[1].content == "## First\n\ufffd\n"
    assert next(f for f in files if f.language == "markdown").size_bytes == (tmp_path / "README.md").stat().st_size
    with pytest.raises(NotADirectoryError):
        resolve_repo_source(str(tmp_path / "README.md"), tmp_path)
    with pytest.raises(FileNotFoundError):
        resolve_repo_source(str(tmp_path / "missing"), tmp_path)


@pytest.mark.parametrize("suffix", ["", ".git"])
def test_github_url(suffix):
    assert is_github_url("https://github.com/an-owner/repo.name_2" + suffix)


@pytest.mark.parametrize("source", [
    "http://github.com/org/repo", "https://github.com.evil/org/repo",
    "https://github.com@evil.org/org/repo", "https://github.com/org/..",
    "https://github.com/org/../repo", "https://github.com/org/r;whoami",
    "https://github.com/org/r --help", "https://github.com/org/r\n",
    "https://github.com/org/r?x=y", "https://github.com/org/r#ref",
    "https://github.com/org/r%2Fs", "https://github.com/org/r/tree/main",
])
def test_reject_invalid_github_source(source, tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("unexpected clone"))
    assert not is_github_url(source)
    with pytest.raises(ValueError):
        resolve_repo_source(source, tmp_path)


def test_clone_and_reuse(tmp_path, monkeypatch):
    url = "https://github.com/org/repo"
    calls = []

    def clone(command, *, check):
        assert command[:-1] == ["git", "clone", "--depth", "1", "--", url] and check
        checkout = Path(command[-1])
        assert checkout.is_relative_to(tmp_path)
        checkout.mkdir()
        (checkout / "main.py").write_text("pass")
        calls.append(command)

    monkeypatch.setattr(subprocess, "run", clone)
    root, origin = resolve_repo_source(url + ".git", tmp_path)
    assert origin == url and root.is_relative_to(tmp_path)
    summary, files, _ = load_repository(url, tmp_path)
    assert Path(summary.root_path) == root and summary.name == "repo"
    assert [f.file_path for f in files] == ["main.py"] and len(calls) == 1


def test_graph_resolution_degrees_and_traversal():
    sources = {
        "pkg/__init__.py": "",
        "pkg/service.py": "import external\nimport pkg.sub.mod\nfrom . import util\nimport pkg.service",
        "pkg/sub/mod.py": "from ..util import run\nfrom .. import util\n",
        "pkg/util.py": "from pkg import sub\n",
        "pkg/sub/__init__.py": "",
        "web/main.ts": "import './views'; import lib from 'lib';",
        "web/views/index.tsx": "export { run } from '../run';",
        "web/run.js": 'require("./views/index.tsx")',
    }
    files = []
    for path, source in sources.items():
        if path.endswith(".py"):
            record, _ = parse_python_file(path, source)
        else:
            record, _ = parse_js_file(path, source, "javascript" if path.endswith(".js") else "typescript")
        files.append(record)
    graph = DependencyGraph(files)
    data = graph.to_data()
    edges = {(e.source, e.target): e.weight for e in data.edges}
    assert edges == {
        ("pkg/service.py", "pkg/sub/mod.py"): 1, ("pkg/service.py", "pkg/util.py"): 1,
        ("pkg/sub/mod.py", "pkg/util.py"): 2, ("pkg/util.py", "pkg/sub/__init__.py"): 1,
        ("web/main.ts", "web/views/index.tsx"): 1, ("web/views/index.tsx", "web/run.js"): 1,
        ("web/run.js", "web/views/index.tsx"): 1,
    }
    assert all(e.kind == "import" for e in data.edges)
    nodes = {n.id: n for n in data.nodes}
    assert (nodes["pkg/util.py"].in_degree, nodes["pkg/util.py"].out_degree) == (2, 1)
    assert nodes["pkg/__init__.py"].in_degree == nodes["pkg/__init__.py"].out_degree == 0
    assert {n.id for n in graph.get_hub_files(2)} == {"pkg/util.py", "web/views/index.tsx"}
    assert graph.get_neighbors("web/main.ts") == {
        "imports": ["web/views/index.tsx"], "imported_by": [], "related": ["web/views/index.tsx"]}
    assert graph.get_neighbors("web/main.ts", 2)["imports"] == ["web/run.js", "web/views/index.tsx"]
    assert graph.get_neighbors("pkg/sub/__init__.py", 2)["imported_by"] == [
        "pkg/service.py", "pkg/sub/mod.py", "pkg/util.py"]
    assert graph.get_neighbors("web/run.js", 2)["related"] == ["web/main.ts", "web/views/index.tsx"]


def test_graph_accepts_path_imports_in_file_records():
    main, _ = parse_python_file("main.py", "")
    main.imports = ["pkg/mod.py", "lib/__init__.py", "absent", "main"]
    files = [main, *(parse_python_file(path, "")[0] for path in ("pkg/mod.py", "lib/__init__.py"))]
    assert DependencyGraph(files).get_neighbors("main.py")["imports"] == ["lib/__init__.py", "pkg/mod.py"]
