(() => {
  const state = {
    repo: null,
    selectedNodeId: null,
    graphTransform: { x: 0, y: 0, k: 1 },
    nodePositions: new Map(),
    busy: false,
    askController: null,
    drawerController: null,
  };

  const $ = (id) => document.getElementById(id);

  function showToast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => el.classList.add("hidden"), 3200);
  }

  function escapeHtml(text) {
    return String(text)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  async function init() {
    bindEvents();
    await refreshHealth();
    try {
      const res = await fetch("/api/repo");
      if (res.ok) {
        const data = await res.json();
        renderRepo(data);
        $("repo-input").value = data.summary.source || ".";
      }
    } catch {
      // No repo preloaded yet
    }
  }

  async function refreshHealth() {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) return;
      const info = await res.json();
      const badge = $("runtime-badge");
      if (info.llm_enabled) {
        badge.textContent = `LLM: ${info.model}`;
        badge.className = "badge badge-online";
      } else {
        badge.textContent = "Offline Grounded";
        badge.className = "badge badge-offline";
      }
      if ($("cfg-base-url") && info.base_url) $("cfg-base-url").value = info.base_url;
      if ($("cfg-model") && info.llm_enabled && info.model) $("cfg-model").value = info.model;
    } catch {
      // ignore
    }
  }

  function bindEvents() {
    $("load-repo-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const source = $("repo-input").value.trim();
      if (!source) return;
      await loadRepository(source);
    });

    $("file-filter").addEventListener("input", () => renderFiles());

    $("ask-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const q = $("ask-input").value.trim();
      if (!q || state.busy) return;
      $("ask-input").value = "";
      await askAgent(q);
    });

    document.querySelectorAll(".chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (state.busy) return;
        const q = btn.getAttribute("data-q");
        if (q) askAgent(q);
      });
    });

    $("zoom-in").addEventListener("click", () => zoomGraph(1.18));
    $("zoom-out").addEventListener("click", () => zoomGraph(0.85));
    $("zoom-reset").addEventListener("click", () => {
      state.graphTransform = { x: 0, y: 0, k: 1 };
      applyGraphTransform();
    });

    $("drawer-close").addEventListener("click", closeDrawer);
    $("drawer-backdrop").addEventListener("click", closeDrawer);
    $("config-btn").addEventListener("click", () => $("config-modal").classList.remove("hidden"));
    $("config-close").addEventListener("click", closeConfigModal);
    $("config-backdrop").addEventListener("click", closeConfigModal);
    document.querySelectorAll(".preset-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const url = btn.dataset.url || "";
        const model = btn.dataset.model || "";
        $("cfg-base-url").value = url || "https://api.openai.com/v1";
        $("cfg-model").value = model || "gpt-4o-mini";
        if (!url) $("cfg-api-key").value = "";
      });
    });
    $("cfg-clear-btn").addEventListener("click", async () => {
      $("cfg-api-key").value = "";
      await saveApiConfig("", $("cfg-base-url").value, $("cfg-model").value);
    });
    $("config-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      await saveApiConfig($("cfg-api-key").value, $("cfg-base-url").value, $("cfg-model").value);
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeDrawer();
        closeConfigModal();
      }
    });

    setupGraphPanZoom();
  }

  async function loadRepository(source) {
    const btn = $("load-btn");
    btn.disabled = true;
    btn.textContent = "Indexing...";
    try {
      const res = await fetch("/api/repos/load", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to index repository");
      renderRepo(data);
      showToast(`Indexed ${data.summary.file_count} files and ${data.summary.chunk_count} AST chunks.`);
    } catch (err) {
      showToast(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Index Repo";
    }
  }

  function renderRepo(data) {
    const prevRepoId = state.repo?.summary?.repo_id || null;
    state.repo = data;
    state.selectedNodeId = null;

    const s = data.summary;
    if (prevRepoId && prevRepoId !== s.repo_id) {
      if (state.askController) {
        state.askController.abort();
        state.askController = null;
      }
      if (state.drawerController) {
        state.drawerController.abort();
        state.drawerController = null;
      }
      $("chat-feed").innerHTML = `<div class="empty-chat">Switched to repository <strong>${escapeHtml(s.name)}</strong>. Ask a question about its architecture or symbols.</div>`;
      $("citation-pill").textContent = "Ready";
      $("citation-pill").className = "badge badge-muted";
      closeDrawer();
    }
    $("repo-title").textContent = s.name;
    $("kpi-files").textContent = s.file_count;
    $("kpi-chunks").textContent = s.chunk_count;
    $("kpi-edges").textContent = s.edge_count;
    $("kpi-lines").textContent = s.total_lines.toLocaleString();

    const pills = $("repo-lang-pills");
    pills.innerHTML = Object.entries(s.languages || {})
      .map(([lang, count]) => `<span class="lang-pill">${escapeHtml(lang)} · ${count}</span>`)
      .join("");

    renderHubs();
    renderFiles();
    renderGraph();

    if (data.hubs && data.hubs.length > 0) {
      selectNode(data.hubs[0].id);
    }
  }

  function renderHubs() {
    const el = $("hub-list");
    const hubs = (state.repo?.hubs || []).slice(0, 5);
    if (!hubs.length) {
      el.innerHTML = `<div class="inspector-empty">No dependency edges detected.</div>`;
      return;
    }
    el.innerHTML = hubs
      .map(
        (n) => `
        <div class="hub-item" data-id="${escapeHtml(n.id)}">
          <span title="${escapeHtml(n.id)}">${escapeHtml(n.id)}</span>
          <span class="hub-deg">↓${n.in_degree} ↑${n.out_degree}</span>
        </div>`
      )
      .join("");
    el.querySelectorAll(".hub-item").forEach((item) => {
      item.addEventListener("click", () => selectNode(item.dataset.id));
    });
  }

  function renderFiles() {
    const el = $("file-list");
    const q = $("file-filter").value.trim().toLowerCase();
    const files = (state.repo?.files || []).filter(
      (f) => !q || f.file_path.toLowerCase().includes(q)
    );
    el.innerHTML = files
      .map(
        (f) => `
        <div class="file-item ${f.file_path === state.selectedNodeId ? "active" : ""}" data-path="${escapeHtml(f.file_path)}">
          <span title="${escapeHtml(f.file_path)}">${escapeHtml(f.file_path)}</span>
          <span class="file-meta">${f.line_count}L · C${f.complexity}</span>
        </div>`
      )
      .join("");
    el.querySelectorAll(".file-item").forEach((item) => {
      item.addEventListener("click", () => {
        const fp = item.dataset.path;
        selectNode(fp);
        openCodeDrawer(fp, 1, 140);
      });
    });
  }

  function complexityColor(c) {
    if (c >= 18) return "#fbbf24";
    if (c >= 6) return "#38bdf8";
    return "#34d399";
  }

  function renderGraph() {
    const svg = $("graph-svg");
    const stage = $("graph-stage");
    const width = stage.clientWidth || 640;
    const height = stage.clientHeight || 420;
    const graph = state.repo?.graph || { nodes: [], edges: [] };
    const nodes = graph.nodes.filter((n) => n.language !== "markdown");
    const nodeIds = new Set(nodes.map((n) => n.id));
    const edges = graph.edges.filter((e) => nodeIds.has(e.source) && nodeIds.has(e.target));

    // Group nodes by directory for clean architectural clustering
    const groups = new Map();
    nodes.forEach((n) => {
      const parts = n.id.split("/");
      const dir = parts.length > 1 ? parts.slice(0, -1).join("/") : "root";
      if (!groups.has(dir)) groups.set(dir, []);
      groups.get(dir).push(n);
    });

    const dirKeys = Array.from(groups.keys()).sort();
    const cx = width / 2;
    const cy = height / 2;
    const outerR = Math.min(width, height) * 0.34;
    state.nodePositions.clear();

    dirKeys.forEach((dir, gIdx) => {
      const list = groups.get(dir);
      const angle = (2 * Math.PI * gIdx) / Math.max(1, dirKeys.length) - Math.PI / 2;
      const gx = dirKeys.length === 1 ? cx : cx + Math.cos(angle) * outerR;
      const gy = dirKeys.length === 1 ? cy : cy + Math.sin(angle) * outerR;
      const subR = Math.min(82, 26 + list.length * 10);
      list.forEach((n, i) => {
        const subAngle = (2 * Math.PI * i) / Math.max(1, list.length);
        const x = list.length === 1 ? gx : gx + Math.cos(subAngle) * subR;
        const y = list.length === 1 ? gy : gy + Math.sin(subAngle) * subR;
        state.nodePositions.set(n.id, { x, y, node: n });
      });
    });

    const edgeSvg = edges
      .map((e) => {
        const a = state.nodePositions.get(e.source);
        const b = state.nodePositions.get(e.target);
        if (!a || !b) return "";
        return `<line class="g-edge" data-source="${escapeHtml(e.source)}" data-target="${escapeHtml(e.target)}"
          x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}"
          stroke="rgba(148,163,184,0.28)" stroke-width="1.4" marker-end="url(#arrow)" />`;
      })
      .join("");

    const nodeSvg = nodes
      .map((n) => {
        const pos = state.nodePositions.get(n.id);
        const r = Math.max(11, Math.min(24, 10 + (n.in_degree + n.out_degree) * 2.1));
        const fill = complexityColor(n.complexity);
        return `
          <g class="g-node" data-id="${escapeHtml(n.id)}" transform="translate(${pos.x.toFixed(1)}, ${pos.y.toFixed(1)})" style="cursor:pointer;">
            <circle r="${r}" fill="${fill}" fill-opacity="0.22" stroke="${fill}" stroke-width="2" />
            <text y="${r + 13}" text-anchor="middle" fill="#cbd5e1" font-size="10.5" font-family="Consolas, monospace">${escapeHtml(n.label)}</text>
            <title>${escapeHtml(n.id)} (Lines: ${n.line_count}, Complexity: ${n.complexity})</title>
          </g>`;
      })
      .join("");

    svg.innerHTML = `
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="21" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="rgba(148,163,184,0.55)" />
        </marker>
      </defs>
      <g id="graph-viewport">${edgeSvg}${nodeSvg}</g>
    `;

    svg.querySelectorAll(".g-node").forEach((g) => {
      g.addEventListener("click", (e) => {
        e.stopPropagation();
        selectNode(g.dataset.id);
      });
      g.addEventListener("dblclick", (e) => {
        e.stopPropagation();
        openCodeDrawer(g.dataset.id, 1, 140);
      });
    });

    state.graphTransform = { x: 0, y: 0, k: 1 };
    applyGraphTransform();
  }

  function selectNode(nodeId) {
    state.selectedNodeId = nodeId;
    renderFiles();

    const graph = state.repo?.graph || { nodes: [], edges: [] };
    const node = graph.nodes.find((n) => n.id === nodeId);
    const imports = graph.edges.filter((e) => e.source === nodeId).map((e) => e.target);
    const importedBy = graph.edges.filter((e) => e.target === nodeId).map((e) => e.source);
    const neighborSet = new Set([nodeId, ...imports, ...importedBy]);

    document.querySelectorAll(".g-node").forEach((el) => {
      const id = el.dataset.id;
      const active = neighborSet.has(id);
      el.style.opacity = active ? "1" : "0.22";
      const circle = el.querySelector("circle");
      if (circle) circle.setAttribute("stroke-width", id === nodeId ? "3.4" : "2");
    });

    document.querySelectorAll(".g-edge").forEach((el) => {
      const s = el.dataset.source;
      const t = el.dataset.target;
      const linked = s === nodeId || t === nodeId;
      el.setAttribute("stroke", linked ? "#38bdf8" : "rgba(148,163,184,0.16)");
      el.setAttribute("stroke-width", linked ? "2.2" : "1.1");
    });

    const box = $("node-inspector");
    if (!node) {
      box.innerHTML = `<div class="inspector-empty">Node not found.</div>`;
      return;
    }

    const symTags = (node.symbols || [])
      .slice(0, 12)
      .map((s) => `<span class="tag">${escapeHtml(s)}</span>`)
      .join("") || `<span class="inspector-empty">No top-level symbols</span>`;

    const depHtml = (list, label) =>
      `<div><div class="section-title">${label} (${list.length})</div><div class="tag-list">${
        list.length
          ? list.map((p) => `<span class="tag" style="cursor:pointer" data-jump="${escapeHtml(p)}">${escapeHtml(p)}</span>`).join("")
          : `<span class="inspector-empty">None</span>`
      }</div></div>`;

    box.innerHTML = `
      <div class="inspector-head">
        <span class="inspector-path">${escapeHtml(node.id)}</span>
        <button id="inspect-open-btn" class="btn-ghost">View Source (${node.line_count}L · C${node.complexity})</button>
      </div>
      <div class="inspector-cols">
        ${depHtml(imports, "Imports")}
        ${depHtml(importedBy, "Imported By")}
      </div>
      <div style="margin-top:8px;">
        <div class="section-title">AST Symbols</div>
        <div class="tag-list">${symTags}</div>
      </div>
    `;

    $("inspect-open-btn").addEventListener("click", () => openCodeDrawer(node.id, 1, 140));
    box.querySelectorAll("[data-jump]").forEach((t) => {
      t.addEventListener("click", () => selectNode(t.dataset.jump));
    });
  }

  function zoomGraph(factor) {
    state.graphTransform.k = Math.max(0.45, Math.min(2.8, state.graphTransform.k * factor));
    applyGraphTransform();
  }

  function applyGraphTransform() {
    const vp = $("graph-viewport");
    if (!vp) return;
    const { x, y, k } = state.graphTransform;
    vp.setAttribute("transform", `translate(${x.toFixed(1)}, ${y.toFixed(1)}) scale(${k.toFixed(3)})`);
  }

  function setupGraphPanZoom() {
    const stage = $("graph-stage");
    let dragging = false;
    let lastX = 0;
    let lastY = 0;
    stage.addEventListener("mousedown", (e) => {
      if (e.target.closest(".g-node")) return;
      dragging = true;
      lastX = e.clientX;
      lastY = e.clientY;
    });
    window.addEventListener("mousemove", (e) => {
      if (!dragging) return;
      state.graphTransform.x += e.clientX - lastX;
      state.graphTransform.y += e.clientY - lastY;
      lastX = e.clientX;
      lastY = e.clientY;
      applyGraphTransform();
    });
    window.addEventListener("mouseup", () => {
      dragging = false;
    });
    stage.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        zoomGraph(e.deltaY < 0 ? 1.1 : 0.9);
      },
      { passive: false }
    );
  }

  async function askAgent(question) {
    if (!state.repo) {
      showToast("Please index a repository first.");
      return;
    }
    state.busy = true;
    $("ask-btn").disabled = true;
    $("citation-pill").textContent = "Reasoning...";

    const feed = $("chat-feed");
    const empty = feed.querySelector(".empty-chat");
    if (empty) empty.remove();

    const userEl = document.createElement("div");
    userEl.className = "msg-user";
    userEl.textContent = question;
    feed.appendChild(userEl);

    const agentEl = document.createElement("div");
    agentEl.className = "msg-agent";
    agentEl.innerHTML = `
      <details class="steps-box" open>
        <summary>Agent Tool Trace (0 steps)</summary>
        <div class="steps-list"></div>
      </details>
      <div class="answer-body"></div>
      <div class="answer-footer"><span>Streaming...</span></div>
    `;
    feed.appendChild(agentEl);
    feed.scrollTop = feed.scrollHeight;

    const stepsSummary = agentEl.querySelector("summary");
    const stepsList = agentEl.querySelector(".steps-list");
    const bodyEl = agentEl.querySelector(".answer-body");
    const footerEl = agentEl.querySelector(".answer-footer");

    let rawText = "";
    let stepCount = 0;
    let receivedDone = false;
    const activeRepoId = state.repo.summary.repo_id;
    const controller = new AbortController();
    state.askController = controller;

    try {
      const mode = $("retrieval-mode").value;
      const res = await fetch("/api/ask/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, top_k: 6, mode, repo_id: activeRepoId }),
        signal: controller.signal,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Request failed" }));
        throw new Error(err.detail || "Stream failed");
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split("\n\n");
        buffer = frames.pop() || "";

        for (const frame of frames) {
          const dataLine = frame
            .split("\n")
            .find((l) => l.startsWith("data:"));
          if (!dataLine) continue;
          const payload = JSON.parse(dataLine.slice(5).trim());

          if (payload.type === "step") {
            stepCount += 1;
            const st = payload.data;
            stepsSummary.textContent = `Agent Tool Trace (${stepCount} step${stepCount > 1 ? "s" : ""})`;
            const row = document.createElement("div");
            row.className = "step-row";
            row.innerHTML = `<span class="step-tool">#${st.step} ${escapeHtml(st.tool_name)}</span>(${escapeHtml(JSON.stringify(st.tool_args))})`;
            stepsList.appendChild(row);
          } else if (payload.type === "token") {
            rawText += payload.data.delta || "";
            bodyEl.innerHTML = renderMarkdownWithCitations(rawText, null, activeRepoId);
            bindCitationButtons(bodyEl);
          } else if (payload.type === "done") {
            receivedDone = true;
            const ans = payload.data;
            const boundRepoId = ans.repo_id || activeRepoId;
            const validMap = new Map();
            (ans.citations || []).forEach((c) => {
              validMap.set(`${c.file_path}:${c.start_line}-${c.end_line}`, c.valid);
              validMap.set(`${c.file_path}:${c.start_line}`, c.valid);
            });
            bodyEl.innerHTML = renderMarkdownWithCitations(ans.answer, validMap, boundRepoId);
            bindCitationButtons(bodyEl);

            const pct = Math.round((ans.citation_accuracy ?? 1) * 100);
            const cCount = (ans.citations || []).length;
            $("citation-pill").textContent = cCount ? `Citations ${pct}% (${cCount})` : "No Citations";
            $("citation-pill").className = cCount && pct === 100 ? "badge badge-online" : "badge badge-offline";
            footerEl.innerHTML = `
              <span>Mode: <strong>${escapeHtml(mode)}</strong> · ${escapeHtml(ans.model)}</span>
              <span>Citations: ${cCount ? pct + "% verified" : "0"} · ${Math.round(ans.latency_ms)} ms</span>
            `;
          } else if (payload.type === "error") {
            throw new Error(payload.data?.detail || "Agent error");
          }
          feed.scrollTop = feed.scrollHeight;
        }
      }
      if (!receivedDone) {
        footerEl.textContent = "Stream interrupted before completion.";
        $("citation-pill").textContent = "Interrupted";
        $("citation-pill").className = "badge badge-muted";
      }
    } catch (err) {
      if (err && err.name === "AbortError") {
        return;
      }
      bodyEl.innerHTML = `<span style="color:#fb7185;">Error: ${escapeHtml(err.message)}</span>`;
      footerEl.textContent = "Failed";
      $("citation-pill").textContent = "Error";
    } finally {
      if (state.askController === controller) state.askController = null;
      state.busy = false;
      $("ask-btn").disabled = false;
    }
  }

  function renderMarkdownWithCitations(md, validMap, repoId) {
    const codeBlocks = [];
    let html = escapeHtml(md).replace(/```[\w-]*\n([\s\S]*?)```/g, (_, code) => {
      const idx = codeBlocks.length;
      codeBlocks.push(`<pre><code>${code}</code></pre>`);
      return `@@CODEBLOCK_${idx}@@`;
    });

    html = html
      .replace(/^### (.+)$/gm, "<h3>$1</h3>")
      .replace(/`([^`\n]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\[([A-Za-z0-9_./\\-]+\.[A-Za-z0-9]+):(\d+)(?:-(\d+))?\]/g, (full, fp, s, e) => {
        const norm = fp.replaceAll("\\", "/").replace(/^\.\//, "");
        const start = parseInt(s, 10);
        const end = e ? parseInt(e, 10) : start;
        const keyRange = `${norm}:${start}-${end}`;
        const hasStatus = Boolean(validMap && validMap.has(keyRange));
        const status = hasStatus ? validMap.get(keyRange) : null;
        const cls = status === false ? "invalid" : "";
        const icon = status === true ? "✓" : status === false ? "!" : "•";
        return `<button class="cite-btn ${cls}" data-repo="${escapeHtml(repoId || "")}" data-file="${norm}" data-start="${start}" data-end="${end}">${icon} ${norm}:${start}${e ? "-" + end : ""}</button>`;
      });

    // Convert bullet lists
    const lines = html.split("\n");
    const out = [];
    let inList = false;
    for (const line of lines) {
      if (line.startsWith("- ")) {
        if (!inList) {
          out.push("<ul>");
          inList = true;
        }
        out.push(`<li>${line.slice(2)}</li>`);
      } else {
        if (inList) {
          out.push("</ul>");
          inList = false;
        }
        if (line.startsWith("&gt; ")) {
          out.push(`<blockquote>${line.slice(5)}</blockquote>`);
        } else if (line.trim()) {
          out.push(line.startsWith("<h3>") || line.startsWith("@@CODEBLOCK_") ? line : `<p>${line}</p>`);
        }
      }
    }
    if (inList) out.push("</ul>");
    html = out.join("\n");

    codeBlocks.forEach((block, idx) => {
      html = html.replace(`@@CODEBLOCK_${idx}@@`, block);
    });
    return html;
  }

  function bindCitationButtons(container) {
    container.querySelectorAll(".cite-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const fp = btn.dataset.file;
        const repoId = btn.dataset.repo || state.repo?.summary?.repo_id || "";
        const start = parseInt(btn.dataset.start, 10) || 1;
        const end = parseInt(btn.dataset.end, 10) || start;
        if (!repoId || repoId === state.repo?.summary?.repo_id) {
          selectNode(fp);
        }
        openCodeDrawer(fp, start, end, repoId);
      });
    });
  }

  async function openCodeDrawer(filePath, hlStart, hlEnd, repoId) {
    const padStart = Math.max(1, hlStart - 15);
    const padEnd = Math.max(hlEnd + 35, padStart + 80);
    const boundRepoId = repoId || state.repo?.summary?.repo_id || "";
    if (state.drawerController) state.drawerController.abort();
    const controller = new AbortController();
    state.drawerController = controller;
    try {
      const params = {
        file_path: filePath,
        start_line: String(padStart),
        end_line: String(padEnd),
      };
      if (boundRepoId) params.repo_id = boundRepoId;
      const qs = new URLSearchParams(params);
      const res = await fetch(`/api/files/lines?${qs.toString()}`, { signal: controller.signal });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Unable to read file");
      if (state.drawerController !== controller) return;

      $("drawer-title").textContent = data.file_path;
      $("drawer-meta").textContent = `${data.language} · Highlight L${hlStart}-${hlEnd} (Total ${data.total_lines} lines)`;
      $("drawer-code").innerHTML = (data.lines || [])
        .map((row) => {
          const isHl = row.line >= hlStart && row.line <= hlEnd;
          return `<div class="code-line ${isHl ? "hl" : ""}" data-ln="${row.line}"><span class="ln">${row.line}</span><span class="code-text">${escapeHtml(row.text)}</span></div>`;
        })
        .join("");

      $("code-drawer").classList.remove("hidden");
      const firstHl = $("drawer-code").querySelector(".code-line.hl");
      if (firstHl) firstHl.scrollIntoView({ block: "center" });
    } catch (err) {
      if (err && err.name === "AbortError") return;
      showToast(err.message);
    } finally {
      if (state.drawerController === controller) state.drawerController = null;
    }
  }

  function closeDrawer() {
    $("code-drawer").classList.add("hidden");
  }

  function closeConfigModal() {
    $("config-modal").classList.add("hidden");
  }

  async function saveApiConfig(apiKey, baseUrl, model) {
    try {
      const res = await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ api_key: apiKey, base_url: baseUrl, model }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to update config");
      await refreshHealth();
      closeConfigModal();
      showToast(data.llm_enabled ? `Connected to ${data.model}` : "Switched to Offline Grounded mode");
    } catch (err) {
      showToast(err.message);
    }
  }

  init();
})();
