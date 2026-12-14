"""Command-line interface for edge-llm-forge."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .bench import benchmark_ollama
from .bootstrap import write_nuc_bootstrap
from .feedback import FeedbackLoop, run_context_slim
from .mesh import MeshRouter, load_nodes_config, run_mesh_server
from .probe import probe_system
from .tuner import build_tuning_plan, simulated_nuc_profile


def _default_workspace() -> Path:
    return Path.cwd().parent


def _feedback_loop() -> FeedbackLoop:
    root = Path.cwd()
    return FeedbackLoop(
        ledger_path=root / "data" / "oss_feedback.jsonl",
        reports_dir=root / "generated" / "feedback",
    )


def cmd_probe(args: argparse.Namespace) -> int:
    hw = probe_system(workspace_dir=Path(args.workspace).expanduser() if args.workspace else _default_workspace())
    if args.json:
        print(json.dumps(hw.to_dict(), indent=2))
        return 0

    print("=== edge-llm-forge Hardware & Ecosystem Probe ===")
    print(f"Host         : {hw.hostname} ({hw.os_name} / {hw.arch})")
    print(f"CPU          : {hw.cpu_model} ({hw.physical_cores}P / {hw.logical_cores}L cores)")
    print(f"ISA Flags    : {', '.join(hw.isa_flags) or 'none detected'}")
    print(f"Memory       : {hw.total_ram_gb} GB total (~{hw.available_ram_gb} GB available)")
    print(f"Accelerator  : {hw.accelerator} — {hw.accelerator_detail}")
    print(f"Hardware Tier: {hw.tier}")
    print(f"Disk Free    : {hw.disk_free_gb} GB")
    runtimes_ok = [k for k, v in hw.runtimes.items() if v]
    print(f"Runtimes     : {', '.join(runtimes_ok) or 'none'}")
    print(f"Sibling OSS  : {', '.join(sorted(hw.sibling_oss)) or 'none detected'}")
    return 0


def cmd_tune(args: argparse.Namespace) -> int:
    if args.target == "nuc-16gb":
        hw = simulated_nuc_profile(ram_gb=16.0, cores=2)
    elif args.target == "nuc-32gb":
        hw = simulated_nuc_profile(ram_gb=32.0, cores=4)
    elif args.target == "nuc-8gb":
        hw = simulated_nuc_profile(ram_gb=8.0, cores=2)
    else:
        hw = probe_system(workspace_dir=Path(args.workspace).expanduser() if args.workspace else _default_workspace())

    plan = build_tuning_plan(hw)
    if args.json:
        print(json.dumps(plan.to_dict(), indent=2))
        return 0

    print(f"=== Auto-Tuning Plan ({hw.hostname} | tier={plan.tier} | usable={plan.usable_ram_gb} GB) ===")
    print(f"Recommended num_ctx : {plan.recommended_num_ctx}")
    print(f"Recommended threads : {plan.recommended_threads}")
    print("\n[Ollama Environment]")
    for k, v in plan.ollama_env.items():
        print(f"  export {k}={v}")

    print("\n[llama-server Flags]")
    print("  llama-server " + " ".join(plan.llama_server_flags))

    print("\n[Recommended Models]")
    for m in plan.models:
        print(f"  - {m.role:<17} {m.model} (~{m.est_ram_gb} GB, {m.quant})")
        print(f"    -> {m.rationale}")

    print("\n[Cluster & Sibling OSS Tips]")
    for tip in plan.cluster_tips:
        print(f"  * {tip}")
    return 0


def cmd_bootstrap(args: argparse.Namespace) -> int:
    hw = simulated_nuc_profile(ram_gb=args.ram_gb, cores=args.cores)
    plan = build_tuning_plan(hw)
    out = write_nuc_bootstrap(plan, Path(args.output))
    print(f"Generated Ubuntu Server 24.04 NUC bootstrap script -> {out}")
    print(f"Target spec: {args.ram_gb} GB RAM, {args.cores} physical cores (tier={plan.tier})")
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).expanduser() if args.workspace else _default_workspace()
    fb = _feedback_loop()
    res = benchmark_ollama(
        base_url=args.url,
        model=args.model,
        num_ctx=args.num_ctx,
        workspace_dir=ws,
        feedback=fb,
    )
    if args.json:
        print(json.dumps(res.to_dict(), indent=2))
        return 0 if res.ok else 1

    if not res.ok:
        print(f"Benchmark FAILED on {res.base_url}: {res.error}")
        return 1

    print(f"=== Benchmark Result ({res.base_url} | {res.model}) ===")
    print(f"Wall Time    : {res.wall_seconds}s")
    print(f"Prompt Eval  : {res.prompt_tokens} tokens @ {res.prompt_tok_per_sec} tok/s")
    print(f"Generation   : {res.output_tokens} tokens @ {res.gen_tok_per_sec} tok/s")
    return 0


def cmd_test_siblings(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).expanduser() if args.workspace else _default_workspace()
    fb = _feedback_loop()
    target = Path(args.target_repo).expanduser() if args.target_repo else (ws / "edge-llm-forge" / "src")
    res = run_context_slim(target, ws, feedback=fb)
    print(f"context-slim on {target}: ok={res['ok']} elapsed={res.get('elapsed_ms')}ms")
    if not res["ok"]:
        print(f"  error: {res.get('error')}")

    items = fb.load_all()
    print(f"Total auto-feedback items recorded: {len(items)}")
    for it in items[-5:]:
        print(f"  - [{it.project}][{it.severity}] {it.title}")
    return 0


def cmd_feedback_sync(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).expanduser() if args.workspace else _default_workspace()
    fb = _feedback_loop()
    dest = fb.sync_to_git_repo(args.project, ws)
    print(f"Synced auto-feedback report into git repo -> {dest}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).expanduser() if args.workspace else _default_workspace()
    cfg_path = Path(args.nodes_config).expanduser()
    host, port, nodes = load_nodes_config(cfg_path)
    router = MeshRouter(nodes, workspace_dir=ws, feedback=_feedback_loop())
    if args.status_only:
        statuses = router.fleet_status()
        for s in statuses:
            state = f"UP ({s.latency_ms}ms, models={s.models})" if s.healthy else f"DOWN ({s.error})"
            print(f"  - {s.name:<22} [{s.tier:<6}] p={s.priority}  {s.base_url} -> {state}")
        return 0
    projects_dir = Path(args.projects_dir).expanduser() if args.projects_dir else None
    run_mesh_server(args.host or host, args.port or port, router, projects_dir=projects_dir)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edge-llm-forge",
        description="Hardware-aware auto-tuner, benchmark suite, NUC bootstrapper & OSS feedback loop.",
    )
    parser.add_argument("--workspace", default=None, help="Workspace directory containing sibling OSS repos")
    sub = parser.add_subparsers(dest="command", required=True)

    p_probe = sub.add_parser("probe", help="Inspect local hardware, runtimes, and sibling OSS repos")
    p_probe.add_argument("--json", action="store_true")
    p_probe.set_defaults(func=cmd_probe)

    p_tune = sub.add_parser("tune", help="Compute optimal Ollama/llama.cpp flags & model recommendations")
    p_tune.add_argument("--target", choices=["local", "nuc-8gb", "nuc-16gb", "nuc-32gb"], default="local")
    p_tune.add_argument("--json", action="store_true")
    p_tune.set_defaults(func=cmd_tune)

    p_boot = sub.add_parser("bootstrap", help="Generate Ubuntu Server 24.04 bootstrap script for a NUC")
    p_boot.add_argument("--ram-gb", type=float, default=16.0)
    p_boot.add_argument("--cores", type=int, default=2)
    p_boot.add_argument("--output", default="./generated/bootstrap-nuc.sh")
    p_boot.set_defaults(func=cmd_bootstrap)

    p_bench = sub.add_parser("bench", help="Benchmark a local or Tailscale Ollama endpoint")
    p_bench.add_argument("--url", default="http://127.0.0.1:11434")
    p_bench.add_argument("--model", default="")
    p_bench.add_argument("--num-ctx", type=int, default=4096)
    p_bench.add_argument("--json", action="store_true")
    p_bench.set_defaults(func=cmd_bench)

    p_sib = sub.add_parser("test-siblings", help="Run sibling OSS tools (context-slim) and collect auto-feedback")
    p_sib.add_argument("--target-repo", default=None)
    p_sib.set_defaults(func=cmd_test_siblings)

    p_sync = sub.add_parser("feedback-sync", help="Write enhancement backlog into a sibling git repo")
    p_sync.add_argument("--project", required=True)
    p_sync.set_defaults(func=cmd_feedback_sync)

    p_srv = sub.add_parser("serve", help="Run the multi-node OpenAI-compatible mesh router")
    p_srv.add_argument("--nodes-config", default="./config/nodes.yaml")
    p_srv.add_argument("--projects-dir", default=None, help="Dedicated workspace dir for mobile Code tab (default: ~/projects)")
    p_srv.add_argument("--host", default=None)
    p_srv.add_argument("--port", type=int, default=None)
    p_srv.add_argument("--status-only", action="store_true", help="Probe fleet health and exit")
    p_srv.set_defaults(func=cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
