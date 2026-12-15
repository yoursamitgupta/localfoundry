# Architecture

`LocalFoundry` turns modest hardware (Intel NUCs, mini-PCs, spare laptops, and Apple Silicon Macs) into a single, auto-tuned, mobile-controlled local AI cluster with a built-in **Virtual Context Engine (VCE)**, **Smart Intent Auto-Router**, **Parallel Multi-Node Map-Reduce**, and **SQLite Cross-Device History**.

```mermaid
flowchart LR
  Mobile["Mobile PWA (/ui) & Chat Apps\n(Android / iOS via Tailscale)"] --> Gateway
  IDE["IDEs & CLI (Cursor / Continue / Aider)"] --> Gateway

  subgraph Gateway["localfoundry serve (:8090)"]
    VCE["Virtual Context Engine (vce.py)\nSink Pinning · Code Folding · <=6,144 Budget"]
    Router["Smart Intent Router & Map-Reduce\n(distributor.py + mesh.py)"]
    Hist["SQLite History Store\n(history.py · data/history.db)"]
    Work["Workspace & Auto-Test Loop\n(workspace.py · ~/projects)"]
    VCE --> Router
  end

  Router -->|"Priority 1 (heavy)"| Mac["Apple Silicon Mac\n(Metal GPU, 14B / 30B MoE)"]
  Router -->|"Priority 2 (fast/medium)"| NUC2["Linux NUC #2\n(Ubuntu 26.04, qwen2.5:3b/1.5b)"]
  Router -->|"Priority 3 (code/reasoning)"| NUC1["Linux NUC #1\n(Ubuntu 24.04, qwen2.5-coder:7b / qwen3:4b)"]
  VCE -.->|"Async Shadow Summarizer (1.5B)"| NUC2
  Router -.->|"Auto Token Logging"| TM["tokenmeter"]
```

## Core Modules

1. **`probe.py` — Hardware & Ecosystem Profiler:** Detects OS, CPU cores, SIMD ISA (`AVX2`, `AVX-512`, `FMA`, `NEON`, `AMX`), RAM, GPU/iGPU, installed runtimes, and sibling OSS tools.
2. **`tuner.py` — Hardware-Aware Auto-Tuner:** Computes optimal `OLLAMA_FLASH_ATTENTION`, `OLLAMA_KV_CACHE_TYPE`, `OLLAMA_NUM_PARALLEL`, `llama-server` flags, and best-fit quantized / MoE / speculative decoding pairs.
3. **`bootstrap.py` — Bare-Metal Linux Bootstrapper:** Generates a reproducible Ubuntu Server 24.04/26.04 script (`zram`, `vm.swappiness=10`, Wi-Fi firmware, Intel Vulkan drivers, disabling `systemd-networkd-wait-online`, Tailscale, tuned Ollama).
4. **`vce.py` — Virtual Context Engine:** Enforces a strict `<= 6,144`-token CPU input ceiling via Attention-Sink pinning, middle-tier code folding (Python/JS/TS/Rust/Go, preserving tracebacks), and an async `1.5B` Shadow Memory Worker that maintains a System Context Ledger.
5. **`distributor.py` — Smart Intent Auto-Router & Parallel Map-Reduce:** Classifies prompt intent (`code`, `reasoning`, `fast`) in `<0.1ms` to select the optimal node/model, and supports parallel multi-node fan-out + synthesis via `POST /api/mesh/distribute`.
6. **`mesh.py` — OpenAI-Compatible SSE Gateway (`serve`):** Aggregates `/v1/models`, streams OpenAI SSE (`stream: true`), dynamically right-sizes `num_ctx` (`4096`/`8192`/`16384`) with `repeat_penalty: 1.15`, and serves the `/ui` Mobile PWA.
7. **`workspace.py` & `history.py` — Remote Coding Studio & SQLite History:** Path-safe folder explorer, inline file viewer, zero-setup auto-project creation, direct `===FILE===` / `### FILE:` writes, resilient Auto-Test & Self-Fix Loop, live `git diff`, and cross-device SQLite thread history.
8. **`feedback.py` — Sibling OSS Auto-Feedback Loop:** Exercises companion OSS tools (`context-slim`, `tokenmeter`) and logs real-world bugs/enhancements into per-project Markdown backlogs.

## Real-World Measured Benchmarks (Identical Intel Core i5-7260U NUCs)

| Configuration | Prompt Eval | Generation | Stability |
| :--- | :---: | :---: | :--- |
| Untuned NUC (Defaults: `PARALLEL=2`, FP16 KV) | `14.04 tok/s` | `6.06 tok/s` | Baseline |
| Vulkan iGPU (`OLLAMA_IGPU_ENABLE=1`, Kaby Lake Iris Plus 640) | `14.29 tok/s` | `6.14 tok/s` | -44% prefill; Mesa resets on 24.04 |
| **LocalFoundry Tuned AVX2 CPU** (`Flash Attn + q8_0 KV + PARALLEL=1 + zram`) | **`25.62 tok/s` (+82%)** | **`7.18 tok/s` (+18.5%)** | **Rock-solid (0 MB swap)** |
