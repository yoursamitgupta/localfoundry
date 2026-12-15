# LocalFoundry 🏭

**Private, Mobile-Controlled Local AI Cluster with Virtual Context Engine, Smart Intent Routing, Parallel Multi-Node Map-Reduce & Gemini-Style Remote Coding Studio** · **MIT License** · **Zero-Egress**

[![CI](https://github.com/yoursamitgupta/localfoundry/actions/workflows/ci.yml/badge.svg)](https://github.com/yoursamitgupta/localfoundry/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-green.svg)](pyproject.toml)

Turn spare Intel NUCs, mini-PCs, and Apple Silicon Macs into a **fast, auto-tuned, 24/7 local AI cloud** — exposing a single OpenAI-compatible SSE gateway (`/v1`) and a built-in **5-tab Gemini-style Mobile PWA (`/ui`)** over Tailscale at **\$0 cloud API cost**.

---

## Real Measured Benchmarks (Identical Intel Core i5-7260U NUCs)

| Configuration (Intel i5-7260U, 2P/4L, 14–15 GB RAM) | Prompt Eval | Generation | Notes |
| :--- | :---: | :---: | :--- |
| Untuned Ollama Defaults (`PARALLEL=2`, FP16 KV, no Flash Attn) | `14.04 tok/s` | `6.06 tok/s` | Baseline |
| Vulkan iGPU (`OLLAMA_IGPU_ENABLE=1`, Kaby Lake Iris Plus 640) | `14.29 tok/s` | `6.14 tok/s` | Slower prefill (-44%); older Mesa resets on Ubuntu 24.04 |
| **LocalFoundry Tuned AVX2 CPU** (`Flash Attn + q8_0 KV + PARALLEL=1 + zram + swappiness=10`) | **`25.62 tok/s` (+82%)** | **`7.18 tok/s` (+18.5%)** | **Best throughput & 100% stability (0 MB swap)** |

---

## Key Features (v0.3.0)

### 1. Virtual Context Engine (`vce.py`) — Fast CPU Prefill Under Tight RAM
- **Token Budget Arbiter (`<= 6,144` input tokens):** Prevents quadratic CPU prefill stalls and OOM/swap when IDEs or long threads send huge contexts.
- **Middle-Tier Code Folding:** Automatically folds fenced Python, JS/TS, Rust, and Go code blocks in older turns down to signatures/classes/docstrings while preserving active code and error tracebacks intact.
- **Attention-Sink + Sliding Window Pinning:** Always pins the System Prompt + Initial Goal + latest 6 turns at full fidelity.
- **Async Shadow Memory Worker:** When conversations cross 75% of budget, distills evicted middle turns out-of-band on a fast `1.5B` model (`qwen2.5:1.5b`) into a **System Context Ledger** injected beneath the system prompt — zero foreground lag.
- **Live Telemetry Headers:** Emits `x-forge-vce-raw-tokens`, `x-forge-vce-final-tokens`, and `x-forge-vce-saved-tokens` on every `/v1/chat/completions` call.

### 2. Smart Intent Auto-Router & Parallel Multi-Node Map-Reduce (`distributor.py`)
- **`✨ Auto (Smart Route)` (`model: "auto"`):** Classifies each prompt in `<0.1ms` (`code` / `reasoning` / `fast`) and routes to the best healthy machine + model (e.g., code → NUC #1 `qwen2.5-coder:7b`, reasoning → Apple Silicon Mac / `qwen3:4b`, quick chat → lowest-latency NUC #2 `qwen2.5:3b`).
- **`⚡ Parallel (Combine All NUCs)` (`POST /api/mesh/distribute`):** Splits complex prompts into complementary tracks (e.g., *Implementation Architect* + *Edge-Cases, Security & Test Reviewer*), runs **multiple NUCs simultaneously**, and merges their outputs with per-node timing.
- **Dynamic Per-Workload `num_ctx` & Anti-Loop Tuning:** Right-sizes `num_ctx` automatically (`4096` for snappy chat → `8192` for coding/builds → `16384` only for large reviews) with `repeat_penalty: 1.15` to prevent repetition loops on quantized 3B–7B models.

### 3. Hardware Profiler, Auto-Tuner & Ubuntu NUC Bootstrapper (`probe`, `tune`, `bench`, `bootstrap`)
- Auto-detects CPU ISA (`AVX2`, `AVX-512`, `NEON`, `AMX`), RAM, GPU/iGPU, and sibling OSS tools.
- Outputs tuned Ollama (`OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`, `OLLAMA_NUM_PARALLEL=1`) & `llama-server` flags (including MoE & speculative decoding pairs).
- Generates a reproducible **Ubuntu Server 24.04 / 26.04 LTS** bootstrap script (`zram`, `vm.swappiness=10`, Wi-Fi firmware, disables 2-min `systemd-networkd-wait-online` hang, Tailscale, tuned Ollama).

### 4. Gemini-Style 5-Tab Mobile PWA (`/ui`) & SQLite Cross-Device History (`history.py`)
Open `http://<NUC_TAILSCALE_IP>:8090/ui` in Chrome/Safari and tap **Add to Home Screen**:
- **⚡ Fleet:** Parallel health checks, latency, and clickable model pills across all nodes.
- **💬 Chat:** Gemini-style streaming chat with `✨ Auto (Smart Route)`, `⚡ Parallel (Combine All NUCs)`, VCE token-savings badge, and persistent SQLite thread history synced across phone & laptop.
- **💻 Code Studio:** Zero-setup **Discuss & Build** chat (`🛠️ Build` / `💬 Discuss`), automatic project naming & scaffolding in `~/projects`, collapsible **📂 Files** folder explorer + inline code viewer + **Attach to Chat**, collapsible **± Diff** colorized `git diff` viewer, **Auto-Test & Self-Fix Loop**, and per-project SQLite conversation history.
- **⚙️ Pipelines:** Generate blog + social drafts from **any custom topic**, **any public GitHub repo URL** (live README fetch — no local clones), or a daily rotation queue.
- **🚀 Publish:** One-tap **Post to X**, **Copy & Open LinkedIn**, **Copy Markdown**, and direct **Dev.to / Hashnode Draft** push.

### 5. Sibling-OSS Auto-Feedback Loop (`feedback.py`)
Dogfoods companion OSS tools ([`context-slim`](https://github.com/yoursamitgupta/context-slim), [`tokenmeter`](https://github.com/yoursamitgupta/tokenmeter), [`llm-smart-route`](https://github.com/yoursamitgupta/llm-smart-route)) and logs real-world bugs/gaps into per-project git enhancement backlogs.

---

## 60-Second Quickstart

```bash
git clone https://github.com/yoursamitgupta/localfoundry.git
cd localfoundry
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 1. Inspect hardware & sibling OSS tools
localfoundry probe

# 2. Compute optimal tuning plan (local machine or target NUC)
localfoundry tune
localfoundry tune --target nuc-16gb

# 3. Generate Ubuntu Server 24.04/26.04 bootstrap script for a NUC
localfoundry bootstrap --ram-gb 16 --cores 4 --output generated/bootstrap-nuc.sh

# 4. Benchmark any local or Tailscale Ollama node
localfoundry bench --url http://100.64.0.10:11434

# 5. Start the OpenAI SSE gateway + VCE + 5-tab Mobile PWA (/ui)
localfoundry serve --nodes-config config/nodes.yaml
```

---

## Connect Your Mobile Phone or IDE

1. Turn **Tailscale ON** on your phone/laptop (same Tailnet as your NUC).
2. **Built-in Mobile Studio:** Open `http://<NUC_TAILSCALE_IP>:8090/ui` → **Add to Home Screen**.
3. **External Chat Apps / IDEs (ChatterUI, Open WebUI, PocketPal, Continue, Cline, Cursor, Aider):**
   - **Provider:** `OpenAI` / `OpenAI-compatible`
   - **Base URL:** `http://<NUC_TAILSCALE_IP>:8090/v1`
   - **API Key:** `local-forge` *(any non-empty string)*
   - **Model:** `auto` *(or any specific model on your fleet)*

---

## Documentation & Trust
- [ARCHITECTURE.md](./ARCHITECTURE.md) — System topology, Virtual Context Engine flow & measured benchmarks
- [SECURITY.md](./SECURITY.md) — Zero-Egress Guarantee & Tailscale security guidance
- [CONTRIBUTING.md](./CONTRIBUTING.md) — PR workflow & DCO
- [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md) — Community standards
- [LICENSE](./LICENSE) — MIT License
