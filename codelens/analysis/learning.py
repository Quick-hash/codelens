"""Static AST & dependency-graph powered learning roadmap, knowledge points, and study notes."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import PurePosixPath
from typing import Any

from codelens.indexing.graph import DependencyGraph
from codelens.models import CodeChunk, FileRecord, GraphNode, RepoSummary

# Well-known Python / JS ecosystem libraries for clean tech-stack badges
_KNOWN_TECH: dict[str, tuple[str, str, str]] = {
    "fastapi": ("FastAPI", "Web API 框架", "Web API Framework"),
    "starlette": ("Starlette", "ASGI 底层框架", "ASGI Toolkit"),
    "uvicorn": ("Uvicorn", "ASGI 高性能服务器", "ASGI Server"),
    "pydantic": ("Pydantic", "数据建模与校验", "Data Validation"),
    "httpx": ("HTTPX", "异步 HTTP 客户端", "Async HTTP Client"),
    "requests": ("Requests", "HTTP 客户端", "HTTP Client"),
    "pytest": ("Pytest", "自动化测试框架", "Testing Framework"),
    "flask": ("Flask", "轻量 Web 框架", "Web Microframework"),
    "django": ("Django", "全栈 Web 框架", "Full-Stack Web Framework"),
    "sqlalchemy": ("SQLAlchemy", "ORM 与数据库层", "ORM & Database"),
    "numpy": ("NumPy", "数值计算", "Numerical Computing"),
    "pandas": ("Pandas", "数据分析", "Data Analysis"),
    "torch": ("PyTorch", "深度学习框架", "Deep Learning"),
    "transformers": ("Transformers", "预训练大模型库", "Pretrained Models"),
    "openai": ("OpenAI SDK", "大模型接口客户端", "LLM Client"),
    "langchain": ("LangChain", "LLM 编排框架", "LLM Orchestration"),
    "asyncio": ("asyncio", "Python 异步并发", "Async Concurrency"),
    "ast": ("Python AST", "抽象语法树静态分析", "AST Static Analysis"),
    "sqlite3": ("SQLite", "嵌入式关系数据库", "Embedded SQL DB"),
    "typer": ("Typer", "现代 CLI 框架", "CLI Framework"),
    "click": ("Click", "命令行工具框架", "CLI Toolkit"),
    "argparse": ("argparse", "命令行参数解析", "CLI Argument Parsing"),
    "dotenv": ("python-dotenv", "环境变量配置", "Environment Config"),
    "react": ("React", "前端组件库", "UI Component Library"),
    "vue": ("Vue", "渐进式前端框架", "Frontend Framework"),
    "next": ("Next.js", "React 全栈框架", "React Full-Stack Framework"),
    "express": ("Express", "Node.js Web 框架", "Node.js Web Framework"),
    "vite": ("Vite", "前端构建工具", "Frontend Bundler"),
}


# Rule-based engineering knowledge point detectors (works offline on ANY Python/JS/TS repo!)
_KNOWLEDGE_RULES: tuple[dict[str, Any], ...] = (
    {
        "id": "ast_parsing",
        "title_zh": "AST 抽象语法树与代码静态分析",
        "title_en": "AST Parsing & Static Code Analysis",
        "category": "Core CS",
        "difficulty": "进阶",
        "difficulty_en": "Intermediate",
        "summary_zh": "将源码解析为抽象语法树，精确提取函数、类、调用链与圈复杂度，而不是粗暴按字符切片。",
        "summary_en": "Parses source code into an Abstract Syntax Tree to extract symbols, call chains, and cyclomatic complexity accurately.",
        "imports": {"ast"},
        "patterns": [r"\bast\.parse\b", r"\bast\.walk\b", r"cyclomatic|complexity"],
    },
    {
        "id": "async_concurrency",
        "title_zh": "异步编程与非阻塞并发 (asyncio)",
        "title_en": "Async Programming & Non-Blocking Concurrency",
        "category": "Concurrency",
        "difficulty": "进阶",
        "difficulty_en": "Intermediate",
        "summary_zh": "使用 async/await、异步生成器与线程池卸载（to_thread）避免阻塞主事件循环，支撑高并发与流式响应。",
        "summary_en": "Uses async/await, async iterators, and thread offloading (to_thread) to keep the event loop responsive under concurrent load.",
        "imports": {"asyncio", "anyio"},
        "patterns": [r"\basync def\b", r"asyncio\.to_thread", r"AsyncIterator"],
    },
    {
        "id": "hybrid_retrieval",
        "title_zh": "混合检索 (BM25 + 向量 + RRF 融合)",
        "title_en": "Hybrid Retrieval (BM25 + Vectors + RRF)",
        "category": "AI / IR",
        "difficulty": "核心",
        "difficulty_en": "Core",
        "summary_zh": "结合词法精确匹配（BM25）、语义向量相似度（Cosine）与倒数排名融合（RRF），显著提升跨文件召回率。",
        "summary_en": "Combines lexical BM25, vector cosine similarity, and Reciprocal Rank Fusion (RRF) to improve cross-file retrieval recall.",
        "imports": set(),
        "patterns": [r"\bbm25\b", r"\brrf\b", r"cosine|embed", r"HybridRetriever"],
    },
    {
        "id": "graph_algorithms",
        "title_zh": "依赖图谱构建与 BFS 图遍历",
        "title_en": "Dependency Graph & BFS Traversal",
        "category": "Algorithms",
        "difficulty": "进阶",
        "difficulty_en": "Intermediate",
        "summary_zh": "解析模块间的有向导入关系，计算入度/出度识别核心枢纽，并用多跳广度优先搜索（BFS）扩展上下文邻域。",
        "summary_en": "Resolves directed module imports, ranks architectural hubs via in/out degree, and runs multi-hop BFS neighbor expansion.",
        "imports": set(),
        "patterns": [r"in_degree|out_degree", r"get_neighbors", r"DependencyGraph"],
    },
    {
        "id": "agent_tool_calling",
        "title_zh": "AI Agent 工具调用与防幻觉校验",
        "title_en": "AI Agent Tool Calling & Citation Verification",
        "category": "AI Engineering",
        "difficulty": "核心",
        "difficulty_en": "Core",
        "summary_zh": "通过结构化 Tool Schema 驱动多步查证循环，设置步数预算防死循环，并用引用校验器核实文件与行号边界。",
        "summary_en": "Drives bounded multi-step tool execution via structured schemas and verifies inline file/line citations against indexed source.",
        "imports": set(),
        "patterns": [r"TOOL_SCHEMAS|tool_calls", r"verify_citations", r"max_agent_steps"],
    },
    {
        "id": "web_api_sse",
        "title_zh": "REST API 设计与 SSE 流式推送",
        "title_en": "REST API Design & SSE Streaming",
        "category": "Backend",
        "difficulty": "入门",
        "difficulty_en": "Beginner",
        "summary_zh": "基于 FastAPI / Flask / Express 等构建 HTTP 接口、请求体校验、状态码规范及 Server-Sent Events 实时流式推送。",
        "summary_en": "Builds typed HTTP routes, request validation, clean status codes, and Server-Sent Events (SSE) real-time streaming.",
        "imports": {"fastapi", "flask", "django", "starlette", "express"},
        "patterns": [r"text/event-stream", r"StreamingResponse", r"@app\.(get|post|put|delete)"],
    },
    {
        "id": "data_modeling",
        "title_zh": "强类型数据契约与配置管理",
        "title_en": "Typed Data Contracts & Configuration",
        "category": "Architecture",
        "difficulty": "入门",
        "difficulty_en": "Beginner",
        "summary_zh": "通过 Pydantic BaseModel / dataclass 固化模块间接口契约，配合环境变量解耦敏感密钥与运行参数。",
        "summary_en": "Defines clean module contracts with Pydantic models or dataclasses and externalizes runtime config via environment variables.",
        "imports": {"pydantic", "dataclasses", "dotenv"},
        "patterns": [r"class .+\(BaseModel\)", r"@dataclass"],
    },
    {
        "id": "security_sandboxing",
        "title_zh": "路径安全、防注入与边界防护",
        "title_en": "Path Containment & Injection Defense",
        "category": "Security",
        "difficulty": "进阶",
        "difficulty_en": "Intermediate",
        "summary_zh": "对外部 URL、本地路径穿越（`..`）、符号链接和子进程参数做严格白名单与 `is_relative_to` 边界校验。",
        "summary_en": "Guards against command injection, path traversal, and symlink escape using strict allowlists and containment checks.",
        "imports": {"subprocess"},
        "patterns": [r"is_relative_to", r"O_NOFOLLOW", r"is_github_url", r"allowed_root"],
    },
    {
        "id": "decorators_oop",
        "title_zh": "面向对象、装饰器与模块化封装",
        "title_en": "OOP, Decorators & Modular Design",
        "category": "Language",
        "difficulty": "入门",
        "difficulty_en": "Beginner",
        "summary_zh": "利用类封装状态、装饰器复用横切逻辑（路由、属性、工厂方法）以及清晰的包分层降低耦合。",
        "summary_en": "Encapsulates state in classes, applies decorators for cross-cutting concerns, and separates packages cleanly.",
        "imports": set(),
        "patterns": [r"@classmethod|@staticmethod|@property", r"class [A-Z][A-Za-z0-9_]*"],
    },
    {
        "id": "automated_testing",
        "title_zh": "自动化测试、Mock 与质量门禁",
        "title_en": "Automated Testing, Mocking & Quality Gates",
        "category": "Engineering",
        "difficulty": "入门",
        "difficulty_en": "Beginner",
        "summary_zh": "编写覆盖正常路径与异常边界的单元测试、集成测试及 Mock 桩，确保重构与持续集成（CI）安全可控。",
        "summary_en": "Covers happy paths, edge cases, and mocked external services to keep refactoring safe under continuous integration.",
        "imports": {"pytest", "unittest"},
        "patterns": [r"def test_", r"TestClient", r"pytest\."],
    },
)


def _normalize_root_pkg(imp: str) -> str:
    clean = imp.strip().lstrip(".")
    if not clean or "/" in clean:
        return ""
    return clean.split(".")[0].lower()


def _detect_tech_stack(files: list[FileRecord]) -> list[dict[str, Any]]:
    counts: Counter[str] = Counter()
    sample_files: dict[str, str] = {}
    for f in files:
        for imp in f.imports:
            root = _normalize_root_pkg(imp)
            if root in _KNOWN_TECH:
                counts[root] += 1
                sample_files.setdefault(root, f.file_path)
    items = []
    for key, cnt in counts.most_common(12):
        name, role_zh, role_en = _KNOWN_TECH[key]
        items.append(
            {
                "key": key,
                "name": name,
                "role_zh": role_zh,
                "role_en": role_en,
                "count": cnt,
                "sample_file": sample_files[key],
            }
        )
    return items


def _is_test_file(path: str) -> bool:
    p = path.lower()
    name = PurePosixPath(p).name
    return p.startswith("tests/") or "/tests/" in p or name.startswith("test_") or ".test." in name or ".spec." in name


def _is_entry_file(path: str) -> bool:
    name = PurePosixPath(path.lower()).name
    return name in {
        "cli.py", "main.py", "app.py", "server.py", "wsgi.py", "asgi.py",
        "index.ts", "index.js", "main.ts", "main.js", "manage.py",
        "readme.md", "readme_cn.md",
    } or path.lower().endswith("/app.py") or path.lower().endswith("/cli.py")


def _module_docstring(file_path: str, chunks_by_file: dict[str, list[CodeChunk]]) -> str:
    for ch in chunks_by_file.get(file_path, []):
        if ch.docstring.strip():
            return ch.docstring.strip().splitlines()[0][:140]
    for ch in chunks_by_file.get(file_path, []):
        if ch.symbol_type != "module" and ch.signature:
            return ch.signature[:120]
    return ""


def _build_roadmap(
    files: list[FileRecord],
    chunks_by_file: dict[str, list[CodeChunk]],
    graph: DependencyGraph,
) -> list[dict[str, Any]]:
    node_map: dict[str, GraphNode] = {n.id: n for n in graph.to_data().nodes}
    file_map = {f.file_path: f for f in files}
    code_files = [f for f in files if f.language != "markdown" and not _is_test_file(f.file_path)]
    test_files = [f for f in files if _is_test_file(f.file_path)]

    assigned: set[str] = set()

    def make_item(fp: str, role_zh: str, role_en: str, reason_zh: str, reason_en: str) -> dict[str, Any]:
        f = file_map[fp]
        node = node_map.get(fp)
        return {
            "file_path": fp,
            "language": f.language,
            "line_count": f.line_count,
            "complexity": f.complexity,
            "in_degree": node.in_degree if node else 0,
            "out_degree": node.out_degree if node else 0,
            "symbols": f.symbols[:6],
            "summary": _module_docstring(fp, chunks_by_file),
            "role_zh": role_zh,
            "role_en": role_en,
            "reason_zh": reason_zh,
            "reason_en": reason_en,
        }

    # Stage 1: Project overview & entry points
    stage1_items: list[dict[str, Any]] = []
    for preferred in ("README_CN.md", "README.md"):
        if preferred in file_map and preferred not in assigned:
            stage1_items.append(
                make_item(
                    preferred,
                    "项目文档",
                    "Documentation",
                    "先看整体定位、核心特性与运行方式，建立全局认知。",
                    "Start here for high-level goals, architecture overview, and usage.",
                )
            )
            assigned.add(preferred)
            break

    entry_candidates = sorted(
        [f for f in code_files if _is_entry_file(f.file_path) and f.file_path not in assigned],
        key=lambda f: (-((node_map[f.file_path].out_degree if f.file_path in node_map else 0)), f.file_path),
    )
    for f in entry_candidates[:3]:
        stage1_items.append(
            make_item(
                f.file_path,
                "程序入口",
                "Entry Point",
                "程序启动、命令调度或 Web 接口入口，能看清请求如何进入系统。",
                "Main CLI, server, or application entry point where execution begins.",
            )
        )
        assigned.add(f.file_path)

    # Stage 2: Core data models & foundations (high in-degree, low out-degree)
    foundation_candidates = sorted(
        [
            f for f in code_files
            if f.file_path not in assigned
            and not f.file_path.endswith("__init__.py")
            and (
                (node_map[f.file_path].in_degree if f.file_path in node_map else 0) >= 2
                or any(k in f.file_path.lower() for k in ("model", "schema", "config", "type", "core", "workspace"))
            )
        ],
        key=lambda f: (
            -(node_map[f.file_path].in_degree if f.file_path in node_map else 0),
            node_map[f.file_path].out_degree if f.file_path in node_map else 0,
            f.file_path,
        ),
    )
    stage2_items = []
    for f in foundation_candidates[:4]:
        deg = node_map[f.file_path].in_degree if f.file_path in node_map else 0
        stage2_items.append(
            make_item(
                f.file_path,
                "基础契约 / 枢纽",
                "Core Foundation",
                f"被 {deg} 个模块依赖的基础文件，看懂它就能串起全项目数据结构。",
                f"Imported by {deg} modules; defines core data models, config, or orchestration.",
            )
        )
        assigned.add(f.file_path)

    # Stage 3: Deep business logic & algorithms (highest complexity remaining)
    logic_candidates = sorted(
        [f for f in code_files if f.file_path not in assigned and not f.file_path.endswith("__init__.py")],
        key=lambda f: (-f.complexity, -f.line_count, f.file_path),
    )
    stage3_items = []
    for f in logic_candidates[:6]:
        stage3_items.append(
            make_item(
                f.file_path,
                "核心实现",
                "Core Logic",
                f"核心算法与业务模块（圈复杂度 C{f.complexity}，{f.line_count} 行），适合逐函数精读。",
                f"Key algorithmic/business module (complexity C{f.complexity}, {f.line_count} lines).",
            )
        )
        assigned.add(f.file_path)

    # Stage 4: Verification & tests
    stage4_items = []
    for f in sorted(test_files, key=lambda x: (-x.line_count, x.file_path))[:3]:
        stage4_items.append(
            make_item(
                f.file_path,
                "测试与用例",
                "Tests & Examples",
                "通过测试用例反推各模块输入输出与边界条件，是极佳的活文档。",
                "Executable specs showing expected inputs, outputs, and edge cases.",
            )
        )

    stages = [
        {
            "step": 1,
            "title_zh": "第 1 步 · 全局认知与程序入口",
            "title_en": "Step 1 · Big Picture & Entry Points",
            "desc_zh": "先了解项目解决什么问题，再找到启动入口，建立从外部请求进入代码的直觉。",
            "desc_en": "Understand the project's purpose and trace where CLI commands or HTTP requests enter.",
            "items": stage1_items,
        },
        {
            "step": 2,
            "title_zh": "第 2 步 · 数据契约与核心枢纽",
            "title_en": "Step 2 · Data Models & Architecture Hubs",
            "desc_zh": "这些文件被全项目广泛依赖，先看清核心数据结构与编排接口，再读细节事半功倍。",
            "desc_en": "Read the most-imported contracts and orchestrators before diving into leaf implementations.",
            "items": stage2_items,
        },
        {
            "step": 3,
            "title_zh": "第 3 步 · 核心算法与关键实现",
            "title_en": "Step 3 · Core Algorithms & Business Logic",
            "desc_zh": "按复杂度与核心度排序的关键模块，建议点击进入「源码精读器」逐个函数拆解。",
            "desc_en": "Highest-value implementation modules; open in Source Reader to inspect function by function.",
            "items": stage3_items,
        },
        {
            "step": 4,
            "title_zh": "第 4 步 · 测试用例与边界验证",
            "title_en": "Step 4 · Tests & Edge-Case Specs",
            "desc_zh": "看测试用例如何构造输入、Mock 外部依赖以及验证核心不变量。",
            "desc_en": "Inspect tests to understand mocking strategies, edge cases, and invariants.",
            "items": stage4_items,
        },
    ]
    return [s for s in stages if s["items"]]


def _extract_knowledge_points(
    files: list[FileRecord],
    chunks_by_file: dict[str, list[CodeChunk]],
) -> list[dict[str, Any]]:
    points: list[dict[str, Any]] = []
    for rule in _KNOWLEDGE_RULES:
        compiled = [re.compile(p, re.IGNORECASE) for p in rule["patterns"]]
        examples: list[dict[str, Any]] = []
        seen_files: set[str] = set()

        for f in files:
            if f.language == "markdown":
                continue
            if rule["id"] != "automated_testing" and _is_test_file(f.file_path):
                continue
            file_pkgs = {_normalize_root_pkg(imp) for imp in f.imports}
            imp_hit = bool(rule["imports"].intersection(file_pkgs))
            matched_chunk: CodeChunk | None = None
            for ch in chunks_by_file.get(f.file_path, []):
                if any(rx.search(ch.content) or rx.search(ch.signature) for rx in compiled):
                    if ch.symbol_type != "module" or matched_chunk is None:
                        matched_chunk = ch
                        if ch.symbol_type != "module":
                            break
            if matched_chunk is None and imp_hit:
                file_chunks = chunks_by_file.get(f.file_path, [])
                if file_chunks:
                    matched_chunk = file_chunks[0]
            if matched_chunk is not None and f.file_path not in seen_files:
                seen_files.add(f.file_path)
                examples.append(
                    {
                        "file_path": f.file_path,
                        "symbol_name": matched_chunk.symbol_name,
                        "start_line": matched_chunk.start_line,
                        "end_line": matched_chunk.end_line,
                    }
                )
        if examples:
            points.append(
                {
                    "id": rule["id"],
                    "title_zh": rule["title_zh"],
                    "title_en": rule["title_en"],
                    "category": rule["category"],
                    "difficulty": rule["difficulty"],
                    "difficulty_en": rule["difficulty_en"],
                    "summary_zh": rule["summary_zh"],
                    "summary_en": rule["summary_en"],
                    "match_count": len(examples),
                    "examples": examples[:5],
                }
            )
    points.sort(key=lambda item: ({"核心": 0, "进阶": 1, "入门": 2}.get(item["difficulty"], 3), -item["match_count"]))
    return points


def _build_layers(
    files: list[FileRecord],
    chunks_by_file: dict[str, list[CodeChunk]],
    graph: DependencyGraph,
) -> list[dict[str, Any]]:
    data = graph.to_data()
    node_map = {n.id: n for n in data.nodes}
    imports_map: dict[str, list[str]] = defaultdict(list)
    imported_by_map: dict[str, list[str]] = defaultdict(list)
    for e in data.edges:
        imports_map[e.source].append(e.target)
        imported_by_map[e.target].append(e.source)

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for f in files:
        if f.language == "markdown" or f.file_path.endswith("__init__.py"):
            continue
        parts = PurePosixPath(f.file_path).parts
        if len(parts) == 1:
            layer_key = "root"
        elif len(parts) == 2:
            layer_key = parts[0]
        else:
            layer_key = f"{parts[0]}/{parts[1]}"
        node = node_map.get(f.file_path)
        grouped[layer_key].append(
            {
                "file_path": f.file_path,
                "label": PurePosixPath(f.file_path).name,
                "language": f.language,
                "line_count": f.line_count,
                "complexity": f.complexity,
                "in_degree": node.in_degree if node else 0,
                "out_degree": node.out_degree if node else 0,
                "symbols": f.symbols[:6],
                "summary": _module_docstring(f.file_path, chunks_by_file),
                "imports": sorted(imports_map.get(f.file_path, [])),
                "imported_by": sorted(imported_by_map.get(f.file_path, [])),
            }
        )

    layers = []
    for key in sorted(grouped.keys(), key=lambda k: (k.startswith("tests"), k == "root", k)):
        modules = sorted(grouped[key], key=lambda m: (-(m["in_degree"] + m["out_degree"]), -m["complexity"], m["file_path"]))
        layers.append(
            {
                "name": key,
                "module_count": len(modules),
                "total_lines": sum(m["line_count"] for m in modules),
                "modules": modules,
            }
        )
    return layers


def build_learning_guide(
    summary: RepoSummary,
    files: list[FileRecord],
    chunks: list[CodeChunk],
    graph: DependencyGraph,
) -> dict[str, Any]:
    """Build complete learning roadmap, tech stack, knowledge points, and layered architecture."""
    chunks_by_file: dict[str, list[CodeChunk]] = defaultdict(list)
    for ch in chunks:
        chunks_by_file[ch.file_path].append(ch)

    return {
        "repo_name": summary.name,
        "tech_stack": _detect_tech_stack(files),
        "roadmap": _build_roadmap(files, chunks_by_file, graph),
        "knowledge_points": _extract_knowledge_points(files, chunks_by_file),
        "layers": _build_layers(files, chunks_by_file, graph),
    }


def render_study_notes_markdown(
    summary: RepoSummary,
    guide: dict[str, Any],
    lang: str = "zh",
) -> str:
    """Export a structured Markdown study guide for the repository."""
    zh = lang.lower().startswith("zh")
    lines: list[str] = []
    if zh:
        lines.append(f"# {summary.name} — 项目深度学习笔记\n")
        lines.append(f"- **来源**：`{summary.source}`")
        lines.append(
            f"- **规模**：{summary.file_count} 个文件 · {summary.chunk_count} 个 AST 代码块 · "
            f"{summary.edge_count} 条依赖边 · {summary.total_lines} 行代码\n"
        )
    else:
        lines.append(f"# {summary.name} — Codebase Study Notes\n")
        lines.append(f"- **Source**: `{summary.source}`")
        lines.append(
            f"- **Scale**: {summary.file_count} files · {summary.chunk_count} AST chunks · "
            f"{summary.edge_count} dependency edges · {summary.total_lines} lines\n"
        )

    if guide["tech_stack"]:
        lines.append("## 技术栈" if zh else "## Tech Stack")
        for t in guide["tech_stack"]:
            role = t["role_zh"] if zh else t["role_en"]
            lines.append(f"- **{t['name']}**（{role}，引用 {t['count']} 处，例：`{t['sample_file']}`）" if zh else f"- **{t['name']}** ({role}, {t['count']} refs, e.g. `{t['sample_file']}`)")
        lines.append("")

    if guide["roadmap"]:
        lines.append("## 推荐阅读路线" if zh else "## Recommended Reading Roadmap")
        for stage in guide["roadmap"]:
            lines.append(f"\n### {stage['title_zh'] if zh else stage['title_en']}")
            lines.append(stage["desc_zh"] if zh else stage["desc_en"])
            for item in stage["items"]:
                reason = item["reason_zh"] if zh else item["reason_en"]
                doc = f" — {item['summary']}" if item["summary"] else ""
                lines.append(f"- `{item['file_path']}` ({item['line_count']}L, C{item['complexity']}): {reason}{doc}")
        lines.append("")

    if guide["knowledge_points"]:
        lines.append("## 核心知识点清单" if zh else "## Key Engineering Knowledge Points")
        for kp in guide["knowledge_points"]:
            title = kp["title_zh"] if zh else kp["title_en"]
            diff = kp["difficulty"] if zh else kp["difficulty_en"]
            desc = kp["summary_zh"] if zh else kp["summary_en"]
            refs = ", ".join(f"`{e['file_path']}:{e['start_line']}-{e['end_line']}`" for e in kp["examples"][:3])
            lines.append(f"- **[{diff}] {title}**：{desc}" if zh else f"- **[{diff}] {title}**: {desc}")
            if refs:
                lines.append(f"  - 源码位置：{refs}" if zh else f"  - Source: {refs}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"
