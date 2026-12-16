"""Multi-node OpenAI-compatible Mesh Router with SSE streaming, model-aware routing, and failover."""

from __future__ import annotations

import ipaddress
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import yaml

from .distributor import classify_intent, distribute_and_combine, select_best_node_and_model
from .feedback import FeedbackLoop, record_with_tokenmeter
from .history import HistoryStore
from .ui import MANIFEST_JSON, MOBILE_UI_HTML
from .distiller import distill_last_user_message, distill_prompt
from .memory import UserMemoryStore, ensure_system_persona
from .vce import ShadowMemoryWorker, VirtualContextEngine
from .workspace import (
    CodeAgentController,
    CodeChatJobManager,
    clone_github_repo,
    create_project,
    git_status_and_diff,
    list_projects,
    list_tree,
    read_project_file,
    run_code_chat_turn,
    run_project_tests,
)


@dataclass
class MeshNode:
    name: str
    provider: str           # "ollama" | "openai"
    base_url: str
    tier: str = "fast"      # "cache" | "heavy" | "medium" | "fast"
    priority: int = 10
    default_model: str = ""
    enabled: bool = True


@dataclass
class NodeStatus:
    name: str
    base_url: str
    tier: str
    priority: int
    healthy: bool
    latency_ms: float
    models: list[str]
    error: str = ""


def _bypass_proxy(base_url: str) -> bool:
    host = (urlparse(base_url).hostname or "").lower()
    return host in {"localhost", "127.0.0.1", "::1"} or host.startswith(("100.", "192.168.", "10.", "172."))


def verify_premises_egress(base_url: str, payload: str = "") -> tuple[bool, str]:
    """Enforce zero-egress premises policy via local-egress-guard (or built-in RFC1918/CGNAT fallback)."""
    mode = os.environ.get("LOCALFOUNDRY_EGRESS_MODE", "STRICT_LOCAL_ONLY").strip().upper()
    sibling = Path(__file__).resolve().parents[3] / "local-egress-guard"
    if sibling.is_dir() and str(sibling) not in sys.path:
        sys.path.insert(0, str(sibling))
    try:
        from guard import EgressGuard  # type: ignore[import-not-found]

        dec = EgressGuard(mode=mode).inspect(base_url, payload=payload)
        return dec.allowed, f"{dec.verdict}: {dec.reason}"
    except Exception:
        pass

    # Standalone zero-dep fallback matching local-egress-guard STRICT_LOCAL_ONLY rules
    host = (urlparse(base_url).hostname or "").strip().lower().strip("[]")
    if host in {"localhost", "ip6-localhost"} or host.endswith((".local", ".ts.net")):
        return True, "ALLOWED_LOCAL"
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_loopback or ip.is_private or ip.is_link_local:
            return True, "ALLOWED_LOCAL"
        if isinstance(ip, ipaddress.IPv4Address) and ip in ipaddress.ip_network("100.64.0.0/10"):
            return True, "ALLOWED_LOCAL"
    except ValueError:
        pass
    if mode == "STRICT_LOCAL_ONLY":
        return False, f"BLOCKED_STRICT_LOCAL: Refused outbound LLM traffic to non-premises host '{host}'"
    return True, "ALLOWED_GATED"


def resolve_keep_alive(model_name: str, requested: str | int | None = None) -> str | int:
    """Scale-to-zero / Cold-Start memory policy for Ollama models.

    When LOCALFOUNDRY_COLD_START=1 (or requested=0), models unload immediately
    after completing a task (0 MB idle RAM) and wake on demand for the next task.
    """
    if requested is not None and requested != "":
        return requested
    cold = os.environ.get("LOCALFOUNDRY_COLD_START", "").strip().lower()
    if cold in {"1", "true", "yes", "strict"}:
        return 0
    env_ka = os.environ.get("LOCALFOUNDRY_KEEP_ALIVE", "").strip()
    if env_ka:
        return 0 if env_ka == "0" else env_ka
    lower = (model_name or "").lower()
    if any(tag in lower for tag in ("moondream", "vl", "vision", "7b", "14b", "30b", "coder")):
        return "30s"
    return "2m"


def _dynamic_num_ctx(messages: list[dict[str, Any]], requested_max_tokens: int) -> int:
    """Right-size num_ctx per workload: 4096 for snappy chat, 8192 for coding, 16384 only for large payloads."""
    from .vce import estimate_messages_tokens

    in_tok = estimate_messages_tokens(messages)
    total = in_tok + min(requested_max_tokens, 4096)
    if in_tok > 6144 or total > 8192:
        return 16384
    if in_tok <= 1500 and requested_max_tokens <= 2048:
        return 4096
    return 8192


def load_nodes_config(path: Path) -> tuple[str, int, list[MeshNode]]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    srv = raw.get("server", {})
    host = srv.get("host", "127.0.0.1")
    port = int(srv.get("port", 8090))
    nodes = [MeshNode(**n) for n in raw.get("nodes", [])]
    return host, port, nodes


