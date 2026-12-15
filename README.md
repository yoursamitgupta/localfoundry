# LocalFoundry 🏭

> **Your dusty Intel NUCs aren't e-waste — they're a \$0/month private AI cloud waiting to be tuned.**

**Auto-Tuning Local AI Cluster · Virtual Context Engine · Smart Intent Router · Parallel Multi-Node Map-Reduce · Gemini-Style 5-Tab Mobile Studio**

[![CI](https://github.com/yoursamitgupta/localfoundry/actions/workflows/ci.yml/badge.svg)](https://github.com/yoursamitgupta/localfoundry/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-green.svg)](pyproject.toml)
[![Zero-Egress](https://img.shields.io/badge/Privacy-100%25%20Zero--Egress-emerald.svg)](SECURITY.md)

---

## The Real Problem (Sound Familiar?)

Every developer tries local LLMs the same way:
1. Pull a model on a spare mini-PC or laptop.
2. Run `ollama run` with default settings.
3. Watch it wheeze at `2.8 tok/s` while the OS frantically swaps 8 GB of FP16 KV cache to disk and the fan sounds like a Boeing 737 preparing for takeoff.
4. Close the terminal and go back to paying \$200/month in cloud API bills.

**The model wasn't the problem. The unoptimized defaults, giant raw IDE prompts, and single-machine bottleneck were.**

**LocalFoundry** fixes all three — turning spare Intel NUCs, mini-PCs, and Apple Silicon Macs into a single, tuned, 24/7 OpenAI-compatible AI cluster you can chat with, code on, and automate **straight from your phone over Tailscale**.

---

## Receipts First: Real Measured Benchmarks (Identical Intel i5-7260U NUCs)

No synthetic marketing slides — measured side-by-side on two identical 15W dual-core Intel Core i5-7260U NUCs (14–15 GB RAM):

| Setup on Identical Intel i5-7260U Hardware | Prompt Eval | Generation | Verdict |
| :--- | :---: | :---: | :--- |
| Untuned Ollama Defaults (`PARALLEL=2`, FP16 KV, no Flash Attn) | `14.04 tok/s` | `6.06 tok/s` | Slow & thrashing |
| Intel Kaby Lake Vulkan iGPU (`OLLAMA_IGPU_ENABLE=1`) | `14.29 tok/s` | `6.14 tok/s` | Tested it; slower prefill (-44%) & Mesa resets on 24.04 |
| **LocalFoundry Tuned AVX2 CPU** (`Flash Attn + q8_0 KV + PARALLEL=1 + zram + swappiness=10`) | **`25.62 tok/s` (+82%)** | **`7.18 tok/s` (+18.5%)** | **Fastest throughput · 0 MB swap · rock-solid 24/7** |

*(Yes, we actually benchmarked Vulkan iGPU on 7th-gen Kaby Lake and reverted it because AVX2 CPU won by 82%. Measure, don't guess.)*

---

## What LocalFoundry Actually Solves (v0.3.0)

### 1. Virtual Context Engine (`vce.py`) — *Give IDEs 64K Context Without Melting Your CPU*
- **Token Budget Arbiter (`<= 6,144` input tokens):** Stops Cursor/Continue/long chats from triggering 60-second quadratic CPU prefill stalls or OOM kills.
- **Middle-Tier Code Folding:** Automatically folds fenced Python, JS/TS, Rust, and Go blocks in older turns down to signatures & docstrings — while keeping your active code and error tracebacks 100% untouched.
- **Attention-Sink + Sliding Window Pinning:** Pins your System Prompt, Initial Goal, and last 6 turns at full fidelity.
- **Async `1.5B` Shadow Memory Worker:** When history crosses 75% of budget, a background thread asks a nimble `1.5B` model to distill evicted turns into a **System Context Ledger** — zero foreground wait.
- **Proof in Headers:** Every response returns `x-forge-vce-saved-tokens` (and shows `VCE -N tok` right in `/ui`).

### 2. Smart Intent Router & Parallel Multi-Node Map-Reduce (`distributor.py`)
- **`✨ Auto (Smart Route)` (`model: "auto"`):** Classifies each prompt in `<0.1ms` (`code` / `reasoning` / `fast`) and sends it to the best online machine — coding to your `7B` coder NUC, heavy reasoning to your Apple Silicon Mac (when awake), quick chat to your lowest-latency `3B` NUC.
- **`⚡ Parallel (Combine All NUCs)` (`POST /api/mesh/distribute`):** Why let NUC #2 nap while NUC #1 thinks? Fans out complex prompts into complementary tracks (*Implementation Architect* + *Edge-Cases, Security & Test Reviewer*) **simultaneously across both NUCs** and merges the answers with per-node timing.
- **Dynamic Per-Workload `num_ctx` & Anti-Loop Guard:** Automatically picks `4096` for snappy chat, `8192` for multi-file coding, and `16384` only when large logs/files demand it — with `repeat_penalty: 1.15` so quantized models never get stuck repeating themselves.

### 3. Hardware Profiler, Auto-Tuner & One-Shot NUC Bootstrapper
- `localfoundry probe` — inspects CPU ISA (`AVX2`, `AVX-512`, `NEON`, `AMX`), RAM, GPU/iGPU, and companion OSS tools.
- `localfoundry tune` — outputs optimal Ollama & `llama-server` flags (plus MoE & speculative decoding draft+target pairs).
- `localfoundry bootstrap` — turns a wiped Windows NUC running fresh **Ubuntu Server 24.04 / 26.04 LTS** into a tuned AI node (`zram`, `vm.swappiness=10`, Intel Wi-Fi firmware, kills the annoying 2-min `systemd-networkd-wait-online` boot hang, Tailscale, tuned Ollama).

### 4. Gemini-Style 5-Tab Mobile PWA (`/ui`) + Cross-Device SQLite History
Open `http://<NUC_TAILSCALE_IP>:8090/ui` in Chrome/Safari → **Add to Home Screen** (zero app store, zero cloud):
- **⚡ Fleet:** Live parallel health checks, latency, and tap-to-chat model pills.
- **💬 Chat:** Streaming mobile chat with `✨ Auto (Smart Route)`, `⚡ Parallel (All NUCs)`, and SQLite thread history synced between your phone and laptop.
- **💻 Code Studio:** Zero-setup **Discuss & Build** chat (`🛠️ Build` / `💬 Discuss`), auto-creates git projects in `~/projects`, collapsible **📂 Files** explorer + inline code viewer + **Attach to Chat**, collapsible **± Diff** colorized `git diff`, **Auto-Test & Self-Fix Loop**, and per-project SQLite history.
- **⚙️ Pipelines & 🚀 Publish:** Generate technical/OSS blog + LinkedIn/X drafts from any custom topic or public GitHub URL (live README fetch — zero local clones) and share to X, LinkedIn, Dev.to, or Hashnode in one tap.

---

## 60-Second Quickstart

```bash
git clone https://github.com/yoursamitgupta/localfoundry.git
cd localfoundry
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 1. See what your hardware can actually run
localfoundry probe && localfoundry tune

# 2. Generate a fresh Ubuntu 24.04/26.04 NUC bootstrap script
localfoundry bootstrap --ram-gb 16 --cores 4 --output generated/bootstrap-nuc.sh

# 3. Benchmark any local or Tailscale Ollama node (real tok/s)
localfoundry bench --url http://100.64.0.10:11434

# 4. Launch the OpenAI SSE Gateway + VCE + 5-Tab Mobile PWA (/ui)
localfoundry serve --nodes-config config/nodes.yaml
```

---

## Point Any Mobile App or IDE at Your Cluster

- **Built-in Mobile Studio:** `http://<NUC_TAILSCALE_IP>:8090/ui` *(tap **Add to Home Screen**)*
- **Cursor / Continue / Cline / Aider / ChatterUI / Open WebUI:**
  - **Base URL:** `http://<NUC_TAILSCALE_IP>:8090/v1`
  - **API Key:** `local-forge` *(any non-empty string)*
  - **Model:** `auto` *(or pick any model across your fleet)*

---

## Companion Open-Source Stack
LocalFoundry includes an automated **sibling-OSS feedback loop** (`test-siblings` / `feedback-sync`) that dogfoods and logs improvements for:
- [`context-slim`](https://github.com/yoursamitgupta/context-slim) — Zero-dep AST context minifier for JS/TS/Python/Rust (-80% tokens)
- [`tokenmeter`](https://github.com/yoursamitgupta/tokenmeter) — Local-first LLM token & cost HUD
- [`llm-smart-route`](https://github.com/yoursamitgupta/llm-smart-route) — Sub-2ms local trigram semantic cache & router

## Documentation & Trust
- [ARCHITECTURE.md](./ARCHITECTURE.md) — Mermaid cluster diagram, Virtual Context Engine & benchmarks
- [SECURITY.md](./SECURITY.md) — Zero-Egress Guarantee & Tailscale security guidance
- [CONTRIBUTING.md](./CONTRIBUTING.md) · [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md) · [LICENSE](./LICENSE) (MIT)
