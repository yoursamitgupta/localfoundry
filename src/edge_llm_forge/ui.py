"""Mobile-first zero-dependency Web Control Dashboard served at /ui."""

from __future__ import annotations

MOBILE_UI_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <meta name="theme-color" content="#0b1020" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <title>edge-llm-forge · Mobile Control</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #0b1020;
      --card: #131b31;
      --border: #223055;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --accent: #3b82f6;
      --ok: #22c55e;
      --down: #ef4444;
      --warn: #f59e0b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg); color: var(--text); line-height: 1.5;
      padding: 1rem 0.9rem 4rem;
    }
    .wrap { max-width: 720px; margin: 0 auto; }
    header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
    h1 { font-size: 1.25rem; margin: 0; letter-spacing: -0.02em; }
    .sub { color: var(--muted); font-size: 0.82rem; }
    .card {
      background: var(--card); border: 1px solid var(--border);
      border-radius: 14px; padding: 1rem; margin-bottom: 0.9rem;
    }
    .card h2 { font-size: 0.98rem; margin: 0 0 0.7rem; display: flex; justify-content: space-between; align-items: center; }
    .node {
      display: flex; justify-content: space-between; align-items: flex-start; gap: 0.6rem;
      padding: 0.65rem 0; border-top: 1px solid rgba(255,255,255,0.06);
    }
    .node:first-of-type { border-top: none; padding-top: 0; }
    .badge {
      font-size: 0.72rem; font-weight: 700; padding: 0.18rem 0.55rem; border-radius: 999px;
      text-transform: uppercase; letter-spacing: 0.04em; white-space: nowrap;
    }
    .up { background: rgba(34,197,94,0.16); color: #4ade80; }
    .down { background: rgba(239,68,68,0.16); color: #f87171; }
    .running { background: rgba(245,158,11,0.18); color: #fbbf24; }
    .pill {
      display: inline-block; background: #1e293b; color: #93c5fd; font-size: 0.75rem;
      padding: 0.12rem 0.48rem; border-radius: 6px; margin: 0.2rem 0.25rem 0 0;
    }
    .row { display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: center; }
    button, select, input, textarea {
      font: inherit; color: var(--text); background: #0f172a;
      border: 1px solid var(--border); border-radius: 10px; padding: 0.6rem 0.85rem;
    }
    button {
      background: var(--accent); border: none; font-weight: 600; cursor: pointer;
      min-height: 44px; touch-action: manipulation;
    }
    button.secondary { background: #1e293b; color: var(--text); }
    button:disabled { opacity: 0.55; cursor: not-allowed; }
    textarea { width: 100%; min-height: 76px; resize: vertical; }
    pre {
      background: #090e1a; border: 1px solid var(--border); border-radius: 10px;
      padding: 0.75rem; overflow-x: auto; white-space: pre-wrap; font-size: 0.82rem;
      max-height: 260px; margin: 0.6rem 0 0;
    }
    .draft-item { border-top: 1px solid rgba(255,255,255,0.07); padding: 0.75rem 0; }
    .draft-item:first-of-type { border-top: none; padding-top: 0; }
    .draft-title { font-weight: 600; font-size: 0.94rem; margin-bottom: 0.25rem; }
    .toast {
      position: fixed; bottom: 1rem; left: 50%; transform: translateX(-50%);
      background: #1e293b; border: 1px solid var(--accent); padding: 0.55rem 1rem;
      border-radius: 999px; font-size: 0.85rem; display: none; z-index: 99;
    }
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>edge-llm-forge</h1>
        <div class="sub">Mobile AI Cluster &amp; Blog Pipeline Control</div>
      </div>
      <button class="secondary" onclick="refreshAll()">Refresh</button>
    </header>

    <section class="card">
      <h2>Fleet Nodes <span id="fleetSummary" class="sub">Checking...</span></h2>
      <div id="nodesList" class="sub">Loading fleet status...</div>
    </section>

    <section class="card">
      <h2>Daily Content Pipeline <span id="pipeBadge" class="badge up">Idle</span></h2>
      <div class="row">
        <select id="pipeCategory" aria-label="Content Category">
          <option value="">Auto Rotation</option>
          <option value="oss">OSS Spotlight</option>
          <option value="tech">Tech Deep Dive</option>
          <option value="leadership">Leadership</option>
        </select>
        <button id="runBtn" onclick="triggerPipeline()">Generate Draft Now</button>
      </div>
      <div id="pipeDetail" class="sub" style="margin-top:0.55rem;">Ready to generate Blog + LinkedIn + X drafts.</div>
    </section>

    <section class="card">
      <h2>Quick Local Chat Test</h2>
      <div class="row" style="margin-bottom:0.5rem;">
        <select id="chatModel" style="flex:1;"></select>
        <button id="chatBtn" onclick="sendChat()">Send</button>
      </div>
      <textarea id="chatPrompt" placeholder="Ask any model across your NUCs + Mac..."></textarea>
      <pre id="chatOut" style="display:none;"></pre>
    </section>

    <section class="card">
      <h2>Recent Generated Drafts</h2>
      <div id="draftsList" class="sub">Loading drafts...</div>
    </section>
  </div>

  <div id="toast" class="toast"></div>

  <script>
    function showToast(msg) {
      const t = document.getElementById('toast');
      t.textContent = msg;
      t.style.display = 'block';
      setTimeout(() => { t.style.display = 'none'; }, 2200);
    }

    async function copyText(text, label) {
      try {
        await navigator.clipboard.writeText(text);
        showToast('Copied ' + label);
      } catch {
        showToast('Clipboard blocked — open draft to copy');
      }
    }

    async function loadFleet() {
      const list = document.getElementById('nodesList');
      const sel = document.getElementById('chatModel');
      try {
        const res = await fetch('/health');
        const data = await res.json();
        const nodes = data.nodes || [];
        const upCount = nodes.filter(n => n.healthy).length;
        document.getElementById('fleetSummary').textContent = `${upCount}/${nodes.length} online`;

        list.innerHTML = nodes.map(n => `
          <div class="node">
            <div>
              <strong>${n.name}</strong> <span class="sub">[${n.tier} · p${n.priority}]</span>
              <div class="sub">${n.base_url} · ${n.latency_ms}ms</div>
              <div>${(n.models || []).map(m => `<span class="pill">${m}</span>`).join('') || '<span class="sub">No models</span>'}</div>
            </div>
            <span class="badge ${n.healthy ? 'up' : 'down'}">${n.healthy ? 'UP' : 'DOWN'}</span>
          </div>
        `).join('');

        const prev = sel.value;
        const models = [...new Set(nodes.filter(n => n.healthy).flatMap(n => n.models || []))];
        sel.innerHTML = models.length
          ? models.map(m => `<option value="${m}">${m}</option>`).join('')
          : '<option value="auto">auto</option>';
        if (prev && models.includes(prev)) sel.value = prev;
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
          detail.textContent = `Running since ${st.started_at || ''}...`;
        } else {
          badge.className = 'badge up';
          badge.textContent = st.last_exit_code === 0 ? 'Idle (OK)' : (st.last_exit_code === null ? 'Idle' : 'Last Failed');
          btn.disabled = false;
          detail.textContent = st.last_message || 'Ready to generate Blog + LinkedIn + X drafts.';
        }
      } catch {}
    }

    async function triggerPipeline() {
      const cat = document.getElementById('pipeCategory').value;
      const btn = document.getElementById('runBtn');
      btn.disabled = true;
      try {
        const res = await fetch('/api/pipeline/run', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ category: cat || null })
        });
        const data = await res.json();
        showToast(data.message || 'Pipeline started');
        await loadPipelineStatus();
      } catch (e) {
        showToast('Error: ' + e);
        btn.disabled = false;
      }
    }

    async function loadDrafts() {
      const box = document.getElementById('draftsList');
      try {
        const res = await fetch('/api/drafts');
        const data = await res.json();
        const items = data.drafts || [];
        if (!items.length) {
          box.textContent = 'No drafts found yet on this node.';
          return;
        }
        window.__drafts = items;
        box.innerHTML = items.map((d, i) => `
          <div class="draft-item">
            <div class="draft-title">${d.title || d.slug}</div>
            <div class="sub">${d.category || ''} · ${d.model_used || ''} · ${d.slug}</div>
            <div class="row" style="margin-top:0.5rem;">
              <button class="secondary" onclick="copyText(window.__drafts[${i}].linkedin || '', 'LinkedIn post')">Copy LinkedIn</button>
              <button class="secondary" onclick="copyText(window.__drafts[${i}].x || '', 'X post')">Copy X</button>
              <button class="secondary" onclick="copyText(window.__drafts[${i}].markdown || '', 'Markdown')">Copy Blog MD</button>
            </div>
          </div>
        `).join('');
      } catch (e) {
        box.textContent = 'Could not load drafts: ' + e;
      }
    }

    async function sendChat() {
      const prompt = document.getElementById('chatPrompt').value.trim();
      if (!prompt) return;
      const model = document.getElementById('chatModel').value || 'auto';
      const out = document.getElementById('chatOut');
      const btn = document.getElementById('chatBtn');
      out.style.display = 'block';
      out.textContent = 'Streaming from mesh...\n';
      btn.disabled = true;
      try {
        const res = await fetch('/v1/chat/completions', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ model, stream: true, messages: [{ role: 'user', content: prompt }] })
        });
        const node = res.headers.get('x-forge-node') || 'mesh';
        out.textContent = `[${node} · ${model}]\n`;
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
              const tok = obj.choices?.[0]?.delta?.content || '';
              if (tok) out.textContent += tok;
            } catch {}
          }
        }
      } catch (e) {
        out.textContent += '\nError: ' + e;
      } finally {
        btn.disabled = false;
      }
    }

    function refreshAll() {
      loadFleet();
      loadPipelineStatus();
      loadDrafts();
    }

    refreshAll();
    setInterval(loadPipelineStatus, 10000);
  </script>
</body>
</html>
"""
