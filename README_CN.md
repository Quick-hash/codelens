# CodeLens

**基于 AST 依赖图谱、混合检索（Hybrid RAG）与源码引用校验的代码库分析 Agent**

[English](README.md) | [简体中文](README_CN.md)

![CI](https://github.com/Quick-hash/codelens/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-SSE%20%E6%B5%81%E5%BC%8F%E8%BE%93%E5%87%BA-009688?logo=fastapi&logoColor=white)
![Zero-Key Mode](https://img.shields.io/badge/%E8%BF%90%E8%A1%8C%E6%A8%A1%E5%BC%8F-OpenAI%20%E5%85%BC%E5%AE%B9%20%2B%20%E7%A6%BB%E7%BA%BF%E5%BC%80%E7%AE%B1%E5%8D%B3%E7%94%A8-38BDF8)
![License](https://img.shields.io/badge/License-MIT-34D399)

**CodeLens** 是一个零黑盒、纯 Python 自研的 **本地与 GitHub 代码库深度学习工作台**。输入本机任意项目目录或 HTTPS GitHub 仓库链接，即可自动生成 **4 阶段由浅入深的阅读路线**、识别 **技术栈与核心工程知识点卡片**、打开带 **AST 符号大纲与一键函数精讲的内嵌源码精读器**、查看清爽的 **模块化架构分层视图**、一键导出 **Markdown 学习笔记**，并搭配支持 **BM25 + 向量 + 1-hop 依赖图谱 RRF 混合检索** 与 **`[file:start-end]` 行号引用校验** 的 AI 代码导师。

> **无 API Key 也能开箱即用**：支持右上角 `⚙ API` 弹窗一键接入 DeepSeek / 硅基流动 / OpenAI 等任意兼容大模型，同时内置零外部依赖的本地特征向量索引与离线 AST 教学/源码精讲模式。

---

## 实机演示

### 学习工作台 — 4 阶段阅读路线、技术栈识别与带引用校验的 AI 代码导师
![CodeLens 学习工作台](docs/images/console-overview.png)

### 内嵌源码精读器 — AST 符号大纲、依赖跳转与一键函数精讲
![CodeLens 源码精读器](docs/images/citation-drawer.png)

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
    Agent --> Verifier["引用校验器 (文件与行号边界 + 论断支撑评分)"]
    Verifier --> UI["FastAPI 内嵌暗黑风控制台 & CLI"]
    Hybrid --> Eval["自动化消融评测 (Recall@5 / MRR@5 / 引用准确率)"]
```

---

## 核心工程亮点

- **中英双语三标签「项目学习工作台」**：
  - **① 学习路线 & 知识点卡片**：基于 AST 与依赖图谱自动规划 4 阶段阅读顺序（程序入口 → 基础契约枢纽 → 核心算法 → 测试用例），自动识别技术栈与 10 类工程知识点并附带可点击源码行号。
  - **② 内嵌源码精读器**：居中全高源码阅读区，附带上下游依赖跳转标签、AST 符号大纲，点一下即可触发 **「AI 讲解此文件 / 讲解此函数 / 提取知识点」**。
  - **③ 架构分层视图 & 笔记导出**：按目录层级清晰展现模块职责与依赖，并支持一键下载结构化 Markdown 学习笔记（`/api/export/notes`）。
  - **任意本机项目 + 热门 GitHub 示例**：本机 `127.0.0.1` 启动支持直接分析电脑上任意目录，顶部内置最近历史记录与热门开源项目一键试玩。
- **代码感知解析与复杂度分析**：基于 Python 标准库 `ast` 精准提取函数、异步函数、类、方法、装饰器、调用链与 McCabe 圈复杂度（语法错误时优雅降级），同时支持 JS/TS 的 ES6/CommonJS 导入与符号解析。
- **零黑盒 Hybrid + Graph 检索管线**：
  - 代码感知分词（拆分 `camelCase` / `snake_case` / 路径 + 中英文双语切片）+ 符号加权 **BM25**
  - 支持 OpenAI 兼容 `/embeddings` 接口，并在离线或异常时自动降级为 512 维 blake2b 哈希词元/3-gram **本地 TF-IDF 向量索引**；可选本地语义 embedding（fastembed，如 BGE）：`pip install "codelens[embeddings]"` + `CODELENS_LOCAL_EMBEDDING_MODEL`
  - **RRF（Reciprocal Rank Fusion）** 融合双路排序，并对 Top 命中文件的 **1-hop 依赖邻域**追加 `graph_boost`
- **可控多步 AI 导师与引用校验**：
  - 内置 5 个安全工具，基于 FastAPI **Server-Sent Events (SSE)** 实时流式推送工具轨迹与回答增量，支持页面右上角 `⚙ API` 热切换在线模型
  - `verify_citations` 自动剥离代码块围栏并逐条核验 `[path:start-end]` 引用的文件存在性与行号区间，再对论断句与被引代码行做支撑评分（IDF 加权的判别性词元覆盖率，阈值经标定），无支撑引用会被标记
- **可复现四组消融评测（Eval）**：一键执行 `codelens eval`，量化对比 BM25 / 纯向量 / Hybrid RRF / Hybrid+Graph 四组检索策略；内置 requests / Flask 两个外部仓库评测集（固定上游版本、按期望文件自动匹配选择），验证检索的跨仓库泛化能力。

---

## 消融评测结果（可本地一键复现）

在本仓库上执行 `codelens eval . --top-k 5`（32 个评测文件、230 个 AST/文档代码块、78 条依赖边、32 条中英文跨文件架构与符号问答用例，确定性离线模式；评测语料排除 README 文件，避免已发布表格反过来影响测量结果）：

| 检索策略 | Recall@5 | HitRate@5 | MRR@5 | 平均延迟 (ms) |
|---|---:|---:|---:|---:|
| BM25 Only（代码感知分词） | 54.7% | 65.6% | 0.466 | 0.81 |
| Vector Only（本地哈希 TF-IDF 向量） | 62.5% | 78.1% | 0.566 | 8.25 |
| Hybrid（BM25 + Vector RRF 融合） | 68.8% | 84.4% | 0.589 | 9.12 |
| **Hybrid + Graph（RRF + 1-hop 依赖图扩展）** | **81.8%** | **93.8%** | **0.572** | **9.07** |

- **端到端引用落点校验**：32 条用例中，模型输出的引用 **100.0%** 能落到真实已索引源码行（逐条核验文件存在性与行号区间边界；平均每次回答包含 9.41 条引用，离线模式端到端平均延迟 19.24 ms，本机实测）。
- **引用支撑校验**（阈值 0.35）：被评估的真实引用中 **93.0%** 被判定为有被引代码行支撑；跨用例错配引用（把论断换到另一文件的代码行上重打分）中 **47.4%** 被标记为无支撑。
- **结论**：BM25 + 向量 RRF 融合将 `Recall@5` 从 `54.7% / 62.5%` 提升至 `68.8%`、`MRR@5` 提升至 `0.589`；在此基础上叠加 **1-hop AST 依赖图谱邻域扩展**，`Recall@5` 进一步升至 **`81.8%`（较 Hybrid +13.0 个百分点，较单路基线 +19.3~27.1 个百分点）**，`HitRate@5` 达 **`93.8%`**，`MRR@5` 基本持平（`0.572`）——图扩展以可忽略的延迟代价补回了更多相关文件，且基本不改变首个命中的排名。
- **校验口径说明**：引用校验分两层——落点校验（文件存在、行号区间合法）与支撑校验（论断句的判别性代码词元被被引行覆盖的 IDF 加权比例，阈值在三个数据集共 623 条真实引用 vs 623 条错配引用上标定）。支撑评分是词面语义代理而非蕴含证明：它能标记指向无关代码的引用，但论断仍可能在与引用共享词汇的同时是错的；LLM 蕴含判定为后续工作。

### 语义 Embedding 对比（哈希 TF-IDF vs. BGE）

零依赖的向量后端是哈希 TF-IDF（数关键词重叠，不懂语义）。装上可选的语义后端（`pip install "codelens[embeddings]"`，`CODELENS_LOCAL_EMBEDDING_MODEL=BAAI/bge-small-en-v1.5`，本地 ONNX 推理，仍不需要 API key）后，三个数据集的格局全部改变（`codelens eval <repo> --local-embedding-model BAAI/bge-small-en-v1.5`）：

| 数据集 | 向量路 Recall@5 / MRR（哈希 → BGE） | Hybrid+Graph Recall@5 / MRR（哈希 → BGE） |
|---|---|---|
| codelens（自评测） | 62.5% / 0.566 → **76.6% / 0.828** | 81.8% / 0.572 → **84.4% / 0.695** |
| requests | 55.0% / 0.392 → **95.0% / 1.000** | 100.0% / 0.812 → 97.5% / 0.785 |
| flask | 65.0% / 0.421 → **97.5% / 0.967** | 90.0% / 0.478 → **100.0% / 0.710** |

- **结论**：语义 embedding 把最弱的一路变成了最强的单路（外部 MRR 1.000 / 0.967）。等权 RRF 此时反而*稀释*强向量路（各数据集 Hybrid 的 MRR 都低于向量路单跑），图扩展仍能买召回（flask 90.0% → 100.0%）但付出 MRR 代价——加权融合是下一个杠杆。代价（本机单线程 ONNX 实测）：查询延迟约 30–63 ms vs 8 ms，索引分钟级 vs 秒级，正常硬件会快得多。一个值得注意的相互作用：自评测的词面支撑通过率在 BGE 下从 93.0% 降到 86.6%，因为语义检索找到的证据与论断的关键词重叠更少，词面支撑评分更难识别（仍高于 0.85 质量门）。哈希 TF-IDF 保留为零依赖默认；能接受可选依赖时推荐 BGE。

---

## 外部仓库评测（泛化验证）

为验证检索不只在 CodeLens 自身代码上有效，同一套四组消融在两个固定版本的第三方仓库上运行（各 20 条跨文件与符号问答，期望文件按固定版本源码标注）。评测运行器会按期望文件与已索引仓库的匹配程度自动选择评测集（可用 `--dataset` 强制指定）：

```bash
git clone https://github.com/psf/requests && git -C requests checkout 3c7baaa05ab4aa49cc819ce3a819d260de19c157
codelens eval requests --top-k 5
git clone https://github.com/pallets/flask && git -C flask checkout 49943b5a94413a530761350f04e896f76e8d620e
codelens eval flask --top-k 5
```

**requests** @ `3c7baaa05ab4`（46 个评测文件、768 个代码块、106 条依赖边）：

| 检索策略 | Recall@5 | HitRate@5 | MRR@5 | 平均延迟 (ms) |
|---|---:|---:|---:|---:|
| BM25 Only（代码感知分词） | 92.5% | 95.0% | 0.879 | 2.27 |
| Vector Only（本地哈希 TF-IDF 向量） | 55.0% | 60.0% | 0.392 | 26.81 |
| Hybrid（BM25 + Vector RRF 融合） | 82.5% | 85.0% | 0.662 | 30.11 |
| **Hybrid + Graph（RRF + 1-hop 依赖图扩展）** | **100.0%** | **100.0%** | **0.812** | **34.32** |

**flask** @ `49943b5a9441`（86 个评测文件、1005 个代码块、166 条依赖边）：

| 检索策略 | Recall@5 | HitRate@5 | MRR@5 | 平均延迟 (ms) |
|---|---:|---:|---:|---:|
| BM25 Only（代码感知分词） | 90.0% | 95.0% | 0.775 | 5.20 |
| Vector Only（本地哈希 TF-IDF 向量） | 65.0% | 70.0% | 0.421 | 35.70 |
| Hybrid（BM25 + Vector RRF 融合） | 85.0% | 90.0% | 0.633 | 39.62 |
| **Hybrid + Graph（RRF + 1-hop 依赖图扩展）** | **90.0%** | **90.0%** | **0.478** | **38.07** |

- **引用落点与支撑校验**：两个仓库落点校验均为 **100.0%**（平均每次回答 12.6 / 12.05 条引用，离线模式）；支撑校验通过真实引用的 **94.9%**（requests）/ **90.1%**（flask），并标记跨用例错配引用的 **34.2%** / **44.8%**。
- **结论（诚实版）**：符号密集型代码问题对词面检索友好，BM25 单路在外部仓库已很强（Recall@5 92.5% / 90.0%）；本地哈希 TF-IDF 向量是短板（55.0% / 65.0%），会把 RRF 融合的 MRR 拉到 BM25 以下。1-hop 图扩展在两个仓库都提升召回（requests 82.5%→100.0%；flask 85.0%→90.0%），但在 Flask 这类枢纽密集的图上会付出 MRR 代价（0.633→0.478），因为高度数枢纽会把大量邻居注入前排。用语义 embedding 替换哈希向量可消除这一短板——见上文对比（外部向量路 MRR 0.392/0.421 → 1.000/0.967）。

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
# 不挂载：直接以镜像内置的 CodeLens 源码为示例仓库，开箱可探索
docker run -p 127.0.0.1:8000:8000 codelens
# 挂载仓库到 /workspace 则分析该仓库（Web 端加载范围限制在 /workspace 内）
docker run -p 127.0.0.1:8000:8000 -v "$(pwd):/workspace" codelens
```

公开托管 demo 时设置 `CODELENS_DEMO_MODE=1`：仅预加载的示例仓库可被加载、LLM 配置被冻结，访客无法把部署变成任意克隆/索引服务。

---

## 运行测试

```bash
pytest -v
```

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。
