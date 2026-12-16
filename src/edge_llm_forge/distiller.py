"""Incoming Bulky Prompt Distiller for LocalFoundry (2-Stage).

Stage 1 (<1ms deterministic, zero LLM cost):
  - Extracts and preserves fenced code blocks verbatim
  - Collapses repeated/timestamped log lines
  - Strips conversational filler and deduplicates repeated prose sentences

Stage 2 (Optional fast-node semantic compressor):
  - When a non-code prompt is still large (>320 tokens) and a fast semantic_fn
    is provided, distills it into a crisp Goal / Key Facts / Exact Ask brief.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Callable


_FILLER_PATTERNS = [
    re.compile(r"\b(?:hey there|hi there|hello there|good morning|good afternoon|good evening)[,!\s]*", re.I),
    re.compile(
        r"\b(?:i was wondering if you could|could you please help me|can you please|would you mind|"
        r"i would really appreciate it if you could)\b[,:\s]*",
        re.I,
    ),
    re.compile(
        r"\b(?:to be honest|honestly speaking|basically|literally|in other words|as a matter of fact|"
        r"for what it's worth|if that makes sense|hope that makes sense|thanks in advance|"
        r"thank you so much in advance)\b[,.\s]*",
        re.I,
    ),
    re.compile(r"\b(?:please let me know|let me know what you think|feel free to)\b[^.!?\n]*[.!?]?", re.I),
]

_ISO_TS_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?\b")
_TIME_RE = re.compile(r"\b\d{2}:\d{2}:\d{2}(?:\.\d+)?\b")
_HEX_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
_CODE_BLOCK_RE = re.compile(r"```[\s\S]*?```")


@dataclass
class DistillResult:
    distilled_prompt: str
    original_tokens: int
    distilled_tokens: int
    saved_tokens: int
    saved_pct: int
    applied: bool
    stage: str  # "none" | "deterministic" | "semantic"
    preserved_code_blocks: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "distilled_prompt": self.distilled_prompt,
            "original_tokens": self.original_tokens,
            "distilled_tokens": self.distilled_tokens,
            "saved_tokens": self.saved_tokens,
            "saved_pct": self.saved_pct,
            "applied": self.applied,
            "stage": self.stage,
            "preserved_code_blocks": self.preserved_code_blocks,
        }


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def _normalize_log_line(line: str) -> str:
    norm = _ISO_TS_RE.sub("<TS>", line)
    norm = _TIME_RE.sub("<TIME>", norm)
    norm = _HEX_RE.sub("<HEX>", norm)
    return re.sub(r"\s+", " ", norm).strip()


def _collapse_repeated_lines(text: str) -> str:
    lines = text.splitlines()
    out: list[str] = []
    prev_norm: str | None = None
    repeat_count = 0

    def flush() -> None:
        nonlocal repeat_count
        if repeat_count > 0:
            out.append(f"  [... similar line repeated {repeat_count} more time(s)]")
            repeat_count = 0

    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            flush()
            if out and out[-1] != "":
                out.append("")
            prev_norm = None
            continue
        norm = _normalize_log_line(line)
        if prev_norm is not None and norm == prev_norm and len(norm) >= 16:
            repeat_count += 1
            continue
        flush()
        out.append(line)
        prev_norm = norm

    flush()
    return "\n".join(out).strip()


def _clean_prose(segment: str) -> str:
    text = _collapse_repeated_lines(segment)
    for pat in _FILLER_PATTERNS:
        text = pat.sub(" ", text)

    paragraphs = re.split(r"\n{2,}", text)
    cleaned_paras: list[str] = []
    seen_sentences: set[str] = set()

    for para in paragraphs:
        trimmed = para.strip()
        if not trimmed:
            continue
        if (
            "Traceback" in trimmed
            or "Exception" in trimmed
            or "Error:" in trimmed
            or re.match(r"^[-*•\d]+[.)]?\s", trimmed)
        ):
            cleaned_paras.append(re.sub(r"[ \t]{2,}", " ", trimmed))
            continue

        sentences = re.split(r"(?<=[.!?])\s+", trimmed)
        kept: list[str] = []
        for s in sentences:
            clean_s = re.sub(r"[ \t]{2,}", " ", s).strip()
            if not clean_s:
                continue
            key = re.sub(r"[^a-z0-9]+", " ", clean_s.lower()).strip()
            if len(key) > 20 and key in seen_sentences:
                continue
            if len(key) > 20:
                seen_sentences.add(key)
            kept.append(clean_s)
        if kept:
            cleaned_paras.append(" ".join(kept))

    return re.sub(r"\n{3,}", "\n\n", "\n\n".join(cleaned_paras)).strip()


def distill_prompt(
    raw_text: str,
    *,
    min_tokens: int = 45,
    semantic_fn: Callable[[str], str] | None = None,
    semantic_threshold: int = 320,
) -> DistillResult:
    """Distills a bulky prompt into a compact backend-ready prompt."""
    original = (raw_text or "").strip()
    orig_tokens = estimate_tokens(original)
    if not original or orig_tokens < min_tokens:
        return DistillResult(
            distilled_prompt=original,
            original_tokens=orig_tokens,
            distilled_tokens=orig_tokens,
            saved_tokens=0,
            saved_pct=0,
            applied=False,
            stage="none",
            preserved_code_blocks=0,
        )

    code_blocks: list[str] = []

    def _stash(match: re.Match[str]) -> str:
        idx = len(code_blocks)
        code_blocks.append(match.group(0))
        return f"\n__LF_CODE_BLOCK_{idx}__\n"

    placeholder_text = _CODE_BLOCK_RE.sub(_stash, original)
    cleaned = _clean_prose(placeholder_text)
    for idx, block in enumerate(code_blocks):
        cleaned = cleaned.replace(f"__LF_CODE_BLOCK_{idx}__", block)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    stage = "deterministic" if cleaned and estimate_tokens(cleaned) < orig_tokens else "none"
    best_text = cleaned if stage == "deterministic" else original

    # Stage 2: Optional fast-model semantic distillation for very bulky prose prompts
    if (
        semantic_fn is not None
        and len(code_blocks) == 0
        and estimate_tokens(best_text) >= semantic_threshold
    ):
        try:
            condensed = (semantic_fn(best_text) or "").strip()
            if condensed and estimate_tokens(condensed) < estimate_tokens(best_text) * 0.85:
                best_text = condensed
                stage = "semantic"
        except Exception:  # noqa: BLE001
            pass

    final_tokens = estimate_tokens(best_text)
    saved = max(0, orig_tokens - final_tokens)
    saved_pct = int(round((saved / orig_tokens) * 100)) if orig_tokens > 0 and saved > 0 else 0

    return DistillResult(
        distilled_prompt=best_text,
        original_tokens=orig_tokens,
        distilled_tokens=final_tokens,
        saved_tokens=saved,
        saved_pct=saved_pct,
        applied=saved > 0,
        stage=stage if saved > 0 else "none",
        preserved_code_blocks=len(code_blocks),
    )


def distill_last_user_message(
    messages: list[dict[str, Any]],
    *,
    min_tokens: int = 45,
    semantic_fn: Callable[[str], str] | None = None,
) -> tuple[list[dict[str, Any]], DistillResult]:
    """Returns a copy of `messages` with the latest user turn distilled if bulky."""
    copied = [dict(m) for m in messages]
    for idx in range(len(copied) - 1, -1, -1):
        if copied[idx].get("role") == "user" and isinstance(copied[idx].get("content"), str):
            res = distill_prompt(
                copied[idx]["content"],
                min_tokens=min_tokens,
                semantic_fn=semantic_fn,
            )
            if res.applied:
                copied[idx]["content"] = res.distilled_prompt
            return copied, res

    return copied, DistillResult("", 0, 0, 0, 0, False, "none", 0)
