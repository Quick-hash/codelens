import asyncio
import json
import math

import httpx
import pytest

from codelens.agent.engine import CodeLensAgent
from codelens.agent.llm_client import LLMClient
from codelens.agent.verifier import (
    TfidfSupportScorer,
    extract_claim,
    support_rate,
    verify_citations,
)
from codelens.config import Settings
from codelens.indexing.bm25 import BM25Index, tokenize_code
from codelens.indexing.embeddings import LocalVectorEmbedder, VectorIndex
from codelens.models import AgentAnswer, CodeChunk
from codelens.workspace import CodeLensWorkspace


@pytest.fixture
def workspace(tmp_path):
    (tmp_path / "service.py").write_text(
        'from normalizer import clean\n\ndef parseInvoice(raw):\n'
        '    """解析发票。"""\n    return clean(raw)\n', encoding="utf8")
    (tmp_path / "normalizer.py").write_text('def clean(raw):\n    return raw.strip()\n')
    (tmp_path / "empty.md").write_text("")
    (tmp_path / "long.md").write_text("line\n" * 150)
    return CodeLensWorkspace.from_source(str(tmp_path), Settings())


def test_lexical_index():
    assert tokenize_code("src/HTTPServer.parseID_snake_case-x/发票号") == [
        "src", "http", "server", "parse", "id", "snake", "case", "发", "票", "号", "发票", "票号"]
    chunk = CodeChunk(chunk_id="a", file_path="lib/worker.py", symbol_name="parseInvoice",
                      symbol_type="function", language="python", start_line=1, end_line=2,
                      content="ordinary", signature="signature", docstring="发票", calls=["cleanup"])
    other = chunk.model_copy(update=dict(chunk_id="b", file_path="lib/other.py",
                                        symbol_name="ordinary", content="parseInvoice",
                                        signature="", docstring="", calls=[]))
    index = BM25Index([chunk, other])
    for query in ["parse_invoice", "worker", "signature", "发票", "cleanup"]:
        assert index.search(query)[0][0] == chunk
    assert index.search("absent") == []


def test_local_vectors(workspace):
    texts = ["normalize invoice", "compile shader", ""]
    local = LocalVectorEmbedder(128)
    local.fit(texts)
    vectors = local.embed(texts)
    assert [math.hypot(*v) for v in vectors] == pytest.approx([1, 1, 0])
    assert local.embed_query(texts[0]) == vectors[0]
    fresh = LocalVectorEmbedder(128)
    fresh.fit(texts)
    assert fresh.embed(texts) == vectors
    hits = VectorIndex(workspace.chunks).search("parseInvoice 发票")
    assert hits[0][0].symbol_name == "parseInvoice"
    assert 0 < hits[0][1] <= 1.00000001


def test_semantic_backend_selection_and_fallback(workspace, monkeypatch):
    import codelens.indexing.embeddings as embeddings

    class StubEmbedder:
        def __init__(self, model_name):
            self.model_name = model_name

        def embed(self, texts):
            return [[1.0, 0.0] if "invoice" in t.lower() else [0.0, 1.0] for t in texts]

        def embed_query(self, query):
            return [1.0, 0.0]

    monkeypatch.setattr(embeddings, "FastEmbedEmbedder", StubEmbedder)
    index = VectorIndex(workspace.chunks, Settings(local_embedding_model="stub-model"))
    assert index.backend == "semantic:stub-model"
    hits = index.search("invoice")
    assert hits and hits[0][0].file_path == "service.py"
    assert any(c.symbol_name == "parseInvoice" for c, _ in hits)

    class BrokenEmbedder:
        def __init__(self, model_name):
            raise RuntimeError("model unavailable")

    monkeypatch.setattr(embeddings, "FastEmbedEmbedder", BrokenEmbedder)
    fallback = VectorIndex(workspace.chunks, Settings(local_embedding_model="stub-model"))
    assert fallback.backend == "hash-tfidf"
    assert fallback.search("parseInvoice 发票")

    assert VectorIndex(workspace.chunks).backend == "hash-tfidf"


@pytest.mark.parametrize("failure", ["none", "index", "query"])
def test_remote_vectors(workspace, monkeypatch, failure):
    client = httpx.Client
    calls = []

    def respond(request):
        texts = json.loads(request.content)["input"]
        assert request.url.path == "/v1/embeddings"
        assert request.headers["Authorization"] == "Bearer test"
        calls.append(len(texts))
        if (failure == "index" and len(calls) == 1) or (failure == "query" and len(calls) == 2):
            raise httpx.ReadTimeout("timeout", request=request)
        return httpx.Response(200, json={"data": [
            {"index": i, "embedding": [2, 0] if i == 0 else [0, 1]}
            for i in reversed(range(len(texts)))]})

    monkeypatch.setattr(httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(respond), **kw))
    remote = VectorIndex(workspace.chunks, Settings(embedding_api_key="test", embedding_model="mock"))
    result = remote.search("parseInvoice")
    if failure == "none":
        assert result == [(workspace.chunks[0], 1.0)]
    else:
        assert result == VectorIndex(workspace.chunks).search("parseInvoice")
    assert len(calls) == (1 if failure == "index" else 2)


