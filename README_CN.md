# CodeLens

**基于 AST 依赖图谱、混合检索（Hybrid RAG）与源码引用校验的代码库分析 Agent**

[English](README.md) | [简体中文](README_CN.md)

![CI](https://github.com/Quick-hash/codelens/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-SSE%20%E6%B5%81%E5%BC%8F%E8%BE%93%E5%87%BA-009688?logo=fastapi&logoColor=white)
![Zero-Key Mode](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C%E6%A8%A1%E5%BC%8F-OpenAI%20%E5%85%BC%E5%AE%B9%20%2B%20%E7%A6%BB%E7%BA%BF%E5%BC%80%E7%AE%B1%E5%8D%B3%E7%94%A8-38BDF8)
![License](https://img.shields.io/badge/License-MIT-34D399)

**CodeLens** 是一个零黑盒、纯 Python 自研的代码仓库理解与架构分析引擎。输入任意本地目录或 HTTPS GitHub 仓库地址，即可完成 **Python AST / JS-TS 符号与圈复杂度解析 → 模块依赖图谱构建 → BM25 + 向量 + 1-hop 图谱 RRF 混合检索 → 多步工具调用 Agent 流式问答 → `[file:start-end]` 源码行号真实性校验** 全流程。

> **无 API Key 也能开箱即用**：支持接入任意 OpenAI 兼容接口（DeepSeek / 硅基流动 / OpenAI / 智谱等），同时内置零外部依赖的本地特征向量索引与离线源码有据合成模式（Offline Grounded Mode），克隆后一条命令即可体验图谱、检索、问答与消融评测。

---

## 实机演示

### 三栏暗黑风 Web 控制台（交互式依赖图谱 + Agent 工具轨迹 + 已校验引用）
![CodeLens 控制台总览](docs/images/console-overview.png)

### 点击 `[file:line]` 引用直达源码高亮抽屉
![CodeLens 源码引用高亮抽屉](docs/images/citation-drawer.png)

---

## 系统架构

```mermaid
flowchart LR
    Repo["仓库导入 (本地目录 / GitHub URL)"] --> Parser["静态解析器 (Python AST + JS/TS 符号)"]
    Parser --> Chunks["语义代码块 (函数 / 类 / 圈复杂度)"]
    Parser --> Graph["依赖图谱 (导入解析 / 入出度枢纽 / 多跳 BFS)"]
    Chunks --> Index["双路索引 (代码分词 BM25 + 本地/API 向量)"]
    Graph --> Hybrid["Hybrid + Graph 检索器 (RRF 融合 + 1-hop 邻域加权)"]
    Index --> Hybrid
    Hybrid --> Agent["多步 Agent 引擎 (Tool Calling + 步数上限 + SSE)"]
    Agent --> Verifier["引用校验器 (校验 [path:start-end] 文件与行号边界)"]
    Verifier --> UI["FastAPI 内嵌暗黑风控制台 & CLI"]
    Hybrid --> Eval["自动化消融评测 (Recall@5 / MRR@5 / 引用准确率)"]
```

---

## 核心工程亮点

- **代码感知解析与复杂度分析**：基于 Python 标准库 `ast` 精准提取函数、异步函数、类、方法、装饰器、调用链与 McCabe 圈复杂度（语法错误时优雅降级），同时支持 JS/TS 的 ES6/CommonJS 导入与符号解析，以及 Markdown 按标题分块。
- **模块依赖图谱与枢纽识别**：准确解析 Python 绝对/相对/包级导入与 JS/TS 相对路径导入，计算节点入度/出度自动识别架构枢纽文件，支持多跳 BFS 邻域查询。
- **零黑盒 Hybrid + Graph 检索管线**：
  - 代码感知分词（拆分 `camelCase` / `snake_case` / 路径 + 中英文双语切片）+ 符号加权 **BM25**
  - 支持 OpenAI 兼容 `/embeddings` 接口，并在离线或调用异常时自动降级为 512 维 blake2b 哈希词元/3-gram **本地 TF-IDF 向量索引**
  - **RRF（Reciprocal Rank Fusion）** 融合双路排序，并对 Top 命中文件的 **1-hop 依赖邻域**追加 `graph_boost`
- **可控多步 Agent 与引用防幻觉校验**：
  - 内置 `search_code`、`get_symbol`、`get_neighbors`、`read_file_lines`（路径穿越防护 + 单次 120 行上限）、`get_repo_overview` 5 个安全工具，通过 `max_agent_steps` 防止死循环
  - 基于 FastAPI **Server-Sent Events (SSE)** 实时流式推送工具调用轨迹（`step`）、回答增量（`token`）与终态校验结果（`done`）
  - `verify_citations` 自动剥离代码块围栏并逐条核验 `[path:start-end]` 引用的文件存在性与行号区间
- **可复现四组消融评测（Eval）**：一键执行 `codelens eval`，量化对比 BM25 / 纯向量 / Hybrid RRF / Hybrid+Graph 四组检索策略。

---

## 消融评测结果（可本地一键复现）

在本仓库上执行 `codelens eval . --top-k 5`（30 个已索引文件、199 个 AST/文档代码块、64 条依赖边、32 条中英文跨文件架构与符号问答用例，确定性离线模式）：

| 检索策略 | Recall@5 | HitRate@5 | MRR@5 | 平均延迟 (ms) |
|---|---:|---:|---:|---:|
| BM25 Only（代码感知分词） | 59.9% | 68.8% | 0.414 | 0.47 |
| Vector Only（本地哈希 TF-IDF 向量） | 63.0% | 75.0% | 0.539 | 7.28 |
| Hybrid（BM25 + Vector RRF 融合） | 69.3% | 81.2% | 0.558 | 7.58 |
| **Hybrid + Graph（RRF + 1-hop 依赖图扩展）** | **79.2%** | **87.5%** | **0.625** | **7.67** |

- **端到端源码引用校验准确率**：32 条用例 **100.0%** 校验通过（逐条核验文件存在性与行号区间边界；平均每次回答包含 8.72 条已校验引用，离线模式端到端平均延迟 8.72 ms）。
- **结论**：四组消融呈清晰单调递增——BM25 + 向量 RRF 融合将 `Recall@5` 从 `59.9% / 63.0%` 提升至 `69.3%`，在此基础上叠加 **1-hop AST 依赖图谱邻域扩展**，进一步将 `Recall@5` 推升至 **`79.2%`（较单路基线 +16.2~19.3 个百分点）**，`MRR@5` 达到 **`0.625`**，且几乎零额外延迟开销。

---

## 快速上手

### 1. 安装依赖
```bash
git clone https://github.com/Quick-hash/codelens.git
cd codelens
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. 可选：配置 OpenAI 兼容模型 API
如需接入在线大模型（跳过此步则默认以离线有据模式运行）：
```bash
cp .env.example .env
# 在 .env 中填写 CODELENS_API_KEY、CODELENS_BASE_URL、CODELENS_MODEL
```

### 3. 一键启动 Web 控制台
```bash
codelens serve . --port 8000
# 浏览器访问 http://127.0.0.1:8000
```

### 4. CLI 常用命令
```bash
# 索引仓库并查看架构枢纽统计
codelens index .

# 命令行向 Agent 提问
codelens ask . "HybridRetriever 是如何融合 BM25、向量与图谱扩展的？"

# 运行四组检索消融与引用校验评测
codelens eval . --top-k 5
```

### 5. Docker 一键运行
```bash
docker build -t codelens .
# 默认仅绑定本机 127.0.0.1，且镜像内通过 CODELENS_ALLOWED_ROOT=/workspace 限制 Web 端仅可加载挂载目录
docker run -p 127.0.0.1:8000:8000 -v "$(pwd):/workspace" codelens codelens serve /workspace --host 0.0.0.0 --port 8000
```

---

## 运行测试

```bash
pytest -v
```

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。
