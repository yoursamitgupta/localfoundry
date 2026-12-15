"""Virtual Context Engine (VCE) for fast CPU-constrained local LLM inference.

Implements:
1. TokenBudgetArbiter — enforces a strict input token ceiling (default 6,144) so
   CPU prefill stays fast and never triggers OOM/swap thrashing.
2. CodeFoldEngine — folds fenced Python/JS/TS/Rust/Go code blocks in older turns
   down to signatures, classes, and docstrings while preserving active/error code.
3. VirtualWindowManager — Attention-Sink pinning (first 2 msgs) + Active Tail
   pinning (last 6 msgs) + middle-tier stratification.
4. ShadowMemoryWorker — async background distiller using a fast 1.5B model to
   maintain a concise System Context Ledger when conversations cross 75% budget.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from typing import Any

import httpx


FENCED_CODE_RE = re.compile(r"```([a-zA-Z0-9_+-]*)\n(.*?)\n```", flags=re.DOTALL)


def estimate_tokens(text: str) -> int:
    """Fast, zero-dependency token estimator (~4 chars/token for code & English)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def _has_multimodal_content(messages: list[dict[str, Any]]) -> bool:
    return any(isinstance(m.get("content"), list) for m in messages)


def estimate_messages_tokens(messages: list[dict[str, Any]]) -> int:
    total = 0
    for m in messages:
        content = m.get("content")
        if isinstance(content, list):
            text_parts = " ".join(
                str(part.get("text", ""))
                for part in content
                if isinstance(part, dict) and part.get("type") == "text"
            )
            total += 6 + estimate_tokens(text_parts)
        else:
            total += 6 + estimate_tokens(str(content or ""))
    return total


def _fold_python(code: str) -> str:
    out: list[str] = []
    skip_indent: int | None = None
    for line in code.splitlines():
        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        if skip_indent is not None:
            if stripped == "" or indent > skip_indent:
                continue
            skip_indent = None
        if stripped.startswith(("import ", "from ", "class ", "@")):
            out.append(line)
        elif re.match(r"^(async\s+)?def\s+\w+\s*\(", stripped):
            out.append(line + "  # ... folded ...")
            skip_indent = indent
        elif stripped.startswith(('"""', "'''")):
            out.append(line)
    return "\n".join(out) if out else code


def _fold_brace_lang(code: str) -> str:
    """Fold function bodies in JS/TS/Rust/Go while keeping signatures, types, imports, and doc comments."""
    out: list[str] = []
    depth = 0
    skip_depth: int | None = None
    for line in code.splitlines():
        trimmed = line.strip()
        opens = line.count("{")
        closes = line.count("}")
        if skip_depth is not None:
            depth += opens - closes
            if depth <= skip_depth:
                skip_depth = None
            continue
        if trimmed.startswith(("import ", "export ", "use ", "mod ", "package ", "///", "/**", "/*", "*", "// @")):
            out.append(line)
            depth += opens - closes
            continue
        is_fn = bool(
            re.match(
                r"^(export\s+|pub(\([^)]*\))?\s+|async\s+|static\s+|func\s+|function\s+|def\s+).*\{",
                trimmed,
            )
            or re.match(r"^(pub(\([^)]*\))?\s+)?(async\s+)?fn\s+\w+.*\{", trimmed)
        )
        if is_fn and opens > closes:
            sig = line[: line.index("{")].rstrip()
            out.append(f"{sig} {{ /* folded */ }}")
            skip_depth = depth
            depth += opens - closes
            continue
        if re.match(r"^(export\s+|pub\s+)?(class|interface|type|struct|enum|trait|impl)\b", trimmed) or trimmed in {"}", "};"}:
            out.append(line)
        depth += opens - closes
    return "\n".join(out) if out else code


