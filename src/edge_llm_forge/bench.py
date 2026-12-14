"""Live local LLM benchmark runner with automatic tokenmeter & feedback integration."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from .feedback import FeedbackLoop, record_with_tokenmeter


BENCH_PROMPT = (
    "In 4 concise bullet points, explain how KV-cache quantization and speculative decoding "
    "speed up local LLM inference on CPU-constrained hardware."
)


@dataclass
class BenchResult:
    ok: bool
    base_url: str
    model: str
    wall_seconds: float
    prompt_tokens: int
    output_tokens: int
    prompt_tok_per_sec: float
    gen_tok_per_sec: float
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _bypass_proxy(base_url: str) -> bool:
    host = (urlparse(base_url).hostname or "").lower()
    return host in {"localhost", "127.0.0.1", "::1"} or host.startswith(("100.", "192.168.", "10.", "172."))


def benchmark_ollama(
    base_url: str,
    model: str = "",
    *,
    num_ctx: int = 4096,
    workspace_dir: Path | None = None,
    feedback: FeedbackLoop | None = None,
) -> BenchResult:
    base = base_url.rstrip("/")
    trust_env = not _bypass_proxy(base)

    try:
        with httpx.Client(base_url=base, timeout=180.0, trust_env=trust_env) as client:
            if not model:
                tags = client.get("/api/tags", timeout=10.0)
                tags.raise_for_status()
                models = [m["name"] for m in tags.json().get("models", [])]
                if not models:
                    return BenchResult(
                        ok=False,
                        base_url=base,
                        model="",
                        wall_seconds=0.0,
                        prompt_tokens=0,
                        output_tokens=0,
                        prompt_tok_per_sec=0.0,
                        gen_tok_per_sec=0.0,
                        error="No models installed on Ollama server.",
                    )
                model = models[0]

            t0 = time.perf_counter()
            resp = client.post(
                "/api/generate",
                json={
                    "model": model,
                    "prompt": BENCH_PROMPT,
                    "stream": False,
                    "options": {"num_ctx": num_ctx, "temperature": 0.2},
                },
            )
            resp.raise_for_status()
            wall = round(time.perf_counter() - t0, 2)
            data = resp.json()

        p_tok = int(data.get("prompt_eval_count", 0))
        p_ns = int(data.get("prompt_eval_duration", 1))
        g_tok = int(data.get("eval_count", 0))
        g_ns = int(data.get("eval_duration", 1))

        p_tps = round(p_tok / (p_ns / 1e9), 2) if p_ns > 0 else 0.0
        g_tps = round(g_tok / (g_ns / 1e9), 2) if g_ns > 0 else 0.0

        if workspace_dir and (p_tok or g_tok):
            record_with_tokenmeter(
                model=model,
                input_tokens=p_tok,
                output_tokens=g_tok,
                workspace_dir=workspace_dir,
                feedback=feedback,
            )

        return BenchResult(
            ok=True,
            base_url=base,
            model=model,
            wall_seconds=wall,
            prompt_tokens=p_tok,
            output_tokens=g_tok,
            prompt_tok_per_sec=p_tps,
            gen_tok_per_sec=g_tps,
        )
    except Exception as exc:  # noqa: BLE001
        return BenchResult(
            ok=False,
            base_url=base,
            model=model,
            wall_seconds=0.0,
            prompt_tokens=0,
            output_tokens=0,
            prompt_tok_per_sec=0.0,
            gen_tok_per_sec=0.0,
            error=str(exc),
        )
