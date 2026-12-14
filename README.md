# edge-llm-forge

**Hardware-Aware Local LLM Auto-Tuner, Linux NUC Bootstrapper, Multi-Node OpenAI Mesh Gateway & OSS Auto-Feedback Loop** · **MIT License** · **Zero-Egress**

Turn spare Intel NUCs, mini-PCs, and Apple Silicon Macs into a fast, private, zero-cloud-bill local AI cluster — usable from your **mobile chat app**, IDE, CLI, and automated workflows.

---

## Measured Speedup (Identical Intel Core i5-7260U NUCs)

| Node | Configuration | Prompt Eval | Generation |
| :--- | :--- | :---: | :---: |
| Untuned NUC (Defaults) | `OLLAMA_NUM_PARALLEL=2`, no Flash Attn, no KV quant | `14.04 tok/s` | `6.06 tok/s` |
| Tuned NUC (`edge-llm-forge`) | `OLLAMA_FLASH_ATTENTION=1`, `KV=q8_0`, `PARALLEL=1`, `zram`, `swappiness=10` | **`25.62 tok/s` (+82%)** | **`7.18 tok/s` (+18.5%)** |

---

## Core Modules

1. **`probe` + `tune` + `bench`** — Inspects CPU ISA (`AVX2`, `AVX-512`, `NEON`, `AMX`), RAM, GPU/iGPU, and sibling OSS repos → outputs tuned Ollama & `llama-server` flags, hardware-matched quantized / MoE / speculative-decoding model picks, and runs live `tok/s` benchmarks.
2. **`bootstrap`** — Generates a reproducible **Ubuntu Server 24.04 / 26.04 LTS** setup script (`zram`, `vm.swappiness=10`, Wi-Fi firmware, Intel Vulkan drivers, disables 2-min `systemd-networkd-wait-online` hang, Tailscale, tuned Ollama).
3. **`serve` (Multi-Node Mesh Gateway)** — Exposes one OpenAI-compatible endpoint (`/v1/models`, `/v1/chat/completions`, `/health`) with **SSE token streaming (`stream: true`)**, **model-aware routing**, **CORS**, and automatic failover across your Mac + Linux NUCs.
4. **`test-siblings` & `feedback-sync`** — Exercises sibling OSS tools (`context-slim`, `tokenmeter`, `llm-smart-route`) in real runs and logs bugs/enhancements into per-project git backlogs.

---

## Quick Start

```bash
git clone https://github.com/yoursamitgupta/edge-llm-forge.git
cd edge-llm-forge
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 1. Inspect hardware & detected sibling OSS repos
edge-llm-forge probe

# 2. Compute optimal tuning flags & model recommendations
edge-llm-forge tune
edge-llm-forge tune --target nuc-16gb

# 3. Generate Ubuntu Server 24.04/26.04 bootstrap script for a NUC
edge-llm-forge bootstrap --ram-gb 16 --cores 4 --output generated/bootstrap-nuc.sh

# 4. Benchmark any local or Tailscale Ollama endpoint
edge-llm-forge bench --url http://100.64.0.10:11434

# 5. Start the unified multi-node OpenAI-compatible gateway
edge-llm-forge serve --nodes-config config/nodes.yaml
```

---

## Use All Your Local Models From Your Mobile Phone (Android & iOS)

Run `edge-llm-forge serve` as a 24/7 `systemd` service on one always-on NUC (`deploy/setup-mesh-nuc2.sh`), then connect any OpenAI-compatible mobile chat app over **Tailscale** (works on 5G or Wi-Fi anywhere, 100% private, \$0 API cost):

1. Install **Tailscale** on your phone and sign into the same Tailnet as your NUCs/Mac.
2. Open your mobile chat app (**ChatterUI**, **Open WebUI**, **PocketPal**, **Maid**, **Enchanted**, **AnythingLLM**, or any OpenAI-compatible client).
3. Add a custom OpenAI-compatible provider:
   - **Base URL:** `http://<NUC_TAILSCALE_IP>:8090/v1`
   - **API Key:** `local-forge` *(any non-empty string)*
   - **Streaming:** Enabled (`stream: true`)
4. Refresh the model list — every model across **NUC #1, NUC #2, and your Mac (whenever awake)** appears in one dropdown, and each chat message automatically routes to the node hosting the selected model.

### Built-In Mobile Control Dashboard (`/ui`)
Open **`http://<NUC_TAILSCALE_IP>:8090/ui`** in Chrome/Safari on your phone (and tap **Add to Home Screen**) to:
- View live UP/DOWN status, latency, and models across all cluster nodes
- Trigger your daily content pipeline with one tap (Auto / OSS / Tech / Leadership)
- Read & one-tap copy generated Blog Markdown, LinkedIn posts, and X threads
- Stream test prompts directly against any model in your fleet

---

## Documentation & Trust
- [ARCHITECTURE.md](./ARCHITECTURE.md) — Mesh flow diagram, modules & measured benchmarks
- [SECURITY.md](./SECURITY.md) — Zero-Egress Guarantee & Tailscale security guidance
- [CONTRIBUTING.md](./CONTRIBUTING.md) — PR workflow & DCO
- [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md) — Community standards
- [LICENSE](./LICENSE) — MIT License
