"""Mobile-first zero-dependency Progressive Web App (PWA) served at /ui."""

from __future__ import annotations

MANIFEST_JSON = r"""{
  "name": "LocalFoundry",
  "short_name": "LocalFoundry",
  "start_url": "/ui",
  "display": "standalone",
  "background_color": "#090d1a",
  "theme_color": "#090d1a"
}
"""

MOBILE_UI_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <meta name="theme-color" content="#090d1a" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="mobile-web-app-capable" content="yes" />
  <link rel="manifest" href="/manifest.json" />
  <title>LocalFoundry · Mobile AI Cluster &amp; Dev Studio</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #090d1a;
      --surface: #11182c;
      --surface2: #18223d;
      --border: #25345c;
      --text: #eef2ff;
      --muted: #94a3b8;
      --accent: #3b82f6;
      --accent2: #6366f1;
      --ok: #22c55e;
      --down: #ef4444;
      --warn: #f59e0b;
    }
    * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
      padding: 0.85rem 0.85rem 5.5rem;
    }
    .wrap { max-width: 760px; margin: 0 auto; }
    header {
      display: flex; justify-content: space-between; align-items: center;
      margin-bottom: 0.9rem; gap: 0.5rem;
    }
    .brand { display: flex; align-items: center; gap: 0.55rem; }
    .logo {
      width: 34px; height: 34px; border-radius: 10px;
      background: linear-gradient(135deg, var(--accent), var(--accent2));
      display: grid; place-items: center; font-weight: 800; font-size: 0.95rem;
    }
    h1 { font-size: 1.15rem; margin: 0; letter-spacing: -0.02em; }
    .sub { color: var(--muted); font-size: 0.8rem; }
    .stats {
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.55rem; margin-bottom: 0.9rem;
    }
    .stat {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 12px; padding: 0.65rem 0.7rem; text-align: center;
    }
    .stat-num { font-size: 1.2rem; font-weight: 700; color: #fff; }
    .stat-lbl { font-size: 0.72rem; color: var(--muted); }
    .card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 14px; padding: 0.95rem; margin-bottom: 0.85rem;
    }
    .card h2 {
      font-size: 0.96rem; margin: 0 0 0.7rem;
      display: flex; justify-content: space-between; align-items: center; gap: 0.5rem;
    }
    .node {
      display: flex; justify-content: space-between; align-items: flex-start; gap: 0.6rem;
      padding: 0.7rem 0; border-top: 1px solid rgba(255,255,255,0.06);
    }
    .node:first-of-type { border-top: none; padding-top: 0; }
    .badge {
      font-size: 0.7rem; font-weight: 700; padding: 0.18rem 0.55rem; border-radius: 999px;
      text-transform: uppercase; letter-spacing: 0.04em; white-space: nowrap;
    }
    .up { background: rgba(34,197,94,0.16); color: #4ade80; }
    .down { background: rgba(239,68,68,0.16); color: #f87171; }
    .running { background: rgba(245,158,11,0.18); color: #fbbf24; }
    .pill {
      display: inline-block; background: var(--surface2); color: #93c5fd; font-size: 0.75rem;
      padding: 0.2rem 0.55rem; border-radius: 8px; margin: 0.25rem 0.3rem 0 0;
      border: 1px solid rgba(147,197,253,0.18); cursor: pointer;
    }
    .row { display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: center; }
    .col { display: flex; flex-direction: column; gap: 0.55rem; }
    button, select, input, textarea {
      font: inherit; color: var(--text); background: #0c1222;
      border: 1px solid var(--border); border-radius: 10px; padding: 0.6rem 0.8rem;
    }
    input, textarea, select { width: 100%; }
    button {
      background: linear-gradient(135deg, var(--accent), var(--accent2));
      border: none; font-weight: 600; cursor: pointer; min-height: 42px;
      touch-action: manipulation; white-space: nowrap;
    }
    button.sec { background: var(--surface2); border: 1px solid var(--border); color: var(--text); }
    button.sm { min-height: 36px; padding: 0.4rem 0.7rem; font-size: 0.82rem; }
    button:disabled { opacity: 0.5; cursor: not-allowed; }
    textarea { min-height: 74px; resize: vertical; }
    .tab-panel { display: none; }
    .tab-panel.active { display: block; }
    .chat-box {
      display: flex; flex-direction: column; gap: 0.65rem;
      max-height: 52vh; overflow-y: auto; padding: 0.25rem 0 0.75rem;
    }
    .msg {
      padding: 0.7rem 0.85rem; border-radius: 14px; font-size: 0.9rem;
      white-space: pre-wrap; word-break: break-word; max-width: 92%;
    }
    .msg.user { align-self: flex-end; background: var(--accent); color: #fff; }
    .msg.bot { align-self: flex-start; background: var(--surface2); border: 1px solid var(--border); }
    .msg-meta { font-size: 0.7rem; color: var(--muted); margin-bottom: 0.25rem; }
    .draft-item { border-top: 1px solid rgba(255,255,255,0.07); padding: 0.85rem 0; }
    .draft-item:first-of-type { border-top: none; padding-top: 0; }
    .draft-title { font-weight: 600; font-size: 0.95rem; margin-bottom: 0.2rem; }
    .preview-box {
      background: #080c17; border: 1px solid var(--border); border-radius: 10px;
      padding: 0.7rem; margin-top: 0.55rem; font-size: 0.8rem;
      white-space: pre-wrap; max-height: 220px; overflow-y: auto; display: none;
    }
    .bottom-nav {
      position: fixed; bottom: 0; left: 0; right: 0;
      background: rgba(17,24,44,0.96); backdrop-filter: blur(10px);
      border-top: 1px solid var(--border);
      display: grid; grid-template-columns: repeat(5, 1fr);
      padding: 0.35rem 0.2rem calc(0.4rem + env(safe-area-inset-bottom));
      z-index: 50;
    }
    .tree-item {
      display: flex; justify-content: space-between; align-items: center;
      padding: 0.45rem 0.55rem; border-radius: 8px; cursor: pointer;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.82rem;
    }
    .tree-item:hover { background: var(--surface2); }
    .code-view {
      background: #080c17; border: 1px solid var(--border); border-radius: 10px;
      padding: 0.7rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.78rem; white-space: pre-wrap; overflow-x: auto; max-height: 260px; overflow-y: auto;
    }
    .diff-add { color: #4ade80; }
    .diff-del { color: #f87171; }
    .diff-hdr { color: #60a5fa; font-weight: 600; }
    .nav-btn {
      background: transparent; border: none; color: var(--muted);
      display: flex; flex-direction: column; align-items: center; gap: 0.15rem;
      font-size: 0.72rem; font-weight: 600; padding: 0.35rem 0.2rem; min-height: 44px;
    }
    .nav-btn.active { color: #60a5fa; }
    .nav-ico { font-size: 1.15rem; line-height: 1; }
    .toast {
      position: fixed; bottom: 4.8rem; left: 50%; transform: translateX(-50%);
      background: #1e293b; border: 1px solid var(--accent); padding: 0.55rem 1rem;
      border-radius: 999px; font-size: 0.84rem; display: none; z-index: 99;
      box-shadow: 0 8px 24px rgba(0,0,0,0.45);
    }
    a.btn-link {
      display: inline-flex; align-items: center; justify-content: center;
      text-decoration: none; color: var(--text); background: var(--surface2);
      border: 1px solid var(--border); border-radius: 10px;
      min-height: 36px; padding: 0.4rem 0.7rem; font-size: 0.82rem; font-weight: 600;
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
          <div class="sub">Local AI Cluster · Chat · Code · Publish</div>
        </div>
      </div>
      <button class="sec sm" onclick="refreshAll()">Refresh</button>
    </header>

    <div class="stats">
      <div class="stat"><div id="statNodes" class="stat-num">-</div><div class="stat-lbl">Nodes Online</div></div>
      <div class="stat"><div id="statModels" class="stat-num">-</div><div class="stat-lbl">Models Ready</div></div>
      <div class="stat"><div id="statDrafts" class="stat-num">-</div><div class="stat-lbl">Saved Drafts</div></div>
    </div>

    <!-- TAB 1: FLEET -->
    <section id="tab-fleet" class="tab-panel active">
      <div class="card">
        <h2>Cluster Nodes <span id="fleetSummary" class="sub">Checking...</span></h2>
        <div id="nodesList" class="sub">Probing nodes...</div>
      </div>
      <div class="card">
        <h2>Mobile Chat Endpoint</h2>
        <div class="sub">Use in ChatterUI / Open WebUI / PocketPal (OpenAI-compatible):</div>
        <div class="row" style="margin-top:0.5rem;">
          <input id="endpointUrl" readonly />
          <button class="sec sm" onclick="copyText(document.getElementById('endpointUrl').value, 'Base URL')">Copy URL</button>
        </div>
      </div>
    </section>

    <!-- TAB 2: CHAT -->
    <section id="tab-chat" class="tab-panel">
      <div class="card">
        <h2>
          Local Mesh Chat
          <button class="sec sm" onclick="clearChat()">Clear</button>
        </h2>
        <div class="row" style="margin-bottom:0.65rem;">
          <select id="chatModel" style="flex:1;"></select>
        </div>
        <div id="chatBox" class="chat-box">
          <div class="msg bot"><div class="msg-meta">LocalFoundry</div>Pick any model across your NUCs or Mac and send a message. Tokens stream live!</div>
        </div>
        <div class="col" style="margin-top:0.5rem;">
          <textarea id="chatPrompt" placeholder="Ask anything (runs 100% locally on your NUCs)..."></textarea>
          <button id="chatBtn" onclick="sendChat()">Send Message</button>
        </div>
      </div>
    </section>

    <!-- TAB 3: PIPELINES -->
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

          <button id="runBtn" onclick="triggerPipeline()">Generate Blog + Social Draft Now</button>
          <div id="pipeDetail" class="sub">Ready.</div>
        </div>
      </div>

      <div class="card">
        <h2>Add New Topic to Daily Queue</h2>
        <div class="col">
          <select id="topicType">
            <option value="tech">Tech Deep Dive</option>
            <option value="leadership">Engineering Leadership</option>
          </select>
          <input id="topicTitle" placeholder="Article title (e.g., Running Local LLMs on Intel NUCs)" />
          <textarea id="topicAngle" placeholder="Key angle, lessons learned, or OSS repo to highlight..."></textarea>
          <input id="topicTags" placeholder="Tags comma-separated (e.g., opensource, localllm, architecture)" />
          <button onclick="addTopic()">Save Topic to Pipeline Queue</button>
        </div>
      </div>
    </section>

    <!-- TAB 4: DRAFTS & PUBLISH -->
    <section id="tab-publish" class="tab-panel">
      <div class="card">
        <h2>Drafts &amp; 1-Tap Social Publishing</h2>
        <div class="sub" style="margin-bottom:0.6rem;">
          Review drafts, post directly to X or LinkedIn, or push to Dev.to / Hashnode.
        </div>
        <div id="draftsList" class="sub">Loading drafts...</div>
      </div>
    </section>
    <!-- TAB 5: CODE & LIVE DIFF -->
    <section id="tab-code" class="tab-panel">
      <div class="card">
        <h2>
          Discuss &amp; Build Studio
          <div class="row">
            <button class="sec sm" onclick="runProjectTests()">Run Tests</button>
            <button class="sec sm" onclick="clearCodeChat()">Clear</button>
          </div>
        </h2>
        <div class="col">
          <div class="row">
            <select id="codeProject" onchange="onProjectChange()" style="flex:1;">
              <option value="__auto__">✨ Auto (Agent creates project)</option>
            </select>
            <select id="codeMode" style="width:auto;">
              <option value="build" selected>🛠️ Build</option>
              <option value="discuss">💬 Discuss</option>
            </select>
          </div>
          <div class="row">
            <select id="codeModel" style="flex:1;"></select>
          </div>
          <input id="codeTargetFile" placeholder="Optional active file (tap any file below to attach)" />
          <div id="codeChatBox" class="chat-box">
            <div class="msg bot">
              <div class="msg-meta">LocalFoundry Coder</div>Start typing right away! In <strong>💬 Discuss</strong> we plan architecture; switch to <strong>🛠️ Build</strong> and I'll name the project, create its folder structure &amp; files, and show them below.
            </div>
          </div>
          <div id="codeActivityBox" class="code-view" style="display:none; max-height:130px;"></div>
          <textarea id="codePrompt" placeholder="e.g., Build a FastAPI task manager with SQLite and pytest..."></textarea>
          <button id="codeRunBtn" onclick="sendCodeChat()">Send to Coding Agent</button>
        </div>
      </div>

      <div class="card">
        <h2>
          Project Files &amp; Folder Structure
          <button class="sec sm" onclick="loadCodeWorkspace()">Refresh</button>
        </h2>
        <div class="col">
          <div class="row">
            <span id="codeBreadcrumb" class="sub" style="flex:1;">No project created yet — ask the agent to build one above!</span>
            <button class="sec sm" onclick="treeUp()">↑ Up</button>
          </div>
          <div id="codeTree" class="sub">Once the agent creates a project (or you clone one below), its folders and files appear here.</div>
          <div class="row" style="margin-top:0.4rem;">
            <input id="cloneRepoUrl" placeholder="Or clone existing: https://github.com/owner/repo" style="flex:1;" />
            <button class="sec sm" onclick="cloneGithubProject()">Clone</button>
          </div>
        </div>
      </div>

      <div id="fileViewerCard" class="card" style="display:none;">
        <h2>
          <span id="fileViewerName">File</span>
          <button class="sec sm" onclick="document.getElementById('fileViewerCard').style.display='none'">Close</button>
        </h2>
        <div id="fileViewerBody" class="code-view"></div>
      </div>

      <div class="card">
        <h2>Live File Changes (git diff) <button class="sec sm" onclick="loadGitDiff()">Refresh Diff</button></h2>
        <div id="gitStatusList" class="sub" style="margin-bottom:0.5rem;">Changes appear here as the agent builds.</div>
        <div id="gitDiffView" class="code-view">(No diff yet)</div>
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
    const chatHistory = [];
    window.__drafts = [];

    document.getElementById('endpointUrl').value = window.location.origin + '/v1';

    function switchTab(name, btn) {
      document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
      document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
      document.getElementById('tab-' + name).classList.add('active');
      if (btn) btn.classList.add('active');
      if (name === 'publish') loadDrafts();
      if (name === 'pipelines') loadPipelineStatus();
      if (name === 'code') loadCodeWorkspace();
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
      const chatNav = document.querySelectorAll('.nav-btn')[1];
      switchTab('chat', chatNav);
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
        sel.innerHTML = models.length
          ? models.map(m => `<option value="${m}">${m}</option>`).join('')
          : '<option value="auto">auto</option>';
        if (prev && models.includes(prev)) sel.value = prev;

        const codeSel = document.getElementById('codeModel');
        if (codeSel) {
          const prevCode = codeSel.value;
          codeSel.innerHTML = sel.innerHTML;
          if (prevCode && models.includes(prevCode)) {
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

    function togglePipeFields() {
      const m = document.getElementById('pipeMode').value;
      document.getElementById('modeTopic').style.display = m === 'topic' ? 'flex' : 'none';
      document.getElementById('modeGithub').style.display = m === 'github' ? 'flex' : 'none';
      document.getElementById('modeQueue').style.display = m === 'queue' ? 'flex' : 'none';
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

      const btn = document.getElementById('runBtn');
      btn.disabled = true;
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
        btn.disabled = false;
      }
    }

    async function addTopic() {
      const category = document.getElementById('topicType').value;
      const title = document.getElementById('topicTitle').value.trim();
      const angle = document.getElementById('topicAngle').value.trim();
      const tags = document.getElementById('topicTags').value.split(',').map(s => s.trim()).filter(Boolean);
      if (!title || !angle) {
        showToast('Enter both title and angle');
        return;
      }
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
              <div class="row" style="margin-top:0.55rem;">
                <a class="btn-link" target="_blank" href="https://x.com/intent/tweet?text=${xText}">Post to X →</a>
                <button class="sec sm" onclick="shareLinkedIn(${i})">Copy &amp; Open LinkedIn</button>
                <button class="sec sm" onclick="copyText(window.__drafts[${i}].markdown || '', 'Blog Markdown')">Copy MD</button>
                <button class="sec sm" onclick="pushRemoteDraft('${d.slug}', 'devto')">Dev.to Draft</button>
                <button class="sec sm" onclick="pushRemoteDraft('${d.slug}', 'hashnode')">Hashnode Draft</button>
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

    function clearChat() {
      chatHistory.length = 0;
      document.getElementById('chatBox').innerHTML =
        '<div class="msg bot"><div class="msg-meta">edge-llm-forge</div>Chat cleared. Pick any model and start typing.</div>';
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

      const bDiv = document.createElement('div');
      bDiv.className = 'msg bot';
      const meta = document.createElement('div');
      meta.className = 'msg-meta';
      meta.textContent = 'Routing ' + model + '...';
      const bodySpan = document.createElement('span');
      bDiv.appendChild(meta);
      bDiv.appendChild(bodySpan);
      box.appendChild(bDiv);
      box.scrollTop = box.scrollHeight;
      btn.disabled = true;

      let fullReply = '';
      try {
        const res = await fetch('/v1/chat/completions', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ model, stream: true, messages: chatHistory })
        });
        if (!res.ok) {
          const errText = await res.text();
          throw new Error(errText || ('HTTP ' + res.status));
        }
        const node = res.headers.get('x-forge-node') || 'mesh';
        meta.textContent = node + ' · ' + model;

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
        if (fullReply) chatHistory.push({ role: 'assistant', content: fullReply });
      } catch (e) {
        bodySpan.textContent = 'Error: ' + e.message;
      } finally {
        btn.disabled = false;
      }
    }

    let currentRelDir = '';

    async function createNewProject() {
      const inp = document.getElementById('newProjName');
      const name = inp.value.trim();
      if (!name) { showToast('Enter a project name'); return; }
      try {
        const res = await fetch('/api/code/create', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name })
        });
        const data = await res.json();
        showToast(data.message || 'Done');
        if (data.ok) {
          inp.value = '';
          await loadCodeWorkspace();
          document.getElementById('codeProject').value = name;
          await onProjectChange();
        }
      } catch (e) {
        showToast('Error: ' + e);
      }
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

    async function loadCodeWorkspace(selectName) {
      const sel = document.getElementById('codeProject');
      try {
        const res = await fetch('/api/code/projects');
        const data = await res.json();
        const projects = data.projects || [];
        const prev = selectName || sel.value || '__auto__';
        const opts = ['<option value="__auto__">✨ Auto (Agent creates project)</option>']
          .concat(projects.map(p => `<option value="${p.name}">📁 ${p.name}${p.is_git ? ' (git)' : ''}</option>`));
        sel.innerHTML = opts.join('');
        if (prev && (prev === '__auto__' || projects.some(p => p.name === prev))) {
          sel.value = prev;
        }
        if (sel.value && sel.value !== '__auto__') {
          await loadTree(currentRelDir);
          await loadGitDiff();
        } else {
          document.getElementById('codeBreadcrumb').textContent = 'Auto mode — agent will name & create your project';
          document.getElementById('codeTree').textContent = 'Once the agent builds a project (or you select one above), its folders and files appear here.';
        }
      } catch (e) {
        document.getElementById('codeTree').textContent = 'Error: ' + e;
      }
    }

    async function onProjectChange() {
      currentRelDir = '';
      document.getElementById('codeTargetFile').value = '';
      const proj = document.getElementById('codeProject').value;
      if (!proj || proj === '__auto__') {
        document.getElementById('codeBreadcrumb').textContent = 'Auto mode — agent will name & create your project';
        document.getElementById('codeTree').textContent = 'Ask the agent in Build mode to scaffold a new project.';
        document.getElementById('gitStatusList').textContent = 'No project selected yet.';
        document.getElementById('gitDiffView').textContent = '(No diff yet)';
        return;
      }
      await loadTree('');
      await loadGitDiff();
    }

    async function loadTree(relDir) {
      const proj = document.getElementById('codeProject').value;
      if (!proj) return;
      currentRelDir = relDir || '';
      document.getElementById('codeBreadcrumb').textContent = proj + '/' + currentRelDir;
      const box = document.getElementById('codeTree');
      try {
        const url = '/api/code/tree?project=' + encodeURIComponent(proj) + '&dir=' + encodeURIComponent(currentRelDir);
        const res = await fetch(url);
        const data = await res.json();
        const entries = data.entries || [];
        if (!entries.length) {
          box.textContent = '(Empty directory)';
          return;
        }
        box.innerHTML = entries.map(e => {
          const ico = e.type === 'dir' ? '📁' : '📄';
          const action = e.type === 'dir'
            ? `loadTree('${e.path.replace(/'/g, "\\'")}')`
            : `openProjectFile('${e.path.replace(/'/g, "\\'")}')`;
          const meta = e.type === 'dir' ? 'dir' : (e.size + ' B');
          return `<div class="tree-item" onclick="${action}"><span>${ico} ${e.name}</span><span class="sub">${meta}</span></div>`;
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
      document.getElementById('codeTargetFile').value = relPath;
      const card = document.getElementById('fileViewerCard');
      const nameEl = document.getElementById('fileViewerName');
      const bodyEl = document.getElementById('fileViewerBody');
      nameEl.textContent = relPath;
      bodyEl.textContent = 'Loading...';
      card.style.display = 'block';
      try {
        const res = await fetch('/api/code/file?project=' + encodeURIComponent(proj) + '&path=' + encodeURIComponent(relPath));
        const data = await res.json();
        bodyEl.textContent = data.content || data.error || '';
      } catch (e) {
        bodyEl.textContent = 'Error: ' + e;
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
      if (!proj) return;
      const stEl = document.getElementById('gitStatusList');
      const dfEl = document.getElementById('gitDiffView');
      try {
        const res = await fetch('/api/code/diff?project=' + encodeURIComponent(proj));
        const data = await res.json();
        if (!data.is_git) {
          stEl.textContent = 'Not a git repository.';
          dfEl.textContent = '(No git repo)';
          return;
        }
        stEl.textContent = data.status && data.status.length
          ? 'Modified files: ' + data.status.join(' · ')
          : 'Working tree clean (no modified files).';
        dfEl.innerHTML = renderColorDiff(data.diff);
      } catch (e) {
        stEl.textContent = 'Diff error: ' + e;
      }
    }

    const codeChatHistory = [];
    let lastRenderedJobId = null;
    let activeJobPollTimer = null;

    function clearCodeChat() {
      codeChatHistory.length = 0;
      document.getElementById('codeChatBox').innerHTML =
        '<div class="msg bot"><div class="msg-meta">LocalFoundry Coder</div>Thread cleared. Pick <strong>Discuss</strong> or <strong>Build</strong> and start building.</div>';
    }

    async function renderCompletedJob(job) {
      if (!job || !job.job_id || lastRenderedJobId === job.job_id) return;
      lastRenderedJobId = job.job_id;
      const box = document.getElementById('codeChatBox');
      const data = job.result;
      const bDiv = document.createElement('div');
      bDiv.className = 'msg bot';
      const meta = document.createElement('div');
      meta.className = 'msg-meta';
      const bodyEl = document.createElement('div');

      if (job.error || !data || !data.ok) {
        meta.textContent = 'Error · ' + (job.elapsed_sec || 0) + 's';
        bodyEl.textContent = job.error || (data && data.error) || 'Job failed.';
        bDiv.appendChild(meta);
        bDiv.appendChild(bodyEl);
        box.appendChild(bDiv);
        box.scrollTop = box.scrollHeight;
        return;
      }

      meta.textContent = (data.node || 'mesh') + ' · ' + (data.model || '') + ' · ' + (data.mode || '').toUpperCase() + ' · ' + (job.elapsed_sec || 0) + 's';
      bodyEl.textContent = data.reply || '';
      codeChatHistory.push({ role: 'assistant', content: data.reply || '' });
      bDiv.appendChild(meta);
      bDiv.appendChild(bodyEl);

      const pills = [];
      if (data.created_project && data.project) {
        pills.push(`<span class="badge up" style="margin-right:0.3rem;">Created 📁 ${data.project}</span>`);
      }
      if (data.files_written && data.files_written.length) {
        for (const f of data.files_written) {
          pills.push(`<span class="badge up" style="margin-right:0.3rem;">Wrote ${f}</span>`);
        }
      }
      if (data.test_result && !(data.test_result.output || '').includes('No recognized test runner')) {
        const tOk = data.test_result.ok;
        const rounds = data.fix_rounds ? (' (' + data.fix_rounds + ' auto-fix)') : '';
        pills.push(`<span class="badge ${tOk ? 'up' : 'down'}" style="margin-right:0.3rem;">Tests: ${tOk ? 'PASS' : 'FAIL'}${rounds}</span>`);
      }
      if (pills.length) {
        const badgeRow = document.createElement('div');
        badgeRow.style.marginTop = '0.5rem';
        badgeRow.innerHTML = pills.join('');
        bDiv.appendChild(badgeRow);
        showToast(data.created_project ? ('Created ' + data.project + '!') : ('Updated ' + (data.files_written || []).length + ' file(s)!'));
        if (data.project) {
          currentRelDir = '';
          await loadCodeWorkspace(data.project);
        } else {
          await loadTree(currentRelDir);
          await loadGitDiff();
        }
      }
      box.appendChild(bDiv);
      box.scrollTop = box.scrollHeight;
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
        actBox.textContent = header + '\n' + (job.events || []).join('\n');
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
      const mode = document.getElementById('codeMode').value || 'discuss';
      const target_file = document.getElementById('codeTargetFile').value.trim();
      const promptEl = document.getElementById('codePrompt');
      const prompt = promptEl.value.trim();
      if (!prompt) { showToast('Type a message or build request'); return; }

      const box = document.getElementById('codeChatBox');
      const btn = document.getElementById('codeRunBtn');

      codeChatHistory.push({ role: 'user', content: prompt });
      const uDiv = document.createElement('div');
      uDiv.className = 'msg user';
      uDiv.textContent = (mode === 'build' ? '[BUILD] ' : '[DISCUSS] ') + prompt;
      box.appendChild(uDiv);
      promptEl.value = '';
      box.scrollTop = box.scrollHeight;
      btn.disabled = true;

      try {
        const res = await fetch('/api/code/job', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ project, mode, model, target_file, messages: codeChatHistory })
        });
        const job = await res.json();
        showToast('Agent started on ' + model + ' — watching live progress...');
        await pollCodeJob();
        if (!activeJobPollTimer) activeJobPollTimer = setInterval(pollCodeJob, 2000);
      } catch (e) {
        showToast('Error: ' + e.message);
        btn.disabled = false;
      }
    }

    async function runProjectTests() {
      const project = document.getElementById('codeProject').value;
      if (!project) return;
      const box = document.getElementById('codeChatBox');
      const div = document.createElement('div');
      div.className = 'msg bot';
      div.innerHTML = '<div class="msg-meta">Test Runner</div>Running tests for ' + project + '...';
      box.appendChild(div);
      box.scrollTop = box.scrollHeight;
      try {
        const res = await fetch('/api/code/test', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ project })
        });
        const data = await res.json();
        div.innerHTML = '<div class="msg-meta">Test Runner · ' + (data.ok ? 'PASS' : 'FAIL') + '</div>';
        const pre = document.createElement('div');
        pre.textContent = data.output || '';
        div.appendChild(pre);
        showToast(data.ok ? 'Tests passed!' : 'Tests failed');
        box.scrollTop = box.scrollHeight;
      } catch (e) {
        div.textContent = 'Test error: ' + e;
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
