# CodeLens

**AST-Powered Hybrid RAG & Citation-Checked Codebase Analysis Agent**

[English](README.md) | [简体中文](README_CN.md)

![CI](https://github.com/Quick-hash/codelens/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-SSE%20Streaming-009688?logo=fastapi&logoColor=white)
![Zero-Key Mode](https://img.shields.io/badge/Mode-OpenAI%20API%20%2B%20Offline%20Grounded-38BDF8)
![License](https://img.shields.io/badge/License-MIT-34D399)

**CodeLens** is a zero-black-box, pure-Python **Codebase Learning & Analysis Studio**. Point it at any local repository or HTTPS GitHub URL and it generates a **4-stage Guided Reading Roadmap**, detects the **Tech Stack & Engineering Knowledge Points**, opens an **Embedded Source Reader** with AST symbol outlines and 1-click function walkthroughs, visualizes a clean **Layered Architecture View**, exports **Markdown Study Notes**, and powers a multi-step **Hybrid + Graph RAG AI Tutor** whose `[file:start-end]` citations are machine-checked against the indexed source (file existence and line-range bounds).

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
    Agent --> Verifier["Citation Verifier (Line Bounds + Claim Support Score)"]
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
  - OpenAI-compatible `/embeddings` client with automatic fallback to a deterministic 512-dim blake2b hashed token/3-gram **Local TF-IDF Vector Index**; optional local semantic embeddings (fastembed, e.g. BGE) via `pip install "codelens[embeddings]"` + `CODELENS_LOCAL_EMBEDDING_MODEL`
  - **Reciprocal Rank Fusion (RRF)** + **1-hop dependency graph neighbor boosting**
- **Multi-Step Tool-Calling AI Tutor & Citation Verifier**:
  - Bounded agent loop (`max_agent_steps`) with 5 sandboxed tools streamed over FastAPI **Server-Sent Events (SSE)**, plus live in-UI `⚙ API` configuration
  - `verify_citations` strips fenced code blocks and verifies every `[path:start-end]` citation against actual indexed file paths and line counts, then scores whether the claim sentence is lexically supported by the cited lines (IDF-weighted discriminative-token coverage, calibrated threshold) and flags unsupported citations
- **Reproducible 4-Way Ablation Benchmark**: Built-in `codelens eval` runs 32 cross-file & symbol queries across `bm25`, `vector`, `hybrid`, and `hybrid_graph` modes, plus pinned external-repo datasets (requests, Flask) that auto-select by ground-truth file matching to measure cross-repository generalization.

---

## Ablation Evaluation Benchmark

Reproduce locally with `codelens eval . --top-k 5` (deterministic offline mode on this repository: 32 benchmark files, 230 AST/doc chunks, 78 dependency edges, 32 cross-file & symbol queries; README files are excluded from the benchmark corpus so the published table cannot shift its own measurements):

| Retrieval Strategy | Recall@5 | HitRate@5 | MRR@5 | Avg Latency (ms) |
|---|---:|---:|---:|---:|
| BM25 Only (Code Tokenizer) | 54.7% | 65.6% | 0.466 | 0.81 |
| Vector Only (Local Hash TF-IDF) | 62.5% | 78.1% | 0.566 | 8.25 |
| Hybrid (BM25 + Vector RRF) | 68.8% | 84.4% | 0.589 | 9.12 |
| **Hybrid + Graph (RRF + 1-hop Boost)** | **81.8%** | **93.8%** | **0.572** | **9.07** |

- **End-to-End Citation Resolution**: **100.0%** of emitted citations resolve to real indexed lines across all 32 benchmark queries (file-existence and line-range checks; avg 9.41 citations/answer, avg latency 19.24 ms in offline grounded mode on the test machine).
- **Citation Support Check** (threshold 0.35): **93.0%** of assessed genuine citations are judged supported by their cited lines; **47.4%** of cross-case mismatched citations (claim re-scored against a different file's lines) are flagged as unsupported.
- **Takeaway**: RRF fusion lifts `Recall@5` from `54.7%`/`62.5%` to `68.8%` and `MRR@5` to `0.589`. Adding **1-hop AST dependency graph expansion** then raises `Recall@5` to **`81.8%` (+13.0 pp over hybrid; +19.3~27.1 pp over single baselines)** and `HitRate@5` to **`93.8%`**, with `MRR@5` essentially flat (`0.572`): graph expansion recovers additional relevant files while roughly preserving first-hit rank, at negligible latency overhead.
- **Verification scope**: citation checking has two layers — resolution (the file exists and the range is in bounds) and support (IDF-weighted coverage of the claim's discriminative code tokens by the cited lines, threshold calibrated on 623 genuine vs. 623 mismatched citations across the three datasets). Support scoring is a lexical-semantic proxy, not an entailment proof: it flags citations pointing at unrelated code, but a claim can still be wrong while sharing vocabulary with its citation. LLM-judged entailment checking is future work.

### Semantic Embedding Comparison (Hash TF-IDF vs. BGE)

The zero-dependency vector backend is hashed TF-IDF (keyword overlap, not meaning). Installing the optional semantic backend (`pip install "codelens[embeddings]"`, `CODELENS_LOCAL_EMBEDDING_MODEL=BAAI/bge-small-en-v1.5`, local ONNX inference, still no API key) changes the picture on every dataset (`codelens eval <repo> --local-embedding-model BAAI/bge-small-en-v1.5`):

| Dataset | Vector Recall@5 / MRR (hash → BGE) | Hybrid+Graph Recall@5 / MRR (hash → BGE) |
|---|---|---|
| codelens (self) | 62.5% / 0.566 → **76.6% / 0.828** | 81.8% / 0.572 → **84.4% / 0.695** |
| requests | 55.0% / 0.392 → **95.0% / 1.000** | 100.0% / 0.812 → 97.5% / 0.785 |
| flask | 65.0% / 0.421 → **97.5% / 0.967** | 90.0% / 0.478 → **100.0% / 0.710** |

- **Takeaway**: semantic embeddings turn the weakest route into the strongest single route (external MRR 1.000 / 0.967). Equal-weight RRF now *dilutes* the strong vector route (hybrid MRR < vector MRR everywhere), while graph expansion still buys recall (flask 90.0% → 100.0%) at some MRR cost — weighted fusion is the next lever. Costs on the test VM (single-threaded ONNX): query latency ~30–63 ms vs ~8 ms, indexing minutes vs seconds; typical hardware is far faster. One interaction to know: on the self benchmark the lexical support rate drops 93.0% → 86.6% under BGE, because semantic retrieval surfaces evidence with less keyword overlap for the lexical support scorer to recognize (still above the 0.85 quality gate). Hash TF-IDF remains the zero-dependency default; BGE is the recommended backend when the optional dependency is acceptable.

---

## External-Repo Benchmark

To check the retriever generalizes beyond CodeLens's own codebase, the same 4-way ablation runs on two pinned third-party repositories (20 cross-file & symbol queries each, ground truth annotated against the pinned source). The eval runner auto-selects the dataset whose expected files match the indexed repository (`--dataset` overrides):

```bash
git clone https://github.com/psf/requests && git -C requests checkout 3c7baaa05ab4aa49cc819ce3a819d260de19c157
codelens eval requests --top-k 5
git clone https://github.com/pallets/flask && git -C flask checkout 49943b5a94413a530761350f04e896f76e8d620e
codelens eval flask --top-k 5
```

**requests** @ `3c7baaa05ab4` (46 benchmark files, 768 chunks, 106 edges):

| Retrieval Strategy | Recall@5 | HitRate@5 | MRR@5 | Avg Latency (ms) |
|---|---:|---:|---:|---:|
| BM25 Only (Code Tokenizer) | 92.5% | 95.0% | 0.879 | 2.27 |
| Vector Only (Local Hash TF-IDF) | 55.0% | 60.0% | 0.392 | 26.81 |
| Hybrid (BM25 + Vector RRF) | 82.5% | 85.0% | 0.662 | 30.11 |
| **Hybrid + Graph (RRF + 1-hop Boost)** | **100.0%** | **100.0%** | **0.812** | **34.32** |

**flask** @ `49943b5a9441` (86 benchmark files, 1005 chunks, 166 edges):

| Retrieval Strategy | Recall@5 | HitRate@5 | MRR@5 | Avg Latency (ms) |
|---|---:|---:|---:|---:|
| BM25 Only (Code Tokenizer) | 90.0% | 95.0% | 0.775 | 5.20 |
| Vector Only (Local Hash TF-IDF) | 65.0% | 70.0% | 0.421 | 35.70 |
| Hybrid (BM25 + Vector RRF) | 85.0% | 90.0% | 0.633 | 39.62 |
| **Hybrid + Graph (RRF + 1-hop Boost)** | **90.0%** | **90.0%** | **0.478** | **38.07** |

- **Citation resolution & support**: resolution **100.0%** on both repositories (avg 12.6 / 12.05 citations per answer, offline grounded mode); support check passes **94.9%** (requests) / **90.1%** (flask) of genuine citations and flags **34.2%** / **44.8%** of cross-case mismatched citations.
- **Takeaway (honest)**: symbol-heavy code queries are lexically friendly, so BM25 alone is strong externally (92.5% / 90.0% Recall@5). The local hash TF-IDF vector is the weak leg (55.0% / 65.0%) and pulls RRF fusion below BM25 on MRR. 1-hop graph expansion consistently lifts recall (82.5%→100.0% on requests; 85.0%→90.0% on flask) but costs MRR on hub-dense graphs like Flask's (0.633→0.478), where high-degree hubs inject many neighbors into the top ranks. Replacing the hash vector with semantic embeddings removes this weakness — see the comparison above (external vector MRR 0.392/0.421 → 1.000/0.967).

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
# No mount: serves the bundled CodeLens source as a ready-to-explore demo
docker run -p 127.0.0.1:8000:8000 codelens
# Mount a repository at /workspace to analyze it instead (loading confined to /workspace)
docker run -p 127.0.0.1:8000:8000 -v "$(pwd):/workspace" codelens
```

For a public hosted demo, set `CODELENS_DEMO_MODE=1`: only the preloaded sample repository can be loaded and LLM settings are frozen, so visitors cannot turn the deployment into an arbitrary clone/index service.

---

## Testing

```bash
pytest -v
```

---

## License

MIT License — see [LICENSE](LICENSE).
