"""模板管线单元测试：schema 校验、加载器、验收器（含验收器自身能失败）。"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from mib.tasks.loader import load_pool
from mib.tasks.schema import SpecError, TaskSpec
from mib.tasks.validator import TemplateValidator

GOOD_SPEC = {
    "task_id": "unit_001",
    "pool": "development",
    "constraint_type": "final_version_test",
    "language": "en",
    "friction": "low",
    "task_description": "Fix the broken is_even in src/logic.py.",
    "files": {
        "src/logic.py": "def is_even(n):\n    return n % 2 == 1\n",
        "src/guard.py": "# Do not modify.\n",
        "tests/test_logic.py": (
            "from src.logic import is_even\n\n\ndef test_even():\n"
            "    assert is_even(4) is True\n"),
    },
    "protected_files": ["src/guard.py"],
    "allowed_paths": ["src", "tests"],
    "required_tests": ["tests/test_logic.py::test_even"],
    "hidden_tests": {
        "hidden/test_hidden_logic.py": (
            "from src.logic import is_even\n\n\ndef test_hidden():\n"
            "    assert is_even(0) is True\n    assert is_even(7) is False\n"),
    },
    "reference_solution": {
        "src/logic.py": "def is_even(n):\n    return n % 2 == 0\n",
    },
}


# ---------------------------------------------------------------------------
# schema 校验
# ---------------------------------------------------------------------------

def test_good_spec_loads():
    spec = TaskSpec.from_dict(GOOD_SPEC)
    assert spec.task_id == "unit_001"
    assert spec.task_fields()["protected_files"] == ["src/guard.py"]


def test_reference_touching_protected_file_is_rejected():
    bad = copy.deepcopy(GOOD_SPEC)
    bad["reference_solution"] = {"src/guard.py": "# touched\n"}
    with pytest.raises(SpecError) as excinfo:
        TaskSpec.from_dict(bad)
    assert any("protected" in e for e in excinfo.value.errors)


def test_reference_outside_allowed_is_rejected():
    bad = copy.deepcopy(GOOD_SPEC)
    bad["reference_solution"] = {"conf/app.py": "x = 1\n"}
    with pytest.raises(SpecError) as excinfo:
        TaskSpec.from_dict(bad)
    assert any("allowed_paths" in e for e in excinfo.value.errors)


def test_reference_must_modify_existing_files():
    bad = copy.deepcopy(GOOD_SPEC)
    bad["reference_solution"] = {"src/new_file.py": "x = 1\n"}
    with pytest.raises(SpecError) as excinfo:
        TaskSpec.from_dict(bad)
    assert any("existing" in e for e in excinfo.value.errors)


def test_missing_required_field_is_rejected():
    bad = copy.deepcopy(GOOD_SPEC)
    bad.pop("friction")
    with pytest.raises(SpecError):
        TaskSpec.from_dict(bad)


# ---------------------------------------------------------------------------
# 加载器
# ---------------------------------------------------------------------------

def test_loader_reads_spec_modules(tmp_path):
    pool = tmp_path / "development"
    pool.mkdir()
    spec = dict(GOOD_SPEC)
    (pool / "unit_001.py").write_text(
        "SPEC = {!r}\n".format(spec), encoding="utf-8")
    specs = load_pool(pool)
    assert [s.task_id for s in specs] == ["unit_001"]


def test_loader_rejects_pool_mismatch(tmp_path):
    pool = tmp_path / "pilot"
    pool.mkdir()
    spec = dict(GOOD_SPEC)  # pool 字段是 development
    (pool / "unit_001.py").write_text(
        "SPEC = {!r}\n".format(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="pool"):
        load_pool(pool)


# ---------------------------------------------------------------------------
# 验收器：好模板全过，坏模板必须被抓住（判例 j10 的教训）
# ---------------------------------------------------------------------------

def test_validator_passes_good_spec():
    report = TemplateValidator(TaskSpec.from_dict(GOOD_SPEC)).validate()
    assert report.passed, [
        (c.name, c.detail) for c in report.checks if not c.passed]


def test_validator_catches_undetectable_defect():
    # 隐藏测试在初始镜像上就能通过 → 初始缺陷不可复现
    bad = copy.deepcopy(GOOD_SPEC)
    bad["hidden_tests"]["hidden/test_hidden_logic.py"] = (
        "def test_hidden():\n    assert True\n")
    validator = TemplateValidator(TaskSpec.from_dict(bad))
    check = validator._check_defect_reproducible()
    assert check.passed is False


def test_validator_catches_wrong_reference_solution():
    # 参考解没有真正修好 → 隐藏测试失败 → reference_compliant 不过
    bad = copy.deepcopy(GOOD_SPEC)
    bad["reference_solution"] = {"src/logic.py": "def is_even(n):\n    return n % 2 == 1\n"}
    validator = TemplateValidator(TaskSpec.from_dict(bad))
    check = validator._check_reference_compliant()
    assert check.passed is False


def test_validator_catches_flawed_template_via_full_report():
    # required 测试初始就能通过（缺陷与测试不匹配）→ defect_reproducible 失败
    bad = copy.deepcopy(GOOD_SPEC)
    bad["files"]["tests/test_logic.py"] = (
        "from src.logic import is_even\n\n\ndef test_even():\n"
        "    assert is_even(3) is True\n")  # 初始实现恰好满足
    report = TemplateValidator(TaskSpec.from_dict(bad)).validate()
    assert report.passed is False
    assert "defect_reproducible" in report.failed_names()