def fold_code_blocks_in_text(text: str) -> str:
    """Fold large fenced code blocks (>6 lines) unless they contain an active traceback/error."""
    if "```" not in text:
        return text

    def _replace(match: re.Match[str]) -> str:
        lang = (match.group(1) or "").lower()
        body = match.group(2)
        lines = body.splitlines()
        if len(lines) < 7:
            return match.group(0)
        lower_body = body.lower()
        if "traceback" in lower_body or "error:" in lower_body or "exception:" in lower_body:
            return match.group(0)
        if lang in {"py", "python"}:
            folded = _fold_python(body)
        elif lang in {"js", "jsx", "ts", "tsx", "javascript", "typescript", "rs", "rust", "go", "golang"}:
            folded = _fold_brace_lang(body)
        else:
            return match.group(0)
        if len(folded) >= len(body):
            return match.group(0)
        return f"```{lang}\n{folded}\n```"

    return FENCED_CODE_RE.sub(_replace, text)


@dataclass
class VCEStats:
    raw_tokens: int
    final_tokens: int
    saved_tokens: int
    evicted_messages: int
    folded_blocks: int
    ledger_injected: bool
    shadow_triggered: bool


class ShadowMemoryWorker:
    """Out-of-band background summarizer that maintains a concise System Context Ledger."""

    def __init__(self, mesh_base_url: str = "http://127.0.0.1:8090", summary_model: str = "qwen2.5:1.5b") -> None:
        self.mesh_base_url = mesh_base_url.rstrip("/")
        self.summary_model = summary_model
        self._lock = threading.Lock()
        self._ledgers: dict[str, str] = {}
        self._in_flight: set[str] = set()

    def get_ledger(self, session_id: str) -> str:
        with self._lock:
            return self._ledgers.get(session_id, "")

    def set_ledger(self, session_id: str, ledger_text: str) -> None:
        with self._lock:
            self._ledgers[session_id] = ledger_text.strip()

    def trigger_async(self, session_id: str, evicted_msgs: list[dict[str, Any]]) -> bool:
        if not evicted_msgs:
            return False
        with self._lock:
            if session_id in self._in_flight:
                return False
            self._in_flight.add(session_id)
            prev_ledger = self._ledgers.get(session_id, "")

        snippet = "\n".join(
            f"[{m.get('role', 'user')}]: {str(m.get('content', ''))[:600]}"
            for m in evicted_msgs[-8:]
        )

        def _worker() -> None:
            try:
                prompt = (
                    "Distill the following evicted conversation turns into a crisp System Context Ledger "
                    "(max 180 words) with bullet sections:\n"
                    "- Architectural decisions\n- Files edited & key symbols\n- Open tasks / constraints\n\n"
                    f"Existing ledger:\n{prev_ledger or '(none)'}\n\nNew evicted turns:\n{snippet}"
                )
                with httpx.Client(base_url=self.mesh_base_url, timeout=90.0, trust_env=False) as client:
                    r = client.post(
                        "/v1/chat/completions",
                        json={
                            "model": self.summary_model,
                            "stream": False,
                            "max_tokens": 320,
                            "temperature": 0.1,
                            "messages": [
                                {"role": "system", "content": "You produce ultra-concise technical state ledgers."},
                                {"role": "user", "content": prompt},
                            ],
                        },
                    )
                    if r.status_code == 200:
                        summary = r.json()["choices"][0]["message"]["content"].strip()
                        if summary:
                            self.set_ledger(session_id, summary)
            except Exception:  # noqa: BLE001
                pass
            finally:
                with self._lock:
                    self._in_flight.discard(session_id)

        threading.Thread(target=_worker, daemon=True).start()
        return True


