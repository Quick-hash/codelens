# CodeLens

**AST-Powered Hybrid RAG & Citation-Verified Codebase Analysis Agent**

[English](README.md) | [简体中文](README_CN.md)

![CI](https://github.com/Quick-hash/codelens/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-SSE%20Streaming-009688?logo=fastapi&logoColor=white)
![Zero-Key Mode](https://img.shields.io/badge/Mode-OpenAI%20API%20%2B%20Offline%20Grounded-38BDF8)
![License](https://img.shields.io/badge/License-MIT-34D399)

**CodeLens** is a zero-black-box, pure-Python **Codebase Learning & Analysis Studio**. Point it at any local repository or HTTPS GitHub URL and it generates a **4-stage Guided Reading Roadmap**, detects the **Tech Stack & Engineering Knowledge Points**, opens an **Embedded Source Reader** with AST symbol outlines and 1-click function walkthroughs, visualizes a clean **Layered Architecture View**, exports **Markdown Study Notes**, and powers a multi-step **Hybrid + Graph RAG AI Tutor** whose `[file:start-end]` citations are strictly verified against real indexed source lines.

> **Runs out of the box without an API key**: CodeLens supports any OpenAI-compatible LLM & Embedding endpoint (DeepSeek, SiliconFlow, OpenAI, etc. — configurable live in the topbar `⚙ API` modal) **and** ships with a built-in zero-dependency local vector embedder + offline grounded learning & walkthrough mode.

---

## Screenshots

### Learning Studio — Guided Reading Roadmap, Tech Stack & Verified AI Tutor
![CodeLens Learning Studio](docs/images/console-overview.png)

### Embedded Source Reader — AST Symbol Outline & 1-Click Function Walkthrough
![CodeLens Source Reader](docs/images/citation-drawer.png)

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

- **3-Tab Bilingual Learning Studio (ZH / EN)**:
  - **Guided Reading Roadmap & Knowledge Cards**: Dependency-ordered 4-stage reading plan (Entry Points → Data Models & Hubs → Core Algorithms → Tests), auto-detected Tech Stack badges, and filterable Engineering Knowledge Points with clickable `[file:start-end]` examples.
  - **Embedded Source Reader**: Center-stage line-numbered code viewer with clickable upstream/downstream dependency pills, AST Symbol Outline chips, and 1-click **Explain File / Explain Function / Extract Concepts** triggers.
  - **Layered Architecture View & 1-Click `.md` Export**: Clean directory-layered module cards (no cluttered spiderwebs) and instant Markdown Study Notes download (`/api/export/notes`).
  - **Local & GitHub Repo History + Quick Demos**: Analyze any local directory on `127.0.0.1` or shallow-clone any public HTTPS GitHub repo, with saved recent history and 1-click open-source demo presets.
- **Deep Python AST + JS/TS Ingestion**: Extracts functions, async functions, classes, methods, decorators, call lists, and McCabe cyclomatic complexity using Python's stdlib `ast` (with graceful syntax-error fallback), plus ES6/CommonJS symbol & import parsing for JS/TS.
- **Zero-Black-Box Hybrid + Graph RAG**:
  - Code-aware tokenizer (`camelCase`, `snake_case`, path segments, and CJK bigrams) + weighted **BM25**
  - OpenAI-compatible `/embeddings` client with automatic fallback to a deterministic 512-dim blake2b hashed token/3-gram **Local TF-IDF Vector Index**
  - **Reciprocal Rank Fusion (RRF)** + **1-hop dependency graph neighbor boosting**
- **Multi-Step Tool-Calling AI Tutor & Anti-Hallucination Verifier**:
  - Bounded agent loop (`max_agent_steps`) with 5 sandboxed tools streamed over FastAPI **Server-Sent Events (SSE)**, plus live in-UI `⚙ API` configuration
  - `verify_citations` strips fenced code blocks and verifies every `[path:start-end]` citation against actual indexed file paths and line counts
- **Reproducible 4-Way Ablation Benchmark**: Built-in `codelens eval` runs 32 cross-file & symbol queries across `bm25`, `vector`, `hybrid`, and `hybrid_graph` modes.

---

## Ablation Evaluation Benchmark

Reproduce locally with `codelens eval . --top-k 5` (deterministic offline mode on this repository: 33 indexed files, 224 AST/doc chunks, 72 dependency edges, 32 cross-file & symbol queries):

| Retrieval Strategy | Recall@5 | HitRate@5 | MRR@5 | Avg Latency (ms) |
|---|---:|---:|---:|---:|
| BM25 Only (Code Tokenizer) | 53.6% | 59.4% | 0.384 | 0.54 |
| Vector Only (Local Hash TF-IDF) | 61.5% | 75.0% | 0.542 | 8.31 |
| Hybrid (BM25 + Vector RRF) | 66.1% | 78.1% | 0.539 | 8.56 |
| **Hybrid + Graph (RRF + 1-hop Boost)** | **79.2%** | **87.5%** | **0.584** | **8.69** |

- **End-to-End Citation Verification**: **100.0%** verified across all 32 benchmark queries (checks indexed file existence and line-range bounds; avg 8.97 verified citations/answer, avg 9.77 ms latency in offline grounded mode).
- **Takeaway**: Each layer yields a clear monotonic gain—RRF fusion lifts `Recall@5` from `53.6%`/`61.5%` to `66.1%`, and adding **1-hop AST dependency graph expansion** further raises `Recall@5` to **`79.2%` (+17.7~25.6 pp over single baselines)** and `MRR@5` to **`0.584`** with negligible latency overhead.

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
