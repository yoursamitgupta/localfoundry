# Architecture

`LocalFoundry` turns modest hardware (Intel NUCs, mini-PCs, spare laptops, and Apple Silicon Macs) into a single, auto-tuned, mobile-controlled local AI cluster for chat, remote coding, and content automation.

```mermaid
flowchart LR
  Mobile["Mobile PWA (/ui) & Chat Apps\n(Android / iOS via Tailscale)"] --> Mesh
  CLI["CLI / IDE / Daily Pipelines"] --> Mesh
  Mesh["localfoundry serve\n(OpenAI /v1 SSE + 5-Tab PWA + Code Explorer)"]

  Mesh -->|"Priority 1 (heavy)"| Mac["Apple Silicon Mac\n(Metal GPU, 14B / 30B MoE)"]
  Mesh -->|"Priority 2 (medium)"| NUC2["Linux NUC #2\n(Ubuntu 26.04, Tuned Ollama)"]
  Mesh -->|"Priority 3 (fast)"| NUC1["Linux NUC #1\n(Ubuntu 24.04, Coder & 3B-7B)"]

  Mesh -.->|"Auto Usage Tracking"| TM["tokenmeter"]
  Forge["edge-llm-forge probe / tune / bench"] -.->|"Auto-Feedback Loop"| CS["context-slim"]
```

## Core Modules

1. **`probe.py` — Hardware & Ecosystem Profiler:** Detects OS, CPU cores, SIMD ISA (`AVX2`, `AVX-512`, `FMA`, `NEON`, `AMX`), RAM, GPU/iGPU, installed runtimes, and sibling OSS tools.
2. **`tuner.py` — Hardware-Aware Auto-Tuner:** Computes optimal `OLLAMA_FLASH_ATTENTION`, `OLLAMA_KV_CACHE_TYPE`, `num_ctx`, `OLLAMA_NUM_PARALLEL`, `llama-server` flags, and best-fit quantized / MoE / speculative decoding pairs.
3. **`bootstrap.py` — Bare-Metal Linux Bootstrapper:** Generates a reproducible Ubuntu Server 24.04/26.04 script (`zram`, `vm.swappiness=10`, Wi-Fi firmware, Intel Vulkan drivers, disabling `systemd-networkd-wait-online`, Tailscale, tuned Ollama).
4. **`mesh.py` — Multi-Node OpenAI-Compatible Gateway (`serve`):** Aggregates `/v1/models` across all healthy nodes, routes by requested model / tier / priority with automatic failover, translates Ollama NDJSON streams into OpenAI SSE (`stream: true`), and adds CORS headers for mobile and browser clients.
5. **`feedback.py` — Sibling OSS Auto-Feedback Loop:** Exercises local OSS tools (`context-slim`, `tokenmeter`) in real workflows and logs bugs/enhancements into per-project Markdown backlogs.

## Real-World Measured Speedup (Identical Intel Core i5-7260U NUCs)

| Node | Configuration | Prompt Eval | Generation |
| :--- | :--- | :---: | :---: |
| Untuned NUC (Defaults) | `OLLAMA_NUM_PARALLEL=2`, no Flash Attn, no KV quant | `14.04 tok/s` | `6.06 tok/s` |
| Tuned NUC (`edge-llm-forge`) | `OLLAMA_FLASH_ATTENTION=1`, `KV=q8_0`, `PARALLEL=1`, `zram`, `swappiness=10` | **`25.62 tok/s` (+82%)** | **`7.18 tok/s` (+18.5%)** |
