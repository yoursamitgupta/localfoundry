from pathlib import Path

from edge_llm_forge.distiller import distill_last_user_message, distill_prompt
from edge_llm_forge.memory import UserMemoryStore, ensure_system_persona


def test_distill_prompt_deterministic_and_code_safe():
    bulky = (
        "Hey there, I was wondering if you could please help me debug this issue. "
        "Basically, to be honest, our service crashes on startup.\n"
        "Our service crashes on startup after updating the pool.\n"
        "Our service crashes on startup after updating the pool.\n"
        "2026-01-01T10:00:01Z INFO retrying db connection worker-1\n"
        "2026-01-01T10:00:02Z INFO retrying db connection worker-1\n"
        "2026-01-01T10:00:03Z INFO retrying db connection worker-1\n"
        "```python\ndef run():\n    raise RuntimeError('db timeout')\n```\n"
        "Thanks in advance! Please let me know what you think."
    )
    res = distill_prompt(bulky, min_tokens=20)
    assert res.applied is True
    assert res.stage == "deterministic"
    assert res.saved_tokens > 15
    assert res.preserved_code_blocks == 1
    assert "raise RuntimeError('db timeout')" in res.distilled_prompt
    assert "repeated 2 more time(s)" in res.distilled_prompt


def test_distill_prompt_stage2_semantic_hook():
    long_prose = " ".join(["Please explain how distributed consensus works in practice for small clusters."] * 25)
    # Use a distinct non-repeating bulky text so Stage 1 doesn't collapse it below threshold
    unique_bulky = "\n".join(
        f"Requirement {i}: the local router must balance traffic across node {i} with low latency and zero cloud egress."
        for i in range(30)
    )
    res = distill_prompt(
        unique_bulky,
        min_tokens=20,
        semantic_threshold=100,
        semantic_fn=lambda _txt: "Goal: Design a zero-egress multi-node local router balancing traffic across 30 nodes.",
    )
    assert res.applied is True
    assert res.stage == "semantic"
    assert res.saved_pct >= 70
    assert long_prose  # silence unused warning


def test_distill_last_user_message_only_touches_latest_user():
    msgs = [
        {"role": "system", "content": "Be helpful."},
        {"role": "user", "content": "Short question?"},
        {"role": "assistant", "content": "Short answer."},
        {
            "role": "user",
            "content": (
                "Hey there, basically I was wondering if you could please help me.\n"
                "2026-01-01T00:00:01Z WARN socket stalled on peer 10.0.0.1\n"
                "2026-01-01T00:00:02Z WARN socket stalled on peer 10.0.0.1\n"
                "2026-01-01T00:00:03Z WARN socket stalled on peer 10.0.0.1\n"
                "2026-01-01T00:00:04Z WARN socket stalled on peer 10.0.0.1\n"
                "Thanks in advance!"
            ),
        },
    ]
    updated, res = distill_last_user_message(msgs, min_tokens=20)
    assert res.applied is True
    assert updated[1]["content"] == "Short question?"
    assert "repeated 3 more time(s)" in updated[-1]["content"]


def test_user_memory_store_and_persona(tmp_path: Path):
    store = UserMemoryStore(tmp_path / "memory.db")
    item = store.add_memory("Prefers concise Python & Flutter answers", category="style")
    assert item["id"] > 0

    mems = store.list_memories()
    assert len(mems) == 1
    assert mems[0]["fact"] == "Prefers concise Python & Flutter answers"

    enriched = ensure_system_persona([{"role": "user", "content": "Hi"}], mems, mode="deep")
    assert enriched[0]["role"] == "system"
    assert "Prefers concise Python & Flutter answers" in enriched[0]["content"]
    assert "step-by-step" in enriched[0]["content"]

    assert store.delete_memory(item["id"]) is True
    assert store.list_memories() == []
