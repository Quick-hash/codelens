# CodeLens

**AST-Powered Hybrid RAG & Citation-Verified Codebase Analysis Agent**

[English](README.md) | [简体中文](README_CN.md)

![CI](https://github.com/Quick-hash/codelens/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-SSE%20Streaming-009688?logo=fastapi&logoColor=white)
![Zero-Key Mode](https://img.shields.io/badge/Mode-OpenAI%20API%20%2B%20Offline%20Grounded-38BDF8)
![License](https://img.shields.io/badge/License-MIT-34D399)

**CodeLens** is a zero-black-box, pure-Python codebase intelligence engine. Point it at any local repository or HTTPS GitHub URL and it parses AST symbols & cyclomatic complexity, constructs an interactive module dependency graph, retrieves cross-file evidence via **BM25 + Vector + 1-hop Graph RRF**, and runs a multi-step tool-calling Agent whose `[file:start-end]` citations are strictly verified against real indexed source lines.

> **Runs out of the box without an API key**: CodeLens supports any OpenAI-compatible LLM & Embedding endpoint (OpenAI, DeepSeek, SiliconFlow, Zhipu, etc.) **and** ships with a built-in zero-dependency local vector embedder + offline grounded synthesis mode so you can index, explore, ask, and run the full evaluation suite immediately.

---

## Screenshots

### 3-Pane Interactive Web Console (Dependency Graph + Streaming Agent Trace + Verified Citations)
![CodeLens Web Console](docs/images/console-overview.png)

### Click-to-Inspect Citation Drawer (Highlighted Source Lines)
![CodeLens Citation Drawer](docs/images/citation-drawer.png)

---

## Architecture

```mermaid
flowchart LR
    Repo["Repository Input (Local Path / GitHub URL)"] --> Parser["Static Parser (Python AST + JS/TS Symbols)"]
    Parser --> Chunks["Semantic Code Chunks (Functions / Classes / Complexity)"]
    Parser --> Graph["Dependency Graph (Imports / In-Out Degree / 1-hop BFS)"]
    Chunks --> Index["Dual Index (Code-Aware BM25 + Local/API Embeddings)"]
    Graph --> Hybrid["Hybrid + Graph Retriever (RRF Fusion + 1-hop Boost)"]
    Index --> Hybrid
    Hybrid --> Agent["Multi-Step Agent (Tool Calling + Step Budget + SSE)"]
    Agent --> Verifier["Citation Verifier (Validates [path:start-end] Line Bounds)"]
    Verifier --> UI["FastAPI Embedded Dark Console & CLI"]
    Hybrid --> Eval["Ablation Eval Suite (Recall@5 / MRR@5 / Citation Rate)"]
```

---

## Key Features

- **Deep Python AST + JS/TS Ingestion**: Extracts functions, async functions, classes, methods, decorators, call lists, and McCabe cyclomatic complexity using Python's stdlib `ast` (with graceful syntax-error fallback), plus ES6/CommonJS symbol & import parsing for JS/TS and heading-aware Markdown chunking.
- **Dependency Graph & Hub Detection**: Resolves Python absolute/relative/package imports and JS/TS relative imports into a directed module graph with in-degree/out-degree hub ranking and multi-hop BFS neighbor traversal.
- **Zero-Black-Box Hybrid + Graph RAG**:
  - Code-aware tokenizer (`camelCase`, `snake_case`, path segments, and CJK bigrams) + weighted **BM25**
  - OpenAI-compatible `/embeddings` client with automatic fallback to a deterministic 512-dim blake2b hashed token/3-gram **Local TF-IDF Vector Index**
  - **Reciprocal Rank Fusion (RRF)** + **1-hop dependency graph neighbor boosting**
- **Multi-Step Tool-Calling Agent & Anti-Hallucination Verifier**:
  - Bounded agent loop (`max_agent_steps`) with 5 sandboxed tools: `search_code`, `get_symbol`, `get_neighbors`, `read_file_lines` (120-line cap, path-traversal safe), and `get_repo_overview`
  - Streams live `step`, `token`, and `done` events over FastAPI **Server-Sent Events (SSE)**
  - `verify_citations` strips fenced code blocks and checks every `[path:start-end]` citation against actual indexed file paths and line counts
- **Reproducible 4-Way Ablation Benchmark**: Built-in `codelens eval` runs 32 cross-file & symbol queries across `bm25`, `vector`, `hybrid`, and `hybrid_graph` modes.

---

## Ablation Evaluation Benchmark

Reproduce locally with `codelens eval . --top-k 5` (deterministic offline mode on this repository: 30 indexed files, 199 AST/doc chunks, 64 dependency edges, 32 cross-file & symbol queries):

| Retrieval Strategy | Recall@5 | HitRate@5 | MRR@5 | Avg Latency (ms) |
|---|---:|---:|---:|---:|
| BM25 Only (Code Tokenizer) | 59.9% | 68.8% | 0.414 | 0.47 |
| Vector Only (Local Hash TF-IDF) | 63.0% | 75.0% | 0.539 | 7.28 |
| Hybrid (BM25 + Vector RRF) | 69.3% | 81.2% | 0.558 | 7.58 |
| **Hybrid + Graph (RRF + 1-hop Boost)** | **79.2%** | **87.5%** | **0.625** | **7.67** |

- **End-to-End Citation Verification**: **100.0%** verified across all 32 benchmark queries (checks indexed file existence and line-range bounds; avg 8.72 verified citations/answer, avg 8.72 ms latency in offline grounded mode).
- **Takeaway**: Each layer yields a clear monotonic gain—RRF fusion lifts `Recall@5` from `59.9%`/`63.0%` to `69.3%`, and adding **1-hop AST dependency graph expansion** further raises `Recall@5` to **`79.2%` (+16.2~19.3 pp over single baselines)** and `MRR@5` to **`0.625`** with negligible latency overhead.

---

## Quick Start

### 1. Install
```bash
git clone https://github.com/Quick-hash/codelens.git
cd codelens
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Optional: Configure an OpenAI-Compatible API
Copy `.env.example` to `.env` if you want LLM synthesis (skip this step to run in zero-key Offline Grounded mode):
```bash
cp .env.example .env
# Edit CODELENS_API_KEY, CODELENS_BASE_URL, CODELENS_MODEL
```

### 3. Launch the Interactive Web Console
```bash
codelens serve . --port 8000
# Open http://127.0.0.1:8000 in your browser
```

### 4. CLI Usage
```bash
# Inspect repository stats & top architecture hubs
codelens index .

# Ask a grounded question from the terminal
codelens ask . "How does HybridRetriever combine BM25, vectors, and graph expansion?"

# Run the 4-way retrieval ablation & citation verification benchmark
codelens eval . --top-k 5
```

### 5. Docker
```bash
docker build -t codelens .
# Bound to localhost (127.0.0.1) with Web repo loading confined to /workspace via CODELENS_ALLOWED_ROOT
docker run -p 127.0.0.1:8000:8000 -v "$(pwd):/workspace" codelens codelens serve /workspace --host 0.0.0.0 --port 8000
```

---

## Testing

```bash
pytest -v
```

---

## License

MIT License — see [LICENSE](LICENSE).
