"""Mobile-first zero-dependency Progressive Web App (PWA) served at /ui."""

from __future__ import annotations

MANIFEST_JSON = r"""{
  "name": "LocalFoundry",
  "short_name": "LocalFoundry",
  "start_url": "/ui",
  "display": "standalone",
  "background_color": "#0e1117",
  "theme_color": "#0e1117"
}
"""

MOBILE_UI_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <meta name="theme-color" content="#0e1117" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="mobile-web-app-capable" content="yes" />
  <link rel="manifest" href="/manifest.json" />
  <title>LocalFoundry · Private AI Cluster &amp; Studio</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #0e1117;
      --surface: #161b26;
      --surface2: #1f2636;
      --border: #2a3347;
      --text: #edf2ff;
      --muted: #9aa4b8;
      --accent: #4c8bf5;
      --accent2: #7c6cf6;
      --ok: #34d399;
      --down: #f87171;
      --warn: #fbbf24;
    }
    * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.55;
      padding: 0.75rem 0.8rem 5.4rem;
    }
    .wrap { max-width: 780px; margin: 0 auto; }
    header {
      display: flex; justify-content: space-between; align-items: center;
      margin-bottom: 0.75rem; gap: 0.5rem;
    }
    .brand { display: flex; align-items: center; gap: 0.55rem; }
    .logo {
      width: 32px; height: 32px; border-radius: 10px;
      background: linear-gradient(135deg, var(--accent), var(--accent2));
      display: grid; place-items: center; font-weight: 800; font-size: 0.88rem;
    }
    h1 { font-size: 1.1rem; margin: 0; letter-spacing: -0.02em; }
    .sub { color: var(--muted); font-size: 0.78rem; }
    .stats {
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.5rem; margin-bottom: 0.85rem;
    }
    .stat {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 14px; padding: 0.6rem; text-align: center;
    }
    .stat-num { font-size: 1.15rem; font-weight: 700; }
    .stat-lbl { font-size: 0.7rem; color: var(--muted); }
    .card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 16px; padding: 0.9rem; margin-bottom: 0.8rem;
    }
    .card h2 {
      font-size: 0.94rem; margin: 0 0 0.65rem;
      display: flex; justify-content: space-between; align-items: center; gap: 0.5rem;
    }
    .node {
      display: flex; justify-content: space-between; align-items: flex-start; gap: 0.6rem;
      padding: 0.65rem 0; border-top: 1px solid rgba(255,255,255,0.06);
    }
    .node:first-of-type { border-top: none; padding-top: 0; }
    .badge {
      font-size: 0.68rem; font-weight: 700; padding: 0.16rem 0.52rem; border-radius: 999px;
      text-transform: uppercase; letter-spacing: 0.04em; white-space: nowrap;
    }
    .up { background: rgba(52,211,153,0.16); color: var(--ok); }
    .down { background: rgba(248,113,113,0.16); color: var(--down); }
    .running { background: rgba(251,191,36,0.18); color: var(--warn); }
    .pill {
      display: inline-block; background: var(--surface2); color: #93c5fd; font-size: 0.74rem;
      padding: 0.18rem 0.55rem; border-radius: 999px; margin: 0.22rem 0.28rem 0 0;
      border: 1px solid rgba(147,197,253,0.16); cursor: pointer;
    }
    .row { display: flex; gap: 0.45rem; flex-wrap: wrap; align-items: center; }
    .col { display: flex; flex-direction: column; gap: 0.55rem; }
    button, select, input, textarea {
      font: inherit; color: var(--text); background: var(--surface2);
      border: 1px solid var(--border); border-radius: 12px; padding: 0.55rem 0.75rem;
    }
    input, textarea, select { width: 100%; }
    button {
      background: linear-gradient(135deg, var(--accent), var(--accent2));
      border: none; font-weight: 600; cursor: pointer; min-height: 40px;
      touch-action: manipulation; white-space: nowrap;
    }
    button.sec { background: var(--surface2); border: 1px solid var(--border); color: var(--text); }
    button.ghost {
      background: transparent; border: 1px solid var(--border); color: var(--text);
      min-height: 34px; padding: 0.3rem 0.65rem; font-size: 0.8rem; border-radius: 999px;
    }
    button.ghost.on { border-color: var(--accent); color: #93c5fd; background: rgba(76,139,245,0.12); }
    button.sm { min-height: 34px; padding: 0.35rem 0.65rem; font-size: 0.8rem; }
    button:disabled { opacity: 0.45; cursor: not-allowed; }
    textarea { min-height: 52px; resize: none; }
    .tab-panel { display: none; }
    .tab-panel.active { display: block; }

    /* Gemini-style Studio Layout */
    .studio-bar {
      display: flex; gap: 0.4rem; align-items: center; flex-wrap: wrap;
      margin-bottom: 0.65rem;
    }
    .studio-bar select {
      flex: 1; min-width: 150px; border-radius: 999px; padding: 0.42rem 0.8rem;
      font-size: 0.84rem; background: var(--surface);
    }
    .drawer {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 16px; padding: 0.8rem; margin-bottom: 0.7rem; display: none;
    }
    .drawer.open { display: block; }
    .chat-canvas {
      display: flex; flex-direction: column; gap: 0.85rem;
      min-height: 46vh; max-height: 56vh; overflow-y: auto;
      padding: 0.4rem 0.1rem 0.9rem;
    }
    .msg {
      font-size: 0.92rem; white-space: pre-wrap; word-break: break-word;
      line-height: 1.55;
    }
    .msg.user {
      align-self: flex-end; max-width: 86%;
      background: #243354; color: #f8fafc;
      padding: 0.68rem 0.95rem; border-radius: 18px 18px 4px 18px;
    }
    .msg.bot {
      align-self: flex-start; width: 100%;
      background: transparent; padding: 0.2rem 0.15rem;
    }
    .msg-head {
      display: flex; align-items: center; gap: 0.4rem;
      font-size: 0.74rem; color: var(--muted); margin-bottom: 0.3rem;
    }
    .spark {
      width: 18px; height: 18px; border-radius: 999px;
      background: linear-gradient(135deg, var(--accent), var(--accent2));
      display: inline-grid; place-items: center; font-size: 0.65rem; color: #fff;
    }
    .composer {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 22px; padding: 0.55rem 0.65rem;
      box-shadow: 0 4px 20px rgba(0,0,0,0.28);
    }
    .composer textarea {
      background: transparent; border: none; outline: none;
      padding: 0.35rem 0.4rem; min-height: 46px; max-height: 140px;
      font-size: 0.93rem;
    }
    .composer-foot {
      display: flex; justify-content: space-between; align-items: center;
      gap: 0.4rem; margin-top: 0.25rem; flex-wrap: wrap;
    }
    .composer-foot select {
      width: auto; border-radius: 999px; padding: 0.3rem 0.65rem;
      font-size: 0.78rem; background: var(--surface2); border-color: transparent;
    }
    .send-btn {
      width: 38px; height: 38px; min-height: 38px; border-radius: 999px;
      padding: 0; display: grid; place-items: center; font-size: 1rem;
    }
    .activity-strip {
      background: #131a2c; border: 1px solid rgba(76,139,245,0.35);
      border-radius: 12px; padding: 0.55rem 0.75rem; margin-bottom: 0.55rem;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.75rem; white-space: pre-wrap; max-height: 110px; overflow-y: auto;
      display: none;
    }
    .ctx-chip {
      display: inline-flex; align-items: center; gap: 0.35rem;
      background: rgba(76,139,245,0.14); color: #93c5fd;
      border-radius: 999px; padding: 0.2rem 0.6rem; font-size: 0.75rem;
      margin-bottom: 0.4rem;
    }
    .tree-item {
      display: flex; justify-content: space-between; align-items: center;
      padding: 0.55rem 0.6rem; border-radius: 10px; cursor: pointer;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.82rem;
      border-bottom: 1px solid rgba(255,255,255,0.04);
    }
    .tree-item:active, .tree-item:hover { background: var(--surface2); }
    .code-view {
      background: #090c14; border: 1px solid var(--border); border-radius: 12px;
      padding: 0.7rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.78rem; white-space: pre-wrap; overflow-x: auto; max-height: 260px; overflow-y: auto;
    }
    .diff-add { color: #4ade80; }
    .diff-del { color: #f87171; }
    .diff-hdr { color: #60a5fa; font-weight: 600; }
    .draft-item { border-top: 1px solid rgba(255,255,255,0.07); padding: 0.8rem 0; }
    .draft-item:first-of-type { border-top: none; padding-top: 0; }
    .draft-title { font-weight: 600; font-size: 0.94rem; margin-bottom: 0.2rem; }
    .preview-box {
      background: #090c14; border: 1px solid var(--border); border-radius: 10px;
      padding: 0.7rem; margin-top: 0.5rem; font-size: 0.8rem;
      white-space: pre-wrap; max-height: 220px; overflow-y: auto; display: none;
    }
    a.btn-link {
      display: inline-flex; align-items: center; justify-content: center;
      text-decoration: none; color: var(--text); background: var(--surface2);
      border: 1px solid var(--border); border-radius: 10px;
      min-height: 34px; padding: 0.35rem 0.65rem; font-size: 0.8rem; font-weight: 600;
    }
    .bottom-nav {
      position: fixed; bottom: 0; left: 0; right: 0;
      background: rgba(14,17,23,0.95); backdrop-filter: blur(12px);
      border-top: 1px solid var(--border);
      display: grid; grid-template-columns: repeat(5, 1fr);
      padding: 0.3rem 0.2rem calc(0.4rem + env(safe-area-inset-bottom));
      z-index: 50;
    }
    .nav-btn {
      background: transparent; border: none; color: var(--muted);
      display: flex; flex-direction: column; align-items: center; gap: 0.14rem;
      font-size: 0.7rem; font-weight: 600; padding: 0.3rem 0.15rem; min-height: 44px;
    }
    .nav-btn.active { color: #7cb3ff; }
    .nav-ico { font-size: 1.12rem; line-height: 1; }
    .toast {
      position: fixed; bottom: 4.8rem; left: 50%; transform: translateX(-50%);
      background: var(--surface2); border: 1px solid var(--accent); padding: 0.5rem 0.95rem;
      border-radius: 999px; font-size: 0.82rem; display: none; z-index: 99;
      box-shadow: 0 8px 24px rgba(0,0,0,0.45);
    }
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div class="brand">
        <div class="logo">LF</div>
        <div>
          <h1>LocalFoundry</h1>
          <div class="sub">Private AI Cluster · Chat · Code · Publish</div>
        </div>
      </div>
      <button class="ghost" onclick="refreshAll()">↻ Sync</button>
    </header>

    <!-- TAB 1: FLEET -->
    <section id="tab-fleet" class="tab-panel active">
      <div class="stats">
        <div class="stat"><div id="statNodes" class="stat-num">-</div><div class="stat-lbl">Nodes Online</div></div>
        <div class="stat"><div id="statModels" class="stat-num">-</div><div class="stat-lbl">Models Ready</div></div>
        <div class="stat"><div id="statDrafts" class="stat-num">-</div><div class="stat-lbl">Saved Drafts</div></div>
      </div>
      <div class="card">
        <h2>Cluster Nodes <span id="fleetSummary" class="sub">Checking...</span></h2>
        <div id="nodesList" class="sub">Probing nodes...</div>
      </div>
      <div class="card">
        <h2>OpenAI-Compatible Mobile Endpoint</h2>
        <div class="sub">Paste into ChatterUI, Open WebUI, PocketPal, or any IDE:</div>
        <div class="row" style="margin-top:0.5rem;">
          <input id="endpointUrl" readonly style="flex:1;" />
          <button class="sec sm" onclick="copyText(document.getElementById('endpointUrl').value, 'Base URL')">Copy</button>
        </div>
      </div>
    </section>

    <!-- TAB 2: GENERAL CHAT (GEMINI-STYLE + SQLITE HISTORY) -->
    <section id="tab-chat" class="tab-panel">
      <div class="studio-bar">
        <select id="chatThreadSelect" onchange="selectChatThread(this.value)">
          <option value="">✨ New Chat</option>
        </select>
        <button class="ghost" onclick="newGeneralChat()">+ New</button>
      </div>
      <div id="chatBox" class="chat-canvas">
        <div class="msg bot">
          <div class="msg-head"><span class="spark">✦</span>LocalFoundry</div>
          Ask anything across your local NUCs and Mac. History syncs automatically between your phone and laptop.
        </div>
      </div>
      <div class="composer">
        <textarea id="chatPrompt" placeholder="Ask LocalFoundry..."></textarea>
        <div class="composer-foot">
          <select id="chatModel"></select>
          <button id="chatBtn" class="send-btn" onclick="sendChat()" aria-label="Send">↑</button>
        </div>
      </div>
    </section>

    <!-- TAB 3: CODE STUDIO (GEMINI-STYLE + FILES DRAWER + DIFF DRAWER + HISTORY) -->
    <section id="tab-code" class="tab-panel">
      <div class="studio-bar">
        <select id="codeProject" onchange="onProjectChange()">
          <option value="__auto__">✨ New Project (Auto)</option>
        </select>
        <button id="btnFiles" class="ghost" onclick="toggleCodeDrawer('files')">📂 Files</button>
        <button id="btnDiff" class="ghost" onclick="toggleCodeDrawer('diff')">± Diff</button>
        <button class="ghost" onclick="runProjectTests()">▶ Test</button>
        <button class="ghost" onclick="clearCodeChat()">Clear</button>
      </div>

      <!-- Collapsible File & Folder Explorer Drawer -->
      <div id="drawer-files" class="drawer">
        <div class="row" style="justify-content:space-between; margin-bottom:0.5rem;">
          <span id="codeBreadcrumb" class="sub" style="font-family:monospace;">/</span>
          <div class="row">
            <button class="ghost" onclick="treeUp()">← Up</button>
            <button class="ghost" onclick="loadCodeWorkspace()">↻</button>
          </div>
        </div>
        <div id="codeTree" class="sub">Select a project or ask LocalFoundry to build one below.</div>
        <div id="fileViewerBox" style="display:none; margin-top:0.65rem;">
          <div class="row" style="justify-content:space-between; margin-bottom:0.35rem;">
            <strong id="fileViewerName" style="font-size:0.82rem; font-family:monospace;"></strong>
            <div class="row">
              <button class="ghost on" onclick="attachViewedFile()">Attach to Chat</button>
              <button class="ghost" onclick="document.getElementById('fileViewerBox').style.display='none'">✕</button>
            </div>
          </div>
          <div id="fileViewerBody" class="code-view"></div>
        </div>
        <div class="row" style="margin-top:0.65rem; padding-top:0.6rem; border-top:1px solid rgba(255,255,255,0.06);">
          <input id="cloneRepoUrl" placeholder="Clone GitHub URL: https://github.com/owner/repo" style="flex:1; font-size:0.82rem;" />
          <button class="sec sm" onclick="cloneGithubProject()">Clone</button>
        </div>
      </div>

      <!-- Collapsible Live Git Diff Drawer -->
      <div id="drawer-diff" class="drawer">
        <div class="row" style="justify-content:space-between; margin-bottom:0.45rem;">
          <span id="gitStatusList" class="sub">No changes yet.</span>
          <button class="ghost" onclick="loadGitDiff()">↻ Refresh</button>
        </div>
        <div id="gitDiffView" class="code-view">(No diff yet)</div>
      </div>

      <!-- Clean Gemini Conversation Canvas -->
      <div id="codeChatBox" class="chat-canvas">
        <div class="msg bot">
          <div class="msg-head"><span class="spark">✦</span>LocalFoundry Coder</div>
          Tell me what to build or discuss. In <strong>Build</strong> mode I'll create the project folder, write files, run tests, and save our history automatically.
        </div>
      </div>

      <!-- Live Activity Strip -->
      <div id="codeActivityBox" class="activity-strip"></div>

      <!-- Active Attached File Chip -->
      <div id="attachedFileRow" style="display:none;">
        <span class="ctx-chip">
          📄 <span id="attachedFileLabel"></span>
          <span style="cursor:pointer; margin-left:0.25rem;" onclick="clearAttachedFile()">✕</span>
        </span>
      </div>

      <!-- Gemini-style Rounded Composer Pill -->
      <div class="composer">
        <textarea id="codePrompt" placeholder="Describe what to build or edit..."></textarea>
        <div class="composer-foot">
          <div class="row">
            <select id="codeMode">
              <option value="build" selected>🛠️ Build</option>
              <option value="discuss">💬 Discuss</option>
            </select>
            <select id="codeModel"></select>
          </div>
          <button id="codeRunBtn" class="send-btn" onclick="sendCodeChat()" aria-label="Send">↑</button>
        </div>
      </div>
    </section>

    <!-- TAB 4: PIPELINES -->
    <section id="tab-pipelines" class="tab-panel">
      <div class="card">
        <h2>Generate Blog &amp; Social Draft <span id="pipeBadge" class="badge up">Idle</span></h2>
        <div class="col">
          <select id="pipeMode" onchange="togglePipeFields()">
            <option value="topic">From Any Custom Topic</option>
            <option value="github">From Any GitHub Repo URL</option>
            <option value="queue">From Daily Queue (Auto / Tech / Leadership)</option>
          </select>
          <div id="modeTopic" class="col">
            <input id="runTopic" placeholder="Topic / Title (e.g., Designing Deterministic AI Guardrails)" />
            <textarea id="runAngle" placeholder="Optional angle, key points, or takeaways..."></textarea>
          </div>
          <div id="modeGithub" class="col" style="display:none;">
            <input id="runGithubUrl" placeholder="https://github.com/owner/repo" />
            <div class="sub">Fetches README &amp; metadata live — no local clone needed.</div>
          </div>
          <div id="modeQueue" class="col" style="display:none;">
            <select id="pipeCategory">
              <option value="">Auto Rotation (Fallback-safe)</option>
              <option value="tech">Tech Deep Dive Queue</option>
              <option value="leadership">Leadership Queue</option>
            </select>
          </div>
          <button id="runBtn" onclick="triggerPipeline()">Generate Blog + Social Draft</button>
          <div id="pipeDetail" class="sub">Ready.</div>
        </div>
      </div>

      <div class="card">
        <h2>Add Topic to Daily Queue</h2>
        <div class="col">
          <select id="topicType">
            <option value="tech">Tech Deep Dive</option>
            <option value="leadership">Engineering Leadership</option>
          </select>
          <input id="topicTitle" placeholder="Article title" />
          <textarea id="topicAngle" placeholder="Key angle or takeaways..."></textarea>
          <input id="topicTags" placeholder="Tags comma-separated (e.g., opensource, localllm)" />
          <button class="sec" onclick="addTopic()">Save Topic</button>
        </div>
      </div>
    </section>

    <!-- TAB 5: DRAFTS & PUBLISH -->
    <section id="tab-publish" class="tab-panel">
      <div class="card">
        <h2>Drafts &amp; 1-Tap Social Publishing</h2>
        <div class="sub" style="margin-bottom:0.6rem;">Review drafts, post to X or LinkedIn, or push to Dev.to / Hashnode.</div>
        <div id="draftsList" class="sub">Loading drafts...</div>
      </div>
    </section>
  </div>

  <nav class="bottom-nav">
    <button class="nav-btn active" onclick="switchTab('fleet', this)"><span class="nav-ico">⚡</span>Fleet</button>
    <button class="nav-btn" onclick="switchTab('chat', this)"><span class="nav-ico">💬</span>Chat</button>
    <button class="nav-btn" onclick="switchTab('code', this)"><span class="nav-ico">💻</span>Code</button>
    <button class="nav-btn" onclick="switchTab('pipelines', this)"><span class="nav-ico">⚙️</span>Pipelines</button>
    <button class="nav-btn" onclick="switchTab('publish', this)"><span class="nav-ico">🚀</span>Publish</button>
  </nav>

  <div id="toast" class="toast"></div>

  <script>
    let chatHistory = [];
    let currentChatThreadId = null;
    let codeChatHistory = [];
    let currentCodeThreadId = null;
    let currentRelDir = '';
    let attachedFile = '';
    let viewedFilePath = '';
    let lastRenderedJobId = null;
    let activeJobPollTimer = null;
    window.__drafts = [];

    document.getElementById('endpointUrl').value = window.location.origin + '/v1';

    function switchTab(name, btn) {
      document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
      document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
      document.getElementById('tab-' + name).classList.add('active');
      if (btn) btn.classList.add('active');
      if (name === 'publish') loadDrafts();
      if (name === 'pipelines') loadPipelineStatus();
      if (name === 'chat') loadChatThreads();
      if (name === 'code') { loadCodeWorkspace(); pollCodeJob(); }
    }

    function showToast(msg) {
      const t = document.getElementById('toast');
      t.textContent = msg;
      t.style.display = 'block';
      clearTimeout(window.__toastTimer);
      window.__toastTimer = setTimeout(() => { t.style.display = 'none'; }, 2400);
    }

    async function copyText(text, label) {
      if (!text) { showToast('Nothing to copy'); return; }
      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(text);
        } else {
          const ta = document.createElement('textarea');
          ta.value = text;
          ta.style.position = 'fixed';
          ta.style.opacity = '0';
          document.body.appendChild(ta);
          ta.focus();
          ta.select();
          document.execCommand('copy');
          document.body.removeChild(ta);
        }
        showToast('Copied ' + label + '!');
      } catch (e) {
        showToast('Copy failed: ' + e);
      }
    }

    function openModelInChat(modelName) {
      const sel = document.getElementById('chatModel');
      sel.value = modelName;
      switchTab('chat', document.querySelectorAll('.nav-btn')[1]);
      showToast('Selected ' + modelName);
    }

    async function loadFleet() {
      const list = document.getElementById('nodesList');
      const sel = document.getElementById('chatModel');
      try {
        const res = await fetch('/health');
        const data = await res.json();
        const nodes = data.nodes || [];
        const upNodes = nodes.filter(n => n.healthy);
        const models = [...new Set(upNodes.flatMap(n => n.models || []))];

        document.getElementById('statNodes').textContent = upNodes.length + '/' + nodes.length;
        document.getElementById('statModels').textContent = String(models.length);
        document.getElementById('fleetSummary').textContent = upNodes.length + ' online';

        list.innerHTML = nodes.map(n => `
          <div class="node">
            <div>
              <strong>${n.name}</strong> <span class="sub">[${n.tier} · p${n.priority}]</span>
              <div class="sub">${n.base_url} · ${n.latency_ms}ms</div>
              <div>${(n.models || []).map(m => `<span class="pill" onclick="openModelInChat('${m}')">${m}</span>`).join('') || '<span class="sub">Offline / no models</span>'}</div>
            </div>
            <span class="badge ${n.healthy ? 'up' : 'down'}">${n.healthy ? 'UP' : 'DOWN'}</span>
          </div>
        `).join('');

        const prev = sel.value;
        const smartOpts = [
          '<option value="auto">✨ Auto (Smart Route)</option>',
          '<option value="__parallel__">⚡ Parallel (Combine All NUCs)</option>',
        ];
        sel.innerHTML = smartOpts.concat(models.map(m => `<option value="${m}">${m}</option>`)).join('');
        if (prev && (prev === 'auto' || prev === '__parallel__' || models.includes(prev))) sel.value = prev;

        const codeSel = document.getElementById('codeModel');
        if (codeSel) {
          const prevCode = codeSel.value;
          codeSel.innerHTML = ['<option value="auto">✨ Auto (Smart Route)</option>']
            .concat(models.map(m => `<option value="${m}">${m}</option>`)).join('');
          if (prevCode && (prevCode === 'auto' || models.includes(prevCode))) {
            codeSel.value = prevCode;
          } else {
            const coder = models.find(m => m.includes('coder:7b')) || models.find(m => m.includes('coder:14b')) || models.find(m => m.includes('coder'));
            if (coder) codeSel.value = coder;
          }
        }
      } catch (e) {
        list.textContent = 'Failed to load fleet: ' + e;
      }
    }

    /* === PERSISTENT GENERAL CHAT === */
    async function loadChatThreads() {
      const sel = document.getElementById('chatThreadSelect');
      try {
        const res = await fetch('/api/history/threads?scope=chat');
        const data = await res.json();
        const threads = data.threads || [];
        const prev = currentChatThreadId || '';
        sel.innerHTML = ['<option value="">✨ New Chat</option>']
          .concat(threads.map(t => `<option value="${t.id}">💬 ${t.title}</option>`))
          .join('');
        if (prev && threads.some(t => t.id === prev)) {
          sel.value = prev;
        } else if (!prev && threads.length && !chatHistory.length) {
          sel.value = threads[0].id;
          await selectChatThread(threads[0].id);
        }
      } catch {}
    }

    async function selectChatThread(tid) {
      currentChatThreadId = tid || null;
      const box = document.getElementById('chatBox');
      if (!tid) {
        chatHistory = [];
        box.innerHTML = '<div class="msg bot"><div class="msg-head"><span class="spark">✦</span>LocalFoundry</div>New conversation started.</div>';
        return;
      }
      try {
        const res = await fetch('/api/history/messages?thread_id=' + encodeURIComponent(tid));
        const data = await res.json();
        const msgs = data.messages || [];
        chatHistory = msgs.map(m => ({ role: m.role, content: m.content }));
        box.innerHTML = '';
        for (const m of msgs) {
          const div = document.createElement('div');
          div.className = 'msg ' + (m.role === 'user' ? 'user' : 'bot');
          if (m.role !== 'user') {
            const head = document.createElement('div');
            head.className = 'msg-head';
            head.innerHTML = '<span class="spark">✦</span>' + ((m.meta && m.meta.node) || 'LocalFoundry') + (m.meta && m.meta.model ? (' · ' + m.meta.model) : '');
            const body = document.createElement('div');
            body.textContent = m.content;
            div.appendChild(head);
            div.appendChild(body);
          } else {
            div.textContent = m.content;
          }
          box.appendChild(div);
        }
        box.scrollTop = box.scrollHeight;
      } catch {}
    }

    function newGeneralChat() {
      document.getElementById('chatThreadSelect').value = '';
      selectChatThread('');
    }

    async function persistChatMsg(role, content, meta) {
      try {
        const res = await fetch('/api/history/messages', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ thread_id: currentChatThreadId, scope: 'chat', role, content, meta })
        });
        const data = await res.json();
        if (data.thread_id) currentChatThreadId = data.thread_id;
      } catch {}
    }

    async function sendChat() {
      const promptEl = document.getElementById('chatPrompt');
      const prompt = promptEl.value.trim();
      if (!prompt) return;
      const model = document.getElementById('chatModel').value || 'auto';
      const box = document.getElementById('chatBox');
      const btn = document.getElementById('chatBtn');

      chatHistory.push({ role: 'user', content: prompt });
      const uDiv = document.createElement('div');
      uDiv.className = 'msg user';
      uDiv.textContent = prompt;
      box.appendChild(uDiv);
      promptEl.value = '';
      await persistChatMsg('user', prompt, { model });

      const bDiv = document.createElement('div');
      bDiv.className = 'msg bot';
      const head = document.createElement('div');
      head.className = 'msg-head';
      head.innerHTML = '<span class="spark">✦</span>Routing ' + model + '...';
      const bodySpan = document.createElement('div');
      bDiv.appendChild(head);
      bDiv.appendChild(bodySpan);
      box.appendChild(bDiv);
      box.scrollTop = box.scrollHeight;
      btn.disabled = true;

      let fullReply = '';
      let node = 'mesh';
      try {
        if (model === '__parallel__') {
          head.innerHTML = '<span class="spark">✦</span>Running across ALL online NUCs in parallel...';
          const res = await fetch('/api/mesh/distribute', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ prompt })
          });
          const data = await res.json();
          if (!data.ok) throw new Error(data.error || 'Parallel execution failed');
          const used = (data.workers || []).map(w => w.node).join(' + ');
          node = 'parallel(' + used + ')';
          head.innerHTML = '<span class="spark">✦</span>' + node + ' · ' + Math.round((data.total_latency_ms || 0) / 1000) + 's';
          fullReply = data.combined || '';
          bodySpan.textContent = fullReply;
        } else {
          const res = await fetch('/v1/chat/completions', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'x-forge-session': currentChatThreadId || 'chat-default',
            },
            body: JSON.stringify({ model, stream: true, messages: chatHistory })
          });
          if (!res.ok) throw new Error((await res.text()) || ('HTTP ' + res.status));
          node = res.headers.get('x-forge-node') || 'mesh';
          const saved = Number(res.headers.get('x-forge-vce-saved-tokens') || '0');
          const vceNote = saved > 0 ? (' · VCE -' + saved + ' tok') : '';
          head.innerHTML = '<span class="spark">✦</span>' + node + vceNote;

          const reader = res.body.getReader();
          const dec = new TextDecoder();
          let buf = '';
          while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buf += dec.decode(value, { stream: true });
            const parts = buf.split('\n\n');
            buf = parts.pop() || '';
            for (const p of parts) {
              if (!p.startsWith('data: ')) continue;
              const payload = p.slice(6).trim();
              if (payload === '[DONE]') continue;
              try {
                const obj = JSON.parse(payload);
                const tok = obj.choices && obj.choices[0] && obj.choices[0].delta && obj.choices[0].delta.content;
                if (tok) {
                  fullReply += tok;
                  bodySpan.textContent = fullReply;
                  box.scrollTop = box.scrollHeight;
                }
              } catch {}
            }
          }
        }
        if (fullReply) {
          chatHistory.push({ role: 'assistant', content: fullReply });
          await persistChatMsg('assistant', fullReply, { node, model });
          await loadChatThreads();
        }
      } catch (e) {
        bodySpan.textContent = 'Error: ' + e.message;
      } finally {
        btn.disabled = false;
      }
    }

    /* === GEMINI-STYLE CODE STUDIO + DRAWERS + HISTORY === */
    function toggleCodeDrawer(which) {
      const fDrawer = document.getElementById('drawer-files');
      const dDrawer = document.getElementById('drawer-diff');
      const fBtn = document.getElementById('btnFiles');
      const dBtn = document.getElementById('btnDiff');
      if (which === 'files') {
        const willOpen = !fDrawer.classList.contains('open');
        fDrawer.classList.toggle('open', willOpen);
        dDrawer.classList.remove('open');
        fBtn.classList.toggle('on', willOpen);
        dBtn.classList.remove('on');
        if (willOpen) {
          const proj = document.getElementById('codeProject').value;
          if (proj && proj !== '__auto__') loadTree(currentRelDir);
        }
      } else {
        const willOpen = !dDrawer.classList.contains('open');
        dDrawer.classList.toggle('open', willOpen);
        fDrawer.classList.remove('open');
        dBtn.classList.toggle('on', willOpen);
        fBtn.classList.remove('on');
        if (willOpen) loadGitDiff();
      }
    }

    async function loadCodeWorkspace(selectName) {
      const sel = document.getElementById('codeProject');
      try {
        const res = await fetch('/api/code/projects');
        const data = await res.json();
        const projects = data.projects || [];
        const prev = selectName || sel.value || '__auto__';
        const opts = ['<option value="__auto__">✨ New Project (Auto)</option>']
          .concat(projects.map(p => `<option value="${p.name}">📁 ${p.name}</option>`));
        sel.innerHTML = opts.join('');
        if (prev && (prev === '__auto__' || projects.some(p => p.name === prev))) {
          sel.value = prev;
        }
        if (sel.value && sel.value !== '__auto__') {
          await loadTree(currentRelDir);
          await loadGitDiff();
          await loadProjectHistory(sel.value);
        } else {
          document.getElementById('codeBreadcrumb').textContent = 'Auto mode — agent will create your project folder';
          document.getElementById('codeTree').textContent = 'Ask LocalFoundry in Build mode to scaffold a project, or clone a repo below.';
        }
      } catch (e) {
        document.getElementById('codeTree').textContent = 'Error: ' + e;
      }
    }

    async function loadProjectHistory(proj) {
      const box = document.getElementById('codeChatBox');
      try {
        const res = await fetch('/api/history/threads?scope=code&project=' + encodeURIComponent(proj));
        const data = await res.json();
        const threads = data.threads || [];
        if (!threads.length) {
          currentCodeThreadId = 'code-' + proj;
          codeChatHistory = [];
          box.innerHTML = '<div class="msg bot"><div class="msg-head"><span class="spark">✦</span>LocalFoundry Coder · ' + proj + '</div>Ready to work on <strong>' + proj + '</strong>. Tap <strong>📂 Files</strong> to browse or tell me what to add.</div>';
          return;
        }
        currentCodeThreadId = threads[0].id;
        const mRes = await fetch('/api/history/messages?thread_id=' + encodeURIComponent(currentCodeThreadId));
        const mData = await mRes.json();
        const msgs = mData.messages || [];
        codeChatHistory = msgs.map(m => ({ role: m.role, content: m.content }));
        box.innerHTML = '';
        for (const m of msgs) {
          appendCodeMessage(m.role, m.content, m.meta || {});
        }
        box.scrollTop = box.scrollHeight;
      } catch {}
    }

    function appendCodeMessage(role, content, meta) {
      const box = document.getElementById('codeChatBox');
      const div = document.createElement('div');
      div.className = 'msg ' + (role === 'user' ? 'user' : 'bot');
      if (role === 'user') {
        div.textContent = content;
      } else {
        const head = document.createElement('div');
        head.className = 'msg-head';
        head.innerHTML = '<span class="spark">✦</span>' + (meta.node || 'LocalFoundry') + (meta.model ? (' · ' + meta.model) : '') + (meta.mode ? (' · ' + String(meta.mode).toUpperCase()) : '');
        const body = document.createElement('div');
        body.textContent = content;
        div.appendChild(head);
        div.appendChild(body);

        const pills = [];
        if (meta.created_project && meta.project) {
          pills.push(`<span class="badge up" style="margin-right:0.3rem;">Created 📁 ${meta.project}</span>`);
        }
        if (meta.files_written && meta.files_written.length) {
          for (const f of meta.files_written) {
            pills.push(`<span class="badge up" style="margin-right:0.3rem; cursor:pointer;" onclick="openProjectFile('${f.replace(/'/g, "\\'")}')">📄 ${f}</span>`);
          }
        }
        if (meta.test_ok === true || meta.test_ok === false) {
          const rounds = meta.fix_rounds ? (' (' + meta.fix_rounds + ' auto-fix)') : '';
          pills.push(`<span class="badge ${meta.test_ok ? 'up' : 'down'}">Tests: ${meta.test_ok ? 'PASS' : 'FAIL'}${rounds}</span>`);
        }
        if (pills.length) {
          const row = document.createElement('div');
          row.style.marginTop = '0.5rem';
          row.innerHTML = pills.join('');
          div.appendChild(row);
        }
      }
      box.appendChild(div);
      box.scrollTop = box.scrollHeight;
    }

    async function onProjectChange() {
      currentRelDir = '';
      clearAttachedFile();
      const proj = document.getElementById('codeProject').value;
      if (!proj || proj === '__auto__') {
        currentCodeThreadId = null;
        codeChatHistory = [];
        document.getElementById('codeBreadcrumb').textContent = 'Auto mode — agent will create your project folder';
        document.getElementById('codeTree').textContent = 'Ask LocalFoundry in Build mode to scaffold a new project.';
        document.getElementById('codeChatBox').innerHTML =
          '<div class="msg bot"><div class="msg-head"><span class="spark">✦</span>LocalFoundry Coder</div>Tell me what to build — I will name the project, create the folders &amp; files, and save history automatically.</div>';
        return;
      }
      await loadTree('');
      await loadGitDiff();
      await loadProjectHistory(proj);
    }

    async function loadTree(relDir) {
      const proj = document.getElementById('codeProject').value;
      if (!proj || proj === '__auto__') return;
      currentRelDir = relDir || '';
      document.getElementById('codeBreadcrumb').textContent = proj + '/' + currentRelDir;
      const box = document.getElementById('codeTree');
      try {
        const res = await fetch('/api/code/tree?project=' + encodeURIComponent(proj) + '&dir=' + encodeURIComponent(currentRelDir));
        const data = await res.json();
        const entries = data.entries || [];
        if (!entries.length) {
          box.textContent = '(Empty directory)';
          return;
        }
        box.innerHTML = entries.map(e => {
          const ico = e.type === 'dir' ? '📁' : '📄';
          const safePath = e.path.replace(/'/g, "\\'");
          const action = e.type === 'dir' ? `loadTree('${safePath}')` : `openProjectFile('${safePath}')`;
          const right = e.type === 'dir' ? '›' : (e.size + ' B');
          return `<div class="tree-item" onclick="${action}"><span>${ico} ${e.name}</span><span class="sub">${right}</span></div>`;
        }).join('');
      } catch (e) {
        box.textContent = 'Error loading tree: ' + e;
      }
    }

    function treeUp() {
      if (!currentRelDir) return;
      const parts = currentRelDir.split('/').filter(Boolean);
      parts.pop();
      loadTree(parts.join('/'));
    }

    async function openProjectFile(relPath) {
      const proj = document.getElementById('codeProject').value;
      if (!proj || proj === '__auto__') return;
      if (!document.getElementById('drawer-files').classList.contains('open')) {
        toggleCodeDrawer('files');
      }
      viewedFilePath = relPath;
      const box = document.getElementById('fileViewerBox');
      document.getElementById('fileViewerName').textContent = relPath;
      document.getElementById('fileViewerBody').textContent = 'Loading...';
      box.style.display = 'block';
      try {
        const res = await fetch('/api/code/file?project=' + encodeURIComponent(proj) + '&path=' + encodeURIComponent(relPath));
        const data = await res.json();
        document.getElementById('fileViewerBody').textContent = data.content || data.error || '';
      } catch (e) {
        document.getElementById('fileViewerBody').textContent = 'Error: ' + e;
      }
    }

    function attachViewedFile() {
      attachedFile = viewedFilePath;
      document.getElementById('attachedFileLabel').textContent = attachedFile;
      document.getElementById('attachedFileRow').style.display = 'block';
      toggleCodeDrawer('files');
      showToast('Attached ' + attachedFile);
    }

    function clearAttachedFile() {
      attachedFile = '';
      document.getElementById('attachedFileRow').style.display = 'none';
    }

    async function cloneGithubProject() {
      const inp = document.getElementById('cloneRepoUrl');
      const github_url = inp.value.trim();
      if (!github_url) { showToast('Paste a GitHub repo URL'); return; }
      showToast('Cloning repo...');
      try {
        const res = await fetch('/api/code/clone', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ github_url })
        });
        const data = await res.json();
        showToast(data.message || 'Done');
        if (data.ok) {
          inp.value = '';
          await loadCodeWorkspace();
        }
      } catch (e) {
        showToast('Clone error: ' + e);
      }
    }

    function renderColorDiff(diffText) {
      return (diffText || '(No unstaged diff)').split('\n').map(ln => {
        const esc = ln.replace(/&/g, '&amp;').replace(/</g, '&lt;');
        if (ln.startsWith('+++') || ln.startsWith('---') || ln.startsWith('@@') || ln.startsWith('diff --git')) {
          return `<span class="diff-hdr">${esc}</span>`;
        }
        if (ln.startsWith('+')) return `<span class="diff-add">${esc}</span>`;
        if (ln.startsWith('-')) return `<span class="diff-del">${esc}</span>`;
        return esc;
      }).join('\n');
    }

    async function loadGitDiff() {
      const proj = document.getElementById('codeProject').value;
      if (!proj || proj === '__auto__') return;
      const stEl = document.getElementById('gitStatusList');
      const dfEl = document.getElementById('gitDiffView');
      try {
        const res = await fetch('/api/code/diff?project=' + encodeURIComponent(proj));
        const data = await res.json();
        stEl.textContent = data.status && data.status.length
          ? 'Changed: ' + data.status.join(' · ')
          : 'Working tree clean.';
        dfEl.innerHTML = renderColorDiff(data.diff);
      } catch (e) {
        stEl.textContent = 'Diff error: ' + e;
      }
    }

    async function clearCodeChat() {
      if (currentCodeThreadId) {
        await fetch('/api/history/clear', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ thread_id: currentCodeThreadId })
        }).catch(() => {});
      }
      codeChatHistory = [];
      document.getElementById('codeChatBox').innerHTML =
        '<div class="msg bot"><div class="msg-head"><span class="spark">✦</span>LocalFoundry Coder</div>Conversation cleared.</div>';
    }

    async function renderCompletedJob(job) {
      if (!job || !job.job_id || lastRenderedJobId === job.job_id) return;
      lastRenderedJobId = job.job_id;
      const data = job.result;
      if (job.error || !data || !data.ok) {
        appendCodeMessage('assistant', job.error || (data && data.error) || 'Job failed.', { node: 'Error' });
        return;
      }
      if (data.thread_id) currentCodeThreadId = data.thread_id;
      const tr = data.test_result;
      const hasTest = tr && !(tr.output || '').includes('No recognized test runner');
      appendCodeMessage('assistant', data.reply || '', {
        node: data.node,
        model: data.model,
        mode: data.mode,
        project: data.project,
        created_project: data.created_project,
        files_written: data.files_written || [],
        test_ok: hasTest ? tr.ok : null,
        fix_rounds: data.fix_rounds || 0,
      });
      codeChatHistory.push({ role: 'assistant', content: data.reply || '' });
      if (data.project) {
        currentRelDir = '';
        await loadCodeWorkspace(data.project);
      }
    }

    async function pollCodeJob() {
      const actBox = document.getElementById('codeActivityBox');
      const btn = document.getElementById('codeRunBtn');
      try {
        const res = await fetch('/api/code/job');
        const job = await res.json();
        if (!job.job_id) return;
        actBox.style.display = 'block';
        const header = job.running
          ? `⏳ RUNNING (${job.elapsed_sec || 0}s) · ${job.stage}`
          : (job.error ? `❌ FAILED (${job.elapsed_sec || 0}s) · ${job.stage}` : `✅ DONE (${job.elapsed_sec || 0}s) · ${job.stage}`);
        actBox.textContent = header + '\n' + (job.events || []).slice(-5).join('\n');
        btn.disabled = !!job.running;

        if (!job.running) {
          if (activeJobPollTimer) { clearInterval(activeJobPollTimer); activeJobPollTimer = null; }
          await renderCompletedJob(job);
        } else if (!activeJobPollTimer) {
          activeJobPollTimer = setInterval(pollCodeJob, 2000);
        }
      } catch {}
    }

    async function sendCodeChat() {
      const project = document.getElementById('codeProject').value || '__auto__';
      const model = document.getElementById('codeModel').value || 'qwen2.5-coder:7b';
      const mode = document.getElementById('codeMode').value || 'build';
      const promptEl = document.getElementById('codePrompt');
      const prompt = promptEl.value.trim();
      if (!prompt) { showToast('Type a message or build request'); return; }

      codeChatHistory.push({ role: 'user', content: prompt });
      appendCodeMessage('user', prompt, {});
      promptEl.value = '';
      document.getElementById('codeRunBtn').disabled = true;

      try {
        const res = await fetch('/api/code/job', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            project,
            mode,
            model,
            target_file: attachedFile,
            thread_id: currentCodeThreadId,
            messages: codeChatHistory,
          })
        });
        const job = await res.json();
        if (job.thread_id) currentCodeThreadId = job.thread_id;
        showToast('Started on ' + model + '...');
        await pollCodeJob();
        if (!activeJobPollTimer) activeJobPollTimer = setInterval(pollCodeJob, 2000);
      } catch (e) {
        showToast('Error: ' + e.message);
        document.getElementById('codeRunBtn').disabled = false;
      }
    }

    async function runProjectTests() {
      const project = document.getElementById('codeProject').value;
      if (!project || project === '__auto__') { showToast('Select a project first'); return; }
      showToast('Running tests for ' + project + '...');
      try {
        const res = await fetch('/api/code/test', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ project })
        });
        const data = await res.json();
        appendCodeMessage('assistant', data.output || '', { node: 'Test Runner', test_ok: !!data.ok });
        showToast(data.ok ? 'Tests passed!' : 'Tests failed');
      } catch (e) {
        showToast('Test error: ' + e);
      }
    }

    /* === PIPELINES & PUBLISH === */
    function togglePipeFields() {
      const m = document.getElementById('pipeMode').value;
      document.getElementById('modeTopic').style.display = m === 'topic' ? 'flex' : 'none';
      document.getElementById('modeGithub').style.display = m === 'github' ? 'flex' : 'none';
      document.getElementById('modeQueue').style.display = m === 'queue' ? 'flex' : 'none';
    }

    async function loadPipelineStatus() {
      try {
        const res = await fetch('/api/pipeline/status');
        const st = await res.json();
        const badge = document.getElementById('pipeBadge');
        const btn = document.getElementById('runBtn');
        const detail = document.getElementById('pipeDetail');
        if (st.running) {
          badge.className = 'badge running';
          badge.textContent = 'Running';
          btn.disabled = true;
          detail.textContent = 'Running since ' + (st.started_at || '') + '... ' + (st.last_message || '');
        } else {
          badge.className = st.last_exit_code && st.last_exit_code !== 0 ? 'badge down' : 'badge up';
          badge.textContent = st.last_exit_code === 0 ? 'Idle (OK)' : (st.last_exit_code === null ? 'Idle' : 'Last Failed');
          btn.disabled = false;
          detail.textContent = st.last_message || 'Ready.';
        }
      } catch {}
    }

    async function triggerPipeline() {
      const mode = document.getElementById('pipeMode').value;
      const payload = {};
      if (mode === 'topic') {
        const topic = document.getElementById('runTopic').value.trim();
        const angle = document.getElementById('runAngle').value.trim();
        if (!topic) { showToast('Enter a topic first'); return; }
        payload.topic = topic;
        if (angle) payload.angle = angle;
      } else if (mode === 'github') {
        const url = document.getElementById('runGithubUrl').value.trim();
        if (!url) { showToast('Paste a GitHub repo URL first'); return; }
        payload.github_url = url;
      } else {
        const cat = document.getElementById('pipeCategory').value;
        if (cat) payload.category = cat;
      }
      document.getElementById('runBtn').disabled = true;
      try {
        const res = await fetch('/api/pipeline/run', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        showToast(data.message || 'Started');
        await loadPipelineStatus();
      } catch (e) {
        showToast('Error: ' + e);
        document.getElementById('runBtn').disabled = false;
      }
    }

    async function addTopic() {
      const category = document.getElementById('topicType').value;
      const title = document.getElementById('topicTitle').value.trim();
      const angle = document.getElementById('topicAngle').value.trim();
      const tags = document.getElementById('topicTags').value.split(',').map(s => s.trim()).filter(Boolean);
      if (!title || !angle) { showToast('Enter both title and angle'); return; }
      try {
        const res = await fetch('/api/topics', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ category, title, angle, tags })
        });
        const data = await res.json();
        showToast(data.message || 'Topic saved!');
        if (data.ok) {
          document.getElementById('topicTitle').value = '';
          document.getElementById('topicAngle').value = '';
          document.getElementById('topicTags').value = '';
        }
      } catch (e) {
        showToast('Error: ' + e);
      }
    }

    function togglePreview(idx) {
      const el = document.getElementById('prev-' + idx);
      el.style.display = el.style.display === 'block' ? 'none' : 'block';
    }

    async function shareLinkedIn(idx) {
      const d = window.__drafts[idx];
      await copyText(d.linkedin || d.markdown || '', 'LinkedIn post');
      window.open('https://www.linkedin.com/feed/?shareActive=true', '_blank');
    }

    async function pushRemoteDraft(slug, target) {
      showToast('Pushing to ' + target + '...');
      try {
        const res = await fetch('/api/drafts/publish', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ slug, target })
        });
        const data = await res.json();
        showToast(data.detail || data.message || 'Done');
      } catch (e) {
        showToast('Publish error: ' + e);
      }
    }

    async function loadDrafts() {
      const box = document.getElementById('draftsList');
      try {
        const res = await fetch('/api/drafts');
        const data = await res.json();
        const items = data.drafts || [];
        document.getElementById('statDrafts').textContent = String(items.length);
        if (!items.length) {
          box.textContent = 'No drafts yet. Go to Pipelines tab to generate one!';
          return;
        }
        window.__drafts = items;
        box.innerHTML = items.map((d, i) => {
          const xText = encodeURIComponent((d.x || d.title || '').slice(0, 275));
          return `
            <div class="draft-item">
              <div class="draft-title">${d.title || d.slug}</div>
              <div class="sub">${d.category || 'post'} · ${d.model_used || 'local'} · ${d.slug}</div>
              <div class="row" style="margin-top:0.5rem;">
                <a class="btn-link" target="_blank" href="https://x.com/intent/tweet?text=${xText}">Post to X →</a>
                <button class="sec sm" onclick="shareLinkedIn(${i})">Copy &amp; Open LinkedIn</button>
                <button class="sec sm" onclick="copyText(window.__drafts[${i}].markdown || '', 'Blog Markdown')">Copy MD</button>
                <button class="sec sm" onclick="pushRemoteDraft('${d.slug}', 'devto')">Dev.to</button>
                <button class="sec sm" onclick="pushRemoteDraft('${d.slug}', 'hashnode')">Hashnode</button>
                <button class="sec sm" onclick="togglePreview(${i})">Preview</button>
              </div>
              <div id="prev-${i}" class="preview-box">${(d.markdown || '').replace(/</g, '&lt;')}</div>
            </div>
          `;
        }).join('');
      } catch (e) {
        box.textContent = 'Could not load drafts: ' + e;
      }
    }

    function refreshAll() {
      loadFleet();
      loadPipelineStatus();
      loadDrafts();
      pollCodeJob();
    }

    refreshAll();
    setInterval(loadPipelineStatus, 10000);
  </script>
</body>
</html>
"""
