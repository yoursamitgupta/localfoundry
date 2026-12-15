"""Smart Task-Intent Auto-Router & Parallel Multi-Node Map-Reduce Distributor."""

from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from typing import Any

import httpx


CODE_KEYWORDS = re.compile(
    r"\b(code|python|typescript|javascript|rust|golang|sql|regex|pytest|unittest|refactor|debug|traceback|"
    r"function|class|api|endpoint|dockerfile|bash|script|cli|parser|bug|fix|implement|build)\b|```",
    flags=re.IGNORECASE,
)
REASONING_KEYWORDS = re.compile(
    r"\b(architect|architecture|trade-?off|design|compare|strategy|roadmap|root cause|analyze|"
    r"evaluate|benchmark|pros and cons|system design|scale|security model|leadership)\b",
    flags=re.IGNORECASE,
)


def classify_intent(prompt: str) -> str:
    """Fast deterministic intent classifier (<0.1ms) -> 'code' | 'reasoning' | 'fast'."""
    text = prompt.strip()
    if CODE_KEYWORDS.search(text):
        return "code"
    if REASONING_KEYWORDS.search(text) or len(text) > 450:
        return "reasoning"
    return "fast"


def select_best_node_and_model(
    healthy_statuses: list[Any],
    intent: str,
) -> tuple[Any | None, str, str]:
    """Choose the most efficient healthy node + model for a given intent."""
    with_models = [s for s in healthy_statuses if s.healthy and s.models]
    if not with_models:
        return None, "", "no healthy nodes with models"

    def _pick_model(models: list[str], patterns: list[str]) -> str | None:
        for pat in patterns:
            for m in models:
                if pat in m.lower():
                    return m
        return None

    if intent == "vision":
        for pat_group in (["qwen2.5vl", "llama3.2-vision", "llava", "minicpm-v"], ["moondream", "vl", "vision"]):
            for s in sorted(with_models, key=lambda x: x.priority):
                m = _pick_model(s.models, pat_group)
                if m:
                    return s, m, f"intent=vision -> {s.name}/{m}"

    if intent == "code":
        # Prefer heavy node with coder model, else any node with coder:14b/7b, else coder:*, else first
        for pat_group in (["coder:14b", "coder:7b", "deepseek-coder"], ["coder", "qwen3"]):
            for s in sorted(with_models, key=lambda x: x.priority):
                m = _pick_model(s.models, pat_group)
                if m:
                    return s, m, f"intent=code -> {s.name}/{m}"

    if intent == "reasoning":
        # Prefer heavy tier (e.g., Apple Silicon Mac) first, else thinking/reasoning models (qwen3, 7b+)
        heavy = [s for s in with_models if s.tier == "heavy"]
        if heavy:
            m = _pick_model(heavy[0].models, ["30b", "14b", "qwen3", "7b"]) or heavy[0].models[0]
            return heavy[0], m, f"intent=reasoning -> heavy {heavy[0].name}/{m}"
        for pat_group in (["qwen3", "r1", "14b", "7b"], ["3b"]):
            for s in sorted(with_models, key=lambda x: x.priority):
                m = _pick_model(s.models, pat_group)
                if m:
                    return s, m, f"intent=reasoning -> {s.name}/{m}"

    # Fast intent: pick lowest-latency node with a nimble 3b/1.5b model
    fastest = sorted(with_models, key=lambda x: x.latency_ms)
    for s in fastest:
        m = _pick_model(s.models, ["3b", "1.5b", "4b"]) or s.models[0]
        return s, m, f"intent=fast -> lowest-latency {s.name}/{m} ({s.latency_ms}ms)"

    s0 = with_models[0]
    return s0, s0.models[0], f"fallback -> {s0.name}/{s0.models[0]}"


@dataclass
class WorkerOutput:
    role: str
    node: str
    model: str
    latency_ms: float
    ok: bool
    content: str
    error: str = ""


def distribute_and_combine(
    router: Any,
    prompt: str,
    *,
    subtasks: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Fan out subtasks in parallel across healthy nodes and combine their results."""
    t_total = time.perf_counter()
    statuses = [s for s in router.fleet_status() if s.healthy and s.models]
    if not statuses:
        raise RuntimeError("No healthy nodes with models available for distributed execution.")

    intent = classify_intent(prompt)
    if not subtasks:
        if intent == "code":
            subtasks = [
                {
                    "role": "Implementation Architect",
                    "intent": "code",
                    "instruction": (
                        "Provide the concrete implementation, clean code structure, and key code snippets for:\n\n"
                        + prompt
                    ),
                },
                {
                    "role": "Quality, Edge-Cases & Security Reviewer",
                    "intent": "fast",
                    "instruction": (
                        "Provide a crisp list of edge cases, failure modes, security checks, and unit test cases for:\n\n"
                        + prompt
                    ),
                },
            ]
        else:
            subtasks = [
                {
                    "role": "Core Analysis & Strategy",
                    "intent": "reasoning",
                    "instruction": "Provide a structured, deep technical analysis and concrete plan for:\n\n" + prompt,
                },
                {
                    "role": "Risks, Trade-offs & Action Checklist",
                    "intent": "fast",
                    "instruction": "Provide key trade-offs, pitfalls to avoid, and a crisp execution checklist for:\n\n" + prompt,
                },
            ]

    # Assign each subtask to a DISTINCT node whenever >=2 healthy nodes are online!
    assignments: list[tuple[dict[str, str], Any, str]] = []
    used_nodes: set[str] = set()
    for task in subtasks:
        pool = [s for s in statuses if s.name not in used_nodes] or statuses
        node_status, model, _ = select_best_node_and_model(pool, task.get("intent", intent))
        if node_status is None:
            continue
        used_nodes.add(node_status.name)
        assignments.append((task, node_status, model))

    def _run_one(item: tuple[dict[str, str], Any, str]) -> WorkerOutput:
        task, st, model = item
        t0 = time.perf_counter()
        try:
            with httpx.Client(base_url=st.base_url.rstrip("/"), timeout=240.0, trust_env=False) as client:
                r = client.post(
                    "/api/chat",
                    json={
                        "model": model,
                        "stream": False,
                        "messages": [
                            {"role": "system", "content": f"You are the {task['role']}. Be concise and high-signal."},
                            {"role": "user", "content": task["instruction"]},
                        ],
                        "options": {"temperature": 0.4, "num_predict": 1024, "num_ctx": 4096, "repeat_penalty": 1.15},
                    },
                )
                r.raise_for_status()
                text = r.json().get("message", {}).get("content", "").strip()
            return WorkerOutput(
                role=task["role"],
                node=st.name,
                model=model,
                latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                ok=True,
                content=text,
            )
        except Exception as exc:  # noqa: BLE001
            return WorkerOutput(
                role=task["role"],
                node=st.name,
                model=model,
                latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                ok=False,
                content="",
                error=str(exc),
            )

    with ThreadPoolExecutor(max_workers=len(assignments)) as pool:
        outputs = list(pool.map(_run_one, assignments))

    sections = []
    for o in outputs:
        if o.ok:
            sections.append(f"## {o.role} ({o.node} · {o.model} · {round(o.latency_ms/1000, 1)}s)\n\n{o.content}")
        else:
            sections.append(f"## {o.role} ({o.node} · FAILED)\n\nError: {o.error}")

    combined = "\n\n---\n\n".join(sections)
    return {
        "ok": any(o.ok for o in outputs),
        "intent": intent,
        "total_latency_ms": round((time.perf_counter() - t_total) * 1000, 1),
        "workers": [asdict(o) for o in outputs],
        "combined": combined,
    }