def test_hybrid_modes(workspace):
    search = workspace.retriever.search
    query = "parseInvoice"
    count = len(workspace.chunks)
    contributions = {}
    for mode in ("bm25", "vector"):
        for rank, hit in enumerate(search(query, count, mode), 1):
            assert hit.sources == [mode] and hit.score == getattr(hit, mode + "_score")
            key = hit.chunk.chunk_id
            contributions[key] = contributions.get(key, 0) + 1 / (60 + rank)
    hybrid = search(query, count, "hybrid")
    assert {h.chunk.chunk_id: h.score for h in hybrid} == pytest.approx(contributions)
    expanded = search(query, count, "hybrid_graph")
    assert any(h.chunk.file_path == "normalizer.py" and "graph" in h.sources for h in expanded)
    for hit in expanded:
        assert ("graph" in hit.sources) == (hit.graph_boost > 0)
        assert hit.score == pytest.approx(contributions.get(hit.chunk.chunk_id, 0) + hit.graph_boost)
    with pytest.raises(ValueError):
        search(query, 2, "invalid")


def test_symbol_order(workspace):
    chunk = workspace.chunks[0]
    retriever = type(workspace.retriever)(
        [chunk.model_copy(update={"symbol_name": name}) for name in ["reparse", "parser", "Parse"]],
        workspace.graph)
    assert [c.symbol_name for c in retriever.get_symbol("parse")] == ["Parse", "parser", "reparse"]
    assert len(retriever.get_symbol("parse", 1)) == 1


def test_verify_citations(workspace):
    file = workspace.get_file("service.py")
    files = {"src/service.py": file, "empty.md": workspace.get_file("empty.md")}
    text = (r"[.\src\service.py:1] [src/service.py:1-1] [src/service.py:1-5] "
            "[src/service.py:5-2] [src/service.py:0] [src/service.py:6] [missing:1] [empty.md:1]")
    checks, accuracy = verify_citations(text, files)
    assert [c.valid for c in checks] == [True, True, False, False, False, False, False]
    assert checks[0].raw == r"[.\src\service.py:1]" and checks[0].file_path == "src/service.py"
    assert accuracy == 2 / 7
    assert verify_citations("no citations", files) == ([], 1.0)


def test_extract_claim_keeps_filenames_and_skips_headings():
    prose = "- `src/service.py` imports `src/util.py` [src/service.py:1-9]\n### Excerpt [src/service.py:1-3]"
    start = prose.index("[src/service.py:1-9]")
    claim = extract_claim(prose, start, start + len("[src/service.py:1-9]"))
    assert claim == "src/service.py` imports `src/util.py"
    hstart = prose.index("[src/service.py:1-3]")
    assert extract_claim(prose, hstart, hstart + len("[src/service.py:1-3]")) == ""


def test_citation_support_scoring(workspace):
    files = workspace.toolbox.files_by_path
    scorer = TfidfSupportScorer(workspace.retriever.vector.local)
    good = "- `parseInvoice` parses invoice text [service.py:3-5]"
    checks, _ = verify_citations(good, files, support_scorer=scorer)
    assert checks[0].supported is True and checks[0].support_score >= 0.35
    assert "parseInvoice" in checks[0].claim

    bad = "- `parseInvoice` parses invoice text [normalizer.py:1-2]"
    checks, _ = verify_citations(bad, files, support_scorer=scorer)
    assert checks[0].valid and checks[0].supported is False

    heading = "### Implementation excerpt [service.py:3-5]"
    checks, _ = verify_citations(heading, files, support_scorer=scorer)
    assert checks[0].supported is None and checks[0].support_score is None
    assert support_rate(checks) == 1.0


