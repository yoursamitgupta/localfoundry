# LocalFoundry 🏭

**Private, Mobile-Controlled Local AI Cluster for Chat, Remote Coding & Automation** · **MIT License** · **Zero-Egress**

[![CI](https://github.com/yoursamitgupta/localfoundry/actions/workflows/ci.yml/badge.svg)](https://github.com/yoursamitgupta/localfoundry/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-green.svg)](pyproject.toml)

Turn spare Intel NUCs, mini-PCs, and Apple Silicon Macs into a **fast, auto-tuned, 24/7 local AI workbench** — with one OpenAI-compatible SSE gateway and a built-in **5-tab Mobile PWA** so you can chat, browse code, inspect live `git diff`, run tests, and generate/publish content right from your phone over Tailscale at **\$0 cloud API cost**.

---

## Real Measured Speedup (Identical Intel Core i5-7260U NUCs)

| Node | Configuration | Prompt Eval | Generation |
| :--- | :--- | :---: | :---: |
| Untuned NUC (Defaults) | `OLLAMA_NUM_PARALLEL=2`, no Flash Attn, no KV quant | `14.04 tok/s` | `6.06 tok/s` |
| **LocalFoundry Tuned NUC** | `OLLAMA_FLASH_ATTENTION=1`, `KV=q8_0`, `PARALLEL=1`, `zram`, `swappiness=10` | **`25.62 tok/s` (+82%)** | **`7.18 tok/s` (+18.5%)** |

---

## What LocalFoundry Gives You

### 1. Hardware Profiler, Auto-Tuner & Benchmark (`probe`, `tune`, `bench`)
- Detects CPU cores, SIMD ISA (`AVX2`, `AVX-512`, `NEON`, `AMX`), RAM, GPU/iGPU, and installed runtimes.
- Outputs optimal Ollama (`OLLAMA_FLASH_ATTENTION`, `OLLAMA_KV_CACHE_TYPE`, `OLLAMA_NUM_PARALLEL`) and `llama-server` flags, plus hardware-matched **quantized, MoE, and speculative decoding** model picks.
- Benchmarks any local or Tailscale Ollama node and logs token volume to [`tokenmeter`](https://github.com/yoursamitgupta/tokenmeter).

### 2. One-Shot Ubuntu Server NUC Bootstrapper (`bootstrap`)
Generates a reproducible setup script for **Ubuntu Server 24.04 / 26.04 LTS** mini-PCs:
- `zstd` `zram` compressed swap + `vm.swappiness=10`
- Intel Wi-Fi firmware (`linux-firmware`) + NetworkManager + Intel Vulkan drivers
- Disables the 2-minute `systemd-networkd-wait-online` boot hang
- Installs Tailscale + tuned Ollama `systemd` overrides and pulls matched models

### 3. Multi-Node OpenAI-Compatible SSE Gateway (`serve`)
Exposes one unified endpoint (`/v1/models`, `/v1/chat/completions`, `/health`) across your entire home fleet:
- **Model-aware routing & automatic failover:** Priority 1 Apple Silicon Mac (when awake) → NUC #1 & NUC #2 (24/7).
- **Live SSE token streaming (`stream: true`)** + CORS for mobile chat apps (**ChatterUI**, **Open WebUI**, **PocketPal**, **Maid**, **Enchanted**) and IDEs.

### 4. Built-In 5-Tab Mobile PWA (`/ui`)
Open `http://<NUC_TAILSCALE_IP>:8090/ui` in Chrome/Safari on your phone and tap **Add to Home Screen**:
- **⚡ Fleet:** Live parallel health checks, latency, and clickable model pills across every node.
- **💬 Chat:** Multi-turn streaming mobile chat across all models in your cluster.
- **💻 Code:** Path-safe folder structure explorer, code viewer, AI coding agent runner (uses `aider` if installed or built-in mesh agent), colorized live **`git diff`**, and one-tap **Run Tests** (`pytest` / `npm test` / `cargo test`).
- **⚙️ Pipelines:** Generate blog + social drafts from **any custom topic**, **any public GitHub repo URL** (fetches README live — no local clones needed), or a daily rotation queue.
- **🚀 Publish:** One-tap **Post to X**, **Copy & Open LinkedIn**, **Copy Markdown**, and direct **Dev.to / Hashnode Draft** push.

### 5. Sibling-OSS Auto-Feedback Loop (`test-siblings`, `feedback-sync`)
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

# 5. Start the unified OpenAI gateway + 5-tab Mobile PWA (/ui)
localfoundry serve --nodes-config config/nodes.yaml
```

---

## Use From Your Mobile Phone (Android & iOS)

1. Turn **Tailscale ON** on your phone (same Tailnet as your NUC/Mac).
2. **Option A — Built-in Mobile App:** Open `http://<NUC_TAILSCALE_IP>:8090/ui` → **Add to Home Screen**.
3. **Option B — External Chat App (ChatterUI / Open WebUI / PocketPal):**
   - **Provider:** `OpenAI` / `OpenAI-compatible`
   - **Base URL:** `http://<NUC_TAILSCALE_IP>:8090/v1`
   - **API Key:** `local-forge` *(any non-empty string)*
   - **Streaming:** Enabled

---

## Documentation & Trust
- [ARCHITECTURE.md](./ARCHITECTURE.md) — Cluster topology diagram, modules & measured benchmarks
- [SECURITY.md](./SECURITY.md) — Zero-Egress Guarantee & Tailscale security guidance
- [CONTRIBUTING.md](./CONTRIBUTING.md) — PR workflow & DCO
- [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md) — Community standards
- [LICENSE](./LICENSE) — MIT License