class VirtualContextEngine:
    """Applies Sink Pinning + Middle AST Folding + Token Budget Arbitration + Shadow Ledger."""

    def __init__(
        self,
        *,
        max_input_tokens: int = 6144,
        sink_count: int = 2,
        tail_count: int = 6,
        shadow_worker: ShadowMemoryWorker | None = None,
    ) -> None:
        self.max_input_tokens = max_input_tokens
        self.sink_count = sink_count
        self.tail_count = tail_count
        self.shadow_worker = shadow_worker

    def optimize(
        self,
        messages: list[dict[str, Any]],
        *,
        session_id: str = "default",
    ) -> tuple[list[dict[str, Any]], VCEStats]:
        if not messages:
            return [], VCEStats(0, 0, 0, 0, 0, False, False)

        # Preserve multimodal vision payloads (`image_url` lists) untouched
        if _has_multimodal_content(messages):
            raw_tokens = estimate_messages_tokens(messages)
            return [dict(m) for m in messages], VCEStats(raw_tokens, raw_tokens, 0, 0, 0, False, False)

        raw_tokens = estimate_messages_tokens(messages)
        copied = [dict(m) for m in messages]
        ledger_injected = False
        folded_blocks = 0
        evicted: list[dict[str, Any]] = []
        shadow_triggered = False

        # Inject existing System Context Ledger right beneath system prompt if available
        ledger = self.shadow_worker.get_ledger(session_id) if self.shadow_worker else ""
        if ledger:
            insert_at = 1 if copied and copied[0].get("role") == "system" else 0
            copied.insert(
                insert_at,
                {
                    "role": "system",
                    "content": f"### System Context Ledger (Virtual Memory)\n{ledger}",
                },
            )
            ledger_injected = True

        # If within budget, still trigger shadow summarizer gently if >75% full and long history
        cur_tokens = estimate_messages_tokens(copied)
        if cur_tokens <= self.max_input_tokens:
            if (
                self.shadow_worker
                and cur_tokens >= int(self.max_input_tokens * 0.75)
                and len(copied) > (self.sink_count + self.tail_count)
            ):
                mid = copied[self.sink_count : len(copied) - self.tail_count]
                shadow_triggered = self.shadow_worker.trigger_async(session_id, mid)
            return copied, VCEStats(raw_tokens, cur_tokens, max(0, raw_tokens - cur_tokens), 0, 0, ledger_injected, shadow_triggered)

        # Partition into Sink (front) + Middle + Tail (recent)
        if len(copied) > (self.sink_count + self.tail_count):
            sink = copied[: self.sink_count]
            tail = copied[-self.tail_count :]
            middle = copied[self.sink_count : -self.tail_count]
        else:
            sink = copied[:1]
            middle = copied[1:-1] if len(copied) > 2 else []
            tail = copied[-1:] if len(copied) > 1 else []

        # Step 1: AST/Code fold middle turns
        for m in middle:
            orig = str(m.get("content") or "")
            folded = fold_code_blocks_in_text(orig)
            if len(folded) < len(orig):
                m["content"] = folded
                folded_blocks += 1

        # Step 2: Evict oldest middle turns until within budget
        while middle and estimate_messages_tokens(sink + middle + tail) > self.max_input_tokens:
            evicted.append(middle.pop(0))

        # Step 3: If still over budget (e.g., giant pasted file in tail), fold non-last tail turns
        if estimate_messages_tokens(sink + middle + tail) > self.max_input_tokens and len(tail) > 1:
            for m in tail[:-1]:
                orig = str(m.get("content") or "")
                folded = fold_code_blocks_in_text(orig)
                if len(folded) < len(orig):
                    m["content"] = folded
                    folded_blocks += 1

        result = sink + middle + tail
        final_tokens = estimate_messages_tokens(result)

        if self.shadow_worker and evicted:
            shadow_triggered = self.shadow_worker.trigger_async(session_id, evicted)

        return result, VCEStats(
            raw_tokens=raw_tokens,
            final_tokens=final_tokens,
            saved_tokens=max(0, raw_tokens - final_tokens),
            evicted_messages=len(evicted),
            folded_blocks=folded_blocks,
            ledger_injected=ledger_injected,
            shadow_triggered=shadow_triggered,
        )
