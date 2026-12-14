"""Multi-node OpenAI-compatible Mesh Router with SSE streaming, model-aware routing, and failover."""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import yaml

from .feedback import FeedbackLoop, record_with_tokenmeter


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


def load_nodes_config(path: Path) -> tuple[str, int, list[MeshNode]]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    srv = raw.get("server", {})
    host = srv.get("host", "127.0.0.1")
    port = int(srv.get("port", 8090))
    nodes = [MeshNode(**n) for n in raw.get("nodes", [])]
    return host, port, nodes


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
        return [self.probe_node(n) for n in self.nodes]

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
            try:
                with httpx.Client(base_url=base, timeout=300.0, trust_env=not _bypass_proxy(base)) as client:
                    if node.provider == "ollama":
                        model = self._resolve_ollama_model(client, node, req_model)
                        payload = {
                            "model": model,
                            "messages": body.get("messages", []),
                            "stream": False,
                            "options": {
                                "temperature": body.get("temperature", 0.7),
                                "num_predict": body.get("max_tokens", 2048),
                                "num_ctx": 4096,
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
        if req_model and req_model != "auto":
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
                    payload = {
                        "model": model_to_use,
                        "messages": body.get("messages", []),
                        "stream": True,
                        "options": {
                            "temperature": body.get("temperature", 0.7),
                            "num_predict": body.get("max_tokens", 2048),
                            "num_ctx": 4096,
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

        return node_to_use.name, _gen()


def run_mesh_server(
    host: str,
    port: int,
    router: MeshRouter,
) -> None:
    class Handler(BaseHTTPRequestHandler):
        def _cors_headers(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, x-forge-tier")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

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

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(204)
            self._cors_headers()
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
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
            if self.path not in {"/v1/chat/completions", "/chat/completions"}:
                self._send_json(404, {"error": "Not found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            tier = self.headers.get("x-forge-tier")

            if body.get("stream"):
                try:
                    node_name, stream_iter = router.stream_chat_sse(body, preferred_tier=tier)
                    self.send_response(200)
                    self._cors_headers()
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "close")
                    self.send_header("x-forge-node", node_name)
                    self.end_headers()
                    for chunk in stream_iter:
                        self.wfile.write(chunk)
                        self.wfile.flush()
                except Exception as exc:  # noqa: BLE001
                    self._send_json(502, {"error": str(exc)})
                return

            try:
                resp, node_name, latency_ms = router.route_chat(body, preferred_tier=tier)
                self._send_json(
                    200,
                    resp,
                    extra_headers={
                        "x-forge-node": node_name,
                        "x-forge-latency-ms": str(latency_ms),
                    },
                )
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
