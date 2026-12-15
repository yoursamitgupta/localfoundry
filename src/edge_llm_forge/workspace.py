"""Safe workspace explorer, git diff viewer, test runner, and local AI coding agent controller."""

from __future__ import annotations

import json
import re
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

IGNORE_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__",
    ".pytest_cache", "target", "dist", "build", ".next",
}
PROJECT_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$")


def _safe_resolve(root: Path, rel: str = "") -> Path:
    root_res = root.resolve()
    target = (root_res / rel.lstrip("/")).resolve()
    if target != root_res and root_res not in target.parents:
        raise ValueError("Path escapes workspace root.")
    return target


def create_project(workspace_dir: Path, name: str) -> tuple[bool, str]:
    """Create a clean git-initialized project inside workspace_dir."""
    clean = name.strip()
    if not PROJECT_NAME_RE.match(clean):
        return False, "Project name must be 1-64 chars (letters, numbers, ., _, -)."
    workspace_dir.mkdir(parents=True, exist_ok=True)
    proj_dir = _safe_resolve(workspace_dir, clean)
    if proj_dir.exists():
        return False, f"Project '{clean}' already exists."
    proj_dir.mkdir(parents=True)
    (proj_dir / "README.md").write_text(f"# {clean}\n\nCreated with LocalFoundry.\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(proj_dir), "init", "-b", "main"], capture_output=True, text=True, check=False)
    return True, f"Created project '{clean}'."


def clone_github_repo(workspace_dir: Path, github_url: str) -> tuple[bool, str]:
    """Clone any public GitHub repository into workspace_dir."""
    url = github_url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in {"https", "http"} or parsed.netloc.lower() != "github.com":
        return False, "URL must be a GitHub URL like https://github.com/owner/repo"
    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) < 2:
        return False, "URL must include owner and repo: https://github.com/owner/repo"
    owner, repo = parts[0], parts[1].removesuffix(".git")
    if not PROJECT_NAME_RE.match(repo):
        return False, f"Invalid repo name: {repo}"
    workspace_dir.mkdir(parents=True, exist_ok=True)
    dest = _safe_resolve(workspace_dir, repo)
    if dest.exists():
        return False, f"Folder '{repo}' already exists in projects workspace."
    clean_url = f"https://github.com/{owner}/{repo}.git"
    proc = subprocess.run(
        ["git", "clone", "--depth", "1", clean_url, str(dest)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if proc.returncode != 0:
        return False, (proc.stderr or proc.stdout).strip()[:300] or "git clone failed."
    return True, f"Cloned '{owner}/{repo}' into projects/{repo}."


def list_projects(workspace_dir: Path) -> list[dict[str, Any]]:
    """List top-level project folders inside the workspace."""
    if not workspace_dir.is_dir():
        return []
    projects: list[dict[str, Any]] = []
    for child in sorted(workspace_dir.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name.startswith(".") or child.name in IGNORE_DIRS:
            continue
        projects.append(
            {
                "name": child.name,
                "is_git": (child / ".git").exists(),
            }
        )
    return projects


def list_tree(workspace_dir: Path, project: str, rel_dir: str = "", max_items: int = 200) -> list[dict[str, Any]]:
    """Return folder/file entries inside a project (safe against path traversal)."""
    proj_root = _safe_resolve(workspace_dir, project)
    target = _safe_resolve(proj_root, rel_dir)
    if not target.is_dir():
        raise FileNotFoundError(f"Directory not found: {project}/{rel_dir}")

    items: list[dict[str, Any]] = []
    entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    for p in entries:
        if p.name in IGNORE_DIRS or (p.name.startswith(".") and p.name not in {".env.example", ".gitignore"}):
            continue
        rel = str(p.relative_to(proj_root))
        items.append(
            {
                "name": p.name,
                "path": rel,
                "type": "dir" if p.is_dir() else "file",
                "size": p.stat().st_size if p.is_file() else 0,
            }
        )
        if len(items) >= max_items:
            break
    return items


def read_project_file(workspace_dir: Path, project: str, rel_file: str, max_bytes: int = 40000) -> dict[str, Any]:
    proj_root = _safe_resolve(workspace_dir, project)
    target = _safe_resolve(proj_root, rel_file)
    if not target.is_file():
        raise FileNotFoundError(f"File not found: {project}/{rel_file}")
    raw = target.read_bytes()[:max_bytes]
    content = raw.decode("utf-8", errors="replace")
    return {
        "path": str(target.relative_to(proj_root)),
        "size": target.stat().st_size,
        "truncated": target.stat().st_size > max_bytes,
        "content": content,
    }


def git_status_and_diff(workspace_dir: Path, project: str) -> dict[str, Any]:
    proj_root = _safe_resolve(workspace_dir, project)
    if not (proj_root / ".git").exists():
        return {"is_git": False, "status": [], "diff": "Not a git repository."}

    st = subprocess.run(
        ["git", "-C", str(proj_root), "status", "--short"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    df = subprocess.run(
        ["git", "-C", str(proj_root), "diff", "--no-color"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    status_lines = [ln for ln in st.stdout.splitlines() if ln.strip()]
    diff_text = df.stdout[:30000] if df.stdout else "(No unstaged diff)"
    return {
        "is_git": True,
        "status": status_lines,
        "diff": diff_text,
    }


def run_project_tests(workspace_dir: Path, project: str) -> dict[str, Any]:
    proj_root = _safe_resolve(workspace_dir, project)
    if (proj_root / ".venv" / "bin" / "pytest").is_file():
        cmd = [str(proj_root / ".venv" / "bin" / "pytest"), "-v"]
    elif (proj_root / "pytest.ini").is_file() or (proj_root / "pyproject.toml").is_file():
        cmd = ["python3", "-m", "pytest", "-v"]
    elif (proj_root / "package.json").is_file():
        cmd = ["npm", "test"]
    elif (proj_root / "Cargo.toml").is_file():
        cmd = ["cargo", "test"]
    else:
        return {"ok": False, "exit_code": 1, "output": "No recognized test runner (pytest/npm/cargo) found."}

    proc = subprocess.run(cmd, cwd=str(proj_root), capture_output=True, text=True, timeout=180, check=False)
    out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-12000:]
    return {"ok": proc.returncode == 0, "exit_code": proc.returncode, "output": out}


class CodeAgentController:
    """Runs autonomous coding edits via local mesh LLM (aider if installed, else built-in file editor)."""

    def __init__(self, workspace_dir: Path, mesh_base_url: str = "http://127.0.0.1:8090") -> None:
        self.workspace_dir = workspace_dir
        self.mesh_base_url = mesh_base_url.rstrip("/")
        self._lock = threading.Lock()
        self.running = False
        self.project: str = ""
        self.model: str = ""
        self.started_at: str | None = None
        self.last_exit_code: int | None = None
        self.last_log: str = "Idle. Select a project and enter a coding task."

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "running": self.running,
                "project": self.project,
                "model": self.model,
                "started_at": self.started_at,
                "last_exit_code": self.last_exit_code,
                "last_log": self.last_log,
            }

    def trigger(self, *, project: str, prompt: str, model: str = "qwen2.5-coder:7b", target_file: str = "") -> tuple[bool, str]:
        if not project or not prompt.strip():
            return False, "Both project and prompt are required."
        try:
            proj_root = _safe_resolve(self.workspace_dir, project)
        except ValueError as exc:
            return False, str(exc)
        if not proj_root.is_dir():
            return False, f"Project not found: {project}"

        with self._lock:
            if self.running:
                return False, "Code agent is already running a task."
            self.running = True
            self.project = project
            self.model = model
            self.started_at = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
            self.last_log = f"Starting coding task on '{project}' using {model}..."

        def _worker() -> None:
            try:
                aider_bin = Path.home() / ".aider-venv" / "bin" / "aider"
                if aider_bin.is_file():
                    cmd = [
                        str(aider_bin),
                        "--yes-always",
                        "--no-auto-commits",
                        "--openai-api-base",
                        f"{self.mesh_base_url}/v1",
                        "--openai-api-key",
                        "local-forge",
                        "--model",
                        f"openai/{model}",
                        "--message",
                        prompt,
                    ]
                    if target_file:
                        cmd.append(target_file)
                    proc = subprocess.run(cmd, cwd=str(proj_root), capture_output=True, text=True, timeout=600, check=False)
                    out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-6000:]
                    with self._lock:
                        self.last_exit_code = proc.returncode
                        self.last_log = out or f"aider exited with {proc.returncode}"
                else:
                    # Built-in lightweight file editor fallback using the local mesh gateway
                    file_ctx = ""
                    if target_file:
                        fp = _safe_resolve(proj_root, target_file)
                        if fp.is_file():
                            file_ctx = f"\nCurrent contents of {target_file}:\n```\n{fp.read_text(encoding='utf-8', errors='ignore')[:12000]}\n```\n"
                    sys_prompt = (
                        "You are an autonomous software engineer. Respond with concise, actionable code changes. "
                        "If editing a specific file, output a fenced code block with the full updated file contents."
                    )
                    user_msg = f"Project: {project}\nTask: {prompt}\n{file_ctx}"
                    with httpx.Client(base_url=self.mesh_base_url, timeout=300.0, trust_env=False) as client:
                        resp = client.post(
                            "/v1/chat/completions",
                            json={
                                "model": model,
                                "stream": False,
                                "messages": [
                                    {"role": "system", "content": sys_prompt},
                                    {"role": "user", "content": user_msg},
                                ],
                            },
                        )
                        resp.raise_for_status()
                        content = resp.json()["choices"][0]["message"]["content"]
                    with self._lock:
                        self.last_exit_code = 0
                        self.last_log = content[-6000:]
            except Exception as exc:  # noqa: BLE001
                with self._lock:
                    self.last_exit_code = 1
                    self.last_log = f"Agent error: {exc}"
            finally:
                with self._lock:
                    self.running = False

        threading.Thread(target=_worker, daemon=True).start()
        return True, f"Code agent started on '{project}' ({model})."


FILE_BLOCK_RE = re.compile(
    r"(?:===|###)\s*FILE:\s*([^\n=#]+?)\s*(?:===|###)?\s*\n(.*?)\n(?:===|###)\s*END_FILE\s*(?:===|###)?",
    flags=re.DOTALL,
)
MD_FILE_BLOCK_RE = re.compile(
    r"(?:^|\n)(?:#{1,4}\s*|\*\*|`)?([A-Za-z0-9._-]+/[A-Za-z0-9._/-]+\.[A-Za-z0-9]+|README\.md|pyproject\.toml|package\.json)(?:\*\*|`)?[:\s]*\n```[a-zA-Z0-9_-]*\n(.*?)\n```",
    flags=re.DOTALL,
)
PROJECT_TAG_RE = re.compile(r"===\s*PROJECT:\s*([a-zA-Z0-9._-]+)\s*===")


def _slug_project_name(text: str) -> str:
    words = re.findall(r"[a-z0-9]+", text.lower())
    stop = {"a", "an", "the", "build", "create", "make", "me", "for", "with", "in", "using", "app", "project"}
    meaningful = [w for w in words if w not in stop][:3] or words[:3]
    slug = "-".join(meaningful)[:40].strip("-")
    return slug or f"project-{int(time.time())}"


VALID_REL_PATH_RE = re.compile(r"^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$")


def apply_file_blocks(proj_root: Path, llm_text: str) -> list[str]:
    """Parse ===FILE: rel/path=== blocks (or Markdown filename+code fences) and write safely inside proj_root."""
    written: list[str] = []
    matches = list(FILE_BLOCK_RE.finditer(llm_text))
    if not matches:
        matches = list(MD_FILE_BLOCK_RE.finditer(llm_text))

    for match in matches:
        raw_rel = match.group(1).strip().strip("`*'\"").lstrip("/")
        rel = re.split(r"[<>\s:]", raw_rel, maxsplit=1)[0].strip("/")
        if not rel or not VALID_REL_PATH_RE.match(rel):
            continue
        content = match.group(2)
        lines = content.splitlines()
        if len(lines) >= 2 and lines[0].strip().startswith("```") and lines[-1].strip() == "```":
            content = "\n".join(lines[1:-1])
        try:
            dest = _safe_resolve(proj_root, rel)
        except ValueError:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content.rstrip("\n") + "\n", encoding="utf-8")
        rel_str = str(dest.relative_to(proj_root.resolve()))
        if rel_str not in written:
            written.append(rel_str)
    return written


def _stream_mesh_completion(
    mesh_base_url: str,
    *,
    model: str,
    messages: list[dict[str, str]],
    temperature: float,
    on_progress: Any = None,
) -> tuple[str, str]:
    """Stream tokens from localfoundry /v1/chat/completions so slow CPU models never hit ReadTimeout."""
    chunks: list[str] = []
    token_count = 0
    node = "mesh"
    with httpx.Client(base_url=mesh_base_url.rstrip("/"), timeout=600.0, trust_env=False) as client:
        with client.stream(
            "POST",
            "/v1/chat/completions",
            json={
                "model": model or "qwen2.5-coder:7b",
                "stream": True,
                "messages": messages,
                "temperature": temperature,
            },
        ) as resp:
            resp.raise_for_status()
            node = resp.headers.get("x-forge-node", "mesh")
            for raw_line in resp.iter_lines():
                if not raw_line or not raw_line.startswith("data: "):
                    continue
                payload = raw_line[6:].strip()
                if payload == "[DONE]":
                    break
                try:
                    obj = json.loads(payload)
                    tok = obj.get("choices", [{}])[0].get("delta", {}).get("content", "")
                    if tok:
                        chunks.append(tok)
                        token_count += 1
                        if on_progress and token_count % 40 == 0:
                            on_progress(node, token_count)
                except Exception:  # noqa: BLE001
                    continue
    text = "".join(chunks).strip()
    if not text:
        raise RuntimeError(f"Model '{model}' on node '{node}' returned an empty response (node may have restarted or timed out).")
    return text, node


def run_code_chat_turn(
    workspace_dir: Path,
    *,
    project: str,
    mode: str,
    model: str,
    messages: list[dict[str, str]],
    target_file: str = "",
    mesh_base_url: str = "http://127.0.0.1:8090",
    auto_fix: bool = True,
    max_fix_rounds: int = 1,
    on_progress: Any = None,
) -> dict[str, Any]:
    """Run one Discuss or Build turn; auto-creates project and self-fixes failing tests in Build mode."""
    auto_new = not project or project == "__auto__"
    tree_summary = "(new project — no files yet)"
    file_ctx = ""

    if not auto_new:
        proj_root = _safe_resolve(workspace_dir, project)
        if not proj_root.is_dir():
            raise FileNotFoundError(f"Project not found: {project}")
        tree_entries = list_tree(workspace_dir, project, "", max_items=60)
        tree_summary = "\n".join(f"- {e['path']} ({e['type']})" for e in tree_entries) or "(empty project)"
        if target_file:
            try:
                finfo = read_project_file(workspace_dir, project, target_file, max_bytes=12000)
                file_ctx = f"\nActive file `{target_file}`:\n```\n{finfo['content']}\n```\n"
            except Exception:  # noqa: BLE001
                file_ctx = ""

    if mode == "build":
        if auto_new:
            sys_prompt = (
                "You are an expert AI software engineer scaffolding a brand-new project from scratch.\n"
                "Choose a clean kebab-case project folder name and output it on its own line:\n"
                "===PROJECT: my-tool===\n\n"
                "Then output each file using this exact format (put ONLY the file path after FILE:):\n"
                "===FILE: src/app.py===\n"
                "print('hello')\n"
                "===END_FILE===\n"
                "Include a concise README.md, clean folder structure, and runnable unit tests."
            )
        else:
            sys_prompt = (
                f"You are an expert AI software engineer working inside project `{project}`.\n"
                f"Top-level files:\n{tree_summary}\n{file_ctx}\n"
                "Output each created or updated file using this exact format (put ONLY the file path after FILE:):\n"
                "===FILE: src/app.py===\n"
                "print('hello')\n"
                "===END_FILE===\n"
                "Briefly explain what you built."
            )
    else:
        scope = f"inside project `{project}`.\nTop-level files:\n{tree_summary}\n{file_ctx}" if not auto_new else "with the user on a new software idea."
        sys_prompt = (
            f"You are a senior Principal Architect pair-programming {scope}\n"
            "Discuss architecture, folder structure, trade-offs, and step-by-step plans concisely. Do NOT write files yet."
        )

    payload_msgs = [{"role": "system", "content": sys_prompt}] + messages[-12:]
    reply, node = _stream_mesh_completion(
        mesh_base_url,
        model=model or "qwen2.5-coder:7b",
        messages=payload_msgs,
        temperature=0.2 if mode == "build" else 0.5,
        on_progress=on_progress,
    )

    active_project = "" if auto_new else project
    files_written: list[str] = []
    created_project = False
    test_result: dict[str, Any] | None = None
    fix_rounds = 0

    if mode == "build":
        has_files = bool(FILE_BLOCK_RE.search(reply) or MD_FILE_BLOCK_RE.search(reply))
        if auto_new and has_files:
            tag_m = PROJECT_TAG_RE.search(reply)
            last_user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "new-project")
            cand = tag_m.group(1).strip().lower() if tag_m else _slug_project_name(last_user)
            if not PROJECT_NAME_RE.match(cand):
                cand = _slug_project_name(last_user)
            workspace_dir.mkdir(parents=True, exist_ok=True)
            base_cand = cand
            idx = 2
            while (workspace_dir / cand).exists():
                cand = f"{base_cand}-{idx}"
                idx += 1
            create_project(workspace_dir, cand)
            active_project = cand
            created_project = True

        if active_project:
            proj_root = _safe_resolve(workspace_dir, active_project)
            files_written = apply_file_blocks(proj_root, reply)

            # Auto-Test & Self-Fix Loop (resilient: never discards already-written files)
            if auto_fix and files_written:
                test_result = run_project_tests(workspace_dir, active_project)
                out_low = (test_result.get("output") or "").lower()
                no_tests = (
                    "no recognized test runner" in out_low
                    or test_result.get("exit_code") == 5
                    or "collected 0 items" in out_low
                )
                if not no_tests:
                    loop_msgs = list(payload_msgs) + [{"role": "assistant", "content": reply}]
                    while not test_result["ok"] and fix_rounds < max_fix_rounds:
                        fix_rounds += 1
                        err_snip = test_result.get("output", "")[-3000:]
                        loop_msgs.append(
                            {
                                "role": "user",
                                "content": (
                                    f"The test suite failed (attempt {fix_rounds}/{max_fix_rounds}):\n"
                                    f"```\n{err_snip}\n```\n"
                                    "Fix the failing code or tests and output ONLY the updated files using "
                                    "===FILE: path=== ... ===END_FILE=== blocks."
                                ),
                            }
                        )
                        try:
                            fix_reply, _ = _stream_mesh_completion(
                                mesh_base_url,
                                model=model or "qwen2.5-coder:7b",
                                messages=loop_msgs[-14:],
                                temperature=0.15,
                                on_progress=on_progress,
                            )
                        except Exception:  # noqa: BLE001
                            break
                        patched = apply_file_blocks(proj_root, fix_reply)
                        loop_msgs.append({"role": "assistant", "content": fix_reply})
                        for pf in patched:
                            if pf not in files_written:
                                files_written.append(pf)
                        if not patched:
                            break
                        test_result = run_project_tests(workspace_dir, active_project)

    diff_info = git_status_and_diff(workspace_dir, active_project) if (active_project and files_written) else None
    return {
        "ok": True,
        "node": node,
        "model": model,
        "mode": mode,
        "project": active_project,
        "created_project": created_project,
        "reply": reply,
        "files_written": files_written,
        "test_result": test_result,
        "fix_rounds": fix_rounds,
        "diff": diff_info,
    }


class CodeChatJobManager:
    """Runs Discuss & Build turns asynchronously with live step progress and SQLite history persistence."""

    def __init__(
        self,
        workspace_dir: Path,
        mesh_base_url: str = "http://127.0.0.1:8090",
        history: Any = None,
    ) -> None:
        self.workspace_dir = workspace_dir
        self.mesh_base_url = mesh_base_url.rstrip("/")
        self.history = history
        self._lock = threading.Lock()
        self._state: dict[str, Any] = {
            "job_id": None,
            "thread_id": None,
            "running": False,
            "stage": "Idle",
            "events": [],
            "started_ts": None,
            "elapsed_sec": 0.0,
            "result": None,
            "error": "",
        }

    def _log_event(self, stage: str, detail: str = "") -> None:
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        line = f"[{ts}] {stage}" + (f" — {detail}" if detail else "")
        with self._lock:
            self._state["stage"] = stage
            self._state["events"] = (self._state["events"] + [line])[-20:]

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            snap = dict(self._state)
            if snap["running"] and snap["started_ts"]:
                snap["elapsed_sec"] = round(time.time() - snap["started_ts"], 1)
            return snap

    def start(
        self,
        *,
        project: str,
        mode: str,
        model: str,
        messages: list[dict[str, str]],
        target_file: str = "",
        thread_id: str | None = None,
    ) -> tuple[bool, dict[str, Any]]:
        clean_proj = "" if (not project or project == "__auto__") else project
        last_user_msg = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
        tid = thread_id
        if self.history is not None:
            tid = self.history.ensure_thread(
                thread_id=tid,
                scope="code",
                project=clean_proj,
                title=f"Project: {clean_proj}" if clean_proj else (last_user_msg[:60] or "New Build"),
            )
            if last_user_msg:
                self.history.add_message(tid, role="user", content=last_user_msg, meta={"mode": mode, "model": model})

        with self._lock:
            if self._state["running"]:
                return False, self.snapshot()
            job_id = f"job-{int(time.time())}"
            self._state = {
                "job_id": job_id,
                "thread_id": tid,
                "running": True,
                "stage": f"Queued ({mode.upper()}) on {model}",
                "events": [f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] Started {mode.upper()} job on {model}"],
                "started_ts": time.time(),
                "elapsed_sec": 0.0,
                "result": None,
                "error": "",
            }

        def _worker() -> None:
            try:
                self._log_event("Streaming from " + model, "waiting for first token...")

                def _on_tok(node_name: str, count: int) -> None:
                    self._log_event(f"Writing code ({count} tokens)", f"node={node_name}")

                res = run_code_chat_turn(
                    self.workspace_dir,
                    project=project,
                    mode=mode,
                    model=model,
                    messages=messages,
                    target_file=target_file,
                    mesh_base_url=self.mesh_base_url,
                    on_progress=_on_tok,
                )
                if res.get("created_project"):
                    self._log_event("Created project", res.get("project", ""))
                    if self.history is not None and tid:
                        self.history.bind_thread_project(tid, res["project"])
                if res.get("files_written"):
                    self._log_event("Wrote files", ", ".join(res["files_written"]))
                tr = res.get("test_result")
                if tr and "No recognized test runner" not in tr.get("output", ""):
                    status = "PASS" if tr.get("ok") else "FAIL"
                    self._log_event(f"Tests {status}", f"auto-fix rounds: {res.get('fix_rounds', 0)}")
                self._log_event("Completed", f"via {res.get('node', 'mesh')}")

                if self.history is not None and tid:
                    self.history.add_message(
                        tid,
                        role="assistant",
                        content=res.get("reply", ""),
                        meta={
                            "node": res.get("node", "mesh"),
                            "model": model,
                            "mode": mode,
                            "project": res.get("project", ""),
                            "created_project": res.get("created_project", False),
                            "files_written": res.get("files_written", []),
                            "test_ok": tr.get("ok") if tr else None,
                            "fix_rounds": res.get("fix_rounds", 0),
                        },
                    )
                res["thread_id"] = tid
                with self._lock:
                    self._state["result"] = res
                    self._state["elapsed_sec"] = round(time.time() - (self._state["started_ts"] or time.time()), 1)
            except Exception as exc:  # noqa: BLE001
                self._log_event("Failed", str(exc))
                with self._lock:
                    self._state["error"] = str(exc)
            finally:
                with self._lock:
                    self._state["running"] = False

        threading.Thread(target=_worker, daemon=True).start()
        return True, self.snapshot()