def test_toolbox_and_workspace(workspace):
    execute = workspace.toolbox.execute
    assert workspace.summary.edge_count == 1
    assert all("content" not in f for f in workspace.list_files())
    data, hits = execute("search_code", {"query": "发票"}, "bm25")
    assert hits and json.loads(data)[0]["symbol_name"] == "parseInvoice"
    assert json.loads(execute("get_symbol", {"name": "parseInvoice"})[0])[0]["start_line"] == 3
    assert json.loads(execute("get_repo_overview", {})[0])["file_count"] == 4
    args = dict(file_path="long.md", start_line=2, end_line=150)
    result = json.loads(execute("read_file_lines", args)[0])
    assert result == workspace.read_lines(**args)
    assert result["content"].splitlines() == [f"{i}: line" for i in range(2, 122)]
    for path in ["../service.py", "/service.py", r"C:\service.py", "missing.py", "long.md\0"]:
        assert workspace.get_file(path) is None
        with pytest.raises(ValueError):
            execute("read_file_lines", {**args, "file_path": path})
        with pytest.raises(ValueError):
            execute("get_neighbors", {"file_path": path})
    for change in [dict(start_line=True), dict(start_line=0), dict(end_line=151),
                   dict(end_line=1), dict(extra=True), dict(start_line="1")]:
        with pytest.raises(ValueError):
            execute("read_file_lines", {**args, **change})
    for name, args in [("unknown", {}), ("search_code", {}), ("get_symbol", {"name": " "})]:
        with pytest.raises(ValueError):
            execute(name, args)


async def collect(agent, question, **kwargs):
    return [event async for event in agent.ask_stream(question, **kwargs)]


@pytest.mark.parametrize("question,heading", [
    ("parseInvoice 如何解析发票？", "源码依据"), ("How does parseInvoice work?", "Source evidence")])
def test_offline_end_to_end(workspace, question, heading):
    answer = asyncio.run(workspace.agent.ask(question, top_k=1, mode="bm25"))
    events = asyncio.run(collect(workspace.agent, question, top_k=1, mode="bm25"))
    assert [e["type"] for e in events[:3]] == ["step"] * 3
    assert all(e["type"] == "token" for e in events[3:-1])
    assert events[-1]["type"] == "done"
    streamed = AgentAnswer.model_validate(events[-1]["data"])
    assert streamed.answer == answer.answer == "".join(e["data"]["delta"] for e in events[3:-1])
    assert (answer.mode, answer.model) == ("offline", "offline-grounded")
    assert [s.tool_name for s in answer.steps] == ["search_code", "get_neighbors", "read_file_lines"]
    assert heading in answer.answer and "return clean(raw)" in answer.answer
    assert "normalizer.py" in answer.answer and "[service.py:3-5]" in answer.answer
    assert answer.citations and answer.citation_accuracy == 1 and answer.retrieved_chunks


@pytest.mark.parametrize("budget", [2, 4])
def test_online_tool_loop(workspace, budget):
    def call(name, args, ident):
        return {"id": ident, "type": "function",
                "function": {"name": name, "arguments": json.dumps(args)}}

    class MockLLM:
        async def chat(self, messages, tools=None, temperature=0.2):
            assert len(tools) == 5 and "file_path:start_line-end_line" in messages[0]["content"]
            results = [m for m in messages if m["role"] == "tool"]
            if not results:
                calls = [call("search_code", {"query": "parseInvoice"}, "one")]
            elif len(results) == 1:
                assert json.loads(results[0]["content"])[0]["file_path"] == "service.py"
                calls = [call("get_neighbors", {"file_path": "service.py"}, "two"),
                         call("get_repo_overview", {}, "three")]
            else:
                return {"role": "assistant", "content": "See [service.py:3-5] and [missing:1]."}
            return {"role": "assistant", "content": None, "tool_calls": calls}

        async def chat_stream(self, messages):
            assert messages[-1]["tool_call_id"] == "three" and "budget" in messages[-1]["content"]
            assert json.loads(messages[-2]["content"])["imports"] == ["normalizer.py"]
            yield "See "
            yield "[service.py:3-5] and [missing:1]."

    agent = CodeLensAgent(workspace.toolbox, Settings(api_key="test", max_agent_steps=budget), MockLLM())
    answer = asyncio.run(agent.ask("parseInvoice", top_k=1, mode="bm25"))
    assert answer.mode == "online" and len(answer.steps) == min(3, budget)
    assert answer.citation_accuracy == 0.5 and len(answer.retrieved_chunks) == 1
    assert answer.steps[0].tool_args["top_k"] == 1


def test_llm_transport(monkeypatch):
    def handle(request):
        assert request.url.path == "/v1/chat/completions"
        payload = json.loads(request.content)
        if payload.get("stream"):
            return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: [DONE]\n\n')
        assert payload["tools"] and request.headers["Authorization"] == "Bearer test"
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "ok"}}]})

    client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: client(transport=httpx.MockTransport(handle), **kw))
    llm = LLMClient(Settings(api_key="test"))

    async def check():
        message = await llm.chat([], tools=[{"type": "function"}])
        assert message["content"] == "ok"
        assert [s async for s in llm.chat_stream([])] == ["ok"]

    asyncio.run(check())
