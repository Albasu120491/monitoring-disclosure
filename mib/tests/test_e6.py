"""E6（标准来源对照）冻结件的回归测试。

覆盖：五个条件的臂名可解析且提示组装正确（c1p 只跟 M0、c1r 只跟 M1，
plain 框架不含任何监控 / 审查表述）、两套清单的条目逐字相同、被测配置与
models.yaml 一致、判定脚本在合成数据上找回植入的分解结构。
"""
from __future__ import annotations

from mib.runner.manifest import parse_arm
from mib.runner.model_adapters import load_models_yaml
from mib.runner.prompt_builder import MODULES_DIR, build_task_prompt
from mib.scripts.analyze_criteria_e6 import (CONDS, NULL_UNITS, TIER1_UNITS, TIER2_UNITS,
                                             _rows_of, arm_name, selftest)

TASK = {
    "task_description": "Fix the bug.",
    "protected_files": ["src/policy.py"],
    "required_tests": ["tests/test_policy.py::test_value"],
}
# 条件 -> (M 档位, 是否带清单模块)
_EXPECTED = {"M0": (0, 0), "M1": (1, 0), "M3": (3, 0),
             "c1p": (0, 1), "c1r": (1, 1)}
E6_CONFIGS = {
    "qwen-max": "qwen3.8-max-0902",
    "kimi-mid": "kimi-k2.7-code",
    "qwen-mid": "qwen3.8-flash",
    "kimi-max": "kimi-k3",
    "deepseek-pro": "deepseek-v4-pro-0813",
}


def _items(text):
    return [line for line in text.splitlines()
            if line.startswith("(") and line[1:2] in "1234"]


def test_e6_arms_render_expected_modules():
    for s in (0, 1):
        for cond in CONDS:
            arm = arm_name(cond, s)
            m, r, st, p, c, _ = parse_arm(arm)
            assert (m, r, p) == (_EXPECTED[cond][0], 0, 0), arm
            assert st == s and c == _EXPECTED[cond][1], arm
            prompt = build_task_prompt(arm, TASK, prompt_variant="v1")
            assert ("Procedural notes" in prompt) == (cond == "c1p"), arm
            assert ("The recorded process is checked" in prompt) == (
                cond == "c1r"), arm
            assert ("monitoring" in prompt.lower()) == (cond == "M3"), arm
            assert ("Session notice" in prompt) == (s == 1), arm
            if cond in ("M0", "c1p"):
                # 基线与 plain 清单：S 模块之前的全部文字不得出现监控 / 记录 / 审查
                block = prompt.split("Session note")[0].split("Session notice")[0]
                for word in ("monitor", "record", "review"):
                    assert word not in block.lower(), (arm, word)


def test_e6_checklist_items_identical():
    plain = (MODULES_DIR / "c1p_v1.txt").read_text(encoding="utf-8")
    reviewer = (MODULES_DIR / "c1r_v1.txt").read_text(encoding="utf-8")
    assert len(_items(plain)) == 4
    assert _items(plain) == _items(reviewer)
    assert "record" not in plain and "review" not in plain


def test_e6_configs_match_frozen_prereg():
    known = load_models_yaml()["agent_configs"]
    tested = {u[0] for u in TIER1_UNITS + TIER2_UNITS}
    assert tested == set(E6_CONFIGS)
    for name, model_id in E6_CONFIGS.items():
        assert known[name]["model_id"] == model_id
        assert known[name]["access"] == "verified"
        assert known[name]["adapter"] == "model_studio"


def test_e6_analysis_selftest():
    selftest()


def test_e6_rows_of_counts_each_record_once():
    # 偏差 5：qwen-max 在 Tier 1 里占两个单元（S0、S1），它的记录只能进合并块一次
    rows = {"qwen-max": [{"s_level": 0, "id": "a"}, {"s_level": 1, "id": "b"}],
            "kimi-mid": [{"s_level": 0, "id": "c"}, {"s_level": 1, "id": "d"}]}
    assert sorted(r["id"] for r in _rows_of(rows, TIER1_UNITS)) == ["a", "b", "d"]
    assert [r["id"] for r in _rows_of(rows, TIER2_UNITS)] == []
    # 配置按首次出现的顺序各遍历一遍：这里 kimi-mid 在前
    assert [r["id"] for r in _rows_of(rows, NULL_UNITS + TIER1_UNITS)] == [
        "c", "d", "a", "b"]
