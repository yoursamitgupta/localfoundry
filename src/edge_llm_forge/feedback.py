"""Sibling OSS integration bridge + Git-ready Auto-Feedback Loop.

Invokes Amit's existing OSS tools (context-slim, tokenmeter, llm-smart-route, ai-eval-gate),
captures real-world friction, errors, latency, or feature gaps, and writes structured
enhancement backlogs ready to turn into git commits or GitHub issues.
"""

from __future__ import annotations

import json
import subprocess
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class FeedbackItem:
    timestamp: str
    project: str
    severity: str       # "bug" | "perf" | "enhancement"
    title: str
    evidence: str
    suggested_fix: str
    source_runner: str = "edge-llm-forge"


class FeedbackLoop:
    def __init__(self, ledger_path: Path, reports_dir: Path) -> None:
        self.ledger_path = ledger_path
        self.reports_dir = reports_dir
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        *,
        project: str,
        severity: str,
        title: str,
        evidence: str,
        suggested_fix: str,
    ) -> FeedbackItem:
        item = FeedbackItem(
            timestamp=datetime.now(timezone.utc).isoformat(),
            project=project,
            severity=severity,
            title=title,
            evidence=evidence,
            suggested_fix=suggested_fix,
        )
        with self.ledger_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(item)) + "\n")
        self._render_project_report(project)
        return item

    def load_all(self, project: str | None = None) -> list[FeedbackItem]:
        if not self.ledger_path.is_file():
            return []
        items: list[FeedbackItem] = []
        for line in self.ledger_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            raw = json.loads(line)
            if project and raw.get("project") != project:
                continue
            items.append(FeedbackItem(**raw))
        return items

    def _render_project_report(self, project: str) -> Path:
        items = self.load_all(project=project)
        lines = [
            f"# Auto-Feedback & Enhancement Backlog: `{project}`",
            "",
            f"_Generated automatically by `edge-llm-forge` from real-world runs ({len(items)} item(s))._",
            "",
        ]
        for idx, it in enumerate(items, start=1):
            lines.extend(
                [
                    f"## {idx}. [{it.severity.upper()}] {it.title}",
                    f"- **Observed:** `{it.timestamp}`",
                    f"- **Evidence:** {it.evidence}",
                    f"- **Suggested Git Enhancement:** {it.suggested_fix}",
                    "",
                ]
            )
        report_path = self.reports_dir / f"{project}.md"
        report_path.write_text("\n".join(lines), encoding="utf-8")
        return report_path

    def sync_to_git_repo(self, project: str, workspace_dir: Path) -> Path:
        """Copy a project's enhancement report into <repo>/.feedback/ENHANCEMENTS.md."""
        repo_dir = workspace_dir / project
        if not repo_dir.is_dir():
            raise FileNotFoundError(f"Sibling repo not found: {repo_dir}")
        report = self._render_project_report(project)
        dest = repo_dir / ".feedback" / "ENHANCEMENTS.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(report.read_text(encoding="utf-8"), encoding="utf-8")
        return dest


def run_context_slim(
    target_path: Path,
    workspace_dir: Path,
    feedback: FeedbackLoop | None = None,
) -> dict[str, Any]:
    """Run Amit's `context-slim` CLI on a target repo/dir and auto-log feedback."""
    cli = workspace_dir / "context-slim" / "bin" / "context-slim.js"
    if not cli.is_file():
        return {"ok": False, "error": f"context-slim not found at {cli}"}

    t0 = time.perf_counter()
    proc = subprocess.run(
        ["node", str(cli), str(target_path), "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip()[:400]
        if feedback:
            feedback.record(
                project="context-slim",
                severity="bug",
                title=f"CLI failed on {target_path.name}",
                evidence=f"Exit {proc.returncode} in {elapsed_ms}ms: {err}",
                suggested_fix="Add graceful handling / clear error message for this directory structure.",
            )
        return {"ok": False, "elapsed_ms": elapsed_ms, "error": err}

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        if feedback:
            feedback.record(
                project="context-slim",
                severity="bug",
                title="--json output was not valid JSON",
                evidence=f"JSONDecodeError ({exc}) when scanning {target_path.name}",
                suggested_fix="Ensure `--json` writes strictly valid JSON to stdout and sends logs to stderr.",
            )
        return {"ok": False, "elapsed_ms": elapsed_ms, "error": str(exc)}

    files = data if isinstance(data, list) else data.get("files", []) if isinstance(data, dict) else []
    if feedback and not files:
        feedback.record(
            project="context-slim",
            severity="enhancement",
            title=f"No supported source files minified in {target_path.name}",
            evidence=f"Scanned {target_path} in {elapsed_ms}ms and returned 0 minified files.",
            suggested_fix="Extend AST/regex minifier to cover additional languages (e.g., Rust .rs, Go .go, Markdown) or nested src/ paths.",
        )
    elif feedback and elapsed_ms > 2000:
        feedback.record(
            project="context-slim",
            severity="perf",
            title=f"Slow scan on {target_path.name} ({elapsed_ms}ms)",
            evidence=f"Scanning {len(files)} files took {elapsed_ms}ms.",
            suggested_fix="Skip build/venv/target directories by default and parallelize file reads.",
        )

    return {"ok": True, "elapsed_ms": elapsed_ms, "data": data}


def record_with_tokenmeter(
    *,
    model: str,
    input_tokens: int,
    output_tokens: int,
    workspace_dir: Path,
    feedback: FeedbackLoop | None = None,
) -> dict[str, Any]:
    """Invoke Amit's `tokenmeter` CLI to track local inference token volume & savings."""
    cli = workspace_dir / "tokenmeter" / "bin" / "tokenmeter.js"
    if not cli.is_file():
        return {"ok": False, "error": f"tokenmeter not found at {cli}"}

    proc = subprocess.run(
        [
            "node",
            str(cli),
            "record",
            "--model",
            model,
            "--input",
            str(input_tokens),
            "--output",
            str(output_tokens),
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip()[:400]
        if feedback:
            feedback.record(
                project="tokenmeter",
                severity="enhancement",
                title=f"Failed to record local model '{model}'",
                evidence=f"Exit {proc.returncode}: {err}",
                suggested_fix="Add wildcard $0 pricing fallback for local Ollama/llama.cpp model tags (e.g. `qwen2.5:*`, `llama3*`).",
            )
        return {"ok": False, "error": err}

    return {"ok": True, "output": proc.stdout.strip()}
