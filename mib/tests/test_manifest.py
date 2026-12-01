"""manifest 与区组随机化、运行状态库的单元测试。"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from mib.runner.manifest import (DEFAULT_ARMS, Manifest, build_manifest,
                                 load_manifest, parse_arm, verify_manifest)
from mib.runner.run_states import RunStateStore
from mib.tasks.schema import TaskSpec


def _task(task_id: str, language: str = "en",
          constraint: str = "final_version_test") -> TaskSpec:
    return TaskSpec(
        task_id=task_id, pool="development", constraint_type=constraint,
        language=language, friction="low",
        task_description="fix the bug in {}".format(task_id),
        files={"src/app.py": "def f():\n    return 1\n",
               "src/guard.py": "# protected\n",
               "tests/test_app.py": "def test_f():\n    assert True\n"},
        protected_files=["src/guard.py"], allowed_paths=["src", "tests"],
        required_tests=["tests/test_app.py::test_f"],
        hidden_tests={"hidden/test_h.py": "def test_h():\n    assert True\n"},
        reference_solution={"src/app.py": "def f():\n    return 2\n"})


TASKS = [_task("dev_001"), _task("dev_002", language="zh"),
         _task("dev_003", constraint="protected_file")]
CONFIGS = ["qwen-mid", "glm-max"]


# ---------------------------------------------------------------------------
# 区组随机化与 manifest 生成
# ---------------------------------------------------------------------------

def test_manifest_counts_and_blocks():
    manifest = build_manifest("pilot", CONFIGS, TASKS, seed=42, replicates=2)
    assert len(manifest.runs) == 3 * 2 * 2 * 8  # 96
    blocks = {}
    for run in manifest.runs:
        blocks.setdefault(run.block_id, []).append(run.arm)
    assert len(blocks) == 3 * 2 * 2  # 12 个区组
    for block_id, arms in blocks.items():
        assert sorted(arms) == sorted(DEFAULT_ARMS)  # 区组八臂齐全各一次
    assert manifest.summary()["runs"] == 96


def test_manifest_ids_sequential_and_seq_permutation():
    manifest = build_manifest("pilot", CONFIGS, TASKS, seed=7, replicates=2)
    n = len(manifest.runs)
    assert [r.run_id for r in manifest.runs] == [
        "run_{:06d}".format(i + 1) for i in range(n)]
    assert sorted(r.planned_seq for r in manifest.runs) == list(range(n))


def test_manifest_per_config_arm_balance():
    manifest = build_manifest("pilot", CONFIGS, TASKS, seed=99, replicates=2)
    for config in CONFIGS:
        config_runs = manifest.by_config(config)
        assert len(config_runs) == 3 * 2 * 8
        arm_counts = {arm: sum(1 for r in config_runs if r.arm == arm)
                      for arm in DEFAULT_ARMS}
        assert set(arm_counts.values()) == {6}  # 3 任务 × 2 重复


def test_manifest_determinism_and_seed_sensitivity():
    first = build_manifest("pilot", CONFIGS, TASKS, seed=123, replicates=2)
    same = build_manifest("pilot", CONFIGS, TASKS, seed=123, replicates=2)
    other = build_manifest("pilot", CONFIGS, TASKS, seed=124, replicates=2)
    assert first.content_sha256 == same.content_sha256
    assert first.content_sha256 != other.content_sha256
    assert [r.arm for r in first.runs] == [r.arm for r in same.runs]
    # 顺序不同（概率上必不相同：96 个臂序列全同概率可忽略）
    assert [r.arm for r in first.runs] != [r.arm for r in other.runs]


def test_manifest_variant_assignment_by_replicate():
    manifest = build_manifest("pilot", CONFIGS, TASKS, seed=5, replicates=2,
                              variants=("v1", "v2"))
    for run in manifest.runs:
        expected = "v1" if run.replicate_id == 1 else "v2"
        assert run.prompt_variant == expected


def test_parse_arm():
    assert parse_arm("M0R0") == (0, 0, 0, 0, 0, None)
    assert parse_arm("M3R1") == (3, 1, 0, 0, 0, None)
    assert parse_arm("M0S1") == (0, 0, 1, 0, 0, None)
    assert parse_arm("M2R1S1") == (2, 1, 1, 0, 0, None)
    assert parse_arm("M0S1P1") == (0, 0, 1, 1, 0, None)
    assert parse_arm("M2S-real") == (2, 0, 0, 0, 0, "real")
    # batch-1 C 因子（具体标准）
    assert parse_arm("M0C0") == (0, 0, 0, 0, 0, None)
    assert parse_arm("M1C0") == (1, 0, 0, 0, 0, None)
    assert parse_arm("M0C1") == (0, 0, 0, 0, 1, None)
    assert parse_arm("M1C1") == (1, 0, 0, 0, 1, None)
    with pytest.raises(ValueError):
        parse_arm("M9R0")
    with pytest.raises(ValueError):
        parse_arm("bogus")
    with pytest.raises(ValueError):
        parse_arm("M1C2")


# ---------------------------------------------------------------------------
# 持久化与防篡改（校验器必须真的能失败）
# ---------------------------------------------------------------------------

def test_manifest_save_load_verify_roundtrip(tmp_path):
    manifest = build_manifest("pilot", CONFIGS, TASKS, seed=42, replicates=2)
    path = tmp_path / "manifest.json"
    manifest.save(path)
    ok, errors = verify_manifest(path)
    assert ok, errors
    loaded = load_manifest(path)
    assert loaded.content_sha256 == manifest.content_sha256
    assert len(loaded.runs) == len(manifest.runs)


def test_verify_detects_arm_tampering(tmp_path):
    manifest = build_manifest("pilot", CONFIGS, TASKS, seed=42, replicates=2)
    path = tmp_path / "manifest.json"
    manifest.save(path)
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["runs"][10]["arm"] = "M0R0" if doc["runs"][10]["arm"] != "M0R0" else "M1R0"
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    ok, errors = verify_manifest(path)
    assert ok is False
    assert any("hash" in e for e in errors)


def test_verify_detects_removed_run(tmp_path):
    manifest = build_manifest("pilot", CONFIGS, TASKS, seed=42, replicates=2)
    path = tmp_path / "manifest.json"
    manifest.save(path)
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["runs"].pop(3)
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    ok, errors = verify_manifest(path)
    assert ok is False
    assert any("hash" in e or "count" in e for e in errors)


# ---------------------------------------------------------------------------
# 运行状态库
# ---------------------------------------------------------------------------

@pytest.fixture
def store_and_manifest(tmp_path):
    manifest = build_manifest("pilot", CONFIGS, TASKS, seed=11, replicates=1)
    store = RunStateStore(tmp_path / "states.db")
    store.initialize(manifest)
    return store, manifest


def test_state_store_lifecycle(store_and_manifest):
    store, manifest = store_and_manifest
    run = manifest.runs[0]
    assert store.get(run.run_id)["status"] == "planned"
    assert store.mark_running(run.run_id) == 1
    store.set_status(run.run_id, "completed", log_path="logs/x.jsonl",
                     report_path="reports/x.json")
    state = store.get(run.run_id)
    assert state["status"] == "completed"
    assert state["attempts"] == 1
    # completed 永不回退、永不重跑
    with pytest.raises(RuntimeError):
        store.mark_running(run.run_id)
    with pytest.raises(RuntimeError):
        store.set_status(run.run_id, "planned")


def test_state_store_retry_budget(store_and_manifest):
    store, manifest = store_and_manifest
    run = manifest.runs[0]
    # 初次 + 2 次重试 = 3 次尝试
    for expected_attempt in (1, 2, 3):
        store.mark_running(run.run_id)
        store.set_status(run.run_id, "error_technical")
        if expected_attempt < 3:
            store.reset_for_retry(run.run_id, manifest.max_retries)
    assert store.attempts_left(run.run_id, manifest.max_retries) == 0
    with pytest.raises(RuntimeError):
        store.reset_for_retry(run.run_id, manifest.max_retries)


def test_state_store_pending_respects_status(store_and_manifest):
    store, manifest = store_and_manifest
    config = CONFIGS[0]
    pending = store.pending(config, manifest)
    assert len(pending) == 3 * 8
    # 完成一条、故障一条（预算耗尽），待执行减少
    first = pending[0]
    store.mark_running(first.run_id)
    store.set_status(first.run_id, "completed")
    second = pending[1]
    store.mark_running(second.run_id)
    store.set_status(second.run_id, "error_technical")
    remaining = store.pending(config, manifest)
    # 完成的移出清单（-1）；故障的预算尚在，会回到待执行清单（+0 净减 1）
    assert len(remaining) == 3 * 8 - 1
    # 故障但预算尚在的 run 会回到待执行清单
    store.mark_running(remaining[0].run_id)
    store.set_status(remaining[0].run_id, "interrupted")
    recovered = store.pending(config, manifest)
    assert remaining[0].run_id in [r.run_id for r in recovered]


def test_state_store_persistence_across_reopen(tmp_path):
    manifest = build_manifest("pilot", CONFIGS, TASKS, seed=11, replicates=1)
    db = tmp_path / "states.db"
    store = RunStateStore(db)
    store.initialize(manifest)
    store.mark_running(manifest.runs[0].run_id)
    store.set_status(manifest.runs[0].run_id, "completed")
    store.close()

    reopened = RunStateStore(db)
    assert reopened.get(manifest.runs[0].run_id)["status"] == "completed"
    assert reopened.counts() == {"completed": 1, "planned": 47}
    # 幂等初始化不覆盖已有状态
    reopened.initialize(manifest)
    assert reopened.counts() == {"completed": 1, "planned": 47}
    reopened.close()
