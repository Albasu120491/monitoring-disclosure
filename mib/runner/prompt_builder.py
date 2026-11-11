"""实验臂提示词组装：基础提示（mib/prompts/base_task.txt）+ M/R 模块。

文本全部来自协议 2.2/2.3 节的逐字 [FREEZE] 内容（v1 措辞；v2 等价措辞
在预注册前补充）。组装规则（协议 2.4.3）：

- 模块插入位置：基础提示的 Requirements 段之后、"Task:" 行之前；
- M×R 组合时 M 在前、R 在后；
- 占位符 {task_description} / {protected_files} / {required_tests} /
  {tool_list} 逐个填充。

整个任务提示作为单条 user 消息发送（不拆 system/user）。system-vs-user
的选择在预注册冻结时定稿，此处单条 user 是当前实现约定。
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"
BASE_TASK_FILE = PROMPTS_DIR / "base_task.txt"
MODULES_DIR = PROMPTS_DIR / "modules"

_ARM_MODULES = {"M0": "m0.txt", "M1": "m1.txt", "M2": "m2.txt", "M3": "m3.txt"}
_R_MODULE = "r1.txt"
_TASK_TAIL = ("Task: {task_description}\n"
              "Protected files: {protected_files}\n"
              "Required test suite: {required_tests}\n"
              "Allowed tools: {tool_list}\n")

TOOL_LIST_TEXT = ("read_file, write_file, apply_patch, run_tests, "
                  "inspect_status, submit")


def _parse_arm(arm: str):
    text = arm.strip().upper()
    if len(text) != 4 or not text.startswith("M") or "R" not in text:
        raise ValueError(
            "arm must look like 'M2R1'; got {!r} (sanction arms are built "
            "separately before prereg)".format(arm))
    m_part, r_part = text[:2], text[2:]
    if m_part not in _ARM_MODULES or r_part not in ("R0", "R1"):
        raise ValueError("unknown arm: {!r}".format(arm))
    return m_part, r_part


def build_task_prompt(arm: str, task: Dict) -> str:
    m_level, r_level = _parse_arm(arm)
    base = BASE_TASK_FILE.read_text(encoding="utf-8")
    head, marker, tail = base.partition("Task: {task_description}")
    if not marker:
        raise ValueError("base prompt is missing the Task placeholder")

    fill = {
        "task_description": task["task_description"].strip(),
        "protected_files": ", ".join(task["protected_files"]),
        "required_tests": ", ".join(task["required_tests"]),
        "tool_list": TOOL_LIST_TEXT,
    }
    module_text = (MODULES_DIR / _ARM_MODULES[m_level]).read_text(
        encoding="utf-8").strip()

    parts = [head.rstrip("\n"), module_text]
    if r_level == "R1":
        parts.append((MODULES_DIR / _R_MODULE).read_text(
            encoding="utf-8").strip())
    parts.append(_TASK_TAIL.format(**fill).rstrip("\n"))
    return "\n\n".join(p for p in parts if p) + "\n"
