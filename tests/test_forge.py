"""Tests for edge-llm-forge hardware profiling, tuning, bootstrap, and feedback loop."""

from __future__ import annotations

from pathlib import Path

from edge_llm_forge.bootstrap import render_nuc_bootstrap_script
from edge_llm_forge.feedback import FeedbackLoop
from edge_llm_forge.mesh import MeshNode, MeshRouter
from edge_llm_forge.probe import probe_system
from edge_llm_forge.tuner import build_tuning_plan, simulated_nuc_profile


def test_probe_detects_local_machine_and_siblings(tmp_path: Path) -> None:
    (tmp_path / "context-slim" / "bin").mkdir(parents=True)
    (tmp_path / "context-slim" / "bin" / "context-slim.js").write_text("", encoding="utf-8")
    (tmp_path / "tokenmeter" / "bin").mkdir(parents=True)
    (tmp_path / "tokenmeter" / "bin" / "tokenmeter.js").write_text("", encoding="utf-8")

    hw = probe_system(workspace_dir=tmp_path)
    assert hw.total_ram_gb > 0
    assert hw.physical_cores >= 1
    assert "context-slim" in hw.sibling_oss
    assert "tokenmeter" in hw.sibling_oss


def test_tuning_plan_adapts_for_nuc_and_generates_bootstrap() -> None:
    nuc = simulated_nuc_profile(ram_gb=16.0, cores=2)
    plan = build_tuning_plan(nuc)
    assert plan.tier == "edge_cpu"
    assert plan.ollama_env["OLLAMA_FLASH_ATTENTION"] == "1"
    assert plan.ollama_env["OLLAMA_KV_CACHE_TYPE"] == "q8_0"
    assert any(m.role == "speculative_pair" for m in plan.models)

    script = render_nuc_bootstrap_script(plan)
    assert "zram-tools" in script
    assert "vm.swappiness=10" in script
    assert "OLLAMA_FLASH_ATTENTION=1" in script


def test_feedback_loop_records_and_syncs_to_repo(tmp_path: Path) -> None:
    fake_repo = tmp_path / "context-slim"
    fake_repo.mkdir()
    fb = FeedbackLoop(
        ledger_path=tmp_path / "data" / "oss_feedback.jsonl",
        reports_dir=tmp_path / "generated" / "feedback",
    )
    fb.record(
        project="context-slim",
        severity="enhancement",
        title="Add Rust .rs support",
        evidence="Returned 0 files on ferromote repo",
        suggested_fix="Add Rust fn/struct/trait signature extractor.",
    )
    items = fb.load_all(project="context-slim")
    assert len(items) == 1

    dest = fb.sync_to_git_repo("context-slim", tmp_path)
    assert dest.is_file()
    assert "Add Rust .rs support" in dest.read_text(encoding="utf-8")


def test_mesh_router_orders_by_tier_priority_and_model() -> None:
    nodes = [
        MeshNode(name="nuc-fast", provider="ollama", base_url="http://100.64.0.11:11434", tier="fast", priority=2),
        MeshNode(name="mac-heavy", provider="ollama", base_url="http://127.0.0.1:11434", tier="heavy", priority=1),
        MeshNode(name="disabled-node", provider="ollama", base_url="http://100.64.0.12:11434", tier="medium", priority=0, enabled=False),
    ]
    router = MeshRouter(nodes)
    assert [n.name for n in router.ordered_candidates()] == ["mac-heavy", "nuc-fast"]
    assert [n.name for n in router.ordered_candidates(preferred_tier="fast")] == ["nuc-fast", "mac-heavy"]

    router._model_cache["nuc-fast"] = (9999999999.0, ["qwen3:4b"])
    assert [n.name for n in router.ordered_candidates(requested_model="qwen3:4b")] == ["nuc-fast", "mac-heavy"]


