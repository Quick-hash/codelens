"""Built-in cross-file retrieval & citation evaluation dataset for CodeLens."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EvalCase:
    """A single benchmark query and its ground-truth expected repository files."""

    case_id: str
    query: str
    expected_files: tuple[str, ...]
    category: str


CODELENS_EVAL_CASES: tuple[EvalCase, ...] = (
    # Ingestion & AST Parsing
    EvalCase(
        "ing_01",
        "How does python_parser compute McCabe cyclomatic complexity for AST nodes?",
        ("codelens/ingestion/python_parser.py",),
        "ast_parsing",
    ),
    EvalCase(
        "ing_02",
        "Python 解析遇到 SyntaxError 时如何优雅降级为模块 chunk？",
        ("codelens/ingestion/python_parser.py",),
        "ast_parsing",
    ),
    EvalCase(
        "ing_03",
        "How are decorators, signatures, and function call lists extracted from Python AST?",
        ("codelens/ingestion/python_parser.py",),
        "ast_parsing",
    ),
    EvalCase(
        "ing_04",
        "How does js_parser extract ES6 imports, require calls, and exported arrow functions?",
        ("codelens/ingestion/js_parser.py",),
        "js_parsing",
    ),
    EvalCase(
        "ing_05",
        "JS/TS 解析器如何统计简化圈复杂度并匹配大括号行号？",
        ("codelens/ingestion/js_parser.py",),
        "js_parsing",
    ),
    EvalCase(
        "ing_06",
        "How does is_github_url validate repository URLs to prevent command injection?",
        ("codelens/ingestion/repo_loader.py",),
        "ingestion",
    ),
    EvalCase(
        "ing_07",
        "resolve_repo_source 如何执行 git shallow clone 并避免并发看到半成品目录？",
        ("codelens/ingestion/repo_loader.py",),
        "ingestion",
    ),
    EvalCase(
        "ing_08",
        "Which directories are ignored and how are Markdown headings split during load_repository?",
        ("codelens/ingestion/repo_loader.py",),
        "ingestion",
    ),
    # Dependency Graph
    EvalCase(
        "grp_01",
        "How does DependencyGraph resolve Python relative imports and package __init__.py files?",
        ("codelens/indexing/graph.py", "codelens/ingestion/python_parser.py"),
        "graph",
    ),
    EvalCase(
        "grp_02",
        "DependencyGraph 如何计算节点入度、出度以及枢纽文件 get_hub_files 排序？",
        ("codelens/indexing/graph.py",),
        "graph",
    ),
    EvalCase(
        "grp_03",
        "How does get_neighbors perform multi-hop BFS traversal across imports and imported_by?",
        ("codelens/indexing/graph.py",),
        "graph",
    ),
    EvalCase(
        "grp_04",
        "How are relative JavaScript and TypeScript import paths resolved to index files in the graph?",
        ("codelens/indexing/graph.py",),
        "graph",
    ),
    # Indexing & Hybrid Retrieval
    EvalCase(
        "ret_01",
        "How does tokenize_code split camelCase, snake_case, and Chinese text?",
        ("codelens/indexing/bm25.py",),
        "retrieval",
    ),
    EvalCase(
        "ret_02",
        "BM25Index 如何给 symbol_name 和 file_path 加权并计算搜索得分？",
        ("codelens/indexing/bm25.py",),
        "retrieval",
    ),
    EvalCase(
        "ret_03",
        "How does LocalVectorEmbedder hash tokens and char 3-grams with blake2b and L2 normalization?",
        ("codelens/indexing/embeddings.py",),
        "retrieval",
    ),
    EvalCase(
        "ret_04",
        "VectorIndex 在启用远程 OpenAI embedding 接口失败时如何降级到本地向量？",
        ("codelens/indexing/embeddings.py", "codelens/config.py"),
        "retrieval",
    ),
    EvalCase(
        "ret_05",
        "How does HybridRetriever combine BM25 and vector rankings using Reciprocal Rank Fusion (RRF)?",
        ("codelens/indexing/hybrid.py", "codelens/indexing/bm25.py", "codelens/indexing/embeddings.py"),
        "hybrid_rag",
    ),
    EvalCase(
        "ret_06",
        "hybrid_graph 模式如何借助依赖图谱 1-hop 邻域对关联文件附加 graph_boost？",
        ("codelens/indexing/hybrid.py", "codelens/indexing/graph.py"),
        "hybrid_rag",
    ),
    EvalCase(
        "ret_07",
        "How does get_symbol rank exact, prefix, and substring symbol matches?",
        ("codelens/indexing/hybrid.py",),
        "retrieval",
    ),
    # Agent, Tools & Citation Verification
    EvalCase(
        "agt_01",
        "How does verify_citations parse [path:start-end] citations and validate line bounds?",
        ("codelens/agent/verifier.py",),
        "verification",
    ),
    EvalCase(
        "agt_02",
        "引用校验器如何处理空文件、反斜杠路径规范化与重复引用去重？",
        ("codelens/agent/verifier.py",),
        "verification",
    ),
    EvalCase(
        "agt_03",
        "What tools are defined in TOOL_SCHEMAS and how does RepoToolbox enforce the 120-line read limit?",
        ("codelens/agent/tools.py",),
        "agent_tools",
    ),
    EvalCase(
        "agt_04",
        "How does LLMClient call OpenAI-compatible chat completions with async streaming?",
        ("codelens/agent/llm_client.py",),
        "llm_client",
    ),
    EvalCase(
        "agt_05",
        "How does CodeLensAgent prevent infinite tool-calling loops with max_agent_steps?",
        ("codelens/agent/engine.py", "codelens/config.py"),
        "agent",
    ),
    EvalCase(
        "agt_06",
        "未配置 API Key 时，CodeLensAgent 离线模式如何执行多步检索并生成带引用的中文或英文回答？",
        ("codelens/agent/engine.py", "codelens/agent/tools.py", "codelens/agent/verifier.py"),
        "agent",
    ),
    # Workspace, Config, Models
    EvalCase(
        "sys_01",
        "How does CodeLensWorkspace.from_source wire repository loading, graph edges, retriever, and agent?",
        ("codelens/workspace.py", "codelens/indexing/graph.py", "codelens/indexing/hybrid.py"),
        "architecture",
    ),
    EvalCase(
        "sys_02",
        "Settings 如何从环境变量加载 LLM、Embedding 与 max_agent_steps 配置？",
        ("codelens/config.py",),
        "config",
    ),
    EvalCase(
        "sys_03",
        "What fields are defined on CodeChunk, RetrievalHit, CitationCheck, and AgentAnswer models?",
        ("codelens/models.py",),
        "models",
    ),
    # Web API, Eval & CLI
    EvalCase(
        "web_01",
        "How does FastAPI stream Server-Sent Events in /api/ask/stream?",
        ("codelens/web/app.py", "codelens/agent/engine.py"),
        "web_api",
    ),
    EvalCase(
        "web_02",
        "Web 接口 /api/files/lines 和 /api/repos/load 如何处理参数校验与错误状态码？",
        ("codelens/web/app.py", "codelens/workspace.py"),
        "web_api",
    ),
    EvalCase(
        "web_03",
        "How does the CLI implement codelens serve, index, ask, and eval subcommands?",
        ("codelens/cli.py",),
        "cli",
    ),
    EvalCase(
        "web_04",
        "How does the ablation evaluation runner compute Recall@K, MRR, and citation accuracy?",
        ("codelens/eval/runner.py", "codelens/eval/dataset.py"),
        "eval",
    ),
)