def _normalize_messages_for_ollama(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert OpenAI multimodal content arrays (`image_url`) into Ollama `/api/chat` `images`."""
    out: list[dict[str, Any]] = []
    for m in messages:
        content = m.get("content")
        if not isinstance(content, list):
            out.append(m)
            continue
        texts: list[str] = []
        images: list[str] = []
        for part in content:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "text":
                texts.append(str(part.get("text", "")))
            elif part.get("type") == "image_url":
                url = str((part.get("image_url") or {}).get("url", ""))
                if "," in url:
                    url = url.split(",", 1)[1]
                if url:
                    images.append(url)
        nm: dict[str, Any] = {"role": m.get("role", "user"), "content": "\n".join(texts).strip()}
        if images:
            nm["images"] = images
        out.append(nm)
    return out


class MeshRouter:
    def __init__(
        self,
        nodes: list[MeshNode],
        *,
        workspace_dir: Path | None = None,
        feedback: FeedbackLoop | None = None,
    ) -> None:
        self.nodes = sorted([n for n in nodes if n.enabled], key=lambda n: n.priority)
        self.workspace_dir = workspace_dir
        self.feedback = feedback
        self._model_cache: dict[str, tuple[float, list[str]]] = {}

    def smart_select(self, messages: list[dict[str, Any]]) -> tuple[MeshNode | None, str, str]:
        """Auto-select the most efficient node + model based on prompt intent (including vision)."""
        has_image = any(
            isinstance(m.get("content"), list)
            and any(isinstance(p, dict) and p.get("type") == "image_url" for p in m["content"])
            for m in messages
        )
        if has_image:
            intent = "vision"
        else:
            last_user = next((str(m.get("content", "")) for m in reversed(messages) if m.get("role") == "user"), "")
            intent = classify_intent(last_user)
        statuses = self.fleet_status()
        best_status, best_model, reason = select_best_node_and_model(statuses, intent)
        if not best_status:
            return None, "", reason
        node = next((n for n in self.nodes if n.name == best_status.name), None)
        return node, best_model, reason

    def probe_node(self, node: MeshNode, timeout: float = 2.0) -> NodeStatus:
        t0 = time.perf_counter()
        base = node.base_url.rstrip("/")
        try:
            with httpx.Client(base_url=base, timeout=timeout, trust_env=not _bypass_proxy(base)) as client:
                if node.provider == "ollama":
                    r = client.get("/api/tags")
                    r.raise_for_status()
                    models = [m["name"] for m in r.json().get("models", []) if "name" in m]
                else:
                    r = client.get("/v1/models")
                    r.raise_for_status()
                    models = [m["id"] for m in r.json().get("data", []) if "id" in m]
            ms = round((time.perf_counter() - t0) * 1000, 1)
            self._model_cache[node.name] = (time.time(), models)
            return NodeStatus(
                name=node.name,
                base_url=base,
                tier=node.tier,
                priority=node.priority,
                healthy=True,
                latency_ms=ms,
                models=models,
            )
        except Exception as exc:  # noqa: BLE001
            ms = round((time.perf_counter() - t0) * 1000, 1)
            return NodeStatus(
                name=node.name,
                base_url=base,
                tier=node.tier,
                priority=node.priority,
                healthy=False,
                latency_ms=ms,
                models=[],
                error=str(exc),
            )

    def fleet_status(self) -> list[NodeStatus]:
        if not self.nodes:
            return []
        with ThreadPoolExecutor(max_workers=len(self.nodes)) as pool:
            return list(pool.map(self.probe_node, self.nodes))

    def fleet_loaded_models(self) -> list[dict[str, Any]]:
        """Query Ollama /api/ps across every node to report active RAM usage."""
        loaded: list[dict[str, Any]] = []
        for node in self.nodes:
            if node.provider != "ollama":
                continue
            base = node.base_url.rstrip("/")
            try:
                with httpx.Client(base_url=base, timeout=3.0, trust_env=not _bypass_proxy(base)) as client:
                    r = client.get("/api/ps")
                    if r.status_code == 200:
                        for m in r.json().get("models", []):
                            loaded.append({
                                "node": node.name,
                                "model": m.get("name", ""),
                                "size_mb": round(int(m.get("size", 0)) / (1024 * 1024), 1),
                                "expires_at": m.get("expires_at", ""),
                            })
            except Exception:
                continue
        return loaded

    def sleep_all_models(self) -> dict[str, Any]:
        """Unload all loaded models across the fleet (keep_alive=0 -> 0 MB idle RAM)."""
        loaded = self.fleet_loaded_models()
        unloaded: list[str] = []
        for item in loaded:
            node = next((n for n in self.nodes if n.name == item["node"]), None)
            if not node:
                continue
            base = node.base_url.rstrip("/")
            try:
                with httpx.Client(base_url=base, timeout=5.0, trust_env=not _bypass_proxy(base)) as client:
                    client.post("/api/generate", json={"model": item["model"], "keep_alive": 0})
                    unloaded.append(f"{node.name}/{item['model']} ({item['size_mb']} MB freed)")
            except Exception:
                continue
        return {"unloaded": unloaded, "count": len(unloaded)}

    def _refresh_model_cache_if_stale(self, ttl: float = 30.0) -> None:
        now = time.time()
        for node in self.nodes:
            cached = self._model_cache.get(node.name)
            if not cached or (now - cached[0]) > ttl:
                self.probe_node(node, timeout=1.5)

    def ordered_candidates(
        self,
        preferred_tier: str | None = None,
        requested_model: str | None = None,
    ) -> list[MeshNode]:
        base = list(self.nodes)
        if preferred_tier:
            base = [n for n in base if n.tier == preferred_tier] + [n for n in base if n.tier != preferred_tier]

        if requested_model and requested_model != "auto":
            has_model = [n for n in base if requested_model in self._model_cache.get(n.name, (0.0, []))[1]]
            rest = [n for n in base if n not in has_model]
            return has_model + rest
        return base

    def _resolve_ollama_model(self, client: httpx.Client, node: MeshNode, requested: str | None) -> str:
        if requested and requested != "auto":
            return requested
        if node.default_model:
            return node.default_model
        tags = client.get("/api/tags", timeout=5.0)
        tags.raise_for_status()
        avail = [m["name"] for m in tags.json().get("models", [])]
        if not avail:
            raise RuntimeError(f"No models installed on {node.name}")
        return avail[0]

    def route_chat(
        self,
        body: dict[str, Any],
        *,
        preferred_tier: str | None = None,
    ) -> tuple[dict[str, Any], str, float]:
        """Try nodes in model/tier/priority order with automatic failover (non-streaming)."""
        req_model = body.get("model")
        if req_model and req_model != "auto":
            self._refresh_model_cache_if_stale()

        errors: list[str] = []
        for node in self.ordered_candidates(preferred_tier, requested_model=req_model):
            t0 = time.perf_counter()
            base = node.base_url.rstrip("/")
            allowed_egress, egress_reason = verify_premises_egress(base, payload=json.dumps(body.get("messages", [])))
            if not allowed_egress:
                errors.append(f"{node.name}: {egress_reason}")
                continue
            try:
                with httpx.Client(base_url=base, timeout=300.0, trust_env=not _bypass_proxy(base)) as client:
                    if node.provider == "ollama":
                        model = self._resolve_ollama_model(client, node, req_model)
                        msgs = _normalize_messages_for_ollama(body.get("messages", []))
                        max_tok = int(body.get("max_tokens", 4096))
                        payload = {
                            "model": model,
                            "messages": msgs,
                            "stream": False,
                            "keep_alive": resolve_keep_alive(model, body.get("keep_alive")),
                            "options": {
                                "temperature": body.get("temperature", 0.7),
                                "num_predict": max_tok,
                                "num_ctx": _dynamic_num_ctx(msgs, max_tok),
                                "repeat_penalty": 1.15,
                            },
                        }
                        r = client.post("/api/chat", json=payload)
                        r.raise_for_status()
                        data = r.json()
                        p_tok = int(data.get("prompt_eval_count", 0))
                        c_tok = int(data.get("eval_count", 0))
                        response_obj = {
                            "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
                            "object": "chat.completion",
                            "created": int(time.time()),
                            "model": model,
                            "choices": [
                                {
                                    "index": 0,
                                    "message": data.get("message", {"role": "assistant", "content": ""}),
                                    "finish_reason": "stop",
                                }
                            ],
                            "usage": {
                                "prompt_tokens": p_tok,
                                "completion_tokens": c_tok,
                                "total_tokens": p_tok + c_tok,
                            },
                        }
                    else:
                        r = client.post("/v1/chat/completions", json=body)
                        r.raise_for_status()
                        response_obj = r.json()
                        usage = response_obj.get("usage", {})
                        p_tok = int(usage.get("prompt_tokens", 0))
                        c_tok = int(usage.get("completion_tokens", 0))
                        model = response_obj.get("model", req_model or "unknown")

                elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
                if self.workspace_dir and (p_tok or c_tok):
                    record_with_tokenmeter(
                        model=model,
                        input_tokens=p_tok,
                        output_tokens=c_tok,
                        workspace_dir=self.workspace_dir,
                        feedback=self.feedback,
                    )
                return response_obj, node.name, elapsed_ms
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{node.name}: {exc}")

        raise RuntimeError("All mesh nodes failed: " + " | ".join(errors))

    def stream_chat_sse(
        self,
        body: dict[str, Any],
        *,
        preferred_tier: str | None = None,
    ) -> tuple[str, Iterator[bytes]]:
        """Route streaming chat completions and yield OpenAI-compatible SSE bytes."""
        req_model = body.get("model")
        route_reason = f"explicit={req_model}"
        if not req_model or req_model == "auto":
            smart_node, smart_model, route_reason = self.smart_select(body.get("messages", []))
            if smart_node and smart_model:
                candidates = [smart_node] + [n for n in self.nodes if n.name != smart_node.name]
                req_model = smart_model
            else:
                candidates = self.ordered_candidates(preferred_tier, requested_model=req_model)
        else:
            self._refresh_model_cache_if_stale()
            candidates = self.ordered_candidates(preferred_tier, requested_model=req_model)

        selected_node: MeshNode | None = None
        selected_model = req_model or ""
        errors: list[str] = []

        for node in candidates:
            status = self.probe_node(node, timeout=2.0)
            if not status.healthy:
                errors.append(f"{node.name}: {status.error}")
                continue
            if req_model and req_model != "auto" and status.models and req_model not in status.models:
                continue
            selected_node = node
            selected_model = (
                req_model
                if (req_model and req_model != "auto")
                else (node.default_model or (status.models[0] if status.models else ""))
            )
            break

        if not selected_node:
            # Fallback to any healthy node if requested model wasn't explicitly listed
            for node in candidates:
                status = self.probe_node(node, timeout=2.0)
                if status.healthy and status.models:
                    selected_node = node
                    selected_model = status.models[0]
                    break

        if not selected_node:
            raise RuntimeError("No healthy mesh node available: " + " | ".join(errors))

        node_to_use = selected_node
        model_to_use = selected_model
        base = node_to_use.base_url.rstrip("/")
        chat_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
        created = int(time.time())

        def _gen() -> Iterator[bytes]:
            with httpx.Client(base_url=base, timeout=300.0, trust_env=not _bypass_proxy(base)) as client:
                if node_to_use.provider == "ollama":
                    msgs = body.get("messages", [])
                    max_tok = int(body.get("max_tokens", 4096))
                    payload = {
                        "model": model_to_use,
                        "messages": msgs,
                        "stream": True,
                        "options": {
                            "temperature": body.get("temperature", 0.7),
                            "num_predict": max_tok,
                            "num_ctx": _dynamic_num_ctx(msgs, max_tok),
                            "repeat_penalty": 1.15,
                        },
                    }
                    with client.stream("POST", "/api/chat", json=payload) as resp:
                        resp.raise_for_status()
                        for line in resp.iter_lines():
                            if not line:
                                continue
                            obj = json.loads(line)
                            piece = obj.get("message", {}).get("content", "")
                            done = bool(obj.get("done", False))
                            if piece:
                                chunk = {
                                    "id": chat_id,
                                    "object": "chat.completion.chunk",
                                    "created": created,
                                    "model": model_to_use,
                                    "choices": [
                                        {
                                            "index": 0,
                                            "delta": {"content": piece},
                                            "finish_reason": None,
                                        }
                                    ],
                                }
                                yield f"data: {json.dumps(chunk)}\n\n".encode("utf-8")
                            if done:
                                end_chunk = {
                                    "id": chat_id,
                                    "object": "chat.completion.chunk",
                                    "created": created,
                                    "model": model_to_use,
                                    "choices": [
                                        {
                                            "index": 0,
                                            "delta": {},
                                            "finish_reason": "stop",
                                        }
                                    ],
                                }
                                yield f"data: {json.dumps(end_chunk)}\n\n".encode("utf-8")
                                yield b"data: [DONE]\n\n"
                                return
                else:
                    stream_body = dict(body, stream=True)
                    with client.stream("POST", "/v1/chat/completions", json=stream_body) as resp:
                        resp.raise_for_status()
                        for raw_line in resp.iter_lines():
                            if raw_line:
                                yield (raw_line + "\n\n").encode("utf-8")

        return f"{node_to_use.name} ({route_reason})", _gen()


def _find_content_engine_dir(workspace_dir: Path | None) -> Path | None:
    candidates = []
    if workspace_dir:
        candidates.append(workspace_dir / "local-content-engine")
    candidates.append(Path.home() / "local-content-engine")
    for c in candidates:
        if c.is_dir():
            return c
    return None


def _list_recent_drafts(workspace_dir: Path | None, limit: int = 10) -> list[dict[str, Any]]:
    ce_dir = _find_content_engine_dir(workspace_dir)
    if not ce_dir:
        return []
    drafts_root = ce_dir / "drafts"
    if not drafts_root.is_dir():
        return []
    dirs = sorted([p for p in drafts_root.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True)
    items: list[dict[str, Any]] = []
    for d in dirs[:limit]:
        meta: dict[str, Any] = {}
        meta_file = d / "meta.json"
        if meta_file.is_file():
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                meta = {}
        post_md = (d / "post.md").read_text(encoding="utf-8", errors="ignore") if (d / "post.md").is_file() else ""
        li_txt = (
            (d / "social" / "linkedin.txt").read_text(encoding="utf-8", errors="ignore").strip()
            if (d / "social" / "linkedin.txt").is_file()
            else ""
        )
        x_txt = (
            (d / "social" / "x.txt").read_text(encoding="utf-8", errors="ignore").strip()
            if (d / "social" / "x.txt").is_file()
            else ""
        )
        items.append(
            {
                "slug": d.name,
                "title": meta.get("title", d.name),
                "category": meta.get("category", ""),
                "model_used": meta.get("model_used", ""),
                "markdown": post_md,
                "linkedin": li_txt,
                "x": x_txt,
            }
        )
    return items


class _PipelineController:
    def __init__(self, workspace_dir: Path | None) -> None:
        self.workspace_dir = workspace_dir
        self._lock = threading.Lock()
        self.running = False
        self.started_at: str | None = None
        self.last_exit_code: int | None = None
        self.last_message: str = "Ready to generate Blog + LinkedIn + X drafts."

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "running": self.running,
                "started_at": self.started_at,
                "last_exit_code": self.last_exit_code,
                "last_message": self.last_message,
            }

    def trigger(
        self,
        category: str | None = None,
        *,
        github_url: str | None = None,
        topic: str | None = None,
        angle: str | None = None,
    ) -> tuple[bool, str]:
        if category not in {None, "", "oss", "tech", "leadership"}:
            return False, "Invalid category. Allowed: oss, tech, leadership."
        if github_url and not github_url.startswith(("https://github.com/", "http://github.com/")):
            return False, "GitHub URL must start with https://github.com/owner/repo"
        ce_dir = _find_content_engine_dir(self.workspace_dir)
        if not ce_dir:
            return False, "local-content-engine directory not found on this node."
        exe = ce_dir / ".venv" / "bin" / "content-engine"
        if not exe.is_file():
            return False, f"content-engine CLI not found at {exe}."

        label = github_url or topic or category or "auto"
        with self._lock:
            if self.running:
                return False, "Pipeline is already running."
            self.running = True
            self.started_at = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
            self.last_message = f"Running content-engine ({label})..."

        cmd = [str(exe), "run"]
        if github_url:
            cmd.extend(["--github-url", github_url])
        elif topic:
            cmd.extend(["--topic", topic])
            if angle:
                cmd.extend(["--angle", angle])
            if category:
                cmd.extend(["--category", category])
        elif category:
            cmd.extend(["--category", category])

        def _worker() -> None:
            try:
                proc = subprocess.run(cmd, cwd=str(ce_dir), capture_output=True, text=True, timeout=600, check=False)
                tail = (proc.stdout or proc.stderr).strip().splitlines()[-3:]
                msg = " | ".join(line.strip() for line in tail) if tail else f"Exited with code {proc.returncode}"
                with self._lock:
                    self.last_exit_code = proc.returncode
                    self.last_message = msg[:300]
            except Exception as exc:  # noqa: BLE001
                with self._lock:
                    self.last_exit_code = 1
                    self.last_message = f"Error: {exc}"
            finally:
                with self._lock:
                    self.running = False

        threading.Thread(target=_worker, daemon=True).start()
        return True, f"Started pipeline ({label})."


def _add_custom_topic(
    workspace_dir: Path | None,
    *,
    category: str,
    title: str,
    angle: str,
    tags: list[str],
) -> tuple[bool, str]:
    ce_dir = _find_content_engine_dir(workspace_dir)
    if not ce_dir:
        return False, "local-content-engine directory not found on this node."
    topics_file = ce_dir / "config" / "topics.yaml"
    if not topics_file.is_file():
        return False, f"topics.yaml not found at {topics_file}."

    list_key = "tech_topics" if category == "tech" else "leadership_topics"
    data = yaml.safe_load(topics_file.read_text(encoding="utf-8")) or {}
    entries = list(data.get(list_key, []))
    slug_id = "".join(c if c.isalnum() else "-" for c in title.lower()).strip("-")[:48] or f"topic-{int(time.time())}"
    entries.insert(
        0,
        {
            "id": slug_id,
            "title": title,
            "angle": angle,
            "tags": tags[:4] if tags else [category],
        },
    )
    data[list_key] = entries
    topics_file.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return True, f"Saved topic '{title}' to {list_key}!"


def _load_dotenv_file(env_path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if not env_path.is_file():
        return env
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def _publish_saved_draft(workspace_dir: Path | None, *, slug: str, target: str) -> tuple[bool, str]:
    ce_dir = _find_content_engine_dir(workspace_dir)
    if not ce_dir:
        return False, "local-content-engine not found on this node."
    draft_dir = ce_dir / "drafts" / slug
    md_file = draft_dir / "post.md"
    if not md_file.is_file():
        return False, f"Draft '{slug}' not found."

    env = _load_dotenv_file(ce_dir / ".env")
    meta: dict[str, Any] = {}
    if (draft_dir / "meta.json").is_file():
        meta = json.loads((draft_dir / "meta.json").read_text(encoding="utf-8"))
    raw_md = md_file.read_text(encoding="utf-8")
    body_md = raw_md.split("---\n", 2)[2].strip() if raw_md.startswith("---\n") and raw_md.count("---\n") >= 2 else raw_md
    title = meta.get("title") or slug.replace("-", " ").title()
    summary = meta.get("summary") or title[:150]
    tags = meta.get("tags") or ["opensource", "localllm"]
    canonical = meta.get("canonical_url") or ""

    if target == "devto":
        key = env.get("DEVTO_API_KEY", "")
        if not key:
            return False, "DEVTO_API_KEY not set in ~/local-content-engine/.env"
        payload: dict[str, Any] = {
            "article": {
                "title": title,
                "body_markdown": body_md,
                "published": False,
                "tags": tags[:4],
                "description": summary,
            }
        }
        if canonical:
            payload["article"]["canonical_url"] = canonical
        with httpx.Client(timeout=25.0) as client:
            r = client.post(
                "https://dev.to/api/articles",
                json=payload,
                headers={"api-key": key, "Content-Type": "application/json"},
            )
            r.raise_for_status()
            return True, f"Created Dev.to draft: {r.json().get('url', 'https://dev.to/dashboard')}"

    if target == "hashnode":
        token = env.get("HASHNODE_TOKEN", "")
        pub_id = env.get("HASHNODE_PUBLICATION_ID", "")
        if not token or not pub_id:
            return False, "HASHNODE_TOKEN or HASHNODE_PUBLICATION_ID not set in ~/local-content-engine/.env"
        query = """
        mutation CreateDraft($input: CreateDraftInput!) {
          createDraft(input: $input) { draft { id title } }
        }
        """
        variables = {
            "input": {
                "title": title,
                "subtitle": summary,
                "publicationId": pub_id,
                "contentMarkdown": body_md,
                "tags": [{"slug": t, "name": t} for t in tags[:4]],
            }
        }
        with httpx.Client(timeout=25.0) as client:
            r = client.post(
                "https://gql.hashnode.com",
                json={"query": query, "variables": variables},
                headers={"Authorization": token, "Content-Type": "application/json"},
            )
            r.raise_for_status()
            data = r.json()
            if data.get("errors"):
                return False, str(data["errors"])
            did = data["data"]["createDraft"]["draft"]["id"]
            return True, f"Created Hashnode draft: https://hashnode.com/draft/{did}"

    return False, f"Unknown publish target: {target}"


def run_mesh_server(
    host: str,
    port: int,
    router: MeshRouter,
    *,
    projects_dir: Path | None = None,
) -> None:
    ws_root = router.workspace_dir or Path.home()
    code_root = (projects_dir or (Path.home() / "projects")).expanduser()
    code_root.mkdir(parents=True, exist_ok=True)
    history = HistoryStore(Path.cwd() / "data" / "history.db")
    memory_store = UserMemoryStore(Path.cwd() / "data" / "memory.db")
    shadow_worker = ShadowMemoryWorker(mesh_base_url=f"http://127.0.0.1:{port}")
    vce = VirtualContextEngine(max_input_tokens=6144, shadow_worker=shadow_worker)
    pipeline = _PipelineController(ws_root)
    code_agent = CodeAgentController(code_root, mesh_base_url=f"http://127.0.0.1:{port}")
    code_jobs = CodeChatJobManager(code_root, mesh_base_url=f"http://127.0.0.1:{port}", history=history)

    class Handler(BaseHTTPRequestHandler):
        def _cors_headers(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header(
                "Access-Control-Allow-Headers",
                "Authorization, Content-Type, x-forge-tier, x-forge-vce, x-forge-distill, x-forge-persona, x-forge-session",
            )
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")

        def _send_json(self, code: int, payload: Any, extra_headers: dict[str, str] | None = None) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self._cors_headers()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def do_DELETE(self) -> None:  # noqa: N802
            if self.path.startswith("/api/memory/"):
                raw_id = self.path.rsplit("/", 1)[-1]
                try:
                    deleted = memory_store.delete_memory(int(raw_id))
                    self._send_json(200, {"ok": True, "deleted": deleted})
                except ValueError:
                    self._send_json(400, {"ok": False, "error": "invalid memory id"})
                return
            self._send_json(404, {"error": "Not found"})

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(204)
            self._cors_headers()
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            if self.path in {"/", "/ui", "/ui/"}:
                raw = MOBILE_UI_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            if self.path == "/manifest.json":
                raw = MANIFEST_JSON.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/manifest+json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            if self.path == "/api/memory":
                self._send_json(200, {"ok": True, "memories": memory_store.list_memories()})
                return
            if self.path == "/api/drafts":
                self._send_json(200, {"drafts": _list_recent_drafts(router.workspace_dir)})
                return
            if self.path == "/api/pipeline/status":
                self._send_json(200, pipeline.status())
                return
            if self.path.startswith("/api/history/threads"):
                qs = parse_qs(urlparse(self.path).query)
                scope = (qs.get("scope") or [None])[0]
                proj = qs.get("project", [None])[0]
                self._send_json(200, {"threads": history.list_threads(scope=scope, project=proj)})
                return
            if self.path.startswith("/api/history/messages"):
                qs = parse_qs(urlparse(self.path).query)
                tid = (qs.get("thread_id") or [""])[0]
                if not tid:
                    self._send_json(400, {"error": "thread_id required"})
                    return
                self._send_json(200, {"thread_id": tid, "messages": history.get_messages(tid)})
                return
            if self.path == "/api/code/projects":
                self._send_json(200, {"projects": list_projects(code_root), "root": str(code_root)})
                return
            if self.path == "/api/code/status":
                self._send_json(200, code_agent.status())
                return
            if self.path == "/api/code/job":
                self._send_json(200, code_jobs.snapshot())
                return
            if self.path.startswith("/api/code/tree"):
                qs = parse_qs(urlparse(self.path).query)
                proj = (qs.get("project") or [""])[0]
                rel = (qs.get("dir") or [""])[0]
                try:
                    self._send_json(200, {"entries": list_tree(code_root, proj, rel)})
                except Exception as exc:  # noqa: BLE001
                    self._send_json(400, {"error": str(exc)})
                return
            if self.path.startswith("/api/code/file"):
                qs = parse_qs(urlparse(self.path).query)
                proj = (qs.get("project") or [""])[0]
                rel = (qs.get("path") or [""])[0]
                try:
                    self._send_json(200, read_project_file(code_root, proj, rel))
                except Exception as exc:  # noqa: BLE001
                    self._send_json(400, {"error": str(exc)})
                return
            if self.path.startswith("/api/code/diff"):
                qs = parse_qs(urlparse(self.path).query)
                proj = (qs.get("project") or [""])[0]
                try:
                    self._send_json(200, git_status_and_diff(code_root, proj))
                except Exception as exc:  # noqa: BLE001
                    self._send_json(400, {"error": str(exc)})
                return
            if self.path == "/health":
                statuses = [asdict(s) for s in router.fleet_status()]
                ok = any(s["healthy"] for s in statuses)
                self._send_json(200 if ok else 503, {"ok": ok, "nodes": statuses})
                return
            if self.path in {"/v1/models", "/models"}:
                seen: set[str] = set()
                models = []
                for s in router.fleet_status():
                    if s.healthy:
                        for m in s.models:
                            if m not in seen:
                                seen.add(m)
                                models.append({"id": m, "object": "model", "owned_by": s.name})
                self._send_json(200, {"object": "list", "data": models})
                return
            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path == "/api/pipeline/run":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                ok, msg = pipeline.trigger(
                    body.get("category"),
                    github_url=(str(body.get("github_url") or "").strip() or None),
                    topic=(str(body.get("topic") or "").strip() or None),
                    angle=(str(body.get("angle") or "").strip() or None),
                )
                self._send_json(202 if ok else 409, {"ok": ok, "message": msg})
                return
            if self.path == "/api/topics":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                ok, msg = _add_custom_topic(
                    router.workspace_dir,
                    category=body.get("category", "tech"),
                    title=str(body.get("title", "")).strip(),
                    angle=str(body.get("angle", "")).strip(),
                    tags=list(body.get("tags", [])),
                )
                self._send_json(200 if ok else 400, {"ok": ok, "message": msg})
                return
            if self.path == "/api/drafts/publish":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                try:
                    ok, detail = _publish_saved_draft(
                        router.workspace_dir,
                        slug=str(body.get("slug", "")).strip(),
                        target=str(body.get("target", "")).strip(),
                    )
                    self._send_json(200 if ok else 400, {"ok": ok, "detail": detail})
                except Exception as exc:  # noqa: BLE001
                    self._send_json(500, {"ok": False, "detail": str(exc)})
                return
            if self.path == "/api/code/create":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                ok, msg = create_project(code_root, str(body.get("name") or ""))
                self._send_json(201 if ok else 400, {"ok": ok, "message": msg})
                return
            if self.path == "/api/code/clone":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                ok, msg = clone_github_repo(code_root, str(body.get("github_url") or ""))
                self._send_json(201 if ok else 400, {"ok": ok, "message": msg})
                return
            if self.path == "/api/history/messages":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                scope = str(body.get("scope") or "chat")
                project = str(body.get("project") or "")
                role = str(body.get("role") or "user")
                content = str(body.get("content") or "")
                tid = history.ensure_thread(
                    thread_id=body.get("thread_id"),
                    scope=scope,
                    project=project,
                    title=content[:60] if role == "user" and content else "New Conversation",
                )
                mid = history.add_message(
                    tid,
                    role=role,
                    content=content,
                    meta=dict(body.get("meta") or {}),
                    title_hint=content[:60] if role == "user" else "",
                )
                self._send_json(201, {"ok": True, "thread_id": tid, "message_id": mid})
                return
            if self.path == "/api/history/clear":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                tid = str(body.get("thread_id") or "").strip()
                if tid:
                    history.clear_thread(tid)
                self._send_json(200, {"ok": True})
                return
            if self.path == "/api/code/job":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                ok, snap = code_jobs.start(
                    project=str(body.get("project") or "").strip(),
                    mode=str(body.get("mode") or "build").strip(),
                    model=str(body.get("model") or "qwen2.5-coder:7b").strip(),
                    messages=list(body.get("messages") or []),
                    target_file=str(body.get("target_file") or "").strip(),
                    thread_id=str(body.get("thread_id") or "").strip() or None,
                )
                self._send_json(202 if ok else 409, snap)
                return
            if self.path == "/api/code/chat":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                try:
                    res = run_code_chat_turn(
                        code_root,
                        project=str(body.get("project") or "").strip(),
                        mode=str(body.get("mode") or "discuss").strip(),
                        model=str(body.get("model") or "qwen2.5-coder:7b").strip(),
                        messages=list(body.get("messages") or []),
                        target_file=str(body.get("target_file") or "").strip(),
                        mesh_base_url=f"http://127.0.0.1:{port}",
                    )
                    self._send_json(200, res)
                except Exception as exc:  # noqa: BLE001
                    self._send_json(400, {"ok": False, "error": str(exc)})
                return
            if self.path == "/api/code/run":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                ok, msg = code_agent.trigger(
                    project=str(body.get("project") or "").strip(),
                    prompt=str(body.get("prompt") or "").strip(),
                    model=str(body.get("model") or "qwen2.5-coder:7b").strip(),
                    target_file=str(body.get("target_file") or "").strip(),
                )
                self._send_json(202 if ok else 409, {"ok": ok, "message": msg})
                return
            if self.path == "/api/code/test":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                try:
                    self._send_json(200, run_project_tests(code_root, str(body.get("project") or "").strip()))
                except Exception as exc:  # noqa: BLE001
                    self._send_json(400, {"ok": False, "output": str(exc)})
                return
            if self.path == "/api/mesh/distribute":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                prompt = str(body.get("prompt") or "").strip()
                if not prompt:
                    self._send_json(400, {"ok": False, "error": "prompt is required"})
                    return
                try:
                    res = distribute_and_combine(router, prompt, subtasks=body.get("subtasks"))
                    self._send_json(200, res)
                except Exception as exc:  # noqa: BLE001
                    self._send_json(502, {"ok": False, "error": str(exc)})
                return
            if self.path == "/api/memory":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                fact = str(body.get("fact") or "").strip()
                category = str(body.get("category") or "general").strip()
                if not fact:
                    self._send_json(400, {"ok": False, "error": "fact is required"})
                    return
                item = memory_store.add_memory(fact, category=category)
                self._send_json(200, {"ok": True, "memory": item})
                return
            if self.path == "/api/distill":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                prompt = str(body.get("prompt") or "")
                res = distill_prompt(prompt)
                self._send_json(200, {"ok": True, **res.to_dict()})
                return
            if self.path not in {"/v1/chat/completions", "/chat/completions"}:
                self._send_json(404, {"error": "Not found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            tier = self.headers.get("x-forge-tier")
            session_id = self.headers.get("x-forge-session") or "default"

            # 1. Incoming Bulky Prompt Distiller (Stage 1 deterministic + optional Stage 2 fast semantic)
            vce_headers: dict[str, str] = {}
            distill_mode = self.headers.get("x-forge-distill", "auto").lower()
            if distill_mode != "off" and isinstance(body.get("messages"), list):
                def _fast_semantic_compress(bulky_text: str) -> str:
                    comp_body = {
                        "model": "auto",
                        "temperature": 0.1,
                        "max_tokens": 220,
                        "messages": [
                            {
                                "role": "system",
                                "content": (
                                    "Compress the user's bulky prompt into a tight, high-signal brief "
                                    "(Goal, Key Facts/Constraints, Exact Question). Preserve all numbers, "
                                    "URLs, file names, and technical terms verbatim. Output only the brief."
                                ),
                            },
                            {"role": "user", "content": bulky_text[:6000]},
                        ],
                    }
                    comp_resp, _, _ = router.route_chat(comp_body, preferred_tier="fast")
                    return str(comp_resp.get("choices", [{}])[0].get("message", {}).get("content", "")).strip()

                d_msgs, dstats = distill_last_user_message(
                    body["messages"],
                    semantic_fn=_fast_semantic_compress if distill_mode in {"auto", "semantic"} else None,
                )
                body["messages"] = d_msgs
                vce_headers.update({
                    "x-forge-distill-raw-tokens": str(dstats.original_tokens),
                    "x-forge-distill-final-tokens": str(dstats.distilled_tokens),
                    "x-forge-distill-saved-tokens": str(dstats.saved_tokens),
                    "x-forge-distill-stage": dstats.stage,
                })

            # 2. Gemini-style Adaptive Persona + Persistent Cross-Chat Memory
            if self.headers.get("x-forge-persona", "on").lower() != "off" and isinstance(body.get("messages"), list):
                persona_mode = "deep" if tier in {"reasoning", "mac"} else ("code" if tier == "code" else "balanced")
                body["messages"] = ensure_system_persona(
                    body["messages"],
                    memory_store.list_memories(limit=15),
                    mode=persona_mode,
                )

            # 3. Apply Virtual Context Engine (VCE) unless explicitly disabled
            if self.headers.get("x-forge-vce", "on").lower() != "off" and isinstance(body.get("messages"), list):
                opt_msgs, vstats = vce.optimize(body["messages"], session_id=session_id)
                body["messages"] = opt_msgs
                vce_headers.update({
                    "x-forge-vce-raw-tokens": str(vstats.raw_tokens),
                    "x-forge-vce-final-tokens": str(vstats.final_tokens),
                    "x-forge-vce-saved-tokens": str(vstats.saved_tokens),
                })

            if body.get("stream"):
                try:
                    node_name, stream_iter = router.stream_chat_sse(body, preferred_tier=tier)
                    self.send_response(200)
                    self._cors_headers()
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "close")
                    self.send_header("x-forge-node", node_name)
                    for hk, hv in vce_headers.items():
                        self.send_header(hk, hv)
                    self.end_headers()
                    for chunk in stream_iter:
                        self.wfile.write(chunk)
                        self.wfile.flush()
                except Exception as exc:  # noqa: BLE001
                    self._send_json(502, {"error": str(exc)})
                return

            try:
                resp, node_name, latency_ms = router.route_chat(body, preferred_tier=tier)
                extra = {
                    "x-forge-node": node_name,
                    "x-forge-latency-ms": str(latency_ms),
                    **vce_headers,
                }
                self._send_json(200, resp, extra_headers=extra)
            except Exception as exc:  # noqa: BLE001
                self._send_json(502, {"error": str(exc)})

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            print(f"[mesh] {self.address_string()} - {format % args}", flush=True)

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"edge-llm-forge Mesh Router listening on http://{host}:{port}/v1", flush=True)
    print(f"Configured active nodes: {', '.join(n.name for n in router.nodes)}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