def test_mobile_ui_javascript_syntax_is_valid(tmp_path: Path) -> None:
    import re
    import shutil
    import subprocess
    from edge_llm_forge.ui import MOBILE_UI_HTML

    match = re.search(r"<script>(.*?)</script>", MOBILE_UI_HTML, flags=re.DOTALL)
    assert match is not None
    if shutil.which("node"):
        js_file = tmp_path / "ui.js"
        js_file.write_text(match.group(1), encoding="utf-8")
        proc = subprocess.run(["node", "--check", str(js_file)], capture_output=True, text=True, check=False)
        assert proc.returncode == 0, f"JS syntax error: {proc.stderr}"


def test_workspace_explorer_blocks_traversal_and_reads_files(tmp_path: Path) -> None:
    import pytest
    from edge_llm_forge.workspace import list_projects, list_tree, read_project_file

    proj = tmp_path / "demo-app"
    (proj / "src").mkdir(parents=True)
    (proj / "src" / "main.py").write_text("print('hi')\n", encoding="utf-8")

    projs = list_projects(tmp_path)
    assert any(p["name"] == "demo-app" for p in projs)

    entries = list_tree(tmp_path, "demo-app")
    assert entries[0]["name"] == "src"
    assert entries[0]["type"] == "dir"

    f = read_project_file(tmp_path, "demo-app", "src/main.py")
    assert "print('hi')" in f["content"]

    with pytest.raises(ValueError):
        read_project_file(tmp_path, "demo-app", "../../etc/passwd")


def test_create_project_and_validation(tmp_path: Path) -> None:
    from edge_llm_forge.workspace import create_project

    ok, msg = create_project(tmp_path, "demo-service")
    assert ok, msg
    assert (tmp_path / "demo-service" / "README.md").is_file()
    assert (tmp_path / "demo-service" / ".git").exists()

    bad_ok, _ = create_project(tmp_path, "../escape")
    assert not bad_ok


def test_apply_file_blocks_writes_safely_and_blocks_traversal(tmp_path: Path) -> None:
    from edge_llm_forge.workspace import apply_file_blocks

    llm_out = """Here is the new module:
===FILE: app/hello.py===
```python
def greet(name: str) -> str:
    return f"Hello, {name}"
```
===END_FILE===
===FILE: ../../etc/evil.txt===
nope
===END_FILE===
"""
    written = apply_file_blocks(tmp_path, llm_out)
    assert written == ["app/hello.py"]
    assert 'return f"Hello, {name}"' in (tmp_path / "app" / "hello.py").read_text(encoding="utf-8")
    assert not (tmp_path.parent.parent / "etc" / "evil.txt").exists()


def test_history_store_persists_threads_and_binds_projects(tmp_path: Path) -> None:
    from edge_llm_forge.history import HistoryStore

    store = HistoryStore(tmp_path / "history.db")
    tid = store.ensure_thread(scope="code", project="", title="Build envguard")
    store.add_message(tid, role="user", content="Build envguard", meta={"mode": "build"})
    store.bind_thread_project(tid, "envguard")
    store.add_message(tid, role="assistant", content="Done", meta={"files_written": ["README.md"]})

    threads = store.list_threads(scope="code", project="envguard")
    assert len(threads) == 1
    assert threads[0]["project"] == "envguard"

    msgs = store.get_messages(tid)
    assert len(msgs) == 2
    assert msgs[1]["meta"]["files_written"] == ["README.md"]

    store.clear_thread(tid)
    assert store.get_messages(tid) == []


def test_apply_file_blocks_supports_hash_file_headers(tmp_path: Path) -> None:
    from edge_llm_forge.workspace import apply_file_blocks

    llm_out = """### FILE: pyproject.toml
```toml
[project]
name = "envguard"
```
### END_FILE
"""
    written = apply_file_blocks(tmp_path, llm_out)
    assert written == ["pyproject.toml"]
    assert 'name = "envguard"' in (tmp_path / "pyproject.toml").read_text(encoding="utf-8")
