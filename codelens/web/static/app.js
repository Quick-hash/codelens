(() => {
  const I18N = {
    zh: {
      brandSub: "代码库深度学习与拆解工作台",
      loadBtn: "分析项目",
      loadingBtn: "索引中...",
      historyPresets: "历史 / 示例 ▾",
      recentRepos: "最近分析",
      featuredDemos: "精选开源示例（点击一键分析）",
      modeLabel: "检索",
      exportNotes: "导出笔记 .md",
      kpiFiles: "代码文件",
      kpiChunks: "AST 代码块",
      kpiEdges: "模块依赖",
      kpiLines: "总行数",
      techStackTitle: "识别技术栈",
      filesTitle: "项目文件",
      tabRoadmap: "① 学习路线 & 知识点",
      tabReader: "② 源码精读器",
      tabLayers: "③ 架构分层视图",
      roadmapTitle: "推荐阅读路线（由浅入深）",
      roadmapHint: "基于 AST 与模块依赖关系自动排序，点击任意文件可直达源码精读或让 AI 讲解。",
      kpTitle: "核心工程知识点卡片",
      kpHint: "自动从源码提取的设计模式、框架用法与关键工程点，点击行号直接定位学习。",
      filterAll: "全部",
      filterCore: "核心",
      filterInter: "进阶",
      filterBasic: "入门",
      readerSelectHint: "请从左侧文件树或学习路线点击一个文件",
      explainFileBtn: "AI 讲解此文件",
      extractKpBtn: "提取知识点",
      symbolOutline: "符号大纲",
      readerEmpty: "点击左侧文件、学习路线卡片或右侧引用徽章，源码会直接在这里高亮展开。",
      layersTitle: "模块化架构分层视图",
      layersHint: "按目录层级清晰列出每个模块的职责、复杂度与上下游依赖（点击依赖标签直接跳转阅读）。",
      tutorTitle: "AI 代码导师（带源码引用校验）",
      tutorHint: "所有结论附带真实 [文件:行号] 引用，点击直接跳转中间源码精读。",
      chatEmpty: "可以直接提问项目原理，或在左侧/中间点击任意文件与函数的「AI 讲解」按钮。",
      askBtn: "提问",
      apiModalTitle: "在线大模型 API 配置",
      apiModalSub: "支持 DeepSeek / 硅基流动 / OpenAI 等任意兼容接口；留空则使用零成本离线模式。",
      presetsLabel: "快捷预设：",
      apiKeyLabel: "API Key（仅保存在当前进程内存，留空切回离线模式）",
      resetOffline: "切回离线",
      saveApply: "保存并生效",
      offlineBadge: "离线模式",
      demoBadge: "公开 Demo · 离线模式",
      readSource: "读源码",
      aiExplain: "AI 讲解",
      deepAsk: "AI 深入讲",
      noRecent: "暂无历史记录",
      noTech: "未检测到常见第三方框架",
      importsLabel: "依赖 →",
      importedByLabel: "← 被依赖",
      repoPlaceholder: "输入本机任意项目路径（如 D:\\my-app）或 GitHub 仓库链接...",
      askPlaceholder: "提问项目架构、核心函数逻辑或知识点...",
      fileFilterPlaceholder: "筛选文件...",
    },
    en: {
      brandSub: "Codebase Learning & Analysis Studio",
      loadBtn: "Analyze",
      loadingBtn: "Indexing...",
      historyPresets: "History / Demos ▾",
      recentRepos: "Recent Repositories",
      featuredDemos: "Featured Open-Source Demos",
      modeLabel: "Mode",
      exportNotes: "Export .md",
      kpiFiles: "Files",
      kpiChunks: "AST Chunks",
      kpiEdges: "Graph Edges",
      kpiLines: "Total Lines",
      techStackTitle: "Detected Tech Stack",
      filesTitle: "Files",
      tabRoadmap: "① Roadmap & Knowledge",
      tabReader: "② Source Reader",
      tabLayers: "③ Layered Architecture",
      roadmapTitle: "Guided Reading Roadmap",
      roadmapHint: "Ordered from entry points and data models to core logic via AST & dependency analysis.",
      kpTitle: "Engineering Knowledge Points",
      kpHint: "Automatically extracted patterns, frameworks, and CS concepts with clickable source lines.",
      filterAll: "All",
      filterCore: "Core",
      filterInter: "Intermediate",
      filterBasic: "Beginner",
      readerSelectHint: "Select any file from the tree or roadmap",
      explainFileBtn: "Explain File",
      extractKpBtn: "Extract Concepts",
      symbolOutline: "Symbols",
      readerEmpty: "Click any file, roadmap card, or citation badge to inspect highlighted source right here.",
      layersTitle: "Layered Architecture View",
      layersHint: "Clean module cards grouped by directory layer with clickable upstream/downstream dependencies.",
      tutorTitle: "Citation-Verified AI Tutor",
      tutorHint: "Every claim cites exact [file:line] ranges — click any badge to open in Source Reader.",
      chatEmpty: "Ask about architecture, data flow, or click Explain on any module or function.",
      askBtn: "Ask",
      apiModalTitle: "LLM API Configuration",
      apiModalSub: "Connect any OpenAI-compatible API (DeepSeek / SiliconFlow / OpenAI) or leave blank for offline mode.",
      presetsLabel: "Presets:",
      apiKeyLabel: "API Key (in-memory only, leave blank for offline mode)",
      resetOffline: "Reset to Offline",
      saveApply: "Save & Apply",
      offlineBadge: "Offline Mode",
      demoBadge: "Public Demo · Offline",
      readSource: "Source",
      aiExplain: "Explain",
      deepAsk: "Ask Tutor",
      noRecent: "No recent repositories",
      noTech: "Standard library / no external framework detected",
      importsLabel: "Imports →",
      importedByLabel: "← Used by",
      repoPlaceholder: "Local directory path (e.g. D:\\my-app) or HTTPS GitHub URL...",
      askPlaceholder: "Ask about architecture, functions, or engineering concepts...",
      fileFilterPlaceholder: "Filter files...",
    },
  };

  const state = {
    lang: localStorage.getItem("codelens_lang") || "zh",
    repo: null,
    activeTab: "roadmap",
    kpFilter: "all",
    activeFile: null,
    busy: false,
    askController: null,
    readerController: null,
  };

  const $ = (id) => document.getElementById(id);
  const t = (key) => (I18N[state.lang] || I18N.zh)[key] || key;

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

  function getRecentRepos() {
    try {
      return JSON.parse(localStorage.getItem("codelens_recent") || "[]");
    } catch {
      return [];
    }
  }

  function pushRecentRepo(source, name) {
    const clean = (source || "").trim();
    if (!clean) return;
    const list = getRecentRepos().filter((item) => item.source !== clean);
    list.unshift({ source: clean, name: name || clean });
    localStorage.setItem("codelens_recent", JSON.stringify(list.slice(0, 6)));
    renderRecentRepos();
  }

  function renderRecentRepos() {
    const el = $("recent-list");
    const list = getRecentRepos();
    if (!list.length) {
      el.innerHTML = `<div style="padding:4px 8px;color:var(--text-muted);font-size:11.5px;">${escapeHtml(t("noRecent"))}</div>`;
      return;
    }
    el.innerHTML = list
      .map(
        (item) => `<button type="button" class="dropdown-item recent-item" data-src="${escapeHtml(item.source)}">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(item.name)}</span>
          <small title="${escapeHtml(item.source)}">${escapeHtml(item.source.slice(-22))}</small>
        </button>`
      )
      .join("");
    el.querySelectorAll(".recent-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        $("presets-menu").classList.add("hidden");
        $("repo-input").value = btn.dataset.src;
        loadRepository(btn.dataset.src);
      });
    });
  }

  function applyLanguage() {
    document.documentElement.lang = state.lang === "zh" ? "zh-CN" : "en";
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (key) el.textContent = t(key);
    });
    $("repo-input").placeholder = t("repoPlaceholder");
    $("ask-input").placeholder = t("askPlaceholder");
    $("file-filter").placeholder = t("fileFilterPlaceholder");
    renderRecentRepos();
    refreshHealth();
    if (state.repo) {
      renderTechStack();
      renderRoadmap();
      renderKnowledgePoints();
      renderLayers();
    }
  }

  async function init() {
    bindEvents();
    applyLanguage();
    await refreshHealth();
    try {
      const res = await fetch("/api/repo");
      if (res.ok) {
        const data = await res.json();
        renderRepo(data);
        $("repo-input").value = data.summary.source || ".";
      }
    } catch {
      // No repo preloaded
    }
  }

  async function refreshHealth() {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) return;
      const info = await res.json();
      const badge = $("runtime-badge");
      if (info.demo_mode) {
        // Public demo: the sample repository is preloaded and fixed;
        // hide repo loading and LLM configuration controls.
        badge.textContent = t("demoBadge");
        badge.className = "badge badge-offline";
        const form = $("load-repo-form");
        if (form) form.style.display = "none";
        const cfgBtn = $("config-btn");
        if (cfgBtn) cfgBtn.style.display = "none";
      } else if (info.llm_enabled) {
        badge.textContent = `LLM: ${info.model}`;
        badge.className = "badge badge-online";
      } else {
        badge.textContent = t("offlineBadge");
        badge.className = "badge badge-offline";
      }
      if ($("cfg-base-url") && info.base_url) $("cfg-base-url").value = info.base_url;
      if ($("cfg-model") && info.llm_enabled && info.model) $("cfg-model").value = info.model;
    } catch {
      // ignore
    }
  }

  function switchTab(tabName) {
    state.activeTab = tabName;
    document.querySelectorAll(".tab-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === tabName);
    });
    document.querySelectorAll(".tab-pane").forEach((p) => {
      p.classList.toggle("active", p.id === `tab-${tabName}`);
    });
  }

  function bindEvents() {
    $("load-repo-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const source = $("repo-input").value.trim();
      if (!source) return;
      await loadRepository(source);
    });

    $("presets-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      $("presets-menu").classList.toggle("hidden");
    });
    document.addEventListener("click", (e) => {
      if (!e.target.closest(".dropdown-wrap")) $("presets-menu").classList.add("hidden");
    });
    document.querySelectorAll(".demo-repo").forEach((btn) => {
      btn.addEventListener("click", () => {
        $("presets-menu").classList.add("hidden");
        $("repo-input").value = btn.dataset.src;
        loadRepository(btn.dataset.src);
      });
    });

    $("lang-btn").addEventListener("click", () => {
      state.lang = state.lang === "zh" ? "en" : "zh";
      localStorage.setItem("codelens_lang", state.lang);
      applyLanguage();
    });

    $("export-btn").addEventListener("click", () => {
      if (!state.repo) {
        showToast(state.lang === "zh" ? "请先分析一个项目" : "Load a repository first.");
        return;
      }
      const qs = new URLSearchParams({
        lang: state.lang,
        repo_id: state.repo.summary.repo_id,
      });
      window.location.href = `/api/export/notes?${qs.toString()}`;
    });

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    document.querySelectorAll(".pill-filter").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.kpFilter = btn.dataset.diff;
        document.querySelectorAll(".pill-filter").forEach((b) => b.classList.toggle("active", b === btn));
        renderKnowledgePoints();
      });
    });

    $("file-filter").addEventListener("input", () => renderFiles());

    $("btn-explain-file").addEventListener("click", () => {
      if (!state.activeFile || state.busy) return;
      const q =
        state.lang === "zh"
          ? `讲解文件 ${state.activeFile} 的核心职责、关键函数与上下游依赖`
          : `Explain module ${state.activeFile}, its key symbols, and dependencies`;
      askAgent(q);
    });

    $("btn-extract-kp").addEventListener("click", () => {
      if (!state.activeFile || state.busy) return;
      const q =
        state.lang === "zh"
          ? `精读 ${state.activeFile} 并提取其中值得学习的技术知识点与设计思路`
          : `Extract key engineering knowledge points and design patterns from ${state.activeFile}`;
      askAgent(q);
    });

    $("ask-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const q = $("ask-input").value.trim();
      if (!q || state.busy) return;
      $("ask-input").value = "";
      await askAgent(q);
    });

    document.querySelectorAll(".prompt-chips .chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (state.busy) return;
        const q = btn.getAttribute("data-q");
        if (q) askAgent(q);
      });
    });

    // API Config modal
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
        closeConfigModal();
        $("presets-menu").classList.add("hidden");
      }
    });
  }

  async function loadRepository(source) {
    const btn = $("load-btn");
    btn.disabled = true;
    btn.textContent = t("loadingBtn");
    try {
      const res = await fetch("/api/repos/load", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to index repository");
      pushRecentRepo(data.summary.source || source, data.summary.name);
      renderRepo(data);
      showToast(
        state.lang === "zh"
          ? `已完成分析：${data.summary.file_count} 个文件，${data.summary.chunk_count} 个 AST 代码块`
          : `Indexed ${data.summary.file_count} files and ${data.summary.chunk_count} AST chunks.`
      );
    } catch (err) {
      showToast(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = t("loadBtn");
    }
  }

  function renderRepo(data) {
    const prevRepoId = state.repo?.summary?.repo_id || null;
    state.repo = data;
    state.activeFile = null;

    const s = data.summary;
    if (prevRepoId && prevRepoId !== s.repo_id) {
      if (state.askController) {
        state.askController.abort();
        state.askController = null;
      }
      if (state.readerController) {
        state.readerController.abort();
        state.readerController = null;
      }
      $("chat-feed").innerHTML = `<div class="empty-chat">${
        state.lang === "zh"
          ? `已切换到项目 <strong>${escapeHtml(s.name)}</strong>，可直接提问或点击左侧/中间的「AI 讲解」。`
          : `Switched to <strong>${escapeHtml(s.name)}</strong>. Ask a question or click Explain on any module.`
      }</div>`;
      $("citation-pill").textContent = state.lang === "zh" ? "就绪" : "Ready";
      $("citation-pill").className = "badge badge-muted";
      switchTab("roadmap");
    }

    $("repo-title").textContent = s.name;
    $("repo-title").title = s.source || s.name;
    $("kpi-files").textContent = s.file_count;
    $("kpi-chunks").textContent = s.chunk_count;
    $("kpi-edges").textContent = s.edge_count;
    $("kpi-lines").textContent = s.total_lines.toLocaleString();

    $("repo-lang-pills").innerHTML = Object.entries(s.languages || {})
      .map(([lang, count]) => `<span class="lang-pill">${escapeHtml(lang)} · ${count}</span>`)
      .join("");

    renderTechStack();
    renderFiles();
    renderRoadmap();
    renderKnowledgePoints();
    renderLayers();
  }

  function renderTechStack() {
    const el = $("tech-stack-list");
    const stack = state.repo?.learning?.tech_stack || [];
    if (!stack.length) {
      el.innerHTML = `<span style="font-size:11.5px;color:var(--text-muted);">${escapeHtml(t("noTech"))}</span>`;
      return;
    }
    el.innerHTML = stack
      .map((item) => {
        const role = state.lang === "zh" ? item.role_zh : item.role_en;
        return `<button type="button" class="tech-pill" data-file="${escapeHtml(item.sample_file)}" title="${escapeHtml(role)} (${item.count})">${escapeHtml(item.name)}</button>`;
      })
      .join("");
    el.querySelectorAll(".tech-pill").forEach((btn) => {
      btn.addEventListener("click", () => openInReader(btn.dataset.file, 1, 40));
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
        <div class="file-item ${f.file_path === state.activeFile ? "active" : ""}" data-path="${escapeHtml(f.file_path)}">
          <span title="${escapeHtml(f.file_path)}">${escapeHtml(f.file_path)}</span>
          <span class="file-meta">${f.line_count}L · C${f.complexity}</span>
        </div>`
      )
      .join("");
    el.querySelectorAll(".file-item").forEach((item) => {
      item.addEventListener("click", () => openInReader(item.dataset.path, 1, 60));
    });
  }

  function renderRoadmap() {
    const el = $("roadmap-container");
    const stages = state.repo?.learning?.roadmap || [];
    if (!stages.length) {
      el.innerHTML = `<div class="empty-chat">No files indexed yet.</div>`;
      return;
    }
    const zh = state.lang === "zh";
    el.innerHTML = stages
      .map(
        (st) => `
        <div class="stage-card">
          <div class="stage-head">
            <span class="stage-badge">${st.step}</span>
            <span class="stage-title">${escapeHtml(zh ? st.title_zh : st.title_en)}</span>
          </div>
          <p class="stage-desc">${escapeHtml(zh ? st.desc_zh : st.desc_en)}</p>
          <div class="roadmap-items">
            ${st.items
              .map(
                (item) => `
                <div class="roadmap-item">
                  <div class="roadmap-main">
                    <div class="roadmap-path-row">
                      <span class="roadmap-path" data-open="${escapeHtml(item.file_path)}">${escapeHtml(item.file_path)}</span>
                      <span class="role-tag">${escapeHtml(zh ? item.role_zh : item.role_en)}</span>
                      <span class="file-meta">${item.line_count}L · C${item.complexity}</span>
                    </div>
                    <div class="roadmap-reason">${escapeHtml(zh ? item.reason_zh : item.reason_en)}</div>
                    ${item.summary ? `<div class="roadmap-summary">${escapeHtml(item.summary)}</div>` : ""}
                  </div>
                  <div class="roadmap-actions">
                    <button type="button" class="btn-ghost btn-xs" data-open="${escapeHtml(item.file_path)}">${escapeHtml(t("readSource"))}</button>
                    <button type="button" class="btn-ghost btn-xs" data-explain="${escapeHtml(item.file_path)}">${escapeHtml(t("aiExplain"))}</button>
                  </div>
                </div>`
              )
              .join("")}
          </div>
        </div>`
      )
      .join("");

    el.querySelectorAll("[data-open]").forEach((btn) => {
      btn.addEventListener("click", () => openInReader(btn.dataset.open, 1, 60));
    });
    el.querySelectorAll("[data-explain]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (state.busy) return;
        const fp = btn.dataset.explain;
        askAgent(zh ? `讲解文件 ${fp} 的核心职责与关键实现` : `Explain module ${fp} and its core implementation`);
      });
    });
  }

  function renderKnowledgePoints() {
    const el = $("kp-container");
    const zh = state.lang === "zh";
    const all = state.repo?.learning?.knowledge_points || [];
    const list = state.kpFilter === "all" ? all : all.filter((k) => k.difficulty === state.kpFilter);
    if (!list.length) {
      el.innerHTML = `<div style="color:var(--text-muted);font-size:12px;">${zh ? "当前筛选下暂无知识点卡片" : "No knowledge points under this filter."}</div>`;
      return;
    }

    const diffCls = (d) => (d === "核心" ? "diff-core" : d === "进阶" ? "diff-inter" : "diff-basic");
    el.innerHTML = list
      .map(
        (kp) => `
        <div class="kp-card">
          <div class="kp-top">
            <span class="kp-diff ${diffCls(kp.difficulty)}">${escapeHtml(zh ? kp.difficulty : kp.difficulty_en)}</span>
            <span class="kp-cat">${escapeHtml(kp.category)} · ${kp.match_count} files</span>
          </div>
          <div class="kp-title">${escapeHtml(zh ? kp.title_zh : kp.title_en)}</div>
          <div class="kp-desc">${escapeHtml(zh ? kp.summary_zh : kp.summary_en)}</div>
          <div class="kp-examples">
            ${kp.examples
              .map(
                (ex) => `<button type="button" class="cite-btn kp-jump" data-file="${escapeHtml(ex.file_path)}" data-start="${ex.start_line}" data-end="${ex.end_line}">${escapeHtml(ex.file_path)}:${ex.start_line}-${ex.end_line}</button>`
              )
              .join("")}
          </div>
          <div class="kp-foot">
            <button type="button" class="btn-ghost btn-xs kp-ask" data-title="${escapeHtml(zh ? kp.title_zh : kp.title_en)}" data-file="${escapeHtml(kp.examples[0]?.file_path || "")}">${escapeHtml(t("deepAsk"))}</button>
          </div>
        </div>`
      )
      .join("");

    el.querySelectorAll(".kp-jump").forEach((btn) => {
      btn.addEventListener("click", () => {
        openInReader(btn.dataset.file, parseInt(btn.dataset.start, 10) || 1, parseInt(btn.dataset.end, 10) || 40);
      });
    });
    el.querySelectorAll(".kp-ask").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (state.busy) return;
        const title = btn.dataset.title;
        const fp = btn.dataset.file;
        askAgent(
          zh
            ? `结合 ${fp} 讲解这个项目里「${title}」是如何实现以及有什么学习要点？`
            : `Explain how "${title}" is implemented in ${fp} and what key takeaways to learn.`
        );
      });
    });
  }

  function renderLayers() {
    const el = $("layers-container");
    const layers = state.repo?.learning?.layers || [];
    const zh = state.lang === "zh";
    if (!layers.length) {
      el.innerHTML = `<div class="empty-chat">No modules detected.</div>`;
      return;
    }
    el.innerHTML = layers
      .map(
        (layer) => `
        <div class="layer-group">
          <div class="layer-header">
            <span class="layer-name">📁 ${escapeHtml(layer.name)}</span>
            <span class="layer-stats">${layer.module_count} modules · ${layer.total_lines} lines</span>
          </div>
          <div class="layer-grid">
            ${layer.modules
              .map(
                (m) => `
                <div class="mod-card">
                  <div class="mod-top">
                    <span class="mod-name" data-open="${escapeHtml(m.file_path)}">${escapeHtml(m.label)}</span>
                    <span class="file-meta">${m.line_count}L · C${m.complexity}</span>
                  </div>
                  ${m.summary ? `<div class="mod-summary">${escapeHtml(m.summary)}</div>` : ""}
                  <div class="mod-deps">
                    ${m.imports.slice(0, 4).map((p) => `<button type="button" class="dep-pill dep-out" data-open="${escapeHtml(p)}" title="${escapeHtml(t("importsLabel"))} ${escapeHtml(p)}">→ ${escapeHtml(p.split("/").pop())}</button>`).join("")}
                    ${m.imported_by.slice(0, 4).map((p) => `<button type="button" class="dep-pill dep-in" data-open="${escapeHtml(p)}" title="${escapeHtml(t("importedByLabel"))} ${escapeHtml(p)}">← ${escapeHtml(p.split("/").pop())}</button>`).join("")}
                  </div>
                  <div style="display:flex;gap:5px;margin-top:auto;padding-top:4px;">
                    <button type="button" class="btn-ghost btn-xs" data-open="${escapeHtml(m.file_path)}">${escapeHtml(t("readSource"))}</button>
                    <button type="button" class="btn-ghost btn-xs" data-explain="${escapeHtml(m.file_path)}">${escapeHtml(t("aiExplain"))}</button>
                  </div>
                </div>`
              )
              .join("")}
          </div>
        </div>`
      )
      .join("");

    el.querySelectorAll("[data-open]").forEach((btn) => {
      btn.addEventListener("click", () => openInReader(btn.dataset.open, 1, 60));
    });
    el.querySelectorAll("[data-explain]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (state.busy) return;
        const fp = btn.dataset.explain;
        askAgent(zh ? `讲解文件 ${fp} 的核心职责与关键实现` : `Explain module ${fp} and its core implementation`);
      });
    });
  }

  async function openInReader(filePath, hlStart = 1, hlEnd = 40, repoId = "") {
    if (!state.repo || !filePath) return;
    const boundRepoId = repoId || state.repo.summary.repo_id;
    state.activeFile = filePath;
    renderFiles();
    switchTab("reader");

    if (state.readerController) state.readerController.abort();
    const controller = new AbortController();
    state.readerController = controller;

    const padStart = Math.max(1, hlStart - 25);
    const padEnd = Math.max(hlEnd + 80, padStart + 220);

    try {
      const lineParams = new URLSearchParams({
        file_path: filePath,
        start_line: String(padStart),
        end_line: String(padEnd),
        repo_id: boundRepoId,
      });
      const symParams = new URLSearchParams({
        file_path: filePath,
        repo_id: boundRepoId,
      });
      const [lineRes, symRes] = await Promise.all([
        fetch(`/api/files/lines?${lineParams.toString()}`, { signal: controller.signal }),
        fetch(`/api/files/symbols?${symParams.toString()}`, { signal: controller.signal }),
      ]);
      const lineData = await lineRes.json();
      if (!lineRes.ok) throw new Error(lineData.detail || "Unable to load source file");
      const symData = symRes.ok ? await symRes.json() : null;
      if (state.readerController !== controller) return;

      $("reader-path").textContent = lineData.file_path;
      $("reader-meta").textContent = `${lineData.language} · ${lineData.total_lines} lines${
        symData ? ` · C${symData.complexity}` : ""
      } · Highlight L${hlStart}-${hlEnd}`;
      $("btn-explain-file").disabled = false;
      $("btn-extract-kp").disabled = false;

      // Render dependencies bar
      const depsEl = $("reader-deps");
      const imports = symData?.neighbors?.imports || [];
      const importedBy = symData?.neighbors?.imported_by || [];
      if (imports.length || importedBy.length) {
        depsEl.classList.remove("hidden");
        depsEl.innerHTML = `
          ${imports.length ? `<span style="color:var(--text-muted);">${escapeHtml(t("importsLabel"))}</span>${imports.map((p) => `<button type="button" class="dep-pill dep-out" data-jump="${escapeHtml(p)}">${escapeHtml(p)}</button>`).join("")}` : ""}
          ${importedBy.length ? `<span style="color:var(--text-muted);margin-left:6px;">${escapeHtml(t("importedByLabel"))}</span>${importedBy.map((p) => `<button type="button" class="dep-pill dep-in" data-jump="${escapeHtml(p)}">${escapeHtml(p)}</button>`).join("")}` : ""}
        `;
        depsEl.querySelectorAll("[data-jump]").forEach((b) => {
          b.addEventListener("click", () => openInReader(b.dataset.jump, 1, 60, boundRepoId));
        });
      } else {
        depsEl.classList.add("hidden");
      }

      // Render symbol outline bar
      const symBar = $("symbol-bar");
      const symList = $("symbol-list");
      const symbols = symData?.symbols || [];
      if (symbols.length) {
        symBar.classList.remove("hidden");
        symList.innerHTML = symbols
          .map(
            (s) => `<span class="sym-chip">
              <span class="sym-name" data-s="${s.start_line}" data-e="${s.end_line}" title="${escapeHtml(s.signature)}">${escapeHtml(s.symbol_name)} <small style="color:var(--text-muted)">L${s.start_line}</small></span>
              <button type="button" class="sym-ask" data-sym="${escapeHtml(s.symbol_name)}">${state.lang === "zh" ? "讲" : "Ask"}</button>
            </span>`
          )
          .join("");
        symList.querySelectorAll(".sym-name").forEach((el) => {
          el.addEventListener("click", () => {
            openInReader(filePath, parseInt(el.dataset.s, 10), parseInt(el.dataset.e, 10), boundRepoId);
          });
        });
        symList.querySelectorAll(".sym-ask").forEach((btn) => {
          btn.addEventListener("click", () => {
            if (state.busy) return;
            const sym = btn.dataset.sym;
            const q =
              state.lang === "zh"
                ? `讲解 ${filePath} 中的 ${sym} 函数/类是如何实现的？`
                : `Explain how ${sym} in ${filePath} works.`;
            askAgent(q);
          });
        });
      } else {
        symBar.classList.add("hidden");
      }

      $("reader-code").innerHTML = (lineData.lines || [])
        .map((row) => {
          const isHl = row.line >= hlStart && row.line <= hlEnd;
          return `<div class="code-line ${isHl ? "hl" : ""}" data-ln="${row.line}"><span class="ln">${row.line}</span><span class="code-text">${escapeHtml(row.text)}</span></div>`;
        })
        .join("");

      const firstHl = $("reader-code").querySelector(".code-line.hl");
      if (firstHl) firstHl.scrollIntoView({ block: "center" });
    } catch (err) {
      if (err && err.name === "AbortError") return;
      showToast(err.message);
    } finally {
      if (state.readerController === controller) state.readerController = null;
    }
  }

  async function askAgent(question) {
    if (!state.repo) {
      showToast(state.lang === "zh" ? "请先分析一个项目" : "Please analyze a repository first.");
      return;
    }
    state.busy = true;
    $("ask-btn").disabled = true;
    $("citation-pill").textContent = state.lang === "zh" ? "分析中..." : "Reasoning...";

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
        <summary>Agent Tool Trace (0)</summary>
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
          const dataLine = frame.split("\n").find((l) => l.startsWith("data:"));
          if (!dataLine) continue;
          const payload = JSON.parse(dataLine.slice(5).trim());

          if (payload.type === "step") {
            stepCount += 1;
            const st = payload.data;
            stepsSummary.textContent = `Agent Tool Trace (${stepCount})`;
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
            $("citation-pill").textContent = cCount ? `引用校验 ${pct}% (${cCount})` : "无引用";
            $("citation-pill").className = cCount && pct === 100 ? "badge badge-online" : "badge badge-offline";
            footerEl.innerHTML = `
              <span>${escapeHtml(mode)} · ${escapeHtml(ans.model)}</span>
              <span>${cCount ? `✓ ${pct}%` : "0 cites"} · ${Math.round(ans.latency_ms)} ms</span>
            `;
          } else if (payload.type === "error") {
            throw new Error(payload.data?.detail || "Agent error");
          }
          feed.scrollTop = feed.scrollHeight;
        }
      }
      if (!receivedDone) {
        footerEl.textContent = "Stream interrupted.";
        $("citation-pill").textContent = "Interrupted";
        $("citation-pill").className = "badge badge-muted";
      }
    } catch (err) {
      if (err && err.name === "AbortError") return;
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
        openInReader(fp, start, end, repoId);
      });
    });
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
      showToast(
        data.llm_enabled
          ? (state.lang === "zh" ? `已连接在线模型：${data.model}` : `Connected to ${data.model}`)
          : (state.lang === "zh" ? "已切换回离线模式" : "Switched to Offline Mode")
      );
    } catch (err) {
      showToast(err.message);
    }
  }

  init();
})();
